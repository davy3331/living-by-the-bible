"""Tests for the Scripture reading and its curated data."""

from contextlib import redirect_stderr, redirect_stdout
import io
import json
from pathlib import Path
import re
import shutil
import tempfile
import unittest

from livingbible.cli import main, no_network
from livingbible.db import import_corpus
from livingbible.render import render_text

ROOT = Path(__file__).resolve().parents[1]
HEADINGS = [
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


def ask(case, *flags):
    output, errors = io.StringIO(), io.StringIO()
    with no_network(), redirect_stdout(output), redirect_stderr(errors):
        code = main(["ask", case, "--project-root", str(ROOT), *flags])
    if code:
        raise AssertionError(errors.getvalue())
    return output.getvalue()


class ReadingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        folder = tempfile.TemporaryDirectory(dir=ROOT)
        cls.addClassCleanup(folder.cleanup)
        cls.database = Path(folder.name) / "fixtures.sqlite"
        import_corpus(ROOT, cls.database, fixtures=True)

    def reading(self, case, *flags):
        return ask(case, "--db", str(self.database), *flags)

    def test_default_reading_is_deterministic(self):
        case = "Should I forgive him?"
        output = self.reading(case)
        self.assertEqual(output, self.reading(case))
        self.assertEqual(re.findall(r"^\d\. .+$", output, re.M), HEADINGS)

    @unittest.skipUnless((ROOT / "data" / "corpus.sqlite").is_file(), "Run the full corpus import first.")
    def test_weak_match_shows_the_exact_keyword(self):
        output = ask("My coworker takes credit for my work. Should I confront him or stay quiet?")
        self.assertIn("Selected because your question matched the topic work (keywords: work).",
                      output)

    def test_full_matches_existing_renderer(self):
        case = "Should I forgive him?"
        result = json.loads(self.reading(case, "--json"))
        self.assertIn("reading", result)
        self.assertEqual(self.reading(case, "--full"), render_text(result))

    def test_urgent_case_shows_only_safety_response(self):
        case = "My partner is punching me right now."
        result = json.loads(self.reading(case, "--json"))
        self.assertFalse(result["analysis_shown"])
        self.assertIn("reading", result)
        self.assertEqual(self.reading(case), render_text(result))
        self.assertIn("SAFETY FIRST", self.reading(case))

    def test_no_topic_does_not_select_an_unrelated_passage(self):
        case = "Should I get a blue sofa?"
        output = self.reading(case)
        self.assertIn("No curated entry matched this question. The reading cannot select a passage that is known "
                      "to be relevant.", " ".join(output.split()))
        self.assertNotIn("[SCRIPTURE]", output)
        self.assertIn("Orientation: wait.", output)

    def test_overlapping_passages_show_shared_verses_once(self):
        case = "How should I apply Mark 6:30-33 to work?"
        result = json.loads(self.reading(case, "--json"))
        reading = result["reading"]
        output = " ".join(self.reading(case).split())
        self.assertEqual(reading["primary"]["reference"], "Mark 6:30-33")
        candidate = next(p for p in result["scripture"] if p["role"] == "counter" and p["available"])
        self.assertEqual(candidate["reference"], "Mark 6:30-34")
        for citation in reading["primary"]["scripture"]["citations"]:
            self.assertEqual(output.count(" ".join(citation["text"].split())), 1)
        self.assertIn("The curated reading aid and setting note cover Mark 6:30-34.", output)

    def test_overlapping_counter_is_ineligible(self):
        case = "How should I apply Mark 6:30-33 to work?"
        reading = json.loads(self.reading(case, "--json"))["reading"]
        self.assertIsNone(reading["counter"])
        self.assertIn("No counter-passage was found in the curated index for this question.", self.reading(case))

    @unittest.skipUnless((ROOT / "data" / "corpus.sqlite").is_file(), "Run the full corpus import first.")
    def test_explicit_reference_without_topic_discloses_numbering(self):
        case = "Matthew 5:9"
        output = ask(case)
        self.assertIn("[SCRIPTURE] Matthew 5:9", output)
        self.assertIn("numbering not verified", output.casefold())
        self.assertNotIn("Selected because your question matched", output)

    @unittest.skipUnless((ROOT / "data" / "corpus.sqlite").is_file(), "Run the full corpus import first.")
    def test_unavailable_named_passage_preserves_the_numbering_gap(self):
        output = ask("What does Psalms 82:3 say?")
        self.assertIn("alignment between Hebrew, Greek, and Catholic Psalm numbering is not verified",
                      " ".join(output.split()))
        self.assertNotIn("[SCRIPTURE]", output)

    def test_question_length_is_limited(self):
        case = "Should I get a blue sofa? " + "word " * 80
        output = self.reading(case)
        self.assertIn(HEADINGS[0], output)
        question = output.split(HEADINGS[1])[0].split(HEADINGS[0])[1]
        self.assertIn(case[:297].rstrip() + "...", " ".join(question.split()))


class ReadingDataTests(unittest.TestCase):
    def test_invalid_reading_reports_orientation_doctrine_and_prose_reference(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as folder:
            root = Path(folder)
            for name in ("curated", "canon"):
                shutil.copytree(ROOT / "data" / name, root / "data" / name)
            path = root / "data" / "curated" / "topics.json"
            topics = json.loads(path.read_text(encoding="utf-8"))
            topics[0]["reading"] = {
                "key_point": "See Unknown Book 5:29.",
                "orientation": "advance",
                "orientation_reason": "Find out what is owed. Ask for advice.",
                "changes_if": ["The obligation is clear."],
                "doctrine": [["CCC", 1806]],
                "author": "Codex (AI), round 5, 2026-12-09",
                "label": "AI INFERENCE",
            }
            path.write_text(json.dumps(topics), encoding="utf-8")
            output = io.StringIO()
            with redirect_stdout(output):
                code = main(["check-data", "--project-root", str(root)])
        self.assertEqual(code, 1, output.getvalue())
        for part in ("invalid orientation", "orientation_reason must be one sentence",
                     "doctrine", "not in the topic", "Unknown Book"):
            self.assertIn(part, output.getvalue())

    def test_retaliation_conditions_change_the_kind_of_proposed_response(self):
        topics = json.loads((ROOT / "data" / "curated" / "topics.json").read_text(encoding="utf-8"))
        reading = next(t["reading"] for t in topics if t["id"] == "retaliation")
        self.assertEqual(reading["orientation"], "hold back")
        self.assertEqual(reading["changes_if"], [
            "The planned response is lawful protection of another person and has no purpose of revenge.",
            "The planned response uses a fair process solely to correct the wrong or repair the harm.",
        ])


@unittest.skipUnless((ROOT / "data" / "corpus.sqlite").is_file(), "Run the full corpus import first.")
class ReadingEvidenceTests(unittest.TestCase):
    def test_debt_counter_overlapping_an_unmapped_primary_is_ineligible(self):
        for greek in ("swete:5 15:1-11", "swete:5 15:3-8"):
            with self.subTest(greek=greek):
                case = f"Should I pay my debt after reading {greek} and Matthew 18:21-35?"
                result = json.loads(ask(case, "--json"))
                primary, = (p for p in result["scripture"] if p["reference"] == greek)
                counter, = (p for p in result["scripture"] if p["role"] == "counter" and p["available"])
                self.assertEqual(counter["reference"], "tahot:Deu 15:1-11")
                for passage in (primary, counter):
                    self.assertTrue(all(a["catholic_verse"] is None for witness in passage["witnesses"]
                                        for citation in witness["citations"] for a in citation["alignments"]))
                self.assertIsNone(result["reading"]["counter"])
                self.assertIn("No counter-passage was found in the curated index for this question.", ask(case))

    def test_other_witnesses_include_unverified_alignments_in_both_directions(self):
        for first, second, name in (
            ("tahot:Gen 1:1", "swete:1 1:1", "Swete Septuagint"),
            ("swete:1 1:1", "tahot:Gen 1:1", "TAHOT"),
        ):
            with self.subTest(first=first):
                output = ask(f"{first} and {second}")
                passage = output.split(HEADINGS[1])[1].split(HEADINGS[2])[0]
                self.assertRegex(" ".join(passage.split()),
                                 rf"{name} .* witness is also available .*alignment unverified")
                self.assertEqual(len(re.findall(r"^  \[SCRIPTURE\]", passage, re.M)), 1)

    def test_counter_context_variant_preserves_all_four_evidence_claims(self):
        case = "Genesis 1:1 and John 7:53–8:11"
        result = json.loads(ask(case, "--json"))
        self.assertEqual(result["reading"]["counter"]["reference"], "John 8:12-13")
        output = " ".join(ask(case).split())
        for prefix in ("Textual authenticity of", "Canonical status of",
                       "Doctrinal authority of", "Edition observation for"):
            claim, = (c for c in result["claims"] if c["text"].startswith(prefix))
            self.assertIn(f"[{claim['label']}] {claim['text']}", output)

    def test_provenance_includes_verses_cited_by_the_edition_observation(self):
        case = "John 8:5 and John 7:53–8:11"
        result = json.loads(ask(case, "--json"))
        observation, = (c for c in result["reading"]["variant_claims"]
                        if c["text"].startswith("Edition observation for"))
        audit = ask(case).split(HEADINGS[8])[1]
        self.assertEqual({(c["source_chapter"], c["source_verse"]) for c in observation["citations"]},
                         {("7", "53"), ("8", "11")})
        for citation in observation["citations"]:
            ref = "{source_id}:{source_book} {source_chapter}:{source_verse}".format(**citation)
            for field in ("content_hash", "license", "revision", "url"):
                self.assertIn(citation[field], audit)
            self.assertEqual(sum(line.lstrip().startswith(f"- {ref} ") for line in audit.splitlines()), 1)

    def test_selected_variant_preserves_each_verified_evidence_claim(self):
        case = "Is John 7:53–8:11 part of the Bible?"
        result = json.loads(ask(case, "--json"))
        reading = " ".join(ask(case).split())
        for prefix, label in (
            ("Textual authenticity of", "SCHOLARLY INTERPRETATION"),
            ("Canonical status of", "CATHOLIC DOCTRINE"),
            ("Doctrinal authority of", "CATHOLIC DOCTRINE"),
            ("Edition observation for", "SCRIPTURE"),
        ):
            with self.subTest(prefix=prefix):
                claim, = (c for c in result["claims"] if c["text"].startswith(prefix))
                self.assertEqual(claim["label"], label)
                self.assertIn(f"[{label}] {claim['text']}", reading)
        other_reading = " ".join(ask("Should I forgive him and recover my money?").split())
        self.assertNotIn("Textual authenticity of John", other_reading)

    def test_reading_reuses_alignment_notices_for_both_selected_passages(self):
        for case in ("Psalm 23:1-6", "How should I respond to retaliation after reading sblgnt:Ro 12:17-21?"):
            with self.subTest(case=case):
                result = json.loads(ask(case, "--json"))
                reading = " ".join(ask(case).split())
                for key in ("primary", "counter"):
                    passage = result["reading"][key]
                    if passage is None:
                        continue
                    prefix = f"{passage['reference']}: verse alignment status"
                    claim, = (c for c in result["claims"] if c["text"].startswith(prefix))
                    self.assertIn("[UNCERTAINTY] " + claim["text"], reading)

    def test_counter_in_a_different_witness_is_ineligible(self):
        case = "How should I respond to retaliation after reading swete:2 21:23-25?"
        result = json.loads(ask(case, "--json"))
        self.assertTrue(any(p["reference"] == "Exodus 21:23-25" and p["role"] == "counter"
                            for p in result["scripture"]))
        self.assertIsNone(result["reading"]["counter"])
        self.assertIn("No counter-passage was found in the curated index for this question.", ask(case))

    def test_counter_selection_continues_after_an_overlap(self):
        case = "How should I respond to retaliation and revenge at work after reading swete:2 21:23-25?"
        result = json.loads(ask(case, "--json"))
        rejected, alternate = [p for p in result["scripture"] if p["role"] == "counter" and p["available"]]
        self.assertEqual(rejected["reference"], "Exodus 21:23-25")
        self.assertEqual(result["reading"]["counter"]["reference"], alternate["reference"])

    def test_counter_overlapping_a_cross_chapter_primary_is_ineligible(self):
        case = "John 7:53–8:12"
        result = json.loads(ask(case, "--json"))
        self.assertTrue(any(p["reference"] == "John 8:12-13" and p["role"] == "counter"
                            for p in result["scripture"]))
        self.assertIsNone(result["reading"]["counter"])

    def test_swete_is_reported_for_equivalent_witnesses_in_other_records(self):
        for reference in ("Exodus 21:23-25", "tahot:Exo 21:23-25"):
            with self.subTest(reference=reference):
                case = f"How does {reference} relate to justice?"
                result = json.loads(ask(case, "--json"))
                self.assertEqual(result["reading"]["primary"]["source_id"], "tahot")
                self.assertTrue(result["reading"]["primary"]["swete_available"])
                self.assertIn("The Swete Septuagint Greek witness is also available", ask(case))

    def test_swete_notice_requires_evidence_for_the_passage(self):
        partial = json.loads(ask("Exodus 21:22-25", "--json"))
        self.assertFalse(partial["reading"]["primary"]["swete_available"])
        for reference, expected in (("swete:2 21:23-25", True), ("swete:2 21:23", False)):
            with self.subTest(reference=reference):
                result = json.loads(ask(f"tahot:Exo 21:23-25 and {reference}", "--json"))
                self.assertEqual(result["reading"]["primary"]["swete_available"], expected)


@unittest.skipUnless((ROOT / "data" / "corpus.sqlite").is_file(), "Run the full corpus import first.")
class ReadingClosingPatchTests(unittest.TestCase):
    """Round-3 review findings fixed by the coordinator's closing patch."""

    def test_counter_passage_lists_its_other_witness(self):
        result = json.loads(ask("Should I seek revenge?", "--json"))
        counter = result["reading"]["counter"]
        self.assertEqual(counter["source_id"], "tahot")
        self.assertIn("swete", [w["source_id"] for w in counter["other_witnesses"]])
        section5 = ask("Should I seek revenge?").split(HEADINGS[4])[1].split(HEADINGS[5])[0]
        self.assertIn("Swete Septuagint Greek witness is also available", section5)

    def test_other_witness_is_listed_only_when_its_own_verses_overlap(self):
        result = json.loads(ask("tahot:Exo 21:22 and Exodus 21:22-25", "--json"))
        primary = result["reading"]["primary"]
        self.assertEqual(primary["reference"], "tahot:Exo 21:22")
        self.assertNotIn("swete", [w["source_id"] for w in primary["other_witnesses"]])

    def test_doctrine_claims_outside_section_6_keep_visible_links(self):
        text = ask("Is John 7:53–8:11 part of the Bible?")
        audit = text.split(HEADINGS[8])[1]
        for document, paragraph in (("Dei Verbum", 11), ("Dei Verbum", 12), ("Catechism of the Catholic Church", 1778)):
            self.assertRegex(audit, rf"- {document} {paragraph}:\s+https://www\.vatican\.va/")

    def test_restitution_conditions_do_not_include_a_mere_dispute(self):
        topic = next(t for t in json.loads((ROOT / "data" / "curated" / "topics.json").read_text())
                     if t["id"] == "restitution")
        self.assertFalse(any("disputed" in fact for fact in topic["reading"]["changes_if"]))

    def test_other_witness_with_a_verse_gap_is_not_listed(self):
        result = json.loads(ask("Psalm 116:14 and Psalm 116:13-15", "--json"))
        primary = result["reading"]["primary"]
        self.assertEqual(primary["reference"], "Psalm 116:14")
        self.assertNotIn("swete", [w["source_id"] for w in primary["other_witnesses"]])
