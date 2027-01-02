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
    def test_swete_supplement_rejects_bad_checksum(self):
        from livingbible.importers import load_swete_supplement

        data = json.loads((ROOT / "data/curated/swete-supplement.json").read_text())
        data["segments"][-1]["text_sha256"] = "0" * 64
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "supplement.json"
            path.write_text(json.dumps(data))
            with self.assertRaisesRegex(ValueError, "text_sha256"):
                load_swete_supplement(path)

    def test_swete_rejects_changed_wisdom_join(self):
        from io import StringIO
        from livingbible.importers import swete

        with self.assertRaisesRegex(ValueError, "33[.]3[.]4"):
            list(swete(StringIO("33.3.4 changed καὶ ἄτιμον ἐπʼ ἐσχάτων τὸ γῆρας αὐτῶν·"), "33", root=ROOT))

    def test_swete_repairs_replace_damaged_judith_verses(self):
        from livingbible.importers import swete

        data = json.loads((ROOT / "data/curated/swete-supplement.json").read_text())
        expected = {(r["chapter"], r["verse"]): r for r in data["repairs"]["verses"]}
        with (ROOT / "data/raw/swete/data/20.Judith.txt").open(encoding="utf-8-sig") as stream:
            rows = {(r.chapter, r.verse): r for r in swete(stream, "20", root=ROOT)}
        self.assertEqual(len(rows), 339)
        self.assertEqual({k for k, r in rows.items() if r.word_provenance}, set(expected))
        self.assertEqual(set(expected), {("1", "1"), ("1", "7"), ("6", "4"), ("9", "3"),
                                         ("11", "1"), ("14", "10"), ("16", "16"), ("16", "17")})
        for key, repair in expected.items():
            with self.subTest(key=key):
                row = rows[key]
                self.assertEqual(row.text, " ".join(s["text"] for s in repair["segments"]))
                for span, segment in zip(row.word_provenance, repair["segments"], strict=True):
                    self.assertEqual(row.text[span["start"]:span["end"]], segment["text"])
                    self.assertEqual((span["scan"], span["printed_page"]),
                                     (segment["scan"], segment["printed_page"]))
        self.assertIn("κύριος πάσης τῆς γῆς. εἶπεν γάρ· οὐ ματαιωθήσεται τὰ ῥήματα", rows["6", "4"].text)
        self.assertNotIn("?", "".join(r.text for r in rows.values()))

    def test_swete_repair_rejects_changed_pinned_text_and_missing_rows(self):
        from io import StringIO
        from livingbible.importers import swete

        with self.assertRaisesRegex(ValueError, "20[.]1[.]1"):
            list(swete(StringIO("20.1.1 changed"), "20", root=ROOT))
        with self.assertRaisesRegex(ValueError, "Missing pinned Swete rows"):
            list(swete(StringIO("20.1.2 text"), "20", root=ROOT))

    def test_swete_repair_rejects_bad_checksum(self):
        from livingbible.importers import load_swete_supplement

        data = json.loads((ROOT / "data/curated/swete-supplement.json").read_text())
        data["repairs"]["verses"][0]["segments"][0]["text_sha256"] = "0" * 64
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "supplement.json"
            path.write_text(json.dumps(data))
            with self.assertRaisesRegex(ValueError, "text_sha256"):
                load_swete_supplement(path)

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

    def test_supplemented_swete_text_and_provenance(self):
        from livingbible.importers import swete

        expected = {
            "33": {
                "4": "καὶ γὰρ ἐν ὄψει ἀνθρώπων ἐὰν κολασθῶσιν, ἡ ἐλπὶς αὐτῶν ἀθανασίας πλήρης·",
                "5": "καὶ ὀλίγα παιδευθέντες μεγάλα εὐεργετηθήσονται, ὅτι ὁ θεὸς ἐπείρασεν αὐτοὺς καὶ εὗρεν αὐτοὺς ἀξίους ἑαυτοῦ·",
                "16": "τέκνα δὲ μοιχῶν ἀτέλεστα ἔσται, καὶ ἐκ παρανόμου κοίτης σπέρμα ἀφανισθήσεται.",
                "17": "ἐάν τε γὰρ μακρόβιοι γένωνται, εἰς οὐθὲν λογισθήσονται, καὶ ἄτιμον ἐπʼ ἐσχάτων τὸ γῆρας αὐτῶν·",
            },
            "59": {
                "36": "καὶ ἐπελάβετο ὁ ἄγγελος Κυρίου τῆς κορυφῆς αὐτοῦ, καὶ βαστάσας τῆς κόμης τῆς κεφαλῆς αὐτοῦ ἔθηκεν αὐτὸν εἰς Βαβυλῶνα ἐπάνω τοῦ λάκκου, ἐν τῷ ῥοίζῳ τοῦ πνεύματος αὐτοῦ.",
                "37": "καὶ ἐβόησεν Ἁμβακοὺμ λέγων Δανιὴλ Δανιήλ, λάβε τὸ ἄριστον ὃ ἀπέστειλέν σοι ὁ θεός.",
                "42": "καὶ ἀνέσπασεν αὐτόν, τοὺς δὲ αἰτίους τῆς ἀπωλείας αὐτοῦ ἐνέβαλεν εἰς τὸν λάκκον, καὶ κατεβρώθησαν παραχρῆμα ἐνώπιον αὐτοῦ.",
            },
        }
        for code, chapter, scan, page in (
            ("33", "3", "oldtestamentingr02swetuoft", "608"),
            ("59", "1", "theoldtestamenti03swetuoft", "593"),
        ):
            path, = (self.root / "data/raw/swete/data").glob(f"{code}.*.txt")
            with path.open(encoding="utf-8-sig") as stream:
                rows = {r.verse: r for r in swete(stream, code, root=self.root) if r.chapter == chapter}
            for verse, text in expected[code].items():
                with self.subTest(code=code, verse=verse):
                    row = rows[verse]
                    self.assertEqual(row.text, text)
                    span, = [part for part in row.word_provenance if "supplement_id" in part]
                    self.assertEqual(span["supplement_id"], "swete-supplement")
                    self.assertEqual((span["scan"], span["printed_page"]), (scan, page))
                    self.assertEqual(span["part"], {"4": "end", "17": "start", "36": "end"}.get(verse, "full"))
                    self.assertEqual(" ".join(text[p["start"]:p["end"]] for p in row.word_provenance), text)

    def test_swete_database_preserves_each_supplement_segment(self):
        from contextlib import closing
        from hashlib import sha256
        import sqlite3

        from livingbible.canon import load_canon
        from livingbible.db import SCHEMA, _insert_verses
        from livingbible.sources import load_lock

        source = load_lock(self.root)["sources"]["swete"]
        source["files"] = [f for f in source["files"] if Path(f["path"]).name.startswith(("33.", "59."))]
        with closing(sqlite3.connect(":memory:")) as db:
            db.executescript(SCHEMA)
            _insert_verses(db, self.root, {"swete": source}, load_canon(self.root), None)
            rows = db.execute("""
                SELECT source_book, source_chapter, source_verse, text, word_provenance, content_hash
                FROM verse_text WHERE source_id = 'swete' AND word_provenance != '[]'
            """).fetchall()
        data = json.loads((self.root / "data/curated/swete-supplement.json").read_text())
        segments = {(s["source_code"], s["chapter"], s["verse"]): s for s in data["segments"]}
        self.assertEqual(len(rows), 21)
        for book, chapter, verse, text, provenance, digest in rows:
            segment = segments.pop((book, chapter, verse))
            self.assertEqual(sha256(text.encode()).hexdigest(), digest)
            spans = json.loads(provenance)
            span, = [p for p in spans if "supplement_id" in p]
            self.assertEqual(text[span["start"]:span["end"]], segment["text"])
            self.assertEqual(span["supplement_id"], data["id"])
            for field in ("scan", "printed_page", "image_sha256", "part", "text_sha256"):
                self.assertEqual(span[field], segment[field])
            if span["part"] != "full":
                pinned, = [p for p in spans if "pinned_reference" in p]
                self.assertEqual(pinned["pinned_reference"], "33.3.4" if book == "33" else "59.1.36")
        self.assertFalse(segments)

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
