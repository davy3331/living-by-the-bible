from hashlib import sha256
import json
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))


class CorpusTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from livingbible.db import import_corpus

        cls.directory = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.directory.cleanup)
        cls.path = Path(cls.directory.name) / "corpus.sqlite"
        with patch("livingbible.sources.urlopen", side_effect=AssertionError("Network used")):
            import_corpus(ROOT, cls.path, fixtures=True)
        cls.db = sqlite3.connect(cls.path)
        cls.addClassCleanup(cls.db.close)
        cls.db.row_factory = sqlite3.Row

    def row(self, source, code, chapter, verse):
        return self.db.execute(
            """SELECT v.*, x.catholic_chapter, x.catholic_verse, x.status, x.addition_id, x.alignment_evidence_url
               FROM verses v JOIN crosswalk x ON x.verse_id = v.id
               WHERE source_id = ? AND source_book = ? AND source_chapter = ? AND source_verse = ?
               ORDER BY id, x.alignment_order LIMIT 1""", (source, code, chapter, verse)
        ).fetchone()

    def test_corpus_schema_is_available(self):
        self.assertEqual(self.db.execute("PRAGMA integrity_check").fetchone()[0], "ok")
        self.assertEqual(self.db.execute("PRAGMA foreign_key_check").fetchall(), [])

    def test_tahot_word_provenance_preserves_reconstruction_markers(self):
        extract = ROOT / "data/fixtures/tahot/genesis-4-8.excerpt"
        expected = []
        for line in extract.read_text(encoding="utf-8").splitlines():
            reference, text, *_ = line.split("\t")
            expected.append((*reference.split("=", 1), text.replace("/", "").replace("\\", "")))
        row = self.row("tahot", "Gen", 4, 8)
        provenance = json.loads(row["word_provenance"])
        self.assertEqual([
            (word["reference"], word["text_type"], row["text"][word["start"]:word["end"]])
            for word in provenance
        ], expected)
        self.assertEqual([word["reference"] for word in provenance if word["text_type"] == "X"],
                         ["Gen.4.8#0501", "Gen.4.8#0502"])
        self.assertEqual(json.loads(self.row("sblgnt", "Mk", 6, 31)["word_provenance"]), [])

    def test_tahot_preserves_daniel_ketiv_and_leningrad_spelling(self):
        fixture = ROOT / "data/fixtures/tahot/daniel-2-4.excerpt"
        source_row = next(line.split("\t") for line in fixture.read_text(encoding="utf-8").splitlines()
                          if line.startswith("Dan.2.4#10=Q(K)\t"))
        row = self.row("tahot", "Dan", 2, 4)
        word = next(word for word in json.loads(row["word_provenance"])
                    if word["reference"] == "Dan.2.4#10")
        self.assertEqual(word["text_type"], "Q(K)")
        self.assertEqual(row["text"][word["start"]:word["end"]],
                         source_row[1].replace("/", "").replace("\\", ""))
        self.assertTrue(source_row[6].startswith("K="))
        self.assertTrue(source_row[7].startswith("L="))
        self.assertEqual(word["meaning_variants"], source_row[6])
        self.assertEqual(word["spelling_variants"], source_row[7])

    def test_tahot_preserves_variants_without_a_main_word(self):
        fixture = ROOT / "data/fixtures/tahot/judges-16-25.excerpt"
        fields = [line.split("\t") for line in fixture.read_text(encoding="utf-8").splitlines()]
        source_row = next(row for row in fields if row[0] == "Jdg.16.25#02=Q(K)")
        self.assertEqual(source_row[1], "")
        row = self.row("tahot", "Jdg", 16, 25)
        words = json.loads(row["word_provenance"])
        self.assertEqual([word["reference"] for word in words], [f[0].split("=")[0] for f in fields])
        word = words[1]
        self.assertEqual(word["text_type"], "Q(K)")
        self.assertEqual(word["meaning_variants"], source_row[6])
        self.assertEqual(word["spelling_variants"], source_row[7])
        self.assertEqual(word["start"], words[0]["end"])
        self.assertEqual(word["start"], word["end"])
        self.assertEqual(row["text"][word["end"]:words[2]["start"]], " ")
        self.assertEqual(row["glosses"], " ".join(f[3] for f in fields if f[1]).strip())

    def test_lookup_discloses_boundary_differences_and_returns_overlapping_rows(self):
        for book, chapter, first, second, source_records in (
            ("Joel", "2", "15", "16", {("Jol", "15", "16"), ("39", "15", "16")}),
            ("Ps", "10", "8", "9", {("Psa", "8", "9"), ("27", "29", "30")}),
        ):
            with self.subTest(book=book):
                for lookup_verse, expected in (
                    (first, {(code, a) for code, a, b in source_records}
                     | ({(code, b) for code, a, b in source_records} if book == "Joel" else set())),
                    (second, {(code, b) for code, a, b in source_records}
                     | ({(code, a) for code, a, b in source_records} if book == "Ps" else set())),
                ):
                    rows = self.db.execute("""
                        SELECT source_book, source_verse, alignment_status, alignment_note,
                               alignment_evidence_url
                        FROM catholic_lookup
                        WHERE book_id = ? AND catholic_chapter = ? AND catholic_verse = ?
                    """, (book, chapter, lookup_verse)).fetchall()
                    self.assertEqual({(r["source_book"], r["source_verse"]) for r in rows}, expected)
                    for row in rows:
                        self.assertEqual(row["alignment_status"], "boundary_differs")
                        self.assertTrue(row["alignment_note"])
                        self.assertTrue(row["alignment_evidence_url"].startswith("https://"))

    def test_coverage_excludes_boundary_differences_from_verified_alternatives(self):
        from livingbible.coverage import coverage_matrix

        by_book = {book["id"]: book for book in coverage_matrix(self.db, ROOT)["books"]}
        for book_id, chapter, first, second in (("Joel", "2", "15", "16"), ("Ps", "10", "8", "9")):
            with self.subTest(book=book_id):
                book = by_book[book_id]
                self.assertEqual(book["verified_alternatives"], [])
                for source in ("tahot", "swete"):
                    coverage = book["sources"][source]
                    location, = coverage["local_files"]
                    self.assertEqual(location["boundary_verified"], {})
                    mapped = {row["catholic_verse"] for row in location["boundary_differs"]
                              if row["catholic_chapter"] == chapter}
                    self.assertEqual(mapped, {first, second})
                    table_rows = self.db.execute(
                        """SELECT count(*) FROM verses v JOIN crosswalk x ON x.verse_id = v.id
                           WHERE source_id = ? AND x.book_id = ? AND x.alignment_order = 0""",
                        (source, book_id),
                    ).fetchone()[0]
                    self.assertEqual(coverage["available_rows"], table_rows)
        for source in ("tahot", "swete"):
            location, = by_book["Joel"]["sources"][source]["local_files"]
            self.assertEqual(location["numbering_mapped"]["3"], "1-5")

    def test_local_alternatives_require_shared_verified_verses(self):
        from livingbible.coverage import coverage_matrix

        def local_alternatives():
            books = coverage_matrix(self.db, ROOT)["books"]
            return {book["id"]: [alt for alt in book["verified_alternatives"] if alt["use"] == "local"]
                    for book in books}

        alternatives = local_alternatives()
        self.assertEqual(alternatives["Gen"], [])
        self.assertEqual(
            {(alt["source"], tuple(alt["alternative_for"])): alt["boundary_verified"]
             for alt in alternatives["Exod"]},
            {("tahot", ("swete",)): {"21": "24-25"},
             ("swete", ("tahot",)): {"21": "24-25"}},
        )
        self.db.execute("""
            UPDATE crosswalk SET status = 'numbering_mapped',
                                 alignment_note = NULL, alignment_evidence_url = NULL
            WHERE verse_id IN (SELECT id FROM verses WHERE source_id = 'swete' AND source_book = '2')
              AND catholic_verse IS NOT NULL
        """)
        try:
            self.assertEqual(local_alternatives()["Exod"], [])
        finally:
            self.db.rollback()

    def test_scenario_references_and_fts(self):
        for source, code, ch, v in (
            ("sblgnt", "Mk", 6, 31), ("sblgnt", "1Tim", 5, 8),
            ("tahot", "Exo", 21, 23), ("sblgnt", "Mt", 5, 38),
        ):
            row = self.row(source, code, ch, v)
            self.assertEqual(row["status"], "boundary_verified")
            self.assertTrue(row["alignment_evidence_url"].startswith("https://"))
            self.assertEqual(row["catholic_verse"], str(v))
            self.assertEqual(row["content_hash"], sha256(row["text"].encode()).hexdigest())
            self.assertIn(row["revision"], row["url"])
            self.assertTrue(row["license"].startswith("CC-BY"))
        self.assertTrue(self.db.execute(
            "SELECT 1 FROM verse_fts WHERE verse_fts MATCH 'ἀναπαύσασθε'"
        ).fetchone())
        self.assertTrue(self.row("sblgnt", "Jn", 7, 53)["text"].startswith("⟦"))
        self.assertTrue(self.row("sblgnt", "Jn", 8, 11)["text"].endswith("⟧"))
        self.assertIsNotNone(self.row("sblgnt", "Jn", 8, 12))

    def test_numbering_mappings_do_not_verify_boundaries(self):
        for source, code, ch, v, catholic_ch, catholic_v in (
            ("tahot", "Jol", 2, 28, "3", "1"),
            ("tahot", "Jol", 3, 1, "4", "1"),
            ("swete", "39", 2, 28, "3", "1"),
            ("tahot", "Mal", 4, 4, "3", "22"),
            ("swete", "47", 4, 6, "3", "22"),
            ("swete", "47", 4, 4, "3", "23"),
            ("swete", "27", 22, 2, "23", "2"),
            ("swete", "27", 9, 22, "10", "1"),
            ("swete", "27", 150, 9, "150", None),
            ("swete", "33", 16, 1, "15", "1"),
            ("swete", "52", 0, 0, "6", None),
            ("swete", "52", 0, 1, "6", "1"),
        ):
            with self.subTest(source=source, code=code, chapter=ch, verse=v):
                row = self.row(source, code, ch, v)
                self.assertEqual((row["catholic_chapter"], row["catholic_verse"]),
                                 (catholic_ch, catholic_v))
                self.assertEqual(row["status"], "numbering_mapped" if catholic_v else "chapter_only")
                self.assertIsNone(row["alignment_evidence_url"])

    def test_additions_exclusions_and_raw_label_order(self):
        for code, ch, v, addition in (
            ("19", "prologue", 1, "Esth.A"), ("19", 3, "1a", "Esth.B"),
            ("19", 4, "1a1", "Esth.C"), ("19", 4, "1b", "Esth.D"),
            ("19", 8, "1a", "Esth.E"), ("19", 10, 1, "Esth.F"),
            ("56", 3, 71, "Dan.3"), ("57", 3, 24, "Dan.3"),
            ("55", 1, 1, "Dan.13"), ("59", 1, 1, "Dan.14"),
            ("52", 0, 1, "Bar.6"),
        ):
            self.assertEqual(self.row("swete", code, ch, v)["addition_id"], addition)
        self.assertIsNone(self.row("swete", "57", 3, 71))
        self.assertEqual(self.row("swete", "27", 151, 6)["status"], "outside_canon")
        duplicate = self.db.execute(
            "SELECT text FROM verses WHERE source_book='27' AND source_chapter='23' "
            "AND source_verse='6' ORDER BY source_order"
        ).fetchall()
        self.assertEqual(len(duplicate), 2)
        self.assertNotEqual(duplicate[0]["text"], duplicate[1]["text"])

    def test_coverage_is_database_derived_and_accounts_for_audit(self):
        from livingbible.coverage import coverage_matrix

        report = coverage_matrix(self.db, ROOT)
        self.assertEqual(report["completeness"], "unverified")
        self.assertEqual(len(report["books"]), 73)
        audit = json.loads((ROOT / "data/canon/source-coverage.json").read_text())
        for source, entries in audit["chapter_discrepancies"].items():
            self.assertEqual([item["finding"] for item in report["anomalies"][source]], entries)
        mark = next(book for book in report["books"] if book["id"] == "Mark")
        self.assertEqual(mark["sources"]["sblgnt"]["local_files"][0]["source_book"], "Mk")
        self.assertGreater(mark["sources"]["sblgnt"]["available_rows"], 0)
        self.assertEqual(mark["sources"]["sblgnt"]["availability"], "fixture_subset")

    def test_psalms_split_and_combined_verse_boundaries(self):
        for raw_chapter, raw_verse, chapter, verse in (
            (113, 8, "114", "8"), (114, 1, "116", "1"), (115, 1, "116", "10"),
            (115, 5, "116", "15"), (115, 7, "116", "16"),
            (146, 11, "147", "11"), (147, 1, "147", "12"),
        ):
            row = self.row("swete", "27", raw_chapter, raw_verse)
            self.assertEqual((row["catholic_chapter"], row["catholic_verse"]), (chapter, verse))
        self.assertIsNone(self.row("swete", "27", 115, 6))

    def test_daniel_versions_have_distinct_numbering(self):
        old_greek = self.row("swete", "58", 1, 1)
        theodotion = self.row("swete", "59", 1, 1)
        self.assertEqual((old_greek["catholic_chapter"], old_greek["catholic_verse"]), ("14", None))
        self.assertEqual((theodotion["catholic_chapter"], theodotion["catholic_verse"]), ("14", "1"))
        self.assertNotEqual(old_greek["content_hash"], theodotion["content_hash"])

    def test_esther_labeled_additions_use_catholic_locations(self):
        for ch, v, catholic_ch, catholic_v in (
            ("prologue", "1", "1", "1a"), ("3", "1a", "3", "13a"),
            ("4", "1a1", "4", "17m"), ("4", "2b", "5", "2a"),
            ("8", "1a", "8", "12c"), ("10", "1", "10", "3a"),
            ("10", "1a", "10", "1"),
        ):
            row = self.row("swete", "19", ch, v)
            self.assertEqual((row["catholic_chapter"], row["catholic_verse"]),
                             (catholic_ch, catholic_v))

    def test_source_order_context_and_gloss_search(self):
        row = self.row("sblgnt", "Jn", 8, 1)
        context = self.db.execute(
            "SELECT source_chapter, source_verse FROM verses "
            "WHERE source_id = ? AND source_path = ? AND source_block = ? "
            "AND source_order BETWEEN ? AND ? "
            "ORDER BY source_order",
            (row["source_id"], row["source_path"], row["source_block"],
             row["source_order"] - 1, row["source_order"] + 1),
        ).fetchall()
        self.assertEqual(list(map(tuple, context)), [("7", "53"), ("8", "1"), ("8", "2")])
        self.assertIsNotNone(self.db.execute(
            "SELECT 1 FROM verse_fts JOIN verses ON verses.id = verse_fts.rowid "
            "WHERE verse_fts MATCH 'glosses:life' AND source_book='Exo' AND source_verse='23'"
        ).fetchone())

    def test_disjoint_fixture_ranges_have_distinct_context_blocks(self):
        last_of_chapter_five = self.row("sblgnt", "Mt", 5, 48)
        first_of_later_excerpt = self.row("sblgnt", "Mt", 18, 15)
        self.assertNotEqual(last_of_chapter_five["source_block"], first_of_later_excerpt["source_block"])
        self.assertEqual(self.row("tahot", "Exo", 21, 22)["source_block"],
                         self.row("tahot", "Exo", 21, 23)["source_block"])


class ImportVerificationTests(unittest.TestCase):
    def test_import_command_reports_missing_lock_for_selected_root(self):
        from contextlib import redirect_stderr
        from io import StringIO
        from livingbible.cli import main

        with tempfile.TemporaryDirectory() as directory:
            stderr = StringIO()
            with redirect_stderr(stderr), patch(
                "livingbible.sources.urlopen", side_effect=AssertionError("Network used")
            ):
                result = main(["import", "--project-root", directory])
            self.assertEqual(result, 1)
            self.assertIn("Import failed.", stderr.getvalue())
            self.assertIn(str(Path(directory) / "sources.lock.json"), stderr.getvalue())

    def test_bad_cache_keeps_previous_database(self):
        from contextlib import closing
        from shutil import copytree
        from livingbible.db import import_corpus
        from livingbible.sources import load_lock

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            copytree(ROOT / "data/canon", root / "data/canon")
            (root / "sources.lock.json").write_bytes((ROOT / "sources.lock.json").read_bytes())
            source_id, source = next(iter(load_lock(root)["sources"].items()))
            entry = next(entry for entry in source["files"] if entry["kind"] == "text")
            damaged = root / "data/raw" / source_id / entry["path"]
            damaged.parent.mkdir(parents=True)
            damaged.write_bytes(b"Damaged cache file")
            destination = root / "data/corpus.sqlite"
            with closing(sqlite3.connect(destination)) as db, db:
                db.execute("CREATE TABLE previous_import (id INTEGER)")
            previous = destination.read_bytes()
            with patch("livingbible.sources.urlopen", side_effect=AssertionError("Network used")):
                with self.assertRaisesRegex(ValueError, "Run fetch"):
                    import_corpus(root, destination)
            self.assertEqual(destination.read_bytes(), previous)
            self.assertEqual(list(root.glob("data/*.sqlite")), [destination])

    def test_fixtures_are_exact_ranges_of_the_pinned_files(self):
        if not (ROOT / "data/raw").is_dir():
            self.skipTest("Pinned corpus cache is unavailable.")
        from livingbible.sources import sha256_file

        folder = ROOT / "data/fixtures"
        manifest = json.loads((folder / "manifest.json").read_text())
        checked = set()
        for item in manifest:
            original = ROOT / "data/raw" / item["source"] / item["source_path"]
            if original not in checked:
                self.assertEqual(sha256_file(original), item["file_sha256"])
                checked.add(original)
            payload = (folder / item["fixture"]).read_bytes()
            with original.open("rb") as stream:
                stream.seek(item["offset"])
                self.assertEqual(stream.read(item["length"]), payload)
            self.assertEqual(sha256(payload).hexdigest(), item["sha256"])

    def test_full_import_matches_audit_and_report(self):
        if not (ROOT / "data/raw").is_dir():
            self.skipTest("Pinned corpus cache is unavailable.")
        from contextlib import closing
        from os import environ
        from subprocess import run

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "data").mkdir()
            (root / "docs").mkdir()
            (root / "data/canon").symlink_to(ROOT / "data/canon", target_is_directory=True)
            (root / "data/raw").symlink_to(ROOT / "data/raw", target_is_directory=True)
            (root / "sources.lock.json").symlink_to(ROOT / "sources.lock.json")
            for command, message in (
                (["livingbible", "import"], "Imported pinned text files"),
                (["livingbible.coverage"], "Wrote coverage for 73 Catholic books"),
            ):
                result = run([sys.executable, "-m", *command], cwd=root,
                             env={**environ, "PYTHONPATH": str(ROOT / "src")},
                             capture_output=True, text=True, timeout=60)
                self.assertEqual(result.returncode, 0, f"{command}: {result.stderr}")
                self.assertIn(message, result.stdout)
            destination = root / "data/corpus.sqlite"
            with closing(sqlite3.connect(f"{destination.as_uri()}?mode=ro", uri=True)) as db:
                self.assertEqual(db.execute("PRAGMA integrity_check").fetchone()[0], "ok")
                self.assertEqual(db.execute("PRAGMA foreign_key_check").fetchall(), [])
                verified = set(db.execute("""
                    SELECT source_id, source_book, source_chapter, source_verse
                    FROM catholic_lookup WHERE alignment_status = 'boundary_verified'
                """))
                self.assertEqual(verified, {
                    ("sblgnt", "Mk", "6", "31"), ("sblgnt", "1Tim", "5", "8"),
                    ("sblgnt", "Mt", "5", "38"),
                    ("tahot", "Exo", "21", "23"), ("tahot", "Exo", "21", "24"),
                    ("tahot", "Exo", "21", "25"), ("swete", "2", "21", "24"),
                    ("swete", "2", "21", "25"),
                })
            generated = (root / "docs/coverage-matrix.json").read_text(encoding="utf-8")
        report = json.loads(generated)
        audit = json.loads((ROOT / "data/canon/source-coverage.json").read_text())
        genesis = next(book for book in report["books"] if book["id"] == "Gen")
        for source in ("tahot", "swete"):
            self.assertEqual(genesis["sources"][source]["availability"], "present")
        self.assertEqual(genesis["verified_alternatives"], [])
        malachi = next(book for book in report["books"] if book["id"] == "Mal")
        swete_malachi = malachi["sources"]["swete"]["local_files"][0]
        self.assertEqual(swete_malachi["chapter_only"]["3"], ["3"])
        self.assertEqual(swete_malachi["numbering_mapped"]["3"], "18-24")
        self.assertEqual(swete_malachi["boundary_verified"], {})
        for observed, expected in zip(report["books"], audit["books"], strict=True):
            self.assertEqual(observed["id"], expected["id"])
            for source, details in expected["sources"].items():
                with self.subTest(source=source, book=observed["id"]):
                    self.assertEqual(
                        [(item["source_book"], item["source_label_count"])
                         for item in observed["sources"][source]["local_files"]],
                        sorted((item["code"], item["reference_count"]) for item in details["locations"]),
                    )
        self.assertEqual(generated, (ROOT / "docs/coverage-matrix.json").read_text())
