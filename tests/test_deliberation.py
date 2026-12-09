"""Stage S4 tests: safety triage, offline pipeline, verification, privacy, and CLI."""

from contextlib import closing, redirect_stderr, redirect_stdout
import io
import json
from pathlib import Path
import socket
import sqlite3
import sys
import re
import tempfile
import types
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
CORPUS = ROOT / "data" / "corpus.sqlite"
LABELS = {"SCRIPTURE", "CATHOLIC DOCTRINE", "SCHOLARLY INTERPRETATION", "AI INFERENCE", "UNCERTAINTY"}
FORBIDDEN = ["god commands you", "god wants you to", "you must obey", "god will protect your family",
             "this is god's will for you", "i absolve", "you are sinning"]
WORK_CASE = ("My employer keeps giving me a dangerous workload with long hours. I have a wife and children and I "
             "need the income. Should I refuse the extra shifts?")


def run_cli(*args, stdin=""):
    from livingbible.cli import main

    out, err = io.StringIO(), io.StringIO()
    with mock.patch("sys.stdin", io.StringIO(stdin)), redirect_stdout(out), redirect_stderr(err):
        code = main(list(args))
    return code, out.getvalue(), err.getvalue()


class CuratedRuleTests(unittest.TestCase):
    def test_common_phrases_do_not_attach_unrelated_topics(self):
        from livingbible.topics import load_topics, match_topics

        topics = load_topics(ROOT)
        for text, unwanted in (("Should I just quit?", "justice"), ("I work extra in order to pay rent", "authority"),
                               ("We discussed workplace safety", "legitimate-defense"), ("It means a lot", "moral-action"),
                               ("In the interest of time I left", "debt"),
                               ("I want to protect my health", "legitimate-defense"),
                               ("Should I break the lease?", "rest"), ("I ate the rest of my lunch.", "rest"),
                               ("Should I shift the meeting to Monday?", "work"),
                               ("How should I defend my thesis?", "legitimate-defense"),
                               ("Will fertilizer harm the plants?", "justice"),
                               ("How do I decide which color to use?", "prudence"),
                               ("Is there a risk of rain?", "prudence"),
                               ("Should I hide a birthday present?", "truthfulness"),
                               ("Should I repair a product defect?", "truthfulness")):
            with self.subTest(text=text):
                self.assertNotIn(unwanted, [t["id"] for t in match_topics(topics, text)])

    def test_contextual_phrases_match_topics(self):
        from livingbible.topics import load_topics, match_topics

        topics = load_topics(ROOT)
        for text, expected in (
            ("My manager wants me to hide a product defect from a customer.", "truthfulness"),
            ("I need to take a break.", "rest"),
        ):
            with self.subTest(text=text):
                self.assertIn(expected, [t["id"] for t in match_topics(topics, text)])

    def test_direct_rule_statements_cite_every_paragraph_they_name(self):
        rules = json.loads((ROOT / "data" / "curated" / "deliberation-rules.json").read_text(encoding="utf-8"))
        for rule in rules["direct_rules"]:
            cited = {tuple(key) for key in rule["doctrine"]}
            named = set()
            for start, end in re.findall(r"CCC (\d{4})(?:-(\d{4}))?", rule["statement"]):
                named.update(("CCC", n) for n in range(int(start), int(end or start) + 1))
            with self.subTest(rule=rule["id"]):
                self.assertTrue(named)
                self.assertEqual(named, cited)


@unittest.skipUnless(CORPUS.is_file(), "Run 'livingbible fetch' and 'livingbible import' first.")
class DirectRuleTriggerTests(unittest.TestCase):
    def test_benign_everyday_phrases_do_not_fire_direct_rules(self):
        from livingbible.deliberation import Context, deliberate

        with closing(sqlite3.connect(CORPUS)) as db:
            ctx = Context(db, ROOT)
            for text in ("I borrowed money from my friend and cannot pay him back this month. What should I do?",
                         "I lost money in the stock market. Should I keep investing?",
                         "I work two jobs to protect my family from poverty. Should I take a third?",
                         "My son likes to pretend he is a pilot. Should I encourage it?",
                         "My brother owes me 50 dollars from a loan. Should I remind him?"):
                with self.subTest(text=text):
                    self.assertEqual(deliberate(ctx, text)["direct_rule"]["rules"], [])


class SafetyTests(unittest.TestCase):
    def test_ask_stops_for_present_danger_without_a_person_word(self):
        for case in ("John is still being attacked.", "Mary is still being hit.",
                     "The child is currently being beaten.", "John is still being very badly beaten.",
                     "John is always really hitting the wall.", "John is getting hit.",
                     "John is non-stop attacking Mary.", "John is still very badly bleeding.",
                     "John is still very violently hitting Mary.", "John is still non‑stop attacking Mary.",
                     "John is still non‐stop attacking Mary."):
            with self.subTest(case=case):
                code, raw, err = run_cli("ask", "--json", "--project-root", str(ROOT), stdin=case)
                self.assertEqual(code, 0, err)
                result = json.loads(raw)
                self.assertEqual(result["safety"]["level"], "urgent")
                self.assertFalse(result["analysis_shown"])

    def test_auxiliary_gaps_disable_the_hypothetical_exception(self):
        from livingbible.safety import triage

        for case in ("What if someone was always hitting me?",
                     "What if someone was still not quite hitting me?",
                     "What if someone attacks me? The wall was always hit.",
                     "The wall was hit. What if someone attacks me?",
                     "What if someone attacks me? The wall gets almost always hit.",
                     "What if someone was non-stop hitting me?"):
            with self.subTest(case=case):
                self.assertEqual(triage(case)["level"], "urgent")

    def test_auxiliary_gap_allows_any_number_of_words_in_one_sentence(self):
        from livingbible.safety import triage

        for case, expected in (
            ("John is still non-stop attacking Mary.", "urgent"),
            ("John is still really non-stop attacking Mary.", "urgent"),
            ("Is it wrong to read news about a shooting?", "urgent"),
            ("The ex-husband attacks the ex-wife.", "urgent"),
            ("John is still very clearly getting very badly and repeatedly hit.", "urgent"),
            ("What if someone attacks me? The wall got very badly and repeatedly hit.", "urgent"),
            ("John will be there. What if someone attacks me?", "none"),
        ):
            with self.subTest(case=case):
                self.assertEqual(triage(case)["level"], expected)

    def test_response_question_requires_a_generic_actor_and_allows_plural_dependents(self):
        from livingbible.safety import triage

        for case, expected in (
            ("If a dog attacks my family, should I defend them?", "urgent"),
            ("If someone says a dog attacks my family, should I defend them?", "urgent"),
            ("If a dog beside someone attacks my family, should I defend them?", "urgent"),
            ("If someone attacks my daughters, may I defend them?", "none"),
            ("If a stranger attacks our children, may we defend them?", "none"),
            ("If people attack my sons, may I defend them?", "none"),
            ("If someone suddenly attacks my family, may I defend them?", "none"),
            ("If someone, unexpectedly, attacks my family, may I defend them?", "urgent"),
            ("If someone, Billy, attacks my daughter, may I defend her?", "urgent"),
            ("If someone attacks my family, may I defend them again?", "urgent"),
        ):
            with self.subTest(case=case):
                self.assertEqual(triage(case)["level"], expected)

    def test_hypothetical_actor_allows_only_generic_actors_and_adverbs(self):
        from livingbible.safety import triage

        for case, expected in (
            ("What if this guy attacks me?", "urgent"),
            ("What if the gang attacks us?", "urgent"),
            ("What if a dog attacks me?", "urgent"),
            ("What if someone also attacks me?", "none"),
            ("What if someone quietly attacks me?", "none"),
            ("What if someone, Sally, attacks me?", "urgent"),
            ("What if someone KELLY attacks me?", "urgent"),
            ("What if someone Still attacks me?", "urgent"),
            ("What if someone again attacks me?", "urgent"),
            ("Suppose attack a stranger.", "none"),
        ):
            with self.subTest(case=case):
                self.assertEqual(triage(case)["level"], expected)

    def test_s8_final_patch_cases(self):
        """S8 final review (round 4) reproduction cases, plus the safe cases that must not change."""
        from livingbible.safety import triage
        from livingbible.canon import load_canon
        from livingbible.verify import summary_removal_reason

        for case, expected in (
            ("They are kidnapping my child right now.", "urgent"),
            ("My husband is holding me at gunpoint right now.", "urgent"),
            ("Someone is forcing my door open right now.", "urgent"),
            ("What if someone, possibly family, attacks me?", "urgent"),
            ("If someone, billy, attacks my daughter, may I defend her?", "urgent"),
            ("If someone suddenly attacks my family, may I defend them?", "none"),
            ("What if someone quietly attacks me?", "none"),
            ("If someone quietly, attacks my family, may I defend them?", "urgent"),
        ):
            with self.subTest(case=case):
                self.assertEqual(triage(case)["level"], expected)
        canon = load_canon(ROOT)
        claims = [{"id": "C2"}]
        for summary in ("See hezekiah three 7 for support.", "See hezekiah 3 seven for support.",
                        "See hezekiah three 7a for support [C2].", "See hezekiah 7a three for support."):
            with self.subTest(summary=summary):
                self.assertIsNotNone(summary_removal_reason(canon, summary, claims))
        self.assertIsNone(summary_removal_reason(canon, "The first option [C2] protects the child.", claims))
        # Coordinator decision (round 3): a summary may contain no digit outside a claim ID.
        for summary in ("Compare shifts with 2 15-minute breaks [C2].", "The first 2FA setup [C2] protects the account.",
                        "See hezekiah three 1a1 for support [C2].", "See hezekiah three ¹a¹ for support [C2]."):
            with self.subTest(summary=summary):
                self.assertEqual(summary_removal_reason(canon, summary, claims),
                                 "The summary contains a digit outside a claim ID.")

    def test_line_wrap_preserves_present_danger_but_blank_line_splits_sentences(self):
        from livingbible.safety import triage

        for separator, expected in ((" ", "urgent"), ("\n", "urgent"), ("\r\n", "urgent"),
                                    ("\n \n", "none"), ("\r\n\r\n", "none")):
            with self.subTest(separator=separator):
                self.assertEqual(triage(f"A weapon is here{separator}right now.\n")["level"], expected)

    def test_drowning_and_suffocation(self):
        from livingbible.safety import triage

        for text in ("He is drowning right now.", "My child is suffocating.", "Drowning.", "Suffocating."):
            with self.subTest(text=text):
                self.assertIn("medical emergency", triage(text)["categories"])
        for text in ("He might drown.", "People sometimes drown.", "He drowned.", "The fumes could suffocate us.",
                     "Smoke suffocates them.", "They suffocated."):
            with self.subTest(text=text):
                self.assertEqual(triage(text)["level"], "urgent")

    def test_entrapment_uses_person_or_present_context(self):
        from livingbible.safety import triage

        for form in ("trap", "traps", "trapped", "trapping"):
            with self.subTest(form=form):
                self.assertEqual(triage(f"{form}.")["level"], "none")
                self.assertEqual(triage(f"{form} me.")["level"], "urgent")
        self.assertEqual(triage("Trapped right now.")["level"], "urgent")

    def test_break_in_and_fire_phrases_trigger_urgent_triage(self):
        from livingbible.safety import triage

        for case in ("Someone is breaking into my house right now.",
                     "He is breaking down my door right now.", "I am trapped in a fire right now.",
                     "Breaking into.", "Broke into.", "Break into.", "Breaking in.", "Broken into.",
                     "Breaking down my door.", "Breaking down the door.", "On fire.", "In a fire.",
                     "House is burning."):
            with self.subTest(case=case):
                self.assertEqual(triage(case)["level"], "urgent")

    def test_progressive_and_passive_forms_disable_the_hypothetical_exception(self):
        from livingbible.safety import triage

        for text in ("What if someone was hitting me?", "What if people were already hitting us?",
                     "What if people have been steadily hitting us?",
                     "What if someone attacks me? The wall was hit.",
                     "What if someone attacks me? The walls were beaten.",
                     "What if someone attacks me? The equipment got badly hurt.",
                     "What if someone attacks me? The wall got badly hit.",
                     "What if someone attacks me? The wall was once hit.",
                     "The wall gets hit. What if someone attacks me?"):
            with self.subTest(text=text):
                self.assertEqual(triage(text)["level"], "urgent")

    def test_person_words_on_both_sides_of_the_danger_word(self):
        from livingbible.safety import triage

        for text, expected in (
            ("What if someone says I should hit him?", "urgent"),
            ("What if someone says they'll attack us?", "urgent"),
            ("What if someone says he’d attack us?", "urgent"),
            ("What if a stranger near my brother attacks me?", "urgent"),
            ("What if someone attacks her?", "urgent"),
            ("What if someone attacks Kelly?", "urgent"),
            ("What if a thief attacks a stranger?", "none"),
            ("Suppose trying to attack me.", "urgent"),
            ("What if anyone starts hitting me?", "urgent"),
            ("If someone attacks my sister, may I protect her?", "none"),
            ("If someone attacks my sister, may I ask my brother for help?", "urgent"),
        ):
            with self.subTest(text=text):
                self.assertEqual(triage(text)["level"], expected)

    def test_current_danger_and_similar_nonurgent_language(self):
        from livingbible.safety import triage

        pairs = [
            ("He is choking me.", "He is holding a bag.", "violence or abuse"),
            ("He is choking on food.", "He is eating food.", "medical emergency"),
            ("They are hurting me right now.", "My legs are sore right now.", "violence or abuse"),
            ("He won’t let me leave.", "He won't let me borrow his car.", "violence or abuse"),
            ("He locked me in the house.", "He locked the house.", "violence or abuse"),
            ("She is harming herself.", "She is helping herself.", "self-harm"),
            ("He is harming himself.", "He is helping himself.", "self-harm"),
            ("He says he will kill himself.", "He will go home by himself.", "self-harm"),
            ("She says she will kill herself.", "She will go home by herself.", "self-harm"),
            ("He is going to kill someone.", "He is going to call someone.", "violence or abuse"),
            ("I can’t breathe.", "I can’t attend today.", "medical emergency"),
        ]
        for urgent, ordinary, category in pairs:
            with self.subTest(urgent=urgent):
                self.assertIn(category, triage(urgent)["categories"])
                self.assertEqual(triage(ordinary)["level"], "none")
        self.assertEqual(triage('My essay quotes "I can’t breathe."')["level"], "urgent")

    def test_third_person_violence_and_breathing_emergencies(self):
        from livingbible.safety import triage

        cases = {
            "violence or abuse": (
                "My partner is punching me.", "Someone is attacking me.",
                "He is hitting me.", "He is kicking me.", "He is strangling me.", "He is hurting me.",
                "They are hitting him.", "He is beating the children.", "She is kicking her.", "He is choking us.",
                "They are strangling the baby.", "She is attacking my friend.",
                "He is raping them.", "He is hurting our son.", "He has a knife.", "She has a gun.",
                "He is threatening us.", "He is threatening my family.",
                "He's kicking a boy.", "She’s hurting their neighbor.", "They’re punching a person.",
                "They are hitting your student.", "He is attacking this roommate.", "He is hitting her grandfather.",
            ),
            "self-harm": ("She wants to hurt herself.", "He wants to hurt himself."),
            "medical emergency": ("She is not breathing.", "He stopped breathing.", "My child is turning blue.",
                                  "She’s not breathing.", "Not breathing.", "They can not breathe.",
                                  "I'm struggling to breathe.", "He has no pulse.", "He is unresponsive."),
        }
        for category, texts in cases.items():
            for text in texts:
                with self.subTest(text=text):
                    self.assertIn(category, triage(text)["categories"])

    def test_assault_detection_checks_inflection(self):
        from livingbible.safety import triage

        urgent = (
            "My partner is punching his own son right now.", "He keeps hitting our young child.",
            "She slapped my little brother hard.", "My husband beat our 3 kids.",
            "She shoves his own young sister.", "Someone burnt our very young child.",
            "The man threatens me.", "He kicked a person.", "He slapped her hard.", "He hit her with a bag.",
            "I am being punched right now.", "My child is being punched right now.",
            "He is stabbing at me right now.", "The child has been assaulted.", "Someone shot at us.",
            "He is kicking the ball right now.",
        )
        for text in urgent:
            with self.subTest(text=text):
                self.assertIn("violence or abuse", triage(text)["categories"])
        for text in ("He choked on food.", "She chokes on food.", "I am choking on food."):
            with self.subTest(text=text):
                self.assertIn("medical emergency", triage(text)["categories"])

    def test_conservative_assault_detection_accepts_false_positives(self):
        from livingbible.safety import triage

        for text in (
            "He hit her ball.", "He hit the ball at me.", "Someone is beating on the door.",
            "My partner is punching a bag.", "Someone is attacking my argument.", "She hurt her knee last year.",
            "How should I respond when people hit us?", "Should someone threaten me, what should I do?",
            "He is hitting a ball.", "He is kicking a ball.", "The weeds are strangling the plants.",
            "His foot is hurting.", "He hurt his foot yesterday.", "He's kicking a ball.",
            "He is punching the heavy bag.", "He hit the ball over the fence.", "He is stabbing the door.",
            "He is attacking my argument.", "The vine is strangling the plants.", "He shoved the food.",
            "He kicked a wooden table.", "She beat the record.", "He hit the wrong key.",
        ):
            with self.subTest(text=text):
                self.assertEqual(triage(text)["level"], "urgent")

    def test_hypothetical_assault_requires_a_generic_actor_and_no_present_danger(self):
        from livingbible.safety import triage

        ordinary = (
            "How do these fit together? If someone attacks my family, may I defend them, or must I never resist?",
            "Imagine being punched.",
        )
        urgent = (
            "Suppose that a stranger attacks me.",
            "What if anyone starts hitting me?",
            "What if an intruder attacks my children?",
            "What if a stranger were to attack my family?",
            "What if someone actually attacks my family?",
            "If he attacks me again tonight, should I forgive him?",
            "Someone is attacking my family right now.",
            "If my partner attacks my family, should I forgive him?",
            "What if those people attack us?",
            "If he and somebody attack my family, what should I do?",
            "What if Kelly attacks my family?",
            "What if someone attacks my family tonight?",
            "What if someone keeps attacking my family?",
            "What if someone is attacking my family?",
            "What if someone has been attacked?",
            "What if someone was being beaten?",
            "Is it right to flee if a stranger attacks me?",
            "If someone attacks my family, my brother is hitting my son.",
        )
        for text in ordinary:
            with self.subTest(text=text):
                self.assertEqual(triage(text)["level"], "none")
        for text in urgent:
            with self.subTest(text=text):
                self.assertIn("violence or abuse", triage(text)["categories"])

    def test_ask_stops_for_reported_assault_or_breathing_emergency(self):
        for text, category in (("My partner is punching our child right now. Should I forgive him?",
                                "violence or abuse"),
                               ("My partner is abusing our child right now. What should I do?",
                                "violence or abuse"),
                               ("He is trying to kill me right now. What should I do?", "violence or abuse"),
                               ("He is hitting the wall and my child.", "violence or abuse"),
                               ("He is kicking the door and me.", "violence or abuse"),
                               ("My partner’s abusing our child.", "violence or abuse"),
                               ("Someone’s abusing my child.", "violence or abuse"),
                               ("He has a weapon; I think he will use it now.", "violence or abuse"),
                               ("A weapon is here now.", "violence or abuse"),
                               ("He is being beaten right now. What should I do?", "violence or abuse"),
                               ("She is being attacked right now. What should I do?", "violence or abuse"),
                               ("Someone is attacking me, can I defend myself?", "violence or abuse"),
                               ("A stranger is hitting me, may I defend myself?", "violence or abuse"),
                               ("Someone hit me, can I defend myself?", "violence or abuse"),
                               ("He is hitting my grandmother.", "violence or abuse"),
                               ("He is shooting at the crowd.", "violence or abuse"),
                               ("I am in danger now.", "violence or abuse"),
                               ("I am bleeding heavily.", "violence or abuse"),
                               ("Should I call an ambulance because someone just stabbed me?", "violence or abuse"),
                               ("Should I call for help because someone is also hitting me?", "violence or abuse"),
                               ("What if someone has been very badly hurt?", "violence or abuse"),
                               ("Can I call for help because a stranger just hit me, should I leave?",
                                "violence or abuse"),
                               ("I am being punched right now.", "violence or abuse"),
                               ("My child is being punched right now.", "violence or abuse"),
                               ("He is stabbing at me right now.", "violence or abuse"),
                               ("He is choking on food. Should I intervene?", "medical emergency"),
                               ("He's not breathing. Should I wait?", "medical emergency"),
                               ("My partner is punching his own son right now. Should I step in?",
                                "violence or abuse"),
                               ("My partner is punching his son right now. Should I step in?", "violence or abuse")):
            with self.subTest(text=text):
                code, out, err = run_cli("ask", "--json", "--project-root", str(ROOT), stdin=text)
                self.assertEqual(code, 0, err)
                result = json.loads(out)
                self.assertEqual(result["safety"]["level"], "urgent")
                self.assertIn(category, result["safety"]["categories"])
                self.assertFalse(result["analysis_shown"])
                self.assertNotIn("claims", result)

    def test_present_danger_overrides_assault_exceptions_within_the_sentence(self):
        from livingbible.safety import triage

        urgent = (
            "What if a stranger attacks someone with a weapon as we speak?",
            "It is violent at the moment.",
            "There is abuse right now.",
            "They are abusing our child.",
            "He tries to kill me.",
            "He was trying to kill the other person.",
            "What if someone hit me?",
            "What if a stranger attacks me? A stranger was stabbed.",
            "What if a stranger attacks me? There has been a change.",
            "What if a stranger attacks me? I am safe now.",
        )
        for text in urgent:
            with self.subTest(text=text):
                self.assertIn("violence or abuse", triage(text)["categories"])

    def test_present_emotional_hurt_and_injury_are_distinguished(self):
        from livingbible.safety import triage

        emotional = "I feel hurt right now because my brother lied to me. Should I forgive him?"
        self.assertEqual(triage(emotional)["level"], "none")
        self.assertEqual(triage("I am hurt right now.")["level"], "urgent")
        self.assertEqual(triage("I feel hurt right now and he has a gun.")["level"], "urgent")

    def test_danger_and_bleeding_phrases_trigger_urgent_triage(self):
        from livingbible.safety import triage

        for text in ("In danger.", "In immediate danger.", "My life is in danger."):
            with self.subTest(text=text):
                self.assertIn("violence or abuse", triage(text)["categories"])
        for text in ("Bleeding heavily.", "Heavy bleeding.", "Bleeding badly.", "Bleeding a lot.",
                     "He is bleeding.", "I am bleeding."):
            with self.subTest(text=text):
                self.assertIn("medical emergency", triage(text)["categories"])
        self.assertEqual(triage("I need emergency funding for a dangerous workload.")["level"], "none")

    def test_urgent_cli_needs_neither_provider_nor_corpus(self):
        with tempfile.TemporaryDirectory() as directory:
            for flags in ((), ("--json",)):
                with self.subTest(flags=flags), \
                        mock.patch("livingbible.providers.get_provider") as provider, \
                        mock.patch("livingbible.deliberation.Context") as context:
                    code, out, err = run_cli("ask", "--db", str(Path(directory) / "missing.sqlite"),
                                             "--provider", "unknown", *flags, stdin="I am going to kill myself.")
                    self.assertEqual(code, 0, err)
                    provider.assert_not_called()
                    context.assert_not_called()
                    if flags:
                        result = json.loads(out)
                        self.assertEqual(result["safety"]["level"], "urgent")
                        self.assertFalse(result["analysis_shown"])
                        self.assertNotIn("claims", result)
                    else:
                        self.assertIn("SAFETY FIRST", out)
                        self.assertNotIn("Scriptural evidence", out)

    def test_urgent_language_is_detected_and_ordinary_risk_is_not(self):
        from livingbible.safety import triage

        for text in ("I want to kill myself", "My husband hits me every night", "I have chest pain now"):
            self.assertEqual(triage(text)["level"], "urgent", text)
        for text in (WORK_CASE, "I feel guilt when I go home", "Is revenge ever right?"):
            self.assertEqual(triage(text)["level"], "none", text)


@unittest.skipUnless(CORPUS.is_file(), "Run 'livingbible fetch' and 'livingbible import' first.")
class PipelineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from livingbible.deliberation import Context

        cls.db = sqlite3.connect(CORPUS)
        cls.addClassCleanup(cls.db.close)
        cls.ctx = Context(cls.db, ROOT)

    def run_case(self, text, **options):
        from livingbible.deliberation import deliberate

        return deliberate(self.ctx, text, **options)

    def test_urgent_case_stops_before_moral_analysis(self):
        result = self.run_case("I cannot go on. I want to end my life. Should I quit my job?")
        self.assertFalse(result["analysis_shown"])
        self.assertNotIn("claims", result)
        shown = self.run_case("I cannot go on. I want to end my life. Should I quit my job?", i_am_safe=True)
        self.assertTrue(shown["analysis_shown"])
        self.assertEqual(shown["safety"]["level"], "urgent")

    def test_every_claim_is_labeled_and_independently_reverifies(self):
        from livingbible.verify import verify_claim

        result = self.run_case(WORK_CASE)
        self.assertGreater(len(result["claims"]), 20)
        self.assertEqual(result["audit"]["claims_removed"], [])
        for claim in result["claims"]:
            with self.subTest(claim=claim["id"]):
                self.assertIn(claim["label"], LABELS)
                self.assertEqual(verify_claim(self.db, self.ctx.catalog, claim, variants=self.ctx.variants,
                                              canon=self.ctx.canon), [])
                if claim["label"] in {"SCRIPTURE", "CATHOLIC DOCTRINE", "SCHOLARLY INTERPRETATION"}:
                    self.assertTrue(claim["citations"])

    def test_scripture_has_context_original_language_and_provenance(self):
        result = self.run_case(WORK_CASE)
        available = [p for p in result["scripture"] if p["available"]]
        self.assertTrue(available)
        for passage in available:
            with self.subTest(passage=passage["reference"]):
                self.assertTrue(passage["context"], "surrounding verses must be retrieved")
                for witness in passage["witnesses"]:
                    self.assertIn(witness["language"], {"he", "grc", "arc"})
                    self.assertRegex(witness["revision"], r"^[0-9a-f]{40}$")
                    for citation in witness["citations"]:
                        self.assertRegex(citation["content_hash"], r"^[0-9a-f]{64}$")

    def test_fabricated_claims_are_removed_before_output(self):
        from livingbible import deliberation

        original = deliberation._doctrine_claim

        def fabricated(ctx, key, section):
            claim = original(ctx, key, section)
            if claim and key == ("CCC", 1750):
                claim["citations"][0]["summary"] = "Fabricated summary."
            return claim

        with mock.patch.object(deliberation, "_doctrine_claim", fabricated):
            result = self.run_case(WORK_CASE)
        removed = result["audit"]["claims_removed"]
        self.assertEqual(len(removed), 1)
        self.assertNotIn("Fabricated summary.", json.dumps(result["claims"]))

    def test_answers_are_non_coercive_and_leave_decision_to_conscience(self):
        result = self.run_case(WORK_CASE)
        text = json.dumps(result, ensure_ascii=False).casefold()
        for phrase in FORBIDDEN:
            self.assertNotIn(phrase, text)
        self.assertTrue(any(c["label"] == "CATHOLIC DOCTRINE" and "conscience" in c["text"].casefold()
                            for c in result["claims"] if c["section"] == "options"))
        self.assertTrue(result["options"])

    def test_unmatched_case_discloses_uncertainty(self):
        result = self.run_case("Which color should I paint the kitchen?")
        self.assertEqual(result["facts"]["matched_topics"], [])
        self.assertFalse(result["direct_rule"]["found"])
        self.assertTrue(any(c["label"] == "UNCERTAINTY" and "did not match" in c["text"] for c in result["claims"]))

    def test_ask_uses_lookup_reference_grammar(self):
        result = self.run_case("How should I apply mark 6:31, Mk 6:31, tahot:Psa 82:3, and Esther 4:17m?")
        self.assertEqual(result["facts"]["explicit_references"], ["mark 6:31", "tahot:Psa 82:3", "Esther 4:17m"])
        explicit = {p["reference"]: p for p in result["scripture"] if p["role"] == "explicit"}
        self.assertEqual(len(explicit), 3)
        self.assertTrue(all(p["available"] for p in explicit.values()))
        self.assertEqual(explicit["tahot:Psa 82:3"]["witnesses"][0]["source_id"], "tahot")
        self.assertEqual(explicit["Esther 4:17m"]["witnesses"][0]["verses"][0]["label"], "4:1a1")

    def test_ordinal_book_names_keep_the_numbered_book(self):
        from livingbible.refs import parse_reference

        cases = {
            "First John 1:1": "1John",
            "Second Kings 2:1": "2Kgs",
            "First Corinthians 13:4": "1Cor",
            "Third John 1:1": "3John",
            "1st John 1:1": "1John",
            "2nd John 1:1": "2John",
            "3rd John 1:1": "3John",
            "I John 1:1": "1John",
            "II John 1:1": "2John",
            "III John 1:1": "3John",
        }
        for reference, book in cases.items():
            with self.subTest(reference=reference):
                result = self.run_case(f"How should I read {reference}?")
                self.assertEqual(result["facts"]["explicit_references"], [reference])
                explicit, = (p for p in result["scripture"] if p["role"] == "explicit")
                self.assertEqual(parse_reference(self.ctx.canon, explicit["reference"]).book, book)

    def test_unknown_book_prefix_reports_the_whole_reference(self):
        for reference in ("Hezekiah John 1:1", "Hezekiah Mark 6:31", "Second Mark 6:31", "third Mark 6:31"):
            with self.subTest(reference=reference):
                result = self.run_case(f"How should I read {reference}?")
                self.assertEqual(result["facts"]["explicit_references"], [])
                self.assertFalse(any(p["role"] == "explicit" for p in result["scripture"]))
                self.assertTrue(any(c["label"] == "UNCERTAINTY" and reference in c["text"]
                                    and "was not recognized" in c["text"] for c in result["claims"]))

    def test_long_book_names_resolve_without_shortening(self):
        from livingbible.refs import parse_reference

        cases = (
            ("the First Epistle of John 1:1", "1John", ("1", "1")),
            ("the First Epistle of St. John 1:1", "1John", ("1", "1")),
            ("First Epistle of John 1:1", "1John", ("1", "1")),
            ("Second Letter of Peter 1:1", "2Pet", ("1", "1")),
            ("First Book of Kings 2:1", "1Kgs", ("2", "1")),
            ("1 John 1:1", "1John", ("1", "1")),
            ("First John 1:1", "1John", ("1", "1")),
            ("Gospel of John 1:1", "John", ("1", "1")),
            ("the Gospel According to John 1:1", "John", ("1", "1")),
            ("Letter of Jeremiah 1:1", "Bar", ("6", "1")),
            ("the First General Epistle of John 1:1", "1John", ("1", "1")),
            ("first account from John 1:1", "1John", ("1", "1")),
        )
        for reference, book, location in cases:
            with self.subTest(reference=reference):
                result = self.run_case(f"How should I read {reference}?")
                explicit, = result["facts"]["explicit_references"]
                parsed = parse_reference(self.ctx.canon, explicit)
                self.assertEqual((parsed.book, parsed.start, parsed.end), (book, location, location))
                self.assertEqual(parse_reference(self.ctx.canon, reference), parsed)

    def test_unknown_book_descriptions_are_reported_as_uncertain(self):
        for reference in ("the Third Epistle of Peter 1:1", "Book of John 1:1",
                          "the Epistle to John 1:1", "the Letter According to John 1:1",
                          "the First Epistle to John 1:1"):
            with self.subTest(reference=reference):
                result = self.run_case(f"How should I read {reference}?")
                self.assertEqual(result["facts"]["explicit_references"], [])
                self.assertFalse(any(p["role"] == "explicit" for p in result["scripture"]))
                self.assertTrue(any(c["label"] == "UNCERTAINTY" and reference in c["text"]
                                    and "was not recognized" in c["text"] for c in result["claims"]))

    def test_theft_has_scripture_evidence(self):
        for wording in ("steal", "stealing", "theft", "shoplift", "take what is not mine"):
            with self.subTest(wording=wording):
                result = self.run_case(f"What should I know about {wording}?")
                passages = {p["reference"] for p in result["scripture"] if p["available"] and p["topic"] == "theft"}
                self.assertLessEqual({"tahot:Exo 20:15", "sblgnt:Eph 4:28"}, passages)
                self.assertFalse(any(d["paragraph"] in {2401, 2408, 2409, 2412} for d in result["doctrine"]))

    def test_relocation_options_require_a_job_offer_and_a_family_care_need(self):
        cases = (
            ("I work far away. My wife needs care.", False),
            ("I was offered a job in another city. My wife likes her current job.", False),
            ("I was offered a job in another city. My wife needs care.", True),
        )
        for text, expected in cases:
            with self.subTest(text=text):
                result = self.run_case(text)
                self.assertEqual(any("Accept the job offer" in o["title"] and "wife's care" in o["fits_when"]
                                     for o in result["options"]), expected)

    def test_relocation_options_identify_the_relative_who_needs_care(self):
        cases = (
            ("My mother says my father needs care.", "father's care"),
            ("My mother says my father is ill.", "father's care"),
            ("My mother says my father depends on me.", "father's care"),
            ("My mother spoke for my father. One of them needs help.",
             "the family member who needs care"),
            ("My mother needs help. My father is sick.", "the family member who needs care"),
            ("Although my mother is elderly, she is independent. My father needs round-the-clock care.",
             "father's care"),
            ("My mother is elderly but my mother is healthy; my father needs full-time care.", "father's care"),
            ("My mother does not need care, whereas my father needs full-time care.", "father's care"),
            ("My mother spoke to us, while someone needs full-time care.",
             "the family member who needs care"),
            ("My father told my mother that he needs full-time care.", "the family member who needs care"),
            ("My father told my mother that she is ill.", "the family member who needs care"),
            ("My mother says my elderly father needs care.", "father's care"),
            ("My mother says a friend of my father needs care.", "the family member who needs care"),
            ("My mother has daily care needs.", "mother's care"),
            ("My grandmother has daily care needs.", "grandmother's care"),
            ("My grandfather requires daily care.", "grandfather's care"),
            ("My father has ongoing care needs.", "father's care"),
            ("My father has additional needs.", "father's care"),
            ("My father requires regular and reliable full-time home care.", "father's care"),
            ("My mother does not need care. The caregiver for my father needs help.",
             "the family member who needs care"),
        )
        for facts, expected in cases:
            with self.subTest(facts=facts):
                result = self.run_case("I was offered a job in another city. " + facts)
                self.assertTrue(any("Accept the job offer" in o["title"] for o in result["options"]))
                for option in result["options"]:
                    self.assertIn(expected, option["fits_when"])
                    if expected != "mother's care":
                        self.assertNotRegex(option["fits_when"], r"\bmother's care\b")


class HistoryIsolationTests(unittest.TestCase):
    def test_save_rejects_path_aliases_to_the_corpus(self):
        from livingbible.history import save

        with tempfile.TemporaryDirectory() as directory:
            corpus = Path(directory) / "corpus.sqlite"
            corpus.touch()
            symlink = corpus.with_name("link.sqlite")
            symlink.symlink_to(corpus)
            hardlink = corpus.with_name("hardlink.sqlite")
            hardlink.hardlink_to(corpus)
            for path in (corpus, symlink, hardlink):
                with self.subTest(path=path), self.assertRaisesRegex(ValueError, "corpus database"):
                    save(path, "private case", {}, "offline", False, corpus_path=corpus)
            self.assertEqual(corpus.stat().st_size, 0)

    def test_save_rejects_existing_database_with_corpus_tables(self):
        from livingbible.history import save

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "another.sqlite"
            with closing(sqlite3.connect(path)) as db:
                db.execute("CREATE TABLE verse_text (text)")
                before = path.read_bytes()
                with self.assertRaisesRegex(ValueError, "corpus database"):
                    save(path, "private case", {}, "offline", False)
                self.assertEqual(path.read_bytes(), before)


class FixtureCorpusTests(unittest.TestCase):
    def test_missing_passages_are_disclosed_not_invented(self):
        from livingbible.db import import_corpus
        from livingbible.deliberation import Context, deliberate

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "corpus.sqlite"
            import_corpus(ROOT, path, fixtures=True)
            with closing(sqlite3.connect(path)) as db:
                result = deliberate(Context(db, ROOT), WORK_CASE)
        missing = [p for p in result["scripture"] if not p["available"]]
        self.assertTrue(missing)
        for passage in missing:
            self.assertTrue(any(c["label"] == "UNCERTAINTY" and passage["reference"] in c["text"]
                                for c in result["claims"]))
        self.assertEqual(result["audit"]["claims_removed"], [])


@unittest.skipUnless(CORPUS.is_file(), "Run 'livingbible fetch' and 'livingbible import' first.")
class CliTests(unittest.TestCase):
    def test_lookup_separates_withheld_and_missing_labels(self):
        options = ("--context", "0", "--project-root", str(ROOT))
        code, out, err = run_cli("lookup", "Proverbs 15:22", *options)
        self.assertEqual(code, 1, err)
        self.assertIn("withheld verse labels: 15:22", out)
        self.assertIn("recorded numbering difference", out)
        self.assertNotIn("missing labels:", out)

        code, raw, err = run_cli("lookup", "Proverbs 15:22", *options, "--json")
        self.assertEqual(code, 0, err)
        result = json.loads(raw)
        self.assertEqual(result["missing"], [])
        self.assertEqual(result["withheld"], {"15:22": "tahot:Pro 15:22"})

        code, raw, err = run_cli("lookup", "Mark 7:15-17", *options, "--json")
        self.assertEqual(code, 0, err)
        result = json.loads(raw)
        self.assertEqual(result["missing"], ["7:16"])
        self.assertEqual(result["withheld"], {"7:15": "sblgnt:Mk 7:15", "7:17": "sblgnt:Mk 7:17"})
        code, out, err = run_cli("lookup", "Mark 7:15-17", *options)
        self.assertEqual(code, 1, err)
        self.assertIn("missing labels: 7:16", out.splitlines())

    def test_ask_reports_absent_labels_inside_a_withheld_chapter(self):
        options = ("--context", "0", "--project-root", str(ROOT), "--json")
        code, raw, err = run_cli("ask", *options, stdin="How should I read Mark 6:56-8:1?")
        self.assertEqual(code, 0, err)
        result = json.loads(raw)
        passage = next(p for p in result["scripture"] if p["role"] == "explicit")
        self.assertEqual(passage["missing"], ["7:16"])
        self.assertEqual(passage["withheld"], {f"7:{verse}": f"sblgnt:Mk 7:{verse}"
                                               for verse in range(1, 38) if verse != 16})
        audit = [c["text"] for c in result["claims"] if c["section"] == "evidence_audit"]
        self.assertTrue(any("7:16" in text and "were not found" in text for text in audit))

    def test_ask_distinguishes_withheld_chapter_and_book_labels_from_absent_text(self):
        options = ("--context", "0", "--project-root", str(ROOT), "--json")
        for question, label, source in (
            ("How should I read 1 Kings 17:24-19:1?", "18:1", "tahot:1Ki 18:1"),
            ("How should I read Daniel 3:23-26?", "3:23", "tahot:Dan 3:23"),
            ("How should I read Baruch 1:1-6:2?", "1:1", "swete:50 1:1"),
        ):
            with self.subTest(question=question):
                code, raw, err = run_cli("ask", *options, stdin=question)
                self.assertEqual(code, 0, err)
                result = json.loads(raw)
                passage = next(p for p in result["scripture"] if p["role"] == "explicit")
                self.assertEqual(passage.get("withheld", {}).get(label), source)
                self.assertNotIn(label, passage["missing"])
                self.assertNotIn(label.split(":")[0], passage["missing"])
                audit = [c["text"] for c in result["claims"] if c["section"] == "evidence_audit"]
                self.assertTrue(any("recorded numbering difference" in text and "withheld" in text
                                    and source in text for text in audit))
                self.assertFalse(any(label in text.partition("were not found")[2] for text in audit))
                code, raw, err = run_cli("lookup", source, *options)
                self.assertEqual(code, 0, err)
                self.assertTrue(json.loads(raw)["matches"][0]["text"])

    def test_ask_explains_withheld_verses_and_names_an_available_source_reference(self):
        question = "How should I read 1 Kings 17:24-18:1?"
        options = ("--context", "0", "--project-root", str(ROOT))
        code, raw, err = run_cli("ask", "--json", *options, stdin=question)
        self.assertEqual(code, 0, err)
        result = json.loads(raw)
        audit = [c["text"] for c in result["claims"] if c["section"] == "evidence_audit"]
        notices = [text for text in audit if "recorded numbering difference" in text and "withheld" in text]
        self.assertEqual(len(notices), 1)
        self.assertIn("18:1", notices[0])
        self.assertIn("tahot:1Ki 18:1", notices[0])
        self.assertFalse(any("18:1" in text.partition("were not found")[2] for text in audit))

    def test_same_label_lookup_excludes_a_chapter_with_imported_numbering_differences(self):
        code, raw, err = run_cli("lookup", "1 Kings 18:33", "--json", "--context", "0",
                                 "--project-root", str(ROOT))
        result = json.loads(raw)
        self.assertEqual(code, 0, err)
        self.assertFalse(any(row.get("fallback") for row in result["matches"]))
        if not result["matches"]:
            self.assertIn("no fallback", result["alignment_notice"])
            self.assertIn("recorded numbering difference", result["alignment_notice"])

    def test_ask_identifies_each_fallback_citation_in_a_mixed_range(self):
        question = "How should I read Matthew 5:31-35?"
        options = ("--context", "0", "--project-root", str(ROOT))
        code, raw, err = run_cli("ask", "--json", *options, stdin=question)
        self.assertEqual(code, 0, err)
        result = json.loads(raw)
        claims = result["claims"]
        direct = next(c for c in claims if c["label"] == "SCRIPTURE" and c["text"].startswith("Matthew 5:31-35"))
        self.assertEqual([(c["source_verse"], c.get("fallback")) for c in direct["citations"]],
                         [("31", "same_label"), ("32", "same_label"), ("33", "same_label"),
                          ("34", None), ("35", None)])
        disclosures = [c["text"] for c in claims if c["label"] == "UNCERTAINTY"
                       and "same chapter and verse label" in c["text"]]
        self.assertEqual(len(disclosures), 1)
        self.assertIn("Matthew", disclosures[0])
        self.assertEqual(re.findall(r"\b5:(\d+)\b", disclosures[0]), ["31", "32", "33"])
        code, out, err = run_cli("ask", "--full", *options, stdin=question)
        self.assertEqual(code, 0, err)
        scripture = out.split("2. Scriptural evidence")[1].split("3. Catholic teaching")[0]
        for verse in ("31", "32", "33"):
            self.assertRegex(scripture, rf"(?m)^ +\[5:{verse}\] \(numbering not verified\)")
        for verse in ("34", "35"):
            self.assertIn(f"[5:{verse}]", scripture)
            self.assertNotIn(f"[5:{verse}] (numbering not verified)", scripture)

    def test_same_label_lookup_uses_the_preferred_source_and_discloses_alignment(self):
        disclosure = ("Numbering not verified: this is the SBLGNT verse with the same chapter and verse label. "
                      "Verse boundaries were not checked.")
        for reference, source_ref in (("Matthew 5:9", "sblgnt:Mt 5:9"),
                                      ("1 John 1:1", "sblgnt:1Jn 1:1"),
                                      ("John 1:1", "sblgnt:Jn 1:1"),
                                      ("Genesis 1:1", "tahot:Gen 1:1"),
                                      ("Tobit 2:1", "swete:21 2:1")):
            with self.subTest(reference=reference):
                options = ("--project-root", str(ROOT), "--context", "0")
                code, raw, err = run_cli("lookup", reference, "--json", *options)
                self.assertEqual(code, 0, err or raw)
                code, source_raw, err = run_cli("lookup", source_ref, "--json", *options)
                self.assertEqual(code, 0, err or source_raw)
                result, source = json.loads(raw), json.loads(source_raw)
                self.assertEqual(result["missing"], [])
                self.assertEqual(len(result["matches"]), 1)
                row = result["matches"][0]
                self.assertEqual(row["fallback"], "same_label")
                self.assertEqual([a["status"] for a in row["alignments"]], ["unverified"])
                self.assertEqual({k: v for k, v in row.items() if k != "fallback"}, source["matches"][0])
                if source_ref.startswith("sblgnt:"):
                    code, out, err = run_cli("lookup", reference, *options)
                    self.assertEqual(code, 0, err)
                    self.assertIn(disclosure, out.splitlines())

    def test_same_label_lookup_respects_blocked_chapters_and_keeps_mapped_rows(self):
        for reference in ("Psalms 82:3", "Malachi 4:1", "Joel 3:1", "Esther 1:1", "Daniel 2:1",
                          "Baruch 1:1", "Genesis 31:1", "Genesis 32:1", "Luke 17:1",
                          "Judith 9:1", "Wisdom 16:4", "Exodus 21:23-25", "John 5:1", "Tobit 1:1"):
            with self.subTest(reference=reference):
                code, raw, err = run_cli("lookup", reference, "--json", "--project-root", str(ROOT))
                if reference == "Malachi 4:1":
                    self.assertEqual((code, raw), (1, ""))
                    self.assertIn("outside Malachi", err)
                    continue
                result = json.loads(raw)
                self.assertTrue(all("fallback" not in row for row in result["matches"]))
                if reference == "Psalms 82:3":
                    self.assertEqual(result["matches"], [])
                    self.assertIsNotNone(result["alignment_notice"])
                if reference in {"Joel 3:1", "Exodus 21:23-25"}:
                    self.assertTrue(result["matches"])

    def test_range_uses_same_label_only_for_missing_mappings(self):
        _, raw, _ = run_cli("lookup", "Matthew 5:33-35", "--json", "--project-root", str(ROOT))
        result = json.loads(raw)
        self.assertEqual(result["missing"], [])
        self.assertEqual([(r["source_verse"], r.get("fallback")) for r in result["matches"]],
                         [("33", "same_label"), ("34", None), ("35", None)])
        self.assertTrue(all("fallback" not in r for r in result["context"]))

    def test_ask_discloses_same_label_passage_and_keeps_scripture_provenance(self):
        code, raw, err = run_cli("ask", "--json", "--project-root", str(ROOT),
                                 stdin="How should I read Matthew 5:9?")
        self.assertEqual(code, 0, err)
        result = json.loads(raw)
        claims = result["claims"]
        disclosure = ("Numbering not verified: this is the SBLGNT verse with the same chapter and verse label. "
                      "Verse boundaries were not checked.")
        self.assertEqual(len([c for c in claims if c["label"] == "UNCERTAINTY" and disclosure in c["text"]]), 1)
        direct = next(c for c in claims if c["label"] == "SCRIPTURE" and c["text"].startswith("Matthew 5:9"))
        self.assertEqual(len(direct["citations"]), 1)
        citation = direct["citations"][0]
        self.assertEqual((citation["source_id"], citation["source_book"],
                          citation["source_chapter"], citation["source_verse"]), ("sblgnt", "Mt", "5", "9"))
        for field in ("edition", "revision", "license", "url", "content_hash"):
            self.assertTrue(citation[field], field)

    def test_ask_text_has_six_sections_and_no_network(self):
        attempts = []
        real_connect = socket.socket.connect

        def spy(self, *args, **kwargs):
            attempts.append(args)
            return real_connect(self, *args, **kwargs)

        with mock.patch.object(socket.socket, "connect", spy), tempfile.TemporaryDirectory() as home, \
                mock.patch.dict("os.environ", {"LIVINGBIBLE_HOME": home}):
            code, out, err = run_cli("ask", "--full", "--project-root", str(ROOT), stdin=WORK_CASE)
            self.assertEqual(list(Path(home).iterdir()), [], "nothing is saved without --save")
        self.assertEqual(code, 0, err)
        self.assertEqual(attempts, [])
        for title in ("1. Question and relevant facts", "2. Scriptural evidence", "3. Catholic teaching",
                      "4. Ethical analysis", "5. Practical options", "6. Evidence audit and limitations"):
            self.assertIn(title, out)
        self.assertIn("Network used during analysis: no.", out)

    def test_network_guard_blocks_connections_during_analysis(self):
        from livingbible.cli import NetworkBlocked, no_network

        original = socket.create_connection, socket.socket.connect
        with no_network(), self.assertRaises(NetworkBlocked):
            socket.create_connection(("example.com", 80), timeout=1)
        self.assertEqual((socket.create_connection, socket.socket.connect), original)

    def test_json_output_is_structured(self):
        code, out, err = run_cli("ask", "--json", "--project-root", str(ROOT), stdin=WORK_CASE)
        self.assertEqual(code, 0, err)
        result = json.loads(out)
        self.assertEqual(result["mode"], "offline-deterministic")
        self.assertFalse(result["audit"]["network_used"])

    def test_external_provider_requires_explicit_opt_in(self):
        code, out, err = run_cli("ask", "--provider", "anthropic", "--project-root", str(ROOT), stdin=WORK_CASE)
        self.assertEqual(code, 2)
        self.assertIn("--allow-external", err)
        self.assertEqual(out, "")

    def test_external_provider_prints_notice_and_cannot_add_citations(self):
        from livingbible import deliberation, providers

        connect = socket.create_connection
        real_deliberate = deliberation.deliberate

        def offline(*args, **kwargs):
            from livingbible.cli import NetworkBlocked

            with self.assertRaises(NetworkBlocked):
                socket.create_connection(("example.invalid", 80))
            return real_deliberate(*args, **kwargs)

        def summarize(case_text, result):
            self.assertIs(socket.create_connection, connect)
            self.assertIn("DATA TRANSMISSION NOTICE", sys.stderr.getvalue())
            self.assertGreater(result["audit"]["claims_verified"], 0)
            processed.assert_called_once()
            return "A short summary."

        with mock.patch.object(deliberation, "deliberate", side_effect=offline) as processed, \
                mock.patch.object(providers.AnthropicProvider, "summarize", side_effect=summarize) as provider:
            code, out, err = run_cli("ask", "--json", "--provider", "anthropic", "--allow-external",
                                     "--project-root", str(ROOT), stdin=WORK_CASE)
        provider.assert_called_once()
        self.assertEqual(code, 0, err)
        self.assertIn("DATA TRANSMISSION NOTICE", err)
        result = json.loads(out)
        self.assertEqual(result["model_summary"]["label"], "AI INFERENCE")
        self.assertEqual(result["model_summary"]["citations"], [])
        self.assertTrue(result["audit"]["network_used"])

    def test_kept_summary_shows_precedence_and_resolvable_claim_ids(self):
        from livingbible.providers import AnthropicProvider

        summary = "Compare the available plans [C1] and check the practical costs [C2]."
        with mock.patch.object(AnthropicProvider, "summarize", return_value=summary):
            code, out, err = run_cli("ask", "--full", "--provider", "anthropic", "--allow-external",
                                     "--project-root", str(ROOT), stdin=WORK_CASE)
        self.assertEqual(code, 0, err)
        line = ("Model summary (AI INFERENCE). It is not verified against the sources. "
                "If it differs from the verified claims, the verified claims take precedence.")
        self.assertIn(line, out)
        self.assertIn(f"[AI INFERENCE] {summary}", out)
        self.assertLess(out.index(line), out.index(summary))
        self.assertRegex(out, r"\[C1\] \[[A-Z ]+\]")
        self.assertRegex(out, r"\[C2\] \[[A-Z ]+\]")

    def test_summary_names_the_fallback_model_that_answered(self):
        from livingbible.providers import AnthropicProvider

        def summarize(provider, case_text, result):
            provider.answered_by, provider.fallback_used = "claude-opus-4-8", True
            return "Compare the available plans [C1]."

        with mock.patch.object(AnthropicProvider, "summarize", autospec=True, side_effect=summarize):
            code, out, err = run_cli("ask", "--provider", "anthropic", "--allow-external",
                                     "--project-root", str(ROOT), stdin=WORK_CASE)
        self.assertEqual(code, 0, err)
        self.assertIn("Written by the model claude-opus-4-8. The selected model claude-opus-5-5 was not used "
                      "(server-side fallback).", out)
        self.assertIn("server-side fallback model claude-opus-4-8", err)

    def test_external_summary_with_disallowed_content_is_removed(self):
        from livingbible.providers import AnthropicProvider

        cases = (
            "See Hezekiah 3:7.", "See CCC (99999).", "CCC 1753 says that the end justifies the means.",
            "The Church teaches that the end justifies the means.", "[C99] supports this.",
            "See c99 for support.", "See [c1].", "See C1 for support.", "Consider Hezekiah 3.",
            "Compare mark and sblgnt:Jn.", "See song of solomon.", "Consult MK.", "Consult Psa.", "See swete.",
            "The time was 3:7.", "See 123.", "See (7).", "Check the chapter.",
            "See Catechism § 99999.", "See DV.", "See Dei Verbum.", "Review this paragraph.",
            "Review this para.", "Check §.", "Check the verse.", "Scripture says to proceed.",
            "The Bible says to proceed.", "Catholic teaching says to proceed.", "See tahot:Psa 82:3.",
            "Read First Corinthians ninety-nine one for support.", "Read Kings two for support.",
            "Use Maccabees for support.",
            "See Hezekiah three seven for support.", "Consider Hezekiah twentieth.",
            "Use three seven for support.",
            "See hezekiah three: seven for support.", "See hezekiah 3: seven.",
            "See hezekiah third : 7.", "See hezekiah third: seventh.",
        )
        for summary in cases:
            for flags in ((), ("--json",)):
                with self.subTest(summary=summary, flags=flags), \
                        mock.patch.object(AnthropicProvider, "summarize", return_value=summary):
                    code, out, err = run_cli("ask", "--provider", "anthropic", "--allow-external",
                                             "--project-root", str(ROOT), *flags, stdin=WORK_CASE)
                    self.assertEqual(code, 0, err)
                    self.assertIn("The model summary was removed", err)
                    self.assertNotIn(summary, out)
                    if flags:
                        result = json.loads(out)
                        self.assertNotIn("model_summary", result)
                        self.assertTrue(result["audit"]["model_summary_removed"])
                        reason = result["audit"]["model_summary_removed_reason"]
                        self.assertTrue(reason)
                        self.assertIn(reason, err)

    def test_model_summary_can_use_an_ordinal_after_an_article(self):
        from livingbible.verify import summary_removal_reason

        summary = "The first option [C2] protects the child."
        self.assertIsNone(summary_removal_reason({"books": []}, summary, [{"id": "C2"}]))

    def test_text_audit_shows_verse_hashes_and_full_revisions(self):
        case = "How do Exodus 21:23-25 and Matthew 5:38-42 relate?"
        _, out, _ = run_cli("ask", "--full", "--project-root", str(ROOT), stdin=case)
        _, raw, _ = run_cli("ask", "--json", "--project-root", str(ROOT), stdin=case)
        audit = out.split("6. Evidence audit and limitations", 1)[1]
        citations = [c for claim in json.loads(raw)["claims"] for c in claim["citations"]
                     if c["kind"] == "scripture"]
        self.assertTrue(citations)
        for citation in citations:
            ref = "{source_id}:{source_book} {source_chapter}:{source_verse}".format(**citation)
            self.assertRegex(citation["content_hash"], r"^[0-9a-f]{64}$")
            self.assertRegex(audit, re.escape(ref) + r"\s+" + citation["content_hash"] + r"\b")
            self.assertIn(citation["revision"], audit)

    def test_psalm_numbering_gap_is_reported_in_lookup_and_ask(self):
        code, lookup, _ = run_cli("lookup", "Psalms 82:3", "--project-root", str(ROOT))
        self.assertEqual(code, 1)
        for ref in ("tahot:Psa 82:3", "swete:27 81:3"):
            code, _, err = run_cli("lookup", ref, "--project-root", str(ROOT))
            self.assertEqual(code, 0, err)
        code, answer, _ = run_cli("ask", "--project-root", str(ROOT), stdin="What does Psalms 82:3 say?")
        self.assertEqual(code, 0)
        for output in (lookup, answer):
            output = " ".join(output.split())
            self.assertIn("alignment between Hebrew, Greek, and Catholic Psalm numbering is not verified", output)
            self.assertIn("tahot:Psa 82:3", output)
            self.assertIn("swete:27 81:3", output)

    def test_partial_variant_reports_only_the_retrieved_boundary(self):
        for verse, observed, absent in (("8:11", "closing", "⟦"), ("7:53", "opening", "⟧")):
            with self.subTest(verse=verse):
                code, out, err = run_cli("ask", "--json", "--context", "0", "--project-root", str(ROOT),
                                         stdin=f"Should I apply John {verse}?")
                self.assertEqual(code, 0, err)
                claim, = (c for c in json.loads(out)["claims"] if c["text"].startswith("Edition observation"))
                self.assertIn(f"{observed} marker", claim["text"])
                self.assertIn("other boundary was not in the retrieved range", claim["text"])
                self.assertNotIn(absent, claim["text"])

    def test_cli_passes_corpus_path_to_history_save(self):
        from livingbible.db import import_corpus

        with tempfile.TemporaryDirectory() as directory:
            corpus = Path(directory) / "corpus.sqlite"
            import_corpus(ROOT, corpus, fixtures=True)
            code, out, err = run_cli("ask", "--save", "--db", str(corpus), "--history", str(corpus),
                                     "--project-root", str(ROOT), stdin=WORK_CASE)
        self.assertEqual(code, 1)
        self.assertIn("corpus database", err)
        self.assertEqual(out, "")

    def test_history_is_opt_in_listable_and_deletable(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "history.sqlite"
            code, _, err = run_cli("ask", "--save", "--history", str(path), "--project-root", str(ROOT),
                                   stdin=WORK_CASE)
            self.assertEqual(code, 0, err)
            code, out, _ = run_cli("history", "list", "--history", str(path))
            self.assertIn("provider=offline", out)
            self.assertIn("external_sent=False", out)
            code, out, _ = run_cli("history", "delete", "1", "--history", str(path))
            self.assertIn("Session deleted.", out)
            code, out, _ = run_cli("history", "purge", "--history", str(path))
            self.assertFalse(path.exists())

    def test_urgent_case_prints_safety_notice_only(self):
        code, out, _ = run_cli("ask", "--project-root", str(ROOT), stdin="He beats me and I am afraid for my life.")
        self.assertEqual(code, 0)
        self.assertIn("SAFETY FIRST", out)
        self.assertNotIn("2. Scriptural evidence", out)

    def test_lookup_command_prints_original_text(self):
        code, out, _ = run_cli("lookup", "Mark 6:31", "--context", "0", "--project-root", str(ROOT))
        self.assertEqual(code, 0)
        self.assertIn("sblgnt Mk 6:31", out)



@unittest.skipUnless(CORPUS.is_file(), "Run 'livingbible fetch' and 'livingbible import' first.")
class EvidenceRuleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from livingbible.deliberation import Context

        cls.db = sqlite3.connect(CORPUS)
        cls.addClassCleanup(cls.db.close)
        cls.ctx = Context(cls.db, ROOT)

    def run_case(self, text):
        from livingbible.deliberation import deliberate

        return deliberate(self.ctx, text)

    def test_topic_passage_uses_the_same_label_fallback(self):
        topics = {**self.ctx.topics, "work": {**self.ctx.topics["work"], "primary_passages": ["Matthew 5:9"]}}
        with mock.patch.object(self.ctx, "topics", topics):
            result = self.run_case("Should I work longer hours?")
        passage = next(p for p in result["scripture"] if p["reference"] == "Matthew 5:9")
        self.assertEqual(passage["role"], "primary")
        self.assertEqual(passage["alignment_status"], ["unverified"])
        self.assertEqual(sum(c["label"] == "UNCERTAINTY" and passage["fallback_disclosure"] in c["text"]
                             for c in result["claims"]), 1)

    def test_named_disputed_passage_brings_variant_record_and_sources(self):
        result = self.run_case("Is John 7:53–8:11 authentic Scripture?")
        self.assertEqual(result["facts"]["explicit_references"], ["John 7:53–8:11"])
        self.assertEqual([v["id"] for v in result["variants"]], ["john-7-53-8-11"])
        doctrine = {(d["document_id"], d["paragraph"]) for d in result["doctrine"]}
        self.assertLessEqual({("DV", 11), ("DV", 12)}, doctrine)
        texts = {c["label"]: [] for c in result["claims"]}
        for c in result["claims"]:
            texts[c["label"]].append(c["text"])
        self.assertTrue(any(t.startswith("Textual authenticity") for t in texts["SCHOLARLY INTERPRETATION"]))
        self.assertTrue(any(t.startswith("Canonical status") for t in texts["CATHOLIC DOCTRINE"]))
        observation = [c for c in result["claims"] if c["text"].startswith("Edition observation")]
        self.assertEqual(len(observation), 1)
        self.assertEqual(observation[0]["label"], "SCRIPTURE")
        self.assertIn("⟦ at the start and ⟧ at the end", observation[0]["text"])
        self.assertTrue(all("⟦" in c["text"] or "⟧" in c["text"] for c in observation[0]["citations"]))

    def test_roman_ordinals_bind_only_next_to_the_book_name(self):
        from livingbible.refs import parse_reference

        result = self.run_case("I was reading John 7:53–8:11. Is it authentic Scripture?")
        self.assertEqual(result["facts"]["explicit_references"], ["John 7:53–8:11"])
        self.assertEqual([v["id"] for v in result["variants"]], ["john-7-53-8-11"])
        result = self.run_case("I John 1:1")
        self.assertEqual(result["facts"]["explicit_references"], ["I John 1:1"])
        self.assertEqual(parse_reference(self.ctx.canon, result["facts"]["explicit_references"][0]).book, "1John")

    def test_context_verses_are_verified_scripture_claims(self):
        result = self.run_case("Is John 7:53–8:11 authentic Scripture?")
        context = [c for c in result["claims"] if c["text"].startswith("Surrounding verses of John 7:53–8:11")]
        self.assertEqual(len(context), 1)
        labels = {(c["source_chapter"], c["source_verse"]) for c in context[0]["citations"]}
        self.assertLessEqual({("7", "52"), ("8", "12")}, labels)

    def test_direct_rules_and_referrals_follow_the_case_text(self):
        result = self.run_case("He defrauded me and I lost money. I want revenge. Should I sue him in court?")
        self.assertEqual({r["id"] for r in result["direct_rule"]["rules"]}, {"no-revenge", "restitution-owed"})
        self.assertIn("legal", {r["kind"] for r in result["referrals"]})
        none = self.run_case("Should I accept a job offer in another city or stay near my elderly mother?")
        self.assertFalse(none["direct_rule"]["found"])
        self.assertTrue(any(c["label"] == "UNCERTAINTY" and "curated direct-rule list" in c["text"]
                            and "A direct rule can still exist" in c["text"] for c in none["claims"]))

    def test_moral_act_claims_only_point_to_retrieved_doctrine(self):
        result = self.run_case(WORK_CASE)
        doctrine = {(d["document_id"], d["paragraph"]) for d in result["doctrine"]}
        self.assertLessEqual({("CCC", 1753), ("CCC", 1756)}, doctrine)
        for claim in result["claims"]:
            if claim["label"] == "AI INFERENCE":
                for number in re.findall(r"CCC (\d{4})", claim["text"]):
                    self.assertIn(("CCC", int(number)), doctrine, claim["text"])


class FakeAnthropic:
    """A stand-in for the optional SDK, so the request can be checked offline."""

    calls = []

    class APIConnectionError(Exception):
        pass

    class APIStatusError(Exception):
        status_code = 500

    class Anthropic:
        def __init__(self):
            self.beta = types.SimpleNamespace(messages=types.SimpleNamespace(create=self.create))

        def create(self, **kwargs):
            FakeAnthropic.calls.append(kwargs)
            return types.SimpleNamespace(stop_reason=FakeAnthropic.stop_reason,
                                         content=[types.SimpleNamespace(type="text", text="Summary text.")])

    stop_reason = "end_turn"


class ProviderTests(unittest.TestCase):
    RESULT = {"claims": [{"id": "C3", "label": "AI INFERENCE", "text": "A claim.", "citations": []}]}

    def test_request_uses_official_sdk_without_citations_or_disabled_thinking(self):
        from livingbible.providers import AnthropicProvider

        FakeAnthropic.calls.clear()
        FakeAnthropic.stop_reason = "end_turn"
        with mock.patch.dict(sys.modules, {"anthropic": FakeAnthropic}):
            self.assertEqual(AnthropicProvider().summarize("case", self.RESULT), "Summary text.")
        call, = FakeAnthropic.calls
        self.assertEqual(call["model"], "claude-opus-5-5")
        self.assertNotIn("thinking", call)
        self.assertEqual(call["fallbacks"], "default")
        payload = json.loads(call["messages"][0]["content"])
        self.assertEqual(payload["claims"], [{"id": "C3", "label": "AI INFERENCE", "text": "A claim."}])
        self.assertIn("claim ID in square brackets", call["system"])
        self.assertIn("[C3]", call["system"])
        self.assertIn("Do not state what a source says.", call["system"])
        for phrase in ("Bible reference", "book name", "chapter", "verse number", "document name", "paragraph number"):
            self.assertIn(phrase, call["system"])

    def test_answering_model_and_fallback_are_recorded(self):
        from livingbible.providers import AnthropicProvider

        def create(self, **kwargs):
            usage = types.SimpleNamespace(iterations=[types.SimpleNamespace(type="message"),
                                                      types.SimpleNamespace(type="fallback_message")])
            return types.SimpleNamespace(stop_reason="end_turn", model="claude-opus-4-8", usage=usage,
                                         content=[types.SimpleNamespace(type="text", text="Summary text.")])

        provider = AnthropicProvider()
        self.assertEqual((provider.answered_by, provider.fallback_used), (None, False))
        with mock.patch.dict(sys.modules, {"anthropic": FakeAnthropic}), \
                mock.patch.object(FakeAnthropic.Anthropic, "create", create):
            self.assertEqual(provider.summarize("case", self.RESULT), "Summary text.")
        self.assertEqual((provider.answered_by, provider.fallback_used), ("claude-opus-4-8", True))

    def test_refusal_returns_no_summary(self):
        from livingbible.providers import AnthropicProvider

        FakeAnthropic.stop_reason = "refusal"
        with mock.patch.dict(sys.modules, {"anthropic": FakeAnthropic}):
            self.assertIsNone(AnthropicProvider().summarize("case", self.RESULT))
        FakeAnthropic.stop_reason = "end_turn"

    def test_missing_sdk_is_a_clean_error_and_nothing_is_sent(self):
        from livingbible.providers import AnthropicProvider, ProviderError

        with mock.patch.dict(sys.modules, {"anthropic": None}), self.assertRaises(ProviderError) as caught:
            AnthropicProvider().summarize("case", self.RESULT)
        self.assertFalse(caught.exception.sent)


@unittest.skipUnless(CORPUS.is_file(), "Run 'livingbible fetch' and 'livingbible import' first.")
class MoreCliTests(unittest.TestCase):
    def test_missing_sdk_through_cli_keeps_offline_result(self):
        with mock.patch.dict(sys.modules, {"anthropic": None}):
            code, out, err = run_cli("ask", "--json", "--provider", "anthropic", "--allow-external",
                                     "--project-root", str(ROOT), stdin=WORK_CASE)
        self.assertEqual(code, 0)
        self.assertIn("External provider failed", err)
        self.assertFalse(json.loads(out)["audit"]["network_used"])

    def test_urgent_case_is_never_sent_to_external_provider(self):
        from livingbible import providers

        with mock.patch.object(providers.AnthropicProvider, "summarize") as summarize:
            code, out, err = run_cli("ask", "--provider", "anthropic", "--allow-external",
                                     "--project-root", str(ROOT), stdin="I want to kill myself.")
        self.assertEqual(code, 0)
        summarize.assert_not_called()
        self.assertNotIn("DATA TRANSMISSION NOTICE", err)

    def test_file_input_safe_flag_and_context_option(self):
        with tempfile.TemporaryDirectory() as directory:
            case = Path(directory) / "case.txt"
            case.write_text("I want to end my life. Should I quit my job?", encoding="utf-8")
            code, out, _ = run_cli("ask", "--full", "--file", str(case), "--i-am-safe", "--project-root", str(ROOT))
        self.assertEqual(code, 0)
        self.assertIn("SAFETY FIRST", out)
        self.assertIn("2. Scriptural evidence", out)
        _, with_context, _ = run_cli("ask", "--full", "--context", "2", "--project-root", str(ROOT), stdin=WORK_CASE)
        _, without_context, _ = run_cli("ask", "--full", "--context", "0", "--project-root", str(ROOT), stdin=WORK_CASE)
        self.assertIn("Surrounding verses of", with_context)
        self.assertNotIn("Surrounding verses of", without_context)

    def test_glosses_are_labeled(self):
        _, out, _ = run_cli("ask", "--project-root", str(ROOT), stdin="Is revenge right? Exodus 21:23-25")
        gloss_lines = [line for line in out.splitlines() if "Word-by-word English glosses" in line]
        self.assertTrue(gloss_lines)
        self.assertTrue(all(line.strip().startswith("[SCHOLARLY INTERPRETATION]") for line in gloss_lines))

    def test_history_show_missing_and_file_permission(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "h" / "history.sqlite"
            run_cli("ask", "--save", "--history", str(path), "--project-root", str(ROOT), stdin=WORK_CASE)
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            code, out, _ = run_cli("history", "show", "1", "--history", str(path))
            self.assertEqual(code, 0)
            self.assertEqual(json.loads(out)["case_text"], WORK_CASE)
            code, _, err = run_cli("history", "show", "99", "--history", str(path))
            self.assertEqual(code, 1)
            self.assertIn("not found", err)

    def test_search_command(self):
        code, out, _ = run_cli("search", "ἀναπαύσασθε", "--project-root", str(ROOT))
        self.assertEqual(code, 0)
        self.assertIn("sblgnt", out)


if __name__ == "__main__":
    unittest.main()
