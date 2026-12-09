from hashlib import sha256
import io
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from livingbible.db import SCHEMA


class TranslationTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parents[1])
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.records = self.root / "data/curated/translation/records"
        self.records.mkdir(parents=True)
        text = "One two three four five six seven eight nine."
        with io.BytesIO() as stream:
            with ZipFile(stream, "w") as archive:
                archive.writestr("01-GEN.usfm", r"""\id GEN
\c 1
\p
\v 1 One two three four
\q1 five six \add seven\add* eight nine.\f + \ft Footnote.\f*
\s A heading
\v 2 One two three four five six seven eight.
""")
            self.payload = stream.getvalue()
        self.edition = {
            "publisher": "Test publisher", "url": "https://example.org/test.zip",
            "download_date": "2026-12-09", "sha256": sha256(self.payload).hexdigest(),
            "license": "Public domain", "license_url": "https://example.org/evidence",
            "attribution": "Synthetic test text", "status": "verified",
            "role": "translation reference (not Scripture, not shown to users)",
        }
        self.path = "test-source.txt"
        self.raw_source = self.root / "data/raw/tahot" / self.path
        self.raw_source.parent.mkdir(parents=True)
        self.raw_source.write_text("Gen.1.1#01=L\tיהוה\tYah.weh\tYahweh\tH9002/{H3068G}\tHNpt\n",
                                   encoding="utf-8")
        self.source_hash = sha256(self.raw_source.read_bytes()).hexdigest()
        self.archive = self.root / "data/raw/translation-references/test.zip"
        self.archive.parent.mkdir()
        self.archive.write_bytes(self.payload)
        self.lock = {
            "schema_version": 1,
            "sources": {"tahot": {"repository": "https://github.com/example/corpus",
                                  "revision": "a" * 40,
                                  "files": [{"path": self.path, "sha256": self.source_hash}]}},
            "translation_references": {"test": self.edition},
        }
        self.write_lock()
        self.database = self.root / "data/corpus.sqlite"
        self.db = sqlite3.connect(self.database)
        self.addCleanup(self.db.close)
        self.db.executescript(SCHEMA)
        self.db.execute("INSERT INTO corpus VALUES ('full')")
        self.db.execute("INSERT INTO source_files VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                        ("tahot", self.path, "Test", "a" * 40, "", "", "", "", "", "", self.source_hash))
        self.digest = sha256("יהוה".encode()).hexdigest()
        self.db.execute("""INSERT INTO verse_text VALUES
            (1, 'tahot', ?, 'Gen', '1', '1', 0, 1, '1', '1', 'he', 'יהוה', 'Yahweh', ?, ?)""",
                        (self.path, json.dumps([{"reference": "Gen.1.1#01", "text_type": "L"}]), self.digest))
        self.db.commit()
        self.record = {
            "source_id": "tahot", "source_path": self.path, "source_book": "Gen",
            "source_chapter": "1", "source_verse": "1", "source_order": 1,
            "source_revision": "a" * 40, "content_hash": self.digest, "english": "The LORD spoke.",
            "notes": [{"kind": "hard reading", "text": "Test reason.", "reference_edition": "test"}],
            "references_compared": [{"edition_id": "test", "sha256": self.edition["sha256"]}],
            "translator": {"agent": "test", "date": "2026-12-09"},
            "review_status": "draft", "label": "AI INFERENCE", "kind": "project translation",
            "license": "CC BY-SA 4.0",
        }
        self.copy = text

    def write_lock(self):
        (self.root / "sources.lock.json").write_text(json.dumps(self.lock), encoding="utf-8")

    def check(self, record, database=True):
        from livingbible import translation
        self.assertTrue(hasattr(translation, "check_translations"), "Translation checks are required.")
        # The round-one synthetic row used 1 both as an import order and as its occurrence.
        record = record.copy()
        record["source_occurrence"] = record.pop("source_order")
        (self.records / "Gen.json").write_text(json.dumps([record]), encoding="utf-8")
        return translation.check_translations(self.root, self.database if database else None)

    def test_valid_record_and_missing_database(self):
        self.assertEqual(self.check(self.record), [])
        self.assertEqual(self.check(self.record, database=False), [])

    def test_reports_each_invalid_field(self):
        cases = (
            ("source_order", 9, "no corpus row"),
            ("source_verse", "2", "source_verse"),
            ("source_revision", "b" * 40, "source_revision"),
            ("content_hash", "0" * 64, "content_hash"),
            ("label", "SCRIPTURE", "label"),
            ("kind", "official", "kind"),
            ("license", "CC0", "license"),
            ("english", "The Lord spoke.", "YHWH"),
            ("english", "World English Bible.", "World English Bible"),
            ("notes", [{"kind": "other", "text": "Test."}], "note kind"),
            ("notes", [{"kind": "hard reading", "text": "Test."}], "reference_edition"),
            ("references_compared", [{"edition_id": "other", "sha256": "a" * 64}], "gated edition"),
            ("references_compared", [{"edition_id": "test", "sha256": "a" * 64}], "reference SHA-256"),
            ("translator", {"agent": "test", "date": "2026-02-30"}, "translator"),
            ("review_status", "unknown", "review_status"),
        )
        for field, value, problem in cases:
            with self.subTest(field=field, value=value):
                record = {**self.record, field: value}
                self.assertIn(problem, "\n".join(self.check(record)))
        missing = self.record.copy()
        del missing["notes"]
        self.assertIn("notes", "\n".join(self.check(missing, database=False)))

    def test_copy_check_uses_pinned_text_and_word_limit(self):
        record = {**self.record, "english": "ONE, two three four five six seven eight   nine!"}
        self.assertIn("identical to test GEN 1:1", "\n".join(self.check(record, database=False)))
        self.assertEqual(self.check({**record, "english": "One two three four five six seven eight."},
                                    database=False), [])
        self.archive.unlink()
        self.assertEqual(self.check(record, database=False), [])

    def _set_tahot_words(self, payload, references):
        self.raw_source.write_bytes(payload)
        digest = sha256(payload).hexdigest()
        self.lock["sources"]["tahot"]["files"][0]["sha256"] = digest
        self.write_lock()
        self.db.execute("UPDATE source_files SET file_hash = ?", (digest,))
        provenance = json.dumps([{"reference": ref, "text_type": "L"} for ref in references])
        self.db.execute("UPDATE verse_text SET word_provenance = ?", (provenance,))
        self.db.commit()

    def test_yhwh_rendering_follows_the_strong_number(self):
        self.assertIn("requires LORD", "\n".join(self.check({**self.record, "english": "GOD spoke."})))
        payload = self.raw_source.read_bytes().replace(b"H3068G", b"H3069")
        self._set_tahot_words(payload, ["Gen.1.1#01"])
        self.assertEqual(self.check({**self.record, "english": "GOD spoke."}), [])
        self.assertIn("requires GOD", "\n".join(self.check(self.record)))
        self.assertIn("requires GOD", "\n".join(self.check({**self.record, "english": "The Lord GOD spoke."})))

    def test_yhwh_with_adonai_uses_the_compound_title_in_either_source_order(self):
        references = ["Gen.1.1#01", "Gen.1.1#02"]
        for (first, second) in (("H0136", "H3069"), ("H3069", "H0136")):
            with self.subTest(first=first):
                payload = "".join(f"{ref}=L\tword\tword\tword\t{{{strong}}}\tHNpt\n"
                                  for ref, strong in zip(references, (first, second), strict=True))
                self._set_tahot_words(payload.encode(), references)
                self.assertEqual(self.check({**self.record, "english": "The Lord GOD spoke."}), [])
                self.assertIn("requires Lord GOD", "\n".join(self.check({**self.record, "english": "GOD spoke."})))

    def test_rejects_changed_local_reference_file(self):
        self.archive.write_bytes(b"wrong archive")
        self.assertIn("local file SHA-256 mismatch", "\n".join(self.check(self.record)))

    def test_preserves_verse_on_the_same_line_as_a_description_marker(self):
        from livingbible.translation import reference_verses
        with ZipFile(self.archive, "w") as archive:
            archive.writestr("ZEC.usfm", r"""\id ZEC
\c 12
\d \v 1 The first line of this verse
\p continues on a second line.
\s Heading for the next paragraph
\v 2 Another verse.
""")
        self.assertEqual(list(reference_verses(self.archive)), [
            ("ZEC", "12", "1", "The first line of this verse continues on a second line."),
            ("ZEC", "12", "2", "Another verse."),
        ])

    def test_rejects_unverified_edition(self):
        self.edition["status"] = "unverified"
        self.write_lock()
        self.assertIn("gated edition", "\n".join(self.check(self.record)))

    def test_fetch_reference_verifies_payload(self):
        from livingbible.sources import fetch
        self.archive.unlink()
        with patch("livingbible.sources.urlopen", return_value=io.BytesIO(b"wrong")):
            with self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
                fetch(self.root, translation_references=True)
        self.assertFalse(self.archive.exists())
        with patch("livingbible.sources.urlopen", return_value=io.BytesIO(self.payload)) as download:
            self.assertEqual(fetch(self.root, translation_references=True), [self.archive])
        download.assert_called_once_with(self.edition["url"], timeout=60)
        self.assertEqual(self.archive.read_bytes(), self.payload)


class StableSourceRecordTests(unittest.TestCase):
    def test_same_source_records_resolve_in_full_and_fixture_imports(self):
        from livingbible.db import import_corpus
        from livingbible.translation import check_translations

        root = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory(dir=root) as folder:
            test_root = Path(folder)
            fixtures = test_root / "fixtures.sqlite"
            import_corpus(root, fixtures, fixtures=True)
            (test_root / "sources.lock.json").write_bytes((root / "sources.lock.json").read_bytes())
            translation = Path("data/curated/translation")
            records = test_root / translation / "records"
            records.mkdir(parents=True)
            index = translation / "source-occurrences.json"
            (test_root / index).write_bytes((root / index).read_bytes())
            examples = (
                ("sblgnt", "data/sblgnt/xml/Mark.xml", "Mk", "6", "27", 1),
                ("swete", "data/27.Psalmi.txt", "27", "23", "6", 2),
            )
            with sqlite3.connect(fixtures) as db:
                for *labels, occurrence in examples:
                    with self.subTest(labels=labels, occurrence=occurrence):
                        found = db.execute("""
                            SELECT id, content_hash, revision, source_order FROM verses
                            WHERE source_id = ? AND source_path = ? AND source_book = ?
                              AND source_chapter = ? AND source_verse = ? ORDER BY source_order
                        """, labels).fetchall()
                        _, digest, revision, fixture_order = found[occurrence - 1]
                        record = dict(zip(("source_id", "source_path", "source_book",
                                           "source_chapter", "source_verse"), labels, strict=True))
                        record.update(source_occurrence=occurrence, content_hash=digest,
                                      source_revision=revision, english="Test rendering.", notes=[],
                                      references_compared=[], translator={"agent": "test", "date": "2026-12-09"},
                                      label="AI INFERENCE", kind="project translation", review_status="draft",
                                      license="CC BY-SA 4.0")
                        output = records / "examples.json"
                        output.write_text(json.dumps([record]), encoding="utf-8")
                        full = root / "data/corpus.sqlite"
                        self.assertEqual(check_translations(test_root, fixtures), [])
                        if full.is_file():
                            self.assertEqual(check_translations(test_root, full), [])
                            with sqlite3.connect(full.as_uri() + "?mode=ro", uri=True) as full_db:
                                order, = full_db.execute("""
                                    SELECT source_order FROM verses WHERE source_id = ? AND source_path = ?
                                    AND source_book = ? AND source_chapter = ? AND source_verse = ?
                                    AND content_hash = ?
                                """, (*labels, digest)).fetchone()
                            self.assertNotEqual(order, fixture_order)
                        if occurrence > 1:
                            # Simulate an excerpt that omits the first occurrence of a repeated label.
                            db.execute("DELETE FROM verse_text WHERE id = ?", (found[0][0],))
                            db.commit()
                            self.assertEqual(check_translations(test_root, fixtures), [])
                            record["source_occurrence"] = 1
                            output.write_text(json.dumps([record]), encoding="utf-8")
                            self.assertIn("content_hash", "\n".join(check_translations(test_root, fixtures)))

    def test_reference_copy_check_and_gate_on_edition_fixtures(self):
        from livingbible.sources import gated_translation_references, load_lock, translation_reference_path
        from livingbible.translation import check_translations, reference_verses

        root = Path(__file__).resolve().parents[1]
        folder = root / "data/fixtures/translation-references"
        manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
        lock = load_lock(root)
        gated = gated_translation_references(lock)
        self.assertEqual({entry["edition_id"] for entry in manifest}, set(gated))
        with tempfile.TemporaryDirectory(dir=root) as temp:
            test_root = Path(temp)
            test_lock = test_root / "sources.lock.json"
            records = test_root / "data/curated/translation/records"
            records.mkdir(parents=True)
            output = records / "examples.json"
            comparisons, copies = [], []
            for entry in manifest:
                edition = entry["edition_id"]
                data = (folder / entry["fixture"]).read_bytes()
                self.assertEqual(sha256(data).hexdigest(), entry["sha256"])
                self.assertEqual(len(data), entry["length"])
                self.assertEqual(len(data), sum(part["length"] for part in entry["ranges"]))
                self.assertEqual(entry["archive_sha256"], gated[edition]["sha256"])
                self.assertEqual(entry["source_url"], gated[edition]["url"])
                # Pin an archive of the excerpt only in this temporary project.
                cached = translation_reference_path(test_root, edition)
                cached.parent.mkdir(parents=True, exist_ok=True)
                with ZipFile(cached, "w") as archive:
                    archive.writestr(entry["archive_member"], data)
                digest = sha256(cached.read_bytes()).hexdigest()
                lock["translation_references"][edition]["sha256"] = digest
                comparisons.append({"edition_id": edition, "sha256": digest})
                verses = list(reference_verses(cached))
                self.assertEqual([verse[:3] for verse in verses],
                                 [(entry["book"], entry["chapter"], v) for v in entry["verses"]])
                book, chapter, verse, english = verses[0]
                copies.append((english, f"identical to {edition} {book} {chapter}:{verse}"))

            test_lock.write_text(json.dumps(lock), encoding="utf-8")
            original = dict(source_id="sblgnt", source_path="test.xml", source_book="Mk",
                            source_chapter="1", source_verse="1", source_occurrence=1,
                            source_revision="a" * 40, content_hash="b" * 64,
                            english="Test rendering.", notes=[], references_compared=comparisons,
                            translator={"agent": "test", "date": "2026-12-09"},
                            label="AI INFERENCE", kind="project translation",
                            review_status="draft", license="CC BY-SA 4.0")
            output.write_text(json.dumps([original]), encoding="utf-8")
            self.assertEqual(check_translations(test_root), [])
            for english, expected in copies:
                with self.subTest(reference=expected):
                    output.write_text(json.dumps([{**original, "english": english}]), encoding="utf-8")
                    self.assertIn(expected, "\n".join(check_translations(test_root)))
            self.assertIn("identical to bsb ZEC 12:1", {expected for _, expected in copies})

            output.write_text(json.dumps([original]), encoding="utf-8")
            for comparison in comparisons:
                edition = comparison["edition_id"]
                with self.subTest(unverified=edition):
                    lock["translation_references"][edition]["status"] = "unverified"
                    test_lock.write_text(json.dumps(lock), encoding="utf-8")
                    self.assertIn(f"gated edition, got {edition!r}", "\n".join(check_translations(test_root)))
                    lock["translation_references"][edition]["status"] = "verified"
                with self.subTest(hash_pin=edition):
                    test_lock.write_text(json.dumps(lock), encoding="utf-8")
                    digest = comparison["sha256"]
                    comparison["sha256"] = "0" * 64
                    output.write_text(json.dumps([original]), encoding="utf-8")
                    self.assertIn(f"reference SHA-256 mismatch for {edition}",
                                  "\n".join(check_translations(test_root)))
                    comparison["sha256"] = digest
                    output.write_text(json.dumps([original]), encoding="utf-8")

    def test_check_data_reports_missing_reference_archives_without_failing(self):
        from contextlib import redirect_stderr, redirect_stdout
        from shutil import copytree
        from livingbible.cli import main

        root = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory(dir=root) as temp:
            test_root = Path(temp)
            for path in ("data/curated", "data/canon"):
                copytree(root / path, test_root / path)
            (test_root / "sources.lock.json").write_bytes((root / "sources.lock.json").read_bytes())
            out, err = io.StringIO(), io.StringIO()
            with redirect_stdout(out), redirect_stderr(err):
                code = main(["check-data", "--project-root", str(test_root)])
            self.assertEqual(code, 0, out.getvalue() + err.getvalue())
            self.assertIn("Translation reference archives unavailable", err.getvalue())
            for edition in ("eng-web-c", "bsb", "eng-Brenton"):
                self.assertIn(edition, err.getvalue())
