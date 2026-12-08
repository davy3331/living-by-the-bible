from collections import Counter
from copy import deepcopy
import json
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))


class RetrievalTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from livingbible.canon import load_canon
        from livingbible.db import import_corpus

        directory = tempfile.TemporaryDirectory()
        cls.addClassCleanup(directory.cleanup)
        path = Path(directory.name) / "corpus.sqlite"
        import_corpus(ROOT, path, fixtures=True)
        cls.db = sqlite3.connect(path)
        cls.addClassCleanup(cls.db.close)
        cls.canon = load_canon(ROOT)

    def lookup(self, reference, **options):
        from livingbible.retrieval import lookup

        return lookup(self.db, self.canon, reference, **options)

    def test_same_label_fallback_respects_chapter_only_rows(self):
        reference = "Genesis 4:8"
        match, = self.lookup(reference)["matches"]
        self.assertEqual(match.get("fallback"), "same_label")
        self.db.execute("SAVEPOINT chapter_alignment")
        try:
            self.db.execute("""
                INSERT INTO crosswalk
                    (verse_id, alignment_order, book_id, catholic_chapter, status, canon_status, kind)
                VALUES (?, 1, 'Gen', '4', 'chapter_only', 'catholic', 'text')
            """, (match["id"],))
            self.assertEqual(self.lookup(reference)["matches"], [])
        finally:
            self.db.execute("ROLLBACK TO chapter_alignment")
            self.db.execute("RELEASE chapter_alignment")

    def test_same_label_fallback_requires_whole_book_preferred_source(self):
        from livingbible.retrieval import lookup

        canon = deepcopy(self.canon)
        genesis = next(book for book in canon["books"] if book["id"] == "Gen")
        genesis["sources"]["tahot"][0]["chapter_range"] = [1, 5]
        self.assertEqual(lookup(self.db, canon, "Genesis 4:8")["matches"], [])

    def test_same_label_fallback_excludes_coverage_matrix_label_gap_chapters(self):
        from livingbible.crosswalk import same_label_source

        matrix = json.loads((ROOT / "docs/coverage-matrix.json").read_text(encoding="utf-8"))
        for book in matrix["books"]:
            for source in book["sources"].values():
                for gap in source["missing_portions"].get("internal_source_label_gaps", ()):
                    chapter = gap["source_chapter"]
                    with self.subTest(book=book["id"], chapter=chapter):
                        self.assertIsNone(same_label_source(self.canon, book["id"], [chapter]))

    def test_parser_uses_canon_aliases_and_inclusive_ranges(self):
        from livingbible.refs import parse_reference

        ref = parse_reference(self.canon, "  1  Timothy 5:8–10  ")
        self.assertEqual((ref.book, ref.start, ref.end), ("1Tim", ("5", "8"), ("5", "10")))
        for invalid in ("Not a book 1:1", "Psalm 151:1", "John 8:11-7:53", "Mark 6:0",
                        "Mark 6:31 extra", "Mark 6:31-5", "unknown:Jn 8:1"):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                parse_reference(self.canon, invalid)

    def test_canonical_text_and_context_preserve_provenance(self):
        result = self.lookup("1 Timothy 5:8")
        self.assertEqual(result["missing"], [])
        row, = result["matches"]
        self.assertEqual((row["source_id"], row["source_chapter"], row["source_verse"]),
                         ("sblgnt", "5", "8"))
        self.assertIn("boundary_verified", {mapping["status"] for mapping in row["alignments"]})
        self.assertEqual([part["source_verse"] for part in result["context"]],
                         ["6", "7", "9", "10"])
        for part in [row, *result["context"]]:
            for field in ("edition", "revision", "license", "url", "content_hash", "alignments"):
                self.assertTrue(part[field], field)

    def test_canonical_psalm_overlap_keeps_each_source_group_once(self):
        result = self.lookup("Psalm 10:8-9", context=0)
        greek = [item for item in result["matches"] if item["source_id"] == "swete"]
        self.assertEqual([(item["source_chapter"], item["source_verse"]) for item in greek],
                         [("9", "29"), ("9", "30")])
        self.assertEqual({m["catholic_verse"] for m in greek[0]["alignments"]}, {"8", "9"})
        self.assertTrue(all(m["status"] == "boundary_differs" for m in greek[0]["alignments"]))

    def test_cross_chapter_range_and_variant_context(self):
        result = self.lookup("John 7:53–8:11", context=2)
        self.assertEqual(result["missing"], [])
        self.assertEqual(len(result["matches"]), 12)
        self.assertIn("⟦", result["matches"][0]["text"])
        self.assertIn("⟧", result["matches"][-1]["text"])
        self.assertEqual([(item["source_chapter"], item["source_verse"])
                          for item in result["context"]], [("7", "51"), ("7", "52"),
                                                              ("8", "12"), ("8", "13")])
        self.assertEqual(set(result["variant_ids"]), {"john-7-53-8-11"})
        self.assertEqual({v for row in result["matches"] for v in row["variant_ids"]},
                         {"john-7-53-8-11"})
        self.assertTrue(all(not row["variant_ids"] for row in result["context"]))

    def test_source_lookup_retains_unverified_alignment(self):
        result = self.lookup("tahot:Gen 4:8", context=2)
        row, = result["matches"]
        self.assertEqual(row["alignments"][0]["status"], "unverified")
        self.assertTrue(any(word["text_type"] == "X" for word in row["word_provenance"]))
        self.assertEqual(result["context"], [])
        self.assertNotIn("fallback", row)
        catholic = self.lookup("Genesis 4:8")
        self.assertEqual(catholic["missing"], [])
        self.assertEqual(catholic["matches"], [{**row, "fallback": "same_label"}])

    def test_sparse_source_range_reports_missing_labels_and_respects_fixture_blocks(self):
        result = self.lookup("sblgnt:Lu 17:35-37", context=10)
        self.assertEqual([row["source_verse"] for row in result["matches"]], ["35", "37"])
        self.assertEqual(result["missing"], ["17:36"])
        self.assertEqual([row["source_verse"] for row in result["context"]], ["33", "34"])

    def test_source_anchors_in_separate_fixture_blocks_stay_unpaired(self):
        result = self.lookup("sblgnt:Mt 5:47-18:16", context=1)
        self.assertEqual([(row["source_chapter"], row["source_verse"]) for row in result["matches"]],
                         [("5", "47"), ("18", "16")])
        self.assertEqual([segment["status"] for segment in result["segments"]],
                         ["ambiguous_label", "ambiguous_label"])
        self.assertTrue(all(segment["start_order"] == segment["end_order"] for segment in result["segments"]))
        self.assertIn("5:48", result["missing"])
        self.assertIn("18:15", result["missing"])

    def test_additions_keep_source_numbering(self):
        from livingbible.retrieval import lookup_addition

        esther = lookup_addition(self.db, self.canon, "Esth.C")
        self.assertTrue(any(row["source_verse"] == "1a1" for row in esther))
        daniel = lookup_addition(self.db, self.canon, "Dan.13")
        self.assertEqual({row["source_book"] for row in daniel}, {"54", "55"})
        self.assertTrue(any(m["status"] == "numbering_mapped"
                            for row in daniel for m in row["alignments"]))
        with self.assertRaises(ValueError):
            lookup_addition(self.db, self.canon, "Dan.99")

    def test_fts_search_uses_original_text_and_glosses(self):
        from livingbible.retrieval import search

        greek = search(self.db, "Ζακχαῖος")
        self.assertTrue(any(row["source_id"] == "sblgnt" for row in greek))
        glosses = search(self.db, "Cain", limit=4)
        self.assertTrue(any(row["source_id"] == "tahot" for row in glosses))
        self.assertTrue(all(row["alignments"] and row["content_hash"] for row in glosses))
        self.assertEqual(search(self.db, '"""*()'), [])

    def test_verifier_rejects_changed_scripture_and_provenance(self):
        from livingbible.verify import scripture_citation, verify_claim

        row, = self.lookup("Mark 6:31", context=0)["matches"]
        citation = scripture_citation(row)
        claim = {"label": "SCRIPTURE", "citations": [citation]}
        self.assertEqual(verify_claim(self.db, {}, claim), [])
        for field in ("source_verse", "source_order", "source_block", "content_hash", "text", "url", "alignments", "variant_ids"):
            with self.subTest(field=field):
                altered = deepcopy(claim)
                altered["citations"][0][field] = "fabricated"
                self.assertTrue(verify_claim(self.db, {}, altered))
        self.assertTrue(verify_claim(self.db, {}, {"citations": [citation]}))
        self.assertTrue(verify_claim(self.db, {}, {"label": "SCRIPTURE", "citations": []}))
        self.assertTrue(verify_claim(self.db, {}, {"label": "CATHOLIC DOCTRINE", "citations": [citation]}))

    def test_verifier_reports_malformed_citations_without_raising(self):
        from livingbible.verify import scripture_citation, verify_claim

        row, = self.lookup("Mark 6:31", context=0)["matches"]
        base = scripture_citation(row)
        scoped_reference = f"{base['source_id']}:{base['source_book']} 6:30-32"
        references = (None, "Mark 6:31", scoped_reference)
        for reference in references:
            with self.subTest(valid_reference=reference):
                self.assertEqual(verify_claim(self.db, {}, {"label": "SCRIPTURE", "citations": [base]},
                                              reference=reference, canon=self.canon), [])
        # Oversized or non-numeric labels reach location_key only in a scoped source reference.
        for field, value in (("source_verse", "9" * 5000), ("source_chapter", "9" * 5000)):
            altered = deepcopy(base)
            altered[field] = value
            with self.subTest(field=field):
                errors = verify_claim(self.db, {}, {"label": "SCRIPTURE", "citations": [altered]},
                                      reference=scoped_reference, canon=self.canon)
                self.assertIn("Citation 1 is malformed.", errors)
        malformed = []
        for field, value in (("source_verse", "9" * 5000), ("source_verse", "x-1"), ("source_chapter", "9" * 5000),
                             ("source_verse", None), ("source_order", [1]), ("alignments", None)):
            altered = deepcopy(base)
            altered[field] = value
            malformed.append(altered)
        missing = deepcopy(base)
        del missing["source_book"]
        malformed += [missing, {"kind": "scripture"}, {"kind": "doctrine", "paragraph": "9" * 5000}, "text", None]
        for citation in malformed:
            for reference in references:
                with self.subTest(citation=str(citation)[:60], reference=reference):
                    errors = verify_claim(self.db, {}, {"label": "SCRIPTURE", "citations": [citation, base]},
                                          reference=reference, canon=self.canon)
                    # The malformed first citation is reported and the valid second citation is still checked.
                    self.assertTrue(errors)
                    self.assertTrue(all(error.startswith("Citation 1 ") for error in errors), errors)

    def test_verifier_rejects_oversized_labels_in_the_requested_reference(self):
        from livingbible.verify import verify_claim

        for reference in ("sblgnt:Mk 6:1-" + "9" * 5000, "Mark 6:" + "9" * 5000, "Mark " + "9" * 5000 + ":1"):
            with self.subTest(reference=reference[:20]):
                errors = verify_claim(self.db, {}, {"label": "AI INFERENCE", "citations": []},
                                      reference=reference, canon=self.canon)
                self.assertEqual(len(errors), 1)
                self.assertTrue(errors[0].startswith("Invalid verse reference"))

    def test_cross_chapter_source_range_pairs_in_source_order(self):
        result = self.lookup("sblgnt:Jn 7:52-8:12", context=0)
        self.assertEqual([segment["status"] for segment in result["segments"]], ["exact"])
        labels = [(row["source_chapter"], row["source_verse"]) for row in result["matches"]]
        self.assertEqual(labels, [("7", "52"), ("7", "53")] + [("8", str(n)) for n in range(1, 13)])
        orders = [row["source_order"] for row in result["matches"]]
        self.assertEqual(orders, sorted(orders))
        self.assertEqual(result["missing"], [])

    def test_verifier_checks_catalog_identity_url_and_summary(self):
        from livingbible.doctrine import load_doctrine
        from livingbible.verify import doctrine_citation, verify_claim

        catalog = load_doctrine(ROOT)
        citation = doctrine_citation(catalog[("CCC", 2288)])
        claim = {"label": "CATHOLIC DOCTRINE", "citations": [citation]}
        self.assertEqual(verify_claim(self.db, catalog, claim), [])
        for field in ("document", "paragraph", "url", "summary"):
            with self.subTest(field=field):
                altered = deepcopy(claim)
                altered["citations"][0][field] = "fabricated"
                self.assertTrue(verify_claim(self.db, catalog, altered))
        altered = deepcopy(claim)
        altered["citations"][0]["paragraph"] = 9999
        self.assertTrue(verify_claim(self.db, catalog, altered))

    def test_variant_distinguishes_three_questions(self):
        from livingbible.doctrine import load_variants

        variant = load_variants(ROOT)["john-7-53-8-11"]
        self.assertEqual(variant["textual_authenticity"]["label"], "SCHOLARLY INTERPRETATION")
        self.assertTrue(variant["canonical_status"]["sources"])
        self.assertTrue(variant["doctrinal_authority"]["sources"])
        self.assertEqual(variant["editions"]["NA28"], "not consulted / unavailable")
        self.assertEqual(variant["editions"]["UBS6"], "not consulted / unavailable")

    def test_verifier_authenticates_variant_evidence_and_its_label(self):
        from livingbible.doctrine import load_variants
        from livingbible.verify import variant_citation, verify_claim

        variants = load_variants(ROOT)
        citation = variant_citation(variants["john-7-53-8-11"], "textual_authenticity")
        claim = {"label": "SCHOLARLY INTERPRETATION", "citations": [citation]}
        self.assertEqual(verify_claim(self.db, {}, claim, variants=variants), [])
        self.assertTrue(verify_claim(self.db, {}, claim))
        self.assertTrue(verify_claim(self.db, {}, {**claim, "label": "SCRIPTURE"}, variants=variants))
        changed = {**citation, "summary": "Unverified claim."}
        self.assertTrue(verify_claim(self.db, {}, {**claim, "citations": [changed]}, variants=variants))
        citation["sources"][0]["url"] = "https://example.invalid"
        self.assertNotEqual(citation["sources"][0]["url"],
                            variants["john-7-53-8-11"]["textual_authenticity"]["sources"][0]["url"])
        self.assertTrue(verify_claim(self.db, {}, claim, variants=variants))

    def test_variant_cannot_substitute_for_a_catalog_doctrine_citation(self):
        from livingbible.doctrine import load_doctrine, load_variants
        from livingbible.verify import doctrine_citation, variant_citation, verify_claim

        catalog = load_doctrine(ROOT)
        variants = load_variants(ROOT)
        variant = variants["john-7-53-8-11"]
        for section in ("doctrinal_authority", "canonical_status"):
            citation = variant_citation(variant, section)
            claim = {"label": "CATHOLIC DOCTRINE", "citations": [citation]}
            self.assertTrue(verify_claim(self.db, {}, claim, variants=variants))
            self.assertTrue(verify_claim(self.db, catalog, claim, variants=variants))
        claim["citations"] = [doctrine_citation(catalog[("DV", 11)])]
        self.assertEqual(verify_claim(self.db, catalog, claim, variants=variants), [])
        self.assertEqual(variant["unverified_references"][0]["paragraph"], 1)

    def test_topic_keywords_are_matched_as_whole_words_and_phrases(self):
        from livingbible.topics import load_topics, match_topics

        topics = load_topics(ROOT)
        self.assertEqual(match_topics(topics, "a network of stars in a forest"), [])
        matches = match_topics(topics, "I need time to rest and to care for my elderly parent.")
        self.assertTrue({"rest", "family-duty", "care-for-the-vulnerable"} <=
                        {topic["id"] for topic in matches})


class CuratedDataTests(unittest.TestCase):
    @unittest.skipUnless((ROOT / "data" / "corpus.sqlite").is_file(), "Run the full corpus import first.")
    def test_verifier_rejects_a_fallback_flag_on_an_ineligible_source_row(self):
        from contextlib import closing

        from livingbible.canon import load_canon
        from livingbible.retrieval import lookup
        from livingbible.verify import scripture_citation, verify_claim

        canon = load_canon(ROOT)
        with closing(sqlite3.connect(ROOT / "data" / "corpus.sqlite")) as db:
            matches = lookup(db, canon, "tahot:1Ki 18:33", context=0)["matches"]
            row, = (row for row in matches if row["hebrew_verse"] == "34")
            citation = scripture_citation(row)
            claim = {"label": "SCRIPTURE", "citations": [citation]}
            self.assertEqual(verify_claim(db, {}, claim, canon=canon), [])
            forced = {**claim, "citations": [{**citation, "fallback": "same_label"}]}
            self.assertTrue(verify_claim(db, {}, forced, canon=canon))
            fallback, = lookup(db, canon, "Matthew 5:31", context=0)["matches"]
            valid = {**claim, "citations": [scripture_citation(fallback)]}
            self.assertEqual(verify_claim(db, {}, valid, canon=canon), [])
            self.assertTrue(verify_claim(db, {}, valid))

    @unittest.skipUnless((ROOT / "data" / "corpus.sqlite").is_file(), "Run the full corpus import first.")
    def test_all_fallback_eligible_chapters_have_no_imported_numbering_anomaly(self):
        from contextlib import closing

        from livingbible.canon import load_canon
        from livingbible.crosswalk import same_label_source
        from livingbible.retrieval import _numbering_differences

        canon = load_canon(ROOT)
        with closing(sqlite3.connect(ROOT / "data" / "corpus.sqlite")) as db:
            labels = Counter(db.execute(
                "SELECT source_id, source_book, source_chapter, source_verse FROM verse_text"
            ))
            blocked = _numbering_differences(db)
            eligible = set()
            for book in canon["books"]:
                chapters = [str(n) for n in range(1, book["chapter_count"] + 1)]
                source = same_label_source(canon, book["id"], chapters)
                if source:
                    eligible.update((book["id"], chapter) for chapter in source[2]
                                    if chapter not in blocked.get(book["id"], ()))
            self.assertIn(("Matt", "5"), eligible)
            self.assertNotIn(("1Kgs", "18"), eligible)
            for book, sid, code, chapter, verse, hc, hv, cc, cv, status in db.execute("""
                SELECT x.book_id, v.source_id, v.source_book, v.source_chapter, v.source_verse,
                       v.hebrew_chapter, v.hebrew_verse, x.catholic_chapter, x.catholic_verse, x.status
                FROM verse_text v JOIN crosswalk x ON x.verse_id = v.id
                WHERE x.canon_status = 'catholic'
            """):
                has_difference = (
                    labels[sid, code, chapter, verse] > 1
                    or not (chapter.isdecimal() and verse.isdecimal())
                    or hc not in (None, chapter) or hv not in (None, verse)
                    or cc not in (None, chapter) or cv not in (None, verse)
                    or status in {"chapter_only", "boundary_differs"}
                )
                if has_difference:
                    self.assertTrue(eligible.isdisjoint({(book, chapter), (book, hc), (book, cc)}),
                                    (book, sid, chapter, verse, hc, hv, cc, cv))

    @unittest.skipUnless((ROOT / "data" / "corpus.sqlite").is_file(), "Run the full corpus import first.")
    def test_swete_ranges_pair_eligible_occurrences_in_source_order(self):
        from contextlib import closing

        from livingbible.canon import load_canon
        from livingbible.retrieval import lookup, source_rows
        from livingbible.verify import scripture_citation, verify_claim

        with closing(sqlite3.connect(ROOT / "data" / "corpus.sqlite")) as db:
            canon = load_canon(ROOT)
            for reference, expected_segments in (
                ("swete:27 23:6-7", [("exact", ["6", "7"])]),
                ("swete:27 23:6-10", [("exact", ["6", "7", "8", "9", "10"])]),
                ("swete:27 100:5-6", [("exact", ["5", "6"])]),
                ("swete:31 7:10-13", [("exact", ["10", "11", "12", "13"])]),
                ("swete:31 7:12-13", [("ambiguous_label", ["12"]), ("ambiguous_label", ["12", "13"])]),
                ("swete:31 7:12", [("ambiguous_label", ["12"]), ("ambiguous_label", ["12"])]),
            ):
                with self.subTest(reference=reference):
                    result = lookup(db, canon, reference, context=0)
                    segments = [(segment["status"], [row["source_verse"] for row in segment["matches"]])
                                for segment in result["segments"]]
                    self.assertEqual(segments, expected_segments)
                    self.assertEqual(result["missing"], [])
                    claim = {"label": "SCRIPTURE", "citations": [
                        scripture_citation(row) for row in result["matches"]
                    ]}
                    self.assertEqual(verify_claim(db, {}, claim, reference=reference), [])

            result = lookup(db, canon, "swete:31 7:10-13", context=0)
            earlier, later = source_rows(db, "swete", result["matches"][0]["source_path"], "31", "7", "12")
            self.assertLess(earlier["source_order"], result["segments"][0]["start_order"])
            self.assertNotIn(earlier, result["matches"])
            self.assertIn(later, result["matches"])
            claim = {"label": "SCRIPTURE", "citations": [scripture_citation(earlier)]}
            self.assertEqual(verify_claim(db, {}, claim), [])
            self.assertTrue(verify_claim(db, {}, claim, reference="swete:31 7:10-13"))

    @unittest.skipUnless((ROOT / "data" / "corpus.sqlite").is_file(), "Run the full corpus import first.")
    def test_full_corpus_source_lookups_and_citations_respect_source_intervals(self):
        from bisect import bisect_left
        from collections import defaultdict
        from contextlib import closing
        from itertools import groupby
        import re

        from livingbible.canon import load_canon
        from livingbible.retrieval import _evidence, is_verse, lookup
        from livingbible.verify import scripture_citation, verify_claim

        def label_order(label):
            number, suffix = re.fullmatch(r"(\d+)(.*)", label).groups()
            return int(number), suffix.lower(), suffix

        def segment_order(segment):
            first, _ = segment
            return first["source_path"], first["source_order"]

        def source_stream(row):
            return row["source_path"], row["source_block"]

        canon = load_canon(ROOT)
        uri = (ROOT / "data" / "corpus.sqlite").as_uri() + "?mode=ro"
        with closing(sqlite3.connect(uri, uri=True)) as db:
            self.assertEqual(db.execute("SELECT mode FROM corpus").fetchone()[0], "full")
            cursor = db.cursor()
            cursor.row_factory = sqlite3.Row
            rows = cursor.execute("""
                SELECT * FROM verses ORDER BY source_id, source_book, source_path, source_block, source_order
            """)
            for (source, book), locations in groupby(rows, key=lambda row: (row["source_id"], row["source_book"])):
                streams, chapters = defaultdict(list), defaultdict(list)
                eligible, positions, citations = set(), {}, {}
                for row in _evidence(db, [dict(location) for location in locations]):
                    stream = streams[source_stream(row)]
                    positions[row["id"]] = len(stream)
                    stream.append(row)
                    chapters[row["source_chapter"]].append(row)
                    citations[row["id"]] = scripture_citation(row)
                    if is_verse(row):
                        eligible.add(row["id"])

                for chapter, chapter_rows in chapters.items():
                    anchors = defaultdict(lambda: defaultdict(list))
                    for row in chapter_rows:
                        if row["id"] in eligible:
                            anchors[row["source_verse"]][source_stream(row)].append(row)
                    labels = sorted({row["source_verse"] for row in chapter_rows}, key=label_order)
                    ranges = [(i, i) for i in range(len(labels))]
                    ranges.extend((i, i + 1) for i in range(len(labels) - 1))
                    if len(labels) > 2:
                        ranges.append((0, len(labels) - 1))
                    for left, right in ranges:
                        first, last = labels[left], labels[right]
                        reference = f"{source}:{book} {chapter}:{first}"
                        if left != right:
                            reference += f"-{last}"
                        expected = []
                        paired_count = 0
                        for stream in anchors[first].keys() | anchors[last].keys():
                            starts = anchors[first].get(stream, ())
                            ends = anchors[last].get(stream, ())
                            end_positions = [positions[row["id"]] for row in ends]
                            used_ends = set()
                            for i, start in enumerate(starts):
                                end_index = bisect_left(end_positions, positions[start["id"]])
                                next_start = positions[starts[i + 1]["id"]] if i + 1 < len(starts) else None
                                if end_index < len(ends) and (next_start is None
                                                              or end_positions[end_index] <= next_start):
                                    expected.append((start, ends[end_index]))
                                    used_ends.add(end_index)
                                    paired_count += 1
                                else:
                                    expected.append((start, start))
                            expected.extend((end, end) for i, end in enumerate(ends) if i not in used_ends)
                        expected.sort(key=segment_order)
                        status = "exact" if paired_count == len(expected) == 1 else "ambiguous_label"
                        allowed = set(labels[left:right + 1])
                        result = lookup(db, canon, reference, context=0)
                        self.assertEqual(len(result["segments"]), len(expected), reference)
                        direct_ids, interruption_ids = [], set()
                        for segment, (start, end) in zip(result["segments"], expected, strict=True):
                            interval = streams[source_stream(start)][positions[start["id"]]:positions[end["id"]] + 1]
                            matches, interruptions = [], []
                            for row in interval:
                                if row["source_chapter"] != chapter or row["source_verse"] not in allowed:
                                    interruptions.append({"chapter": row["source_chapter"],
                                                          "verse": row["source_verse"],
                                                          "source_order": row["source_order"]})
                                    interruption_ids.add(row["id"])
                                elif row["id"] in eligible:
                                    matches.append(row["id"])
                            self.assertEqual(segment["status"], status, reference)
                            self.assertEqual((segment["start_order"], segment["end_order"]),
                                             (start["source_order"], end["source_order"]), reference)
                            self.assertEqual([row["id"] for row in segment["matches"]], matches, reference)
                            self.assertEqual(segment["interrupting_labels"], interruptions, reference)
                            direct_ids.extend(matches)
                        self.assertEqual([row["id"] for row in result["matches"]], direct_ids, reference)
                        reported = {row["source_verse"] for row in result["matches"]}
                        self.assertFalse({f"{chapter}:{label}" for label in reported} & set(result["missing"]),
                                         reference)
                        self.assertTrue({f"{chapter}:{label}" for label in allowed - reported}
                                        <= set(result["missing"]), reference)
                        outsiders = ({row["id"] for row in chapter_rows} | interruption_ids) - set(direct_ids)
                        if outsiders:
                            claim = {"label": "SCRIPTURE", "citations": [citations[id_] for id_ in outsiders]}
                            errors = verify_claim(db, {}, claim, reference=reference)
                            self.assertEqual(len(errors), len(outsiders) + 1, reference)

    @unittest.skipUnless((ROOT / "data" / "corpus.sqlite").is_file(), "Run the full corpus import first.")
    def test_addition_lookup_excludes_heading_groups(self):
        from contextlib import closing

        from livingbible.canon import load_canon
        from livingbible.retrieval import lookup_addition

        with closing(sqlite3.connect(ROOT / "data" / "corpus.sqlite")) as db:
            verses = lookup_addition(db, load_canon(ROOT), "Bar.6")
            self.assertTrue(verses)
            self.assertNotIn("0", {row["source_verse"] for row in verses})

    @unittest.skipUnless((ROOT / "data" / "corpus.sqlite").is_file(), "Run the full corpus import first.")
    def test_misclassified_swete_heading_is_never_scripture(self):
        from contextlib import closing

        from livingbible.canon import load_canon
        from livingbible.retrieval import lookup, source_rows
        from livingbible.verify import scripture_citation, verify_claim

        with closing(sqlite3.connect(ROOT / "data" / "corpus.sqlite")) as db:
            canon = load_canon(ROOT)
            for chapter, first, last in (("100", "5", "6"), ("93", "5", "6")):
                reference = f"swete:27 {chapter}:{first}-{last}"
                with self.subTest(reference=reference):
                    result = lookup(db, canon, reference, context=0)
                    self.assertEqual([int(row["source_verse"]) for row in result["matches"]],
                                     list(range(int(first), int(last) + 1)))
                    self.assertEqual(result["missing"], [])
                    heading, verse = source_rows(db, "swete", "data/27.Psalmi.txt", "27", chapter, first)
                    self.assertTrue(verify_claim(db, {}, {"label": "SCRIPTURE",
                                                         "citations": [scripture_citation(heading)]}))
                    self.assertEqual(verify_claim(db, {}, {"label": "SCRIPTURE",
                                                          "citations": [scripture_citation(verse)]}), [])

    def test_doctrine_audit_recognizes_paragraph_markers_instead_of_bare_numbers(self):
        from livingbible.doctrine import paragraph_numbers

        catechism = (
            "<p>See paragraph 1757 for another rule.</p>"
            '<p class="MsoNormal"><b>1750</b> A sample paragraph.</p>'
            '<p class="MsoNormal">2435 A sample. 2436 Another sample.</p>'
            '<p class="MsoNormal">2434 An example includes the year 2437.</p>'
        )
        self.assertEqual(paragraph_numbers(catechism, "CCC"), {1750, 2434, 2435, 2436})
        council = '<p><a name="11">11</a>. A sample.</p><p><b>NOTES</b></p><p>12. A note.</p>'
        self.assertEqual(paragraph_numbers(council, "DV"), {11})

    def test_fetch_runs_doctrine_audit_for_selected_root(self):
        from unittest.mock import patch

        from livingbible.cli import main

        with (patch("livingbible.cli.audit_doctrine", return_value=0) as audit,
              patch("livingbible.cli.fetch") as corpus_fetch):
            self.assertEqual(main(["fetch", "--audit-doctrine", "--project-root", str(ROOT)]), 0)
        audit.assert_called_once_with(ROOT)
        corpus_fetch.assert_not_called()

    def test_doctrine_refresh_keeps_manual_comparison_only_for_the_same_evidence(self):
        from contextlib import redirect_stdout
        from io import StringIO
        import json
        from unittest.mock import patch

        from livingbible.doctrine import audit_doctrine, load_doctrine

        entry = load_doctrine(ROOT)[("CCC", 1459)]
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            folder = root / "data" / "curated"
            folder.mkdir(parents=True)
            catalog = folder / "doctrine.json"
            catalog.write_text(json.dumps([entry]), encoding="utf-8")
            output = folder / "doctrine-audit.json"
            with patch("livingbible.doctrine._audit_page") as fetch_page, redirect_stdout(StringIO()):
                fetch_page.return_value = ("2026-12-08", "a" * 64, {1459}, None)
                self.assertEqual(audit_doctrine(root), 0)
                record, = json.loads(output.read_text(encoding="utf-8"))
                self.assertNotIn("summary_comparison", record)
                comparison = {"reviewer": "test", "session_id": "test", "date": "2026-12-08", "result": "pass"}
                output.write_text(json.dumps([{**record, "summary_comparison": comparison}]), encoding="utf-8")
                self.assertEqual(audit_doctrine(root), 0)
                result, = json.loads(output.read_text(encoding="utf-8"))
                self.assertEqual(result["summary_comparison"], comparison)
                fetch_page.return_value = ("2026-12-08", "b" * 64, {1459}, None)
                self.assertEqual(audit_doctrine(root), 0)
                result, = json.loads(output.read_text(encoding="utf-8"))
                self.assertNotIn("summary_comparison", result)

    def test_doctrine_timeout_preserves_successful_records_and_comparisons(self):
        from contextlib import redirect_stdout
        from io import StringIO
        import json
        from unittest.mock import patch

        from livingbible.doctrine import audit_doctrine, load_doctrine

        catalog = load_doctrine(ROOT)
        entries = [catalog[key] for key in (("CCC", 1459), ("DV", 11))]
        saved = json.loads((ROOT / "data" / "curated" / "doctrine-audit.json").read_text())
        saved = [row for row in saved if (row["document_id"], row["paragraph"]) in
                 {(entry["document_id"], entry["paragraph"]) for entry in entries}]
        with tempfile.TemporaryDirectory() as temp, redirect_stdout(StringIO()):
            root = Path(temp)
            folder = root / "data" / "curated"
            folder.mkdir(parents=True)
            (folder / "doctrine.json").write_text(json.dumps(entries), encoding="utf-8")
            output = folder / "doctrine-audit.json"
            original = json.dumps(saved)
            output.write_text(original, encoding="utf-8")
            with patch("livingbible.doctrine.urlopen", side_effect=TimeoutError("test timeout")):
                self.assertEqual(audit_doctrine(root), 1)
            self.assertEqual(output.read_text(encoding="utf-8"), original)

            def partial_page(page):
                if page[0] == "CCC":
                    return ("2026-12-09", None, set(), "test timeout")
                return ("2026-12-09", saved[1]["page_sha256"], {11}, None)

            with patch("livingbible.doctrine._audit_page", side_effect=partial_page):
                self.assertEqual(audit_doctrine(root), 1)
            refreshed = json.loads(output.read_text(encoding="utf-8"))
            self.assertEqual(refreshed[0], saved[0])
            self.assertEqual(refreshed[1], {**saved[1], "retrieved_on": "2026-12-09"})
            self.assertEqual({path.name for path in folder.iterdir()},
                             {"doctrine.json", "doctrine-audit.json"})
            changed = {
                "CCC": ("2026-12-10", None, set(), "test timeout"),
                "DV": ("2026-12-10", "f" * 64, {11}, None),
            }
            with patch("livingbible.doctrine._audit_page", side_effect=lambda page: changed[page[0]]):
                self.assertEqual(audit_doctrine(root), 1)
            self.assertEqual(json.loads(output.read_text(encoding="utf-8")), refreshed)

    @unittest.skipUnless((ROOT / "data" / "corpus.sqlite").is_file(), "Run the full corpus import first.")
    def test_source_range_uses_verses_when_a_heading_repeats_an_endpoint(self):
        from contextlib import closing

        from livingbible.canon import load_canon
        from livingbible.retrieval import lookup

        canon = load_canon(ROOT)
        uri = (ROOT / "data" / "corpus.sqlite").as_uri() + "?mode=ro"
        with closing(sqlite3.connect(uri, uri=True)) as db:
            for reference, verses in (
                ("swete:27 23:6-7", ["6", "7"]),
                ("swete:27 23:5-6", ["5", "6"]),
                ("swete:27 23:6", ["6"]),
            ):
                with self.subTest(reference=reference):
                    result = lookup(db, canon, reference, context=0)
                    self.assertEqual([row["source_verse"] for row in result["matches"]], verses)
                    for row in result["matches"]:
                        self.assertEqual({item["kind"] for item in row["alignments"]}, {"text"})
                    self.assertEqual(result["missing"], [])

            heading = lookup(db, canon, "swete:27 150:9", context=0)
            self.assertEqual(heading["matches"], [])
            self.assertEqual(heading["missing"], ["150:9"])

    def test_each_doctrine_entry_has_a_current_passing_audit_record(self):
        from datetime import date
        from hashlib import sha256
        import json

        from livingbible.doctrine import load_doctrine

        catalog = load_doctrine(ROOT)
        path = ROOT / "data" / "curated" / "doctrine-audit.json"
        records = json.loads(path.read_text(encoding="utf-8"))
        audited = {(record["document_id"], record["paragraph"]): record for record in records}
        self.assertEqual(len(audited), len(records))
        self.assertEqual(audited.keys(), catalog.keys())
        for identity, entry in catalog.items():
            with self.subTest(document=identity):
                record = audited[identity]
                self.assertEqual(record["url"], entry["url"])
                self.assertGreaterEqual(date.fromisoformat(record["retrieved_on"]),
                                        date.fromisoformat(entry["retrieved_on"]))
                self.assertRegex(record["page_sha256"], r"\A[0-9a-f]{64}\Z")
                self.assertIs(record["paragraph_located"], True)
                self.assertEqual(record["summary_sha256"],
                                 sha256(entry["summary"].encode("utf-8")).hexdigest())
                comparison = record["summary_comparison"]
                self.assertTrue(comparison["reviewer"])
                self.assertTrue(comparison["session_id"])
                self.assertLessEqual(date.fromisoformat(comparison["date"]),
                                     date.fromisoformat(record["retrieved_on"]))
                self.assertEqual(comparison["result"], "pass")

    def test_doctrine_entries_record_edition_basis_and_follow_the_latin_typical_edition(self):
        from livingbible.doctrine import load_doctrine

        catalog = load_doctrine(ROOT)
        self.assertTrue(all(entry.get("edition_basis") for entry in catalog.values()))
        lie = catalog[("CCC", 2483)]
        # The 1997 Latin typical edition removed the condition about a right to know the truth.
        self.assertNotRegex(lie["summary"].lower(), r"right to know|entitled")
        self.assertIn("lead someone into error", lie["summary"])
        self.assertTrue(lie["edition_check"]["latin_url"].startswith("https://www.vatican.va/archive/catechism_lt/"))

    def test_doctrine_catalog_stores_no_official_text(self):
        from livingbible.doctrine import load_doctrine

        allowed = {"document_id", "document", "paragraph", "url", "retrieved_on", "topics", "summary",
                   "label", "edition_basis", "edition_check"}
        allowed_check = {"latin_url", "checked_on", "latin_page_sha256", "latin_paragraph_text_sha256", "result"}
        for key, entry in load_doctrine(ROOT).items():
            with self.subTest(entry=key):
                self.assertLessEqual(set(entry), allowed)
                self.assertLessEqual(set(entry.get("edition_check", {})), allowed_check)
                self.assertNotIn("Mentiri", str(entry))

    def test_doctrine_covers_required_ranges_and_records_official_sources(self):
        from datetime import date
        from urllib.parse import urlparse

        from livingbible.doctrine import load_doctrine

        catalog = load_doctrine(ROOT)
        for first, last in ((1459, 1459), (1750, 1756), (2263, 2265), (2288, 2291), (2302, 2317),
                            (2412, 2412), (2427, 2436), (2443, 2449), (2840, 2845)):
            self.assertTrue(all(("CCC", paragraph) in catalog for paragraph in range(first, last + 1)))
        for first, last in ((1776, 1802), (1803, 1845), (2203, 2233), (2464, 2487)):
            self.assertGreater(sum(("CCC", paragraph) in catalog for paragraph in range(first, last + 1)), 1)
        self.assertTrue(all(("DV", paragraph) in catalog for paragraph in range(9, 13)))
        for entry in catalog.values():
            with self.subTest(document=entry["document_id"], paragraph=entry["paragraph"]):
                self.assertEqual(entry["label"], "CATHOLIC DOCTRINE")
                self.assertEqual(urlparse(entry["url"]).hostname, "www.vatican.va")
                self.assertEqual(date.fromisoformat(entry["retrieved_on"]).isoformat(), entry["retrieved_on"])
                self.assertTrue(entry["summary"])
                self.assertTrue(entry["topics"])

    @unittest.skipUnless((ROOT / "data" / "corpus.sqlite").is_file(), "Run the full corpus import first.")
    def test_all_topic_passages_and_doctrine_links_resolve_in_full_corpus(self):
        from contextlib import closing

        from livingbible.canon import load_canon
        from livingbible.doctrine import load_doctrine
        from livingbible.retrieval import lookup
        from livingbible.topics import load_topics

        catalog = load_doctrine(ROOT)
        canon = load_canon(ROOT)
        uri = (ROOT / "data" / "corpus.sqlite").as_uri() + "?mode=ro"
        with closing(sqlite3.connect(uri, uri=True)) as db:
            self.assertEqual(db.execute("SELECT mode FROM corpus").fetchone()[0], "full")
            for topic in load_topics(ROOT).values():
                for field in ("primary_passages", "counter_passages"):
                    self.assertTrue(topic[field], topic["id"])
                    for reference in topic[field]:
                        with self.subTest(topic=topic["id"], reference=reference):
                            evidence = lookup(db, canon, reference, context=0)
                            self.assertTrue(evidence["matches"])
                            self.assertFalse(evidence["missing"])
                            for row in evidence["matches"]:
                                self.assertTrue(any(m["canon_status"] == "catholic" and m["kind"] == "text"
                                                    for m in row["alignments"]))
                if topic["id"] != "theft":
                    self.assertTrue(topic["doctrine"])
                for link in topic["doctrine"]:
                    self.assertIn(tuple(link), catalog)

            row, = lookup(db, canon, "swete:13 2:35I", context=0)["matches"]
            self.assertEqual(row["source_verse"], "35I")
            for reference, labels, missing in (
                ("swete:13 2:35a-35I", ["35a", "35b", "35c", "35d", "35e", "35f", "35g", "35h", "35I"], []),
                ("swete:13 2:35i-35k", ["35k", "35i"], []),
                ("swete:13 2:35I-35k", ["35I", "35k"], ["2:35i"]),
            ):
                with self.subTest(reference=reference):
                    result = lookup(db, canon, reference, context=0)
                    self.assertEqual([row["source_verse"] for row in result["matches"]], labels)
                    self.assertEqual(result["missing"], missing)
            interrupted = lookup(db, canon, "swete:13 2:35I-35i", context=0)
            segment, = interrupted["segments"]
            self.assertEqual([row["source_verse"] for row in segment["matches"]], ["35I", "35i"])
            self.assertEqual([row["verse"] for row in segment["interrupting_labels"]], ["35k"])
            with self.assertRaises(ValueError):
                lookup(db, canon, "swete:13 2:35k-35i", context=0)


if __name__ == "__main__":
    unittest.main()
