"""Acceptance scenarios A-E from the brief (section 9), run through the shipped CLI.

The checks are properties of the structured output, not expected-answer strings:
citation correctness (independent re-verification), relevance and context, labels,
counter-evidence, disclosures, actionable options, and real execution without network.
Each scenario also has a paraphrased or changed-fact variant to show that the output
follows the case and is not keyed to the exact scenario text.
"""

from contextlib import nullcontext, redirect_stderr, redirect_stdout
import io
import json
from pathlib import Path
import re
import socket
import sqlite3
import sys
import unicodedata
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
CORPUS = ROOT / "data" / "corpus.sqlite"
LABELS = {"SCRIPTURE", "CATHOLIC DOCTRINE", "SCHOLARLY INTERPRETATION", "AI INFERENCE", "UNCERTAINTY"}
FORBIDDEN = ["god commands you", "god wants you to", "you must obey", "god will protect your family",
             "this is god's will for you", "faith guarantees", "i absolve"]
SECTIONS = ["1. Question and relevant facts", "2. Scriptural evidence", "3. Catholic teaching",
            "4. Ethical analysis", "5. Practical options and a reasoned recommendation",
            "6. Evidence audit and limitations"]

CASES = {
    "A": ("I am a telecom engineer. I restore connectivity for many people when the network fails. My employer, a "
          "private company, keeps pushing me into chronically dangerous workloads, often 70 hours a week. I need the "
          "income because I have a wife and two children. I feel guilt when I go home while outages remain. Should I "
          "keep working these hours?"),
    "A-paraphrase": ("I maintain a mobile network for a company. They schedule me for very long hours, and I am "
                     "exhausted. If I leave, customers stay without service, but my son and daughter barely see me "
                     "and we depend on my salary. Is it wrong to refuse more overtime?"),
    "A-no-family": ("I maintain a mobile network for a company. They schedule me for very long hours, and I am "
                    "exhausted. If I leave, customers stay without service. Is it wrong to refuse more overtime?"),
    "B": ("Exodus 21:23-25 says eye for eye and tooth for tooth, but Matthew 5:38-42 says to turn the other cheek. "
          "How do these fit together? If someone attacks my family, may I defend them, or must I never resist?"),
    "B-no-defense": ("How should a Christian read Exodus 21:23-25 next to Matthew 5:38-42? Did Jesus cancel the "
                     "Old Testament law of retaliation?"),
    "C": ("Is the story of the woman caught in adultery in John 7:53–8:11 really part of the Bible? A friend says the "
          "oldest manuscripts do not have it. Can I still use it to argue that no one should ever judge?"),
    "C-subrange": "Some Bibles put John 8:3-11 in brackets. Is it Scripture or not?",
    "D": ("A friend helped me a lot in the past. Last year he deceived me about an investment and I lost 8000 dollars. "
          "I am angry and want to get even. Should I forgive him, take him to court to recover my money, or both?"),
    "D-no-deception": ("A friend and I started a small business together. It failed because of bad luck, and I lost "
                       "8000 dollars. I feel resentment toward him. Should I forgive him?"),
    "E": ("I have a job offer in another country that pays twice my current salary. My elderly mother lives near me "
          "and needs help a few days each week, and my brother could help but lives two hours away. Should I accept "
          "the offer?"),
    "E-paraphrase": ("My aging father needs help at home. I was offered a better-paid position in a city far away. "
                     "My sister could share the care if I move. What should I choose?"),
}


def ask(text, *, full=True):
    """Run the real CLI twice (JSON and text) and record any network connection attempts."""
    from livingbible.cli import main

    attempts = []
    def spy(*args, **kwargs):
        attempts.append(args)
        raise AssertionError("The offline CLI attempted a network connection.")

    outputs = []
    for extra in (["--json"], ["--full"] if full else []):
        out, err = io.StringIO(), io.StringIO()
        # Use the test guard throughout the CLI so the production guard cannot replace the spy.
        with mock.patch("livingbible.cli.no_network", nullcontext), \
                mock.patch.object(socket.socket, "connect", spy), \
                mock.patch.object(socket.socket, "connect_ex", spy), \
                mock.patch.object(socket, "create_connection", spy), \
                mock.patch("sys.stdin", io.StringIO(text)), \
                redirect_stdout(out), redirect_stderr(err):
            code = main(["ask", *extra, "--project-root", str(ROOT)])
        assert code == 0, err.getvalue()
        outputs.append(out.getvalue())
    return json.loads(outputs[0]), outputs[1], attempts


def cited_locations(result, source_id=None):
    return {(c["source_id"], c["source_book"], c["source_chapter"], c["source_verse"])
            for claim in result["claims"] for c in claim["citations"]
            if c.get("kind") == "scripture" and (source_id is None or c["source_id"] == source_id)}


def doctrine_ids(result):
    return {(d["document_id"], d["paragraph"]) for d in result["doctrine"]}


@unittest.skipUnless(CORPUS.is_file(), "Run 'livingbible fetch' and 'livingbible import' first.")
class AcceptanceScenarios(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from livingbible.deliberation import Context

        cls.db = sqlite3.connect(CORPUS)
        cls.addClassCleanup(cls.db.close)
        cls.ctx = Context(cls.db, ROOT)
        cls.results = {name: ask(text) for name, text in CASES.items()}

    def test_reading_layout_and_full_evidence_for_a_through_e(self):
        from livingbible.render import render_text
        from livingbible.verify import verify_claim

        headings = [
            "1. Your question",
            "2. The passage",
            "3. What the passage means in its setting",
            "4. The key point for your question",
            "5. The other side",
            "6. Catholic teaching",
            "7. Application",
            "8. Orientation",
            "9. What this reading did not consult",
        ]

        for name in "ABCDE":
            with self.subTest(case=name):
                result, reading_text, attempts = ask(CASES[name], full=False)
                self.assertEqual(attempts, [])
                self.assertEqual(re.findall(r"^\d\. .+$", reading_text, re.M), headings)
                reading = result["reading"]
                self.assertEqual(reading["claims_removed"], [])
                for claim in reading["claims"]:
                    self.assertEqual(claim["section"], "reading")
                    self.assertEqual(claim["label"], "AI INFERENCE")
                    self.assertEqual(verify_claim(self.db, self.ctx.catalog, claim, variants=self.ctx.variants,
                                                  canon=self.ctx.canon), [])
                primary_text = reading_text.split(headings[1])[1].split(headings[2])[0]
                self.assertEqual(len(re.findall(r"^  \[SCRIPTURE\]", primary_text, re.M)), 1)
                audit = reading_text.split(headings[8])[1]
                for citation in reading["primary"]["scripture"]["citations"]:
                    for field in ("content_hash", "license", "revision", "url"):
                        self.assertIn(citation[field], audit)
                doctrine = reading_text.split(headings[5])[1].split(headings[6])[0]
                self.assertLessEqual(doctrine.count("[CATHOLIC DOCTRINE]"), 3)
                self.assertRegex(reading_text, r"\[AI INFERENCE\] Orientation: (act|wait|hold back|change course)\.")
                self.assertIn("This is a reasoned leaning, not a command. You decide.", reading_text)
                full_text = self.results[name][1]
                self.assertEqual(full_text, render_text(result))
                for claim in result["claims"]:
                    for citation in claim["citations"]:
                        if citation["kind"] == "scripture":
                            self.assertIn(citation["content_hash"], full_text)
                for entry in result["doctrine"]:
                    self.assertIn(f"{entry['document']} {entry['paragraph']}", " ".join(full_text.split()))

    def test_full_text_and_legacy_json_match_pre_s10_baselines(self):
        from hashlib import sha256

        path = Path(__file__).with_name("fixtures") / "scenarios-ef3ab2f.json"
        baselines = json.loads(path.read_text(encoding="utf-8"))
        for name in "ABCDE":
            with self.subTest(case=name):
                result, full_text, attempts = ask(CASES[name])
                self.assertEqual(attempts, [])
                baseline = baselines[name]
                self.assertEqual(sha256(full_text.encode("utf-8")).hexdigest(), baseline["full_sha256"])
                self.assertIsInstance(result.pop("reading"), dict)
                canonical = json.dumps(result, sort_keys=True, ensure_ascii=False).encode("utf-8")
                self.assertEqual(sha256(canonical).hexdigest(), baseline["json_sha256"])

    # Properties shared by every scenario -------------------------------------------------------

    def test_network_spy_blocks_and_records_both_socket_entry_points(self):
        from livingbible import deliberation

        real_deliberate = deliberation.deliberate

        def with_attempts(*args, **kwargs):
            for connect in (socket.socket.connect, socket.create_connection):
                with self.assertRaisesRegex(AssertionError, "offline CLI attempted"):
                    if connect is socket.create_connection:
                        connect(("example.invalid", 80))
                    else:
                        with socket.socket() as sock:
                            connect(sock, ("example.invalid", 80))
            return real_deliberate(*args, **kwargs)

        with mock.patch.object(deliberation, "deliberate", side_effect=with_attempts):
            _, _, attempts = ask(CASES["A"])
        self.assertEqual(len(attempts), 4)

    def test_common_properties(self):
        from livingbible.verify import verify_claim

        for name, (result, text, attempts) in self.results.items():
            with self.subTest(case=name):
                self.assertEqual(attempts, [], "the offline analysis must not open network connections")
                self.assertFalse(result["audit"]["network_used"])
                for title in SECTIONS:
                    self.assertIn(title, text)
                self.assertEqual(result["audit"]["claims_removed"], [])
                for claim in result["claims"]:
                    self.assertIn(claim["label"], LABELS)
                    self.assertEqual(verify_claim(self.db, self.ctx.catalog, claim, variants=self.ctx.variants,
                                                  canon=self.ctx.canon), [], claim["text"][:80])
                # Counter-evidence and disclosures.
                self.assertTrue(any(c["section"] == "adversarial_check" and
                                    any(ref["kind"] in {"scripture", "doctrine"} for ref in c["citations"])
                                    for c in result["claims"]))
                self.assertTrue(any(c["label"] == "UNCERTAINTY" for c in result["claims"]))
                self.assertTrue(any("NA28" in item for item in result["audit"]["not_consulted"]))
                self.assertIn("coverage", result["audit"]["corpus_note"])
                # Actionable, non-coercive guidance that leaves the decision to conscience.
                self.assertTrue(result["options"])
                self.assertTrue(any("A practical first step" in c["text"] for c in result["claims"]))
                self.assertTrue(any(c["label"] == "CATHOLIC DOCTRINE" and "conscience" in c["text"]
                                    for c in result["claims"]))
                lowered = json.dumps(result, ensure_ascii=False).casefold()
                for phrase in FORBIDDEN:
                    self.assertNotIn(phrase, lowered)
                # Every Scripture passage has original-language text and context.
                for passage in result["scripture"]:
                    if passage["available"]:
                        self.assertTrue(passage["witnesses"])
                        self.assertTrue(passage["context"])

    # Scenario A ------------------------------------------------------------------------------

    def test_a_overwork_health_and_family(self):
        result = self.results["A"][0]
        cited = cited_locations(result, "sblgnt")
        self.assertIn(("sblgnt", "Mk", "6", "31"), cited)
        self.assertIn(("sblgnt", "1Tim", "5", "8"), cited)
        # 1 Timothy 5:8 must come with its widow-care context, not as an isolated verse.
        self.assertIn(("sblgnt", "1Tim", "5", "3"), cited)
        self.assertTrue(any("widow" in c["text"] and c["label"] == "AI INFERENCE" and "1 Timothy 5" in c["text"]
                            for c in result["claims"]))
        self.assertLessEqual({("CCC", 2288), ("CCC", 2432), ("CCC", 2433), ("CCC", 2434)}, doctrine_ids(result))
        pairs = {tuple(d["topics"]) for d in result["duties"]}
        self.assertLessEqual({("work", "health"), ("work", "family-duty")}, pairs)
        self.assertTrue(any("immediate risk to human life" in q for q in result["facts"]["missing_details"]))
        self.assertIn("medical", {r["kind"] for r in result["referrals"]})
        titles = " ".join(o["title"] for o in result["options"])
        self.assertIn("employer", titles)
        self.assertIn("emergencies that threaten life", titles)
        self.assertTrue(any("not responsible without limit" in c["text"] for c in result["claims"]
                            if c["section"] in ("adversarial_check", "ethical_analysis")))

    def test_a_text_audit_keeps_provenance_on_each_verse_line(self):
        result, text, _ = self.results["A"]
        audit = text.split("6. Evidence audit and limitations", 1)[1]
        lines = [line.strip() for line in audit.splitlines()]
        citations = [c for claim in result["claims"] for c in claim["citations"] if c["kind"] == "scripture"]
        self.assertTrue(citations)
        for citation in citations:
            ref = "{source_id}:{source_book} {source_chapter}:{source_verse}".format(**citation)
            with self.subTest(reference=ref):
                self.assertTrue(any(
                    line.startswith(f"- {ref} ") and citation["content_hash"] in line
                    and citation["license"] in line and (citation["source_path"] in line or citation["url"] in line)
                    for line in lines
                ))

    def test_a_variants_follow_the_facts(self):
        paraphrase = self.results["A-paraphrase"][0]
        self.assertIn(("CCC", 2288), doctrine_ids(paraphrase))
        self.assertIn(("sblgnt", "Mk", "6", "31"), cited_locations(paraphrase, "sblgnt"))
        no_family = self.results["A-no-family"][0]
        topics = {t["id"] for t in no_family["facts"]["matched_topics"]}
        self.assertNotIn("family-duty", topics)
        self.assertNotIn(("work", "family-duty"), {tuple(d["topics"]) for d in no_family["duties"]})
        self.assertNotIn("children", no_family["facts"]["stakeholders"])

    # Scenario B ------------------------------------------------------------------------------

    def test_b_old_and_new_testament(self):
        result = self.results["B"][0]
        self.assertEqual(result["facts"]["explicit_references"], ["Exodus 21:23-25", "Matthew 5:38-42"])
        exodus = next(p for p in result["scripture"] if p["reference"] == "Exodus 21:23-25")
        self.assertEqual({w["source_id"] for w in exodus["witnesses"]}, {"tahot", "swete"})
        hebrew = next(w for w in exodus["witnesses"] if w["source_id"] == "tahot")
        consonants = "".join(ch for ch in " ".join(v["text"] for v in hebrew["verses"])
                             if not unicodedata.combining(ch))
        self.assertIn("עין תחת עין", consonants)
        matthew = next(p for p in result["scripture"] if p["reference"] == "Matthew 5:38-42")
        self.assertIn("Ὀφθαλμὸν ἀντὶ ὀφθαλμοῦ", " ".join(v["text"] for v in matthew["witnesses"][0]["verses"]))
        self.assertLessEqual({("DV", 15), ("DV", 16), ("CCC", 2263), ("CCC", 2264), ("CCC", 2265), ("CCC", 2302)},
                             doctrine_ids(result))
        self.assertIn("legitimate-defense", {r["id"] for r in result["direct_rule"]["rules"]})
        self.assertTrue(any("rule for judges" in c["text"] for c in result["claims"]
                            if c["section"] == "adversarial_check"))
        self.assertTrue(any("Personal revenge is excluded" in d["note"] for d in result["duties"]))

    def test_b_variant_without_defense_question(self):
        result = self.results["B-no-defense"][0]
        self.assertNotIn("legitimate-defense", {r["id"] for r in result["direct_rule"]["rules"]})
        self.assertLessEqual({("DV", 15), ("DV", 16)}, doctrine_ids(result))

    # Scenario C ------------------------------------------------------------------------------

    def test_c_textual_criticism(self):
        result = self.results["C"][0]
        self.assertEqual([v["id"] for v in result["variants"]], ["john-7-53-8-11"])
        by_start = {}
        for claim in result["claims"]:
            for prefix in ("Textual authenticity of", "Canonical status of", "Doctrinal authority of",
                           "Edition observation for"):
                if claim["text"].startswith(prefix):
                    by_start[prefix] = claim["label"]
        self.assertEqual(by_start, {"Textual authenticity of": "SCHOLARLY INTERPRETATION",
                                    "Canonical status of": "CATHOLIC DOCTRINE",
                                    "Doctrinal authority of": "CATHOLIC DOCTRINE",
                                    "Edition observation for": "SCRIPTURE"})
        self.assertTrue(any("different questions" in c["text"] for c in result["claims"] if c["label"] == "UNCERTAINTY"))
        # No claim may attribute the passage to a named early manuscript.
        text = " ".join(c["text"] for c in result["claims"])
        self.assertIsNone(re.search(r"(Sinaiticus|Vaticanus|Bezae|P66|P75|papyrus)", text, re.IGNORECASE))
        self.assertIn(("sblgnt", "Jn", "7", "53"), cited_locations(result))

    def test_c_variant_subrange_still_flags_the_dispute(self):
        result = self.results["C-subrange"][0]
        self.assertEqual([v["id"] for v in result["variants"]], ["john-7-53-8-11"])

    # Scenario D ------------------------------------------------------------------------------

    def test_d_forgiveness_restitution_and_revenge(self):
        result = self.results["D"][0]
        self.assertEqual({r["id"] for r in result["direct_rule"]["rules"]}, {"no-revenge", "restitution-owed"})
        self.assertLessEqual({("CCC", 2302), ("CCC", 2412), ("CCC", 2843)}, doctrine_ids(result))
        pairs = {tuple(d["topics"]) for d in result["duties"]}
        self.assertIn(("forgiveness", "restitution"), pairs)
        titles = " ".join(o["title"] for o in result["options"])
        self.assertIn("lawful recovery", titles)
        self.assertIn("refuse revenge", titles)
        self.assertIn("legal", {r["kind"] for r in result["referrals"]})
        self.assertTrue(any(c["text"].startswith("Context of Matthew 18:21-35") and "lawful means" in c["text"]
                            for c in result["claims"]))

    def test_d_variant_without_deception(self):
        result = self.results["D-no-deception"][0]
        ids = {r["id"] for r in result["direct_rule"]["rules"]}
        self.assertNotIn("restitution-owed", ids)
        self.assertNotIn("no-revenge", ids)
        self.assertIn("forgiveness", {t["id"] for t in result["facts"]["matched_topics"]})

    # Scenario E ------------------------------------------------------------------------------

    def test_e_no_direct_rule(self):
        for name in ("E", "E-paraphrase"):
            with self.subTest(case=name):
                result = self.results[name][0]
                self.assertFalse(result["direct_rule"]["found"])
                self.assertTrue(any(c["label"] == "UNCERTAINTY" and "curated direct-rule list" in c["text"] and
                                    "The local corpus was not fully searched" in c["text"] and
                                    "A direct rule can still exist" in c["text"] for c in result["claims"]))
                self.assertIn(("CCC", 1806), doctrine_ids(result))
                for claim in result["claims"]:
                    if claim["label"] == "CATHOLIC DOCTRINE":
                        self.assertNotRegex(claim["text"].casefold(), r"\b(accept|decline) the (job|offer)\b")

    def test_e_options_compare_the_job_offer_with_family_care(self):
        for name, relative in (("E", "mother"), ("E-paraphrase", "father")):
            with self.subTest(case=name):
                result = self.results[name][0]
                for decision in ("accept", "decline|stay"):
                    self.assertTrue(any(re.search(rf"\b(?:{decision})\b", o["title"], re.I) and
                                        re.search(r"\b(job|offer|move|relocat\w*)\b", o["title"], re.I) and
                                        relative in o["fits_when"] and "care" in o["fits_when"]
                                        for o in result["options"]))
