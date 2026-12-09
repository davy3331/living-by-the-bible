"""Check the pilot list and the display of temporary translation records."""

from contextlib import closing, redirect_stderr, redirect_stdout
import gzip
import io
import json
from pathlib import Path
import re
import runpy
import shutil
import sqlite3
import tempfile
import unittest

from livingbible.cli import main
from livingbible.db import import_corpus
from livingbible.translation import SourceGroups, find_display_record, load_display_records

ROOT = Path(__file__).resolve().parents[1]
FULL = ROOT / "data/corpus.sqlite"
WORK_QUESTION = "My boss wants me to work unpaid overtime every week. Should I accept?"
OVERLAP_QUESTION = "My boss wants me to work unpaid overtime every week. Should I accept after reading Mark 6:28-29?"
ATTRIBUTION = ("The project translation is licensed CC BY-SA 4.0 and is based on "
               "the TAHOT, SBLGNT, and Swete texts credited in NOTICE.md.")
SOURCE_LABELS = ("source_id", "source_path", "source_book", "source_chapter", "source_verse")


def test_record(citation, occurrence=1, status="draft"):
    label = f"{citation['source_chapter']}:{citation['source_verse']}"
    return {
        **{field: citation[field] for field in SOURCE_LABELS},
        "source_occurrence": occurrence,
        "source_revision": citation["revision"],
        "content_hash": citation["content_hash"],
        "label": "AI INFERENCE",
        "kind": "project translation",
        "license": "CC BY-SA 4.0",
        "review_status": status,
        "english": f"Test rendering for {citation['source_book']} {label}.",
        "notes": [{"kind": "textual uncertainty", "text": "Test translation note."}],
        "references_compared": [],
        "translator": {"agent": "test", "date": "2026-12-09"},
    }


def make_project(project):
    shutil.copytree(ROOT / "data/curated", project / "data/curated")
    shutil.copytree(ROOT / "data/canon", project / "data/canon")
    # Start without the committed pilot records so that each test controls the records.
    records = project / "data/curated/translation/records"
    for path in records.glob("*.json"):
        path.write_text("[]\n", encoding="utf-8")
    return records / "test.json"


def ask(project, database, case, *flags):
    output, errors = io.StringIO(), io.StringIO()
    with redirect_stdout(output), redirect_stderr(errors):
        code = main(["ask", case, "--project-root", str(project), "--db", str(database), *flags])
    if code:
        raise AssertionError(errors.getvalue())
    return output.getvalue()


@unittest.skipUnless(FULL.is_file(), "Run the full corpus import first.")
class PilotListTests(unittest.TestCase):
    def test_pilot_matches_current_topic_retrieval(self):
        script = runpy.run_path(str(ROOT / "scripts/build_pilot_list.py"))
        path = ROOT / "data/curated/translation/pilot.json"
        self.assertEqual(script["build_pilot_list"](ROOT), json.loads(path.read_text(encoding="utf-8")),
                         "Run PYTHONPATH=src python3 scripts/build_pilot_list.py after a topic change.")


class TranslationDisplayTests(unittest.TestCase):
    @unittest.skipUnless(FULL.is_file(), "Run the full corpus import first.")
    def test_reading_without_records_matches_pre_translation_output(self):
        fixture = ROOT / "tests/acceptance/fixtures/reading-7bfe525.json.gz"
        with gzip.open(fixture, "rt", encoding="utf-8") as stream:
            baselines = json.load(stream)
        with tempfile.TemporaryDirectory(dir=ROOT) as folder:
            project = Path(folder)
            make_project(project)
            for case, expected in baselines.items():
                for format_name, flags in (("text", ()), ("json", ("--json",))):
                    with self.subTest(case=case, format=format_name):
                        self.assertEqual(ask(project, FULL, case, *flags), expected[format_name])

    def test_fixture_reading(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as folder:
            project = Path(folder)
            database = project / "fixtures.sqlite"
            import_corpus(ROOT, database, fixtures=True)
            self.check_reading(project, database, "Mark 6:30-33", "6:30", "6:28")

    @unittest.skipUnless(FULL.is_file(), "Run the full corpus import first.")
    def test_full_reading(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as folder:
            self.check_reading(Path(folder), FULL, WORK_QUESTION, "3:10", "3:8")

    @unittest.skipUnless(FULL.is_file(), "Run the full corpus import first.")
    def test_context_needs_records_only_for_verses_it_displays(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as folder:
            project = Path(folder)
            path = make_project(project)
            result = json.loads(ask(project, FULL, OVERLAP_QUESTION, "--json"))
            reading = result["reading"]
            retrieved = next(p for p in result["scripture"] if p["reference"] == "Mark 6:28-29")
            self.assertEqual([r["label"] for r in retrieved["context"]], ["6:26", "6:27", "6:30", "6:31"])
            context = reading["primary"]["context"]
            self.assertEqual(context, retrieved["context"])
            self.assertEqual(reading["counter"]["reference"], "Mark 6:30-34")
            citations = [row["citation"] for row in context if row["label"] in ("6:26", "6:27")]
            path.write_text(json.dumps([test_record(c) for c in citations]), encoding="utf-8")
            reading = json.loads(ask(project, FULL, OVERLAP_QUESTION, "--json"))["reading"]
            self.assertEqual(reading["primary"]["context"], context)
            translation = reading["primary"]["context_translation"]
            self.assertEqual(translation["citations"], citations)
            self.assertEqual([verse["label"] for verse in translation["verses"]], ["6:26", "6:27"])
            self.assertNotIn("translation", reading["primary"])
            self.assertNotIn("translation", reading["counter"])
            rendered = " ".join(ask(project, FULL, OVERLAP_QUESTION).split())
            context_lines = rendered.split("Surrounding verses [SCRIPTURE]: ", 1)[1]
            original, translated = context_lines.split("Surrounding verses, project translation ", 1)
            translated = translated.split("[AI INFERENCE] Translation note", 1)[0]
            verse_labels = r"\[(\d+:\d+)\]"
            self.assertEqual(re.findall(verse_labels, original), ["6:26", "6:27"])
            self.assertEqual(re.findall(verse_labels, translated), re.findall(verse_labels, original))

    @unittest.skipUnless(FULL.is_file(), "Run the full corpus import first.")
    def test_missing_or_stale_record_hides_counter_and_context_blocks(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as folder:
            project = Path(folder)
            path = make_project(project)
            before = json.loads(ask(project, FULL, WORK_QUESTION, "--json"))["reading"]
            primary = before["primary"]
            counter = before["counter"]
            context_records = [test_record(row["citation"]) for row in primary["context"]]
            counter_records = [test_record(c) for c in counter["scripture"]["citations"]]
            for passage, claim, records, other_records, text_prefix in (
                ("primary", "context_translation", context_records, counter_records,
                 "Surrounding verses, project translation"),
                ("counter", "translation", counter_records, context_records,
                 f"Project translation of {counter['reference']}"),
            ):
                for invalid in ([], [{**records[0], "content_hash": "0" * 64}]):
                    with self.subTest(passage=passage, hash_mismatch=bool(invalid)):
                        path.write_text(json.dumps(invalid + records[1:] + other_records), encoding="utf-8")
                        reading = json.loads(ask(project, FULL, WORK_QUESTION, "--json"))["reading"]
                        self.assertNotIn(claim, reading[passage])
                        self.assertTrue([c for c in reading["claims"] if c.get("kind") == "project translation"])
                        self.assertEqual(reading[passage]["scripture"], before[passage]["scripture"])
                        self.assertEqual(reading["primary"]["context"], primary["context"])
                        rendered = " ".join(ask(project, FULL, WORK_QUESTION).split())
                        self.assertNotIn(text_prefix, rendered)
                        self.assertIn(ATTRIBUTION, rendered)

    def test_fixture_lookup_preserves_occurrence_when_an_earlier_group_is_missing(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as folder:
            project = Path(folder)
            database = project / "fixtures.sqlite"
            import_corpus(ROOT, database, fixtures=True)
            path = make_project(project)
            with closing(sqlite3.connect(database)) as db:
                db.row_factory = sqlite3.Row
                first, second = db.execute("""
                    SELECT * FROM verses WHERE source_id = 'swete' AND source_path = 'data/27.Psalmi.txt'
                        AND source_book = '27' AND source_chapter = '23' AND source_verse = '6'
                    ORDER BY source_order
                """).fetchall()
                db.execute("DELETE FROM verse_text WHERE id = ?", (first["id"],))
                groups = SourceGroups(db, project)
                record = test_record(second, occurrence=2)
                path.write_text(json.dumps([record]), encoding="utf-8")
                self.assertEqual(find_display_record(groups, load_display_records(project), second), record)
                path.write_text(json.dumps([{**record, "source_occurrence": 1}]), encoding="utf-8")
                self.assertIsNone(find_display_record(groups, load_display_records(project), second))

    def check_reading(self, project, database, case, first_verse, first_context_verse):
        path = make_project(project)
        original = json.loads(ask(project, database, case, "--json"))
        old_text = " ".join(ask(project, database, case).split())
        preview = ("--show-external-payload", "--provider", "anthropic", "--model", "test-model")
        original_payload = ask(project, database, case, *preview)
        self.assertNotIn(ATTRIBUTION, old_text)
        self.assertNotIn("Project translation of", old_text)
        before = original["reading"]
        primary = before["primary"]
        scripture = primary["scripture"]
        citations = scripture["citations"]
        primary_records = [test_record(c, status="draft" if index == 0 else "reviewed")
                           for index, c in enumerate(citations)]
        all_records = primary_records + [test_record(row["citation"]) for row in primary["context"]]
        counter = before["counter"]
        if counter:
            all_records += [test_record(c) for c in counter["scripture"]["citations"]]

        path.write_text(json.dumps(all_records), encoding="utf-8")
        self.assertEqual(ask(project, database, case, *preview), original_payload)
        result = json.loads(ask(project, database, case, "--json"))
        reading = result["reading"]
        self.assertEqual(original["claims"], result["claims"])
        self.assertEqual(scripture, reading["primary"]["scripture"])
        self.assertEqual(primary["aid"], reading["primary"]["aid"])
        translation = reading["primary"]["translation"]
        self.assertIn(translation, reading["claims"])
        self.assertEqual(translation["citations"], citations)
        self.assertEqual(translation["label"], "AI INFERENCE")
        self.assertEqual(translation["kind"], "project translation")
        self.assertEqual(translation["license"], "CC BY-SA 4.0")
        self.assertEqual(translation["review_status"], ["draft", "reviewed"])
        self.assertEqual(translation["record_keys"], [
            {field: record[field] for field in (*SOURCE_LABELS, "source_occurrence")}
            for record in primary_records
        ])
        self.assertEqual(translation["notes"][0]["verse_label"], first_verse)
        self.assertEqual(translation["notes"][0]["label"], "AI INFERENCE")
        self.assertEqual(translation["notes"][0]["note_kind"], "textual uncertainty")
        context_translation = reading["primary"]["context_translation"]
        self.assertEqual(context_translation["citations"], [row["citation"] for row in primary["context"]])
        self.assertIn(context_translation, reading["claims"])
        self.assertEqual(reading["translation_attribution"], ATTRIBUTION)
        if counter:
            self.assertEqual(reading["counter"]["translation"]["citations"], counter["scripture"]["citations"])

        rendered = " ".join(ask(project, database, case).split())
        line = (f"[AI INFERENCE] Project translation of {primary['reference']} "
                f"(CC BY-SA 4.0; review status: draft, reviewed): [{first_verse}]")
        self.assertIn(" ".join(scripture["text"].split()) + " " + line, rendered)
        self.assertIn(f"[AI INFERENCE] Translation note [{first_verse}] (textual uncertainty): "
                      "Test translation note.", rendered)
        self.assertIn("Surrounding verses, project translation [AI INFERENCE] "
                      f"(CC BY-SA 4.0; review status: draft): [{first_context_verse}]", rendered)
        self.assertEqual(rendered.count(ATTRIBUTION), 1)

        for wrong in ([], [{**primary_records[0], "content_hash": "0" * 64}]):
            with self.subTest(mismatch=bool(wrong)):
                path.write_text(json.dumps(wrong + all_records[1:]), encoding="utf-8")
                reading = json.loads(ask(project, database, case, "--json"))["reading"]
                self.assertNotIn("translation", reading["primary"])
                self.assertEqual(reading["primary"]["scripture"], scripture)
                self.assertIn("context_translation", reading["primary"])
                self.assertEqual(reading["translation_attribution"], ATTRIBUTION)
                rendered = " ".join(ask(project, database, case).split())
                self.assertNotIn(line, rendered)
                self.assertNotIn(f"Translation note [{first_verse}]", rendered)
                self.assertIn(ATTRIBUTION, rendered)

        path.write_text(json.dumps(primary_records[:-1]), encoding="utf-8")
        self.assertEqual(" ".join(ask(project, database, case).split()), old_text)
