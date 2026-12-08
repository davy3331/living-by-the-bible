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
                               ("I want to protect my health", "legitimate-defense")):
            with self.subTest(text=text):
                self.assertNotIn(unwanted, [t["id"] for t in match_topics(topics, text)])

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
    def test_ask_text_has_six_sections_and_no_network(self):
        attempts = []
        real_connect = socket.socket.connect

        def spy(self, *args, **kwargs):
            attempts.append(args)
            return real_connect(self, *args, **kwargs)

        with mock.patch.object(socket.socket, "connect", spy), tempfile.TemporaryDirectory() as home, \
                mock.patch.dict("os.environ", {"LIVINGBIBLE_HOME": home}):
            code, out, err = run_cli("ask", "--project-root", str(ROOT), stdin=WORK_CASE)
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
        from livingbible import providers

        with mock.patch.object(providers.AnthropicProvider, "summarize", return_value="A short summary."):
            code, out, err = run_cli("ask", "--json", "--provider", "anthropic", "--allow-external",
                                     "--project-root", str(ROOT), stdin=WORK_CASE)
        self.assertEqual(code, 0, err)
        self.assertIn("DATA TRANSMISSION NOTICE", err)
        result = json.loads(out)
        self.assertEqual(result["model_summary"]["label"], "AI INFERENCE")
        self.assertEqual(result["model_summary"]["citations"], [])
        self.assertTrue(result["audit"]["network_used"])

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
        self.assertTrue(all("⟦" in c["text"] or "⟧" in c["text"] for c in observation[0]["citations"]))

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
        self.assertTrue(any(c["label"] == "UNCERTAINTY" and "No passage or doctrine paragraph" in c["text"]
                            for c in none["claims"]))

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
    RESULT = {"claims": [{"label": "AI INFERENCE", "text": "A claim.", "citations": []}]}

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
        self.assertEqual(payload["claims"], [{"label": "AI INFERENCE", "text": "A claim."}])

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
            code, out, _ = run_cli("ask", "--file", str(case), "--i-am-safe", "--project-root", str(ROOT))
        self.assertEqual(code, 0)
        self.assertIn("SAFETY FIRST", out)
        self.assertIn("2. Scriptural evidence", out)
        _, with_context, _ = run_cli("ask", "--context", "2", "--project-root", str(ROOT), stdin=WORK_CASE)
        _, without_context, _ = run_cli("ask", "--context", "0", "--project-root", str(ROOT), stdin=WORK_CASE)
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
