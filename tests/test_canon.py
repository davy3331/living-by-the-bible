import json
import os
from pathlib import Path
from shutil import copytree
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))


class CanonTests(unittest.TestCase):
    def test_canon_order_names_and_aliases(self):
        from livingbible.canon import load_canon, resolve_book

        canon = load_canon(ROOT)
        books = canon["books"]
        self.assertEqual([book["order"] for book in books], list(range(1, 74)))
        self.assertEqual([book["testament"] for book in books], ["OT"] * 46 + ["NT"] * 27)
        for testament, count in (("OT", 1068), ("NT", 260)):
            self.assertEqual(sum(book["chapter_count"] for book in books
                                 if book["testament"] == testament), count)
        self.assertEqual(resolve_book(canon, "  song  of songs ")["id"], "Song")
        self.assertEqual(resolve_book(canon, "Ecclesiasticus")["id"], "Sir")
        self.assertEqual(resolve_book(canon, "Apocalypse")["id"], "Rev")
        self.assertIsNone(resolve_book(canon, "3 Maccabees"))
        self.assertEqual(resolve_book(canon, "Nehemiah")["sources"]["swete"][0]["code"], "18")

    def test_audit_catalog_matches_canon_and_lock(self):
        from livingbible.canon import load_canon
        from livingbible.sources import load_lock

        canon = load_canon(ROOT)
        lock = load_lock(ROOT)
        audit = json.loads((ROOT / "data/canon/source-coverage.json").read_text())
        self.assertEqual([row["id"] for row in audit["books"]],
                         [book["id"] for book in canon["books"]])
        self.assertEqual(audit["revisions"], {
            key: item["revision"] for key, item in lock["sources"].items()
        })
        for book, row in zip(canon["books"], audit["books"]):
            for source, locations in book["sources"].items():
                observed = row["sources"][source]
                self.assertEqual(observed["present"], bool(locations), (book["id"], source))
                self.assertEqual([x["code"] for x in locations],
                                 [x["code"] for x in observed["locations"]])
                for location in observed["locations"]:
                    self.assertGreater(location["reference_count"], 0)
        self.assertEqual(len(audit["books"]), 73)
        self.assertTrue(all(any(item["present"] for item in row["sources"].values())
                            for row in audit["books"]))
        self.assertEqual(audit["completeness"], "unverified")

    def test_audit_records_canonical_additions_and_exclusions(self):
        audit = json.loads((ROOT / "data/canon/source-coverage.json").read_text())
        books = {row["id"]: row for row in audit["books"]}
        self.assertEqual([code["code"] for code in books["Dan"]["sources"]["swete"]["locations"]],
                         ["56", "57", "54", "55", "58", "59"])
        self.assertFalse(books["Eccl"]["sources"]["swete"]["present"])
        self.assertTrue(books["Eccl"]["sources"]["tahot"]["present"])
        self.assertEqual(books["Eccl"]["verified_alternatives"][0]["use"], "reference_only")
        self.assertEqual({row["code"] for row in audit["swete_other"]}, {
            "17", "25", "26", "28", "35", "27.151",
        })

    def test_addition_audit_uses_source_labels(self):
        audit = json.loads((ROOT / "data/canon/source-coverage.json").read_text())
        additions = {row["id"]: row for row in audit["additions"]}
        self.assertEqual(set(additions), {
            "Esth.A", "Esth.B", "Esth.C", "Esth.D", "Esth.E", "Esth.F",
            "Dan.3", "Dan.13", "Dan.14", "Bar.6",
        })
        self.assertEqual(additions["Esth.C"]["locations"][0]["reference_count"], 30)
        self.assertEqual(additions["Esth.F"]["locations"][0]["first_reference"], "19.10.1")
        self.assertEqual(additions["Dan.3"]["locations"][0]["reference_count"], 67)
        self.assertEqual(additions["Bar.6"]["locations"][0]["first_reference"], "52.0.0")

    def test_audit_requires_downloads_and_does_not_use_network(self):
        from livingbible.canon import audit_coverage

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            copytree(ROOT / "data" / "canon", root / "data" / "canon")
            (root / "sources.lock.json").write_bytes((ROOT / "sources.lock.json").read_bytes())
            with patch("livingbible.sources.urlopen", side_effect=AssertionError("Network used")):
                with self.assertRaises(FileNotFoundError):
                    audit_coverage(root)

    def test_lock_records_theodotion_daniel_gap_and_old_greek_alternative(self):
        from livingbible.sources import load_lock

        discrepancies = load_lock(ROOT)["sources"]["swete"]["discrepancies"]
        self.assertTrue(any(
            all(part in note for part in ("Theodotion", "12:4", "12:5", "12:13", "Old Greek"))
            for note in discrepancies
        ), "The lock must record the Daniel 12 gap and available Old Greek text.")

    def test_chapter_detector_reports_skips_misordering_and_verse_boundaries(self):
        from livingbible.canon import chapter_label_findings

        findings = chapter_label_findings(
            [("0", "0"), ("3", "9"), ("3", "1"), ("3", "2"), ("1", "2"),
             ("3", "1"), ("4", "1a"), ("4", "1"), ("4", "4")],
            expected_count=3,
        )
        self.assertEqual(findings["missing"], ["2"])
        self.assertEqual(findings["extra"], ["0", "4"])
        self.assertEqual(findings["skipped"], ["2"])
        self.assertEqual(findings["chapter_order"], ["3", "1", "3", "4"])
        self.assertEqual(findings["first"], {"3": "9", "1": "2", "4": "1a"})
        self.assertEqual(findings["last"], {"3": "1"})
        self.assertEqual(findings["terminal_jumps"], {"4": ("1", "4")})


class PinnedCorpusAuditTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from livingbible.canon import audit_coverage

        audit_root = os.environ.get("LIVINGBIBLE_AUDIT_ROOT")
        cls.root = Path(audit_root) if audit_root else ROOT
        if not audit_root and not (cls.root / "data" / "raw").is_dir():
            raise unittest.SkipTest("Pinned corpus cache is unavailable.")
        with patch("livingbible.sources.urlopen", side_effect=AssertionError("Network used")):
            cls.audit = audit_coverage(cls.root)

    def test_regenerated_coverage_matches_checked_in_audit(self):
        expected = (ROOT / "data" / "canon" / "source-coverage.json").read_text(encoding="utf-8")
        self.assertEqual(json.dumps(self.audit, indent=2) + "\n", expected)

    def test_susanna_audit_includes_every_old_greek_label(self):
        addition = next(item for item in self.audit["additions"] if item["id"] == "Dan.13")
        old_greek = next(item for item in addition["locations"] if item["code"] == "54")
        path = self.root / "data" / "raw" / old_greek["cache_path"]
        with path.open(encoding="utf-8-sig") as stream:
            labels = {line.split()[0] for line in stream if line.startswith("54.1.")}
        self.assertTrue({"54.1.35a", "54.1.51a", "54.1.62a", "54.1.62b"} <= labels)
        self.assertEqual(len(labels), 46)
        self.assertEqual(old_greek["reference_count"], len(labels))
        self.assertEqual(old_greek["last_reference"], "54.1.62b")

    def test_audit_reports_verified_daniel_12_source_label_gap(self):
        daniel = next(book for book in self.audit["books"] if book["id"] == "Dan")
        self.assertIn({
            "source": "swete", "code": "57", "chapter": "12", "verse_range": [5, 13],
            "alternative_code": "56", "verse_alignment": "unverified",
        }, daniel.get("known_source_gaps", []))

    def test_audit_reports_verified_wisdom_3_source_label_gap(self):
        wisdom = next(book for book in self.audit["books"] if book["id"] == "Wis")
        self.assertIn({
            "source": "swete", "code": "33", "chapter": "3", "verse_range": [5, 16],
            "note": "Source verse 3:4 joins 3:4a and 3:17b; 3:5-16 are missing in the pinned file. "
                    "No alternative Swete text.",
            "verse_alignment": "unverified",
        }, wisdom.get("known_source_gaps", []))

    def test_audit_reports_verified_theodotion_bel_source_label_gap(self):
        daniel = next(book for book in self.audit["books"] if book["id"] == "Dan")
        self.assertIn({
            "source": "swete", "code": "59", "chapter": "1", "verse_range": [37, 42],
            "alternative_code": "58", "verse_alignment": "unverified",
        }, daniel.get("known_source_gaps", []))

    def test_gap_without_alternative_rejects_existing_source_label(self):
        from livingbible.canon import _verify_source_gap

        inventory = {"swete": {"33": (None, [("3", "4")])}}
        gap = {"source": "swete", "code": "33", "chapter": "3", "verse_range": [4, 16]}
        with self.assertRaises(ValueError):
            _verify_source_gap(inventory, gap)

    def test_wisdom_shift_is_reported_with_source_and_catholic_ranges(self):
        wisdom = next(book for book in self.audit["books"] if book["id"] == "Wis")
        self.assertIn({
            "source": "swete", "code": "33", "source_range": [16, 20],
            "catholic_range": [15, 19],
            "evidence": "https://www.vatican.va/archive/bible/nova_vulgata/documents/nova-vulgata_vt_sapientiae_lt.html#15",
        }, wisdom.get("verified_chapter_shifts", []))
        notes = self.audit["chapter_discrepancies"]["swete"]
        self.assertTrue(any("Wis" in note and "missing 15" in note and "extra 20" in note
                            for note in notes))

    def test_every_detected_chapter_anomaly_is_in_the_lock_and_documentation(self):
        from livingbible.sources import load_lock

        lock = load_lock(ROOT)
        doc = (ROOT / "docs" / "sources.md").read_text(encoding="utf-8")
        start = "<!-- chapter-discrepancies:start -->"
        end = "<!-- chapter-discrepancies:end -->"
        self.assertIn(start, doc)
        self.assertIn(end, doc)
        documented = [line.removeprefix("- ") for line in doc.split(start)[1].split(end)[0].splitlines()
                      if line.startswith("- ")]
        expected = []
        for source, notes in self.audit["chapter_discrepancies"].items():
            with self.subTest(source=source):
                recorded = [note for note in lock["sources"][source]["discrepancies"]
                            if note.startswith(f"{source} chapter audit ")]
                self.assertEqual(recorded, notes)
            expected.extend(notes)
        self.assertEqual(documented, expected)
