from collections import defaultdict
from contextlib import closing
import json
from pathlib import Path
import sqlite3
import unittest


ROOT = Path(__file__).resolve().parents[1]
GLOSSARY = ROOT / "data/curated/translation/glossary.json"


class GlossaryEvidenceTests(unittest.TestCase):
    def test_exact_greek_forms_and_contiguous_phrases(self):
        from livingbible.translation import greek_form_present

        text = "εἰ ἐν πνεύματι ⸀ἁγίῳ· καὶ προσεύχεσθε"
        self.assertTrue(greek_form_present(text, "πνευματι αγιωι"))
        self.assertTrue(greek_form_present(text, "προσευχεσθε"))
        self.assertFalse(greek_form_present(text, "ευχεσθε"))
        self.assertFalse(greek_form_present(text, "και πνευματι"))

    def test_hebrew_lemma_matches_expanded_tag_for_the_exact_strong(self):
        from livingbible.translation import _contains_tahot_lemma, _tahot_word_data

        fields = ["1Sa.1.3#10=L", "צְבָא֖וֹת", "", "", "{H6635B}", "", "", "", "", "", "",
                  "{H6635B=צָבָא=Hosts}{H6635C=צְבָאוֹת=Other}"]
        words = _tahot_word_data(["\t".join(fields)])
        tagged = [words[("1Sa.1.3#10", "L")]]
        self.assertTrue(_contains_tahot_lemma(tagged, {"H6635": "צָבָא"}))
        self.assertFalse(_contains_tahot_lemma(tagged, {"H6635": "צְבָאוֹת"}))
        self.assertFalse(_contains_tahot_lemma(tagged, {"H6635": "צְבָא"}))

        fields[-1] = "{H6635C=צְבָאוֹת=Other}"
        words = _tahot_word_data(["\t".join(fields)])
        self.assertFalse(_contains_tahot_lemma([words[("1Sa.1.3#10", "L")]], {"H6635": "צְבָאוֹת"}))

    def test_glossary_evidence_against_full_corpus(self):
        from livingbible.translation import check_glossary

        if not (ROOT / "data/corpus.sqlite").is_file():
            self.skipTest("Run the full corpus import first.")
        problems = check_glossary(ROOT, ROOT / "data/corpus.sqlite")
        self.assertEqual(problems, [])

    def test_divine_name_entries_distinguish_the_two_strong_numbers(self):
        entries = json.loads(GLOSSARY.read_text(encoding="utf-8"))
        for strong, default in (("H3068", "the LORD"), ("H3069", "GOD")):
            with self.subTest(strong=strong):
                entry = next((e for e in entries if e.get("strong_numbers") == [strong]), None)
                self.assertIsNotNone(entry)
                self.assertEqual(entry["default_english"], default)

    def test_occurrence_index_matches_repeated_labels_in_the_full_import(self):
        corpus = ROOT / "data/corpus.sqlite"
        if not corpus.is_file():
            self.skipTest("Run the full corpus import first.")
        repeated = defaultdict(list)
        with closing(sqlite3.connect(corpus.as_uri() + "?mode=ro", uri=True)) as db:
            for *labels, digest in db.execute("""
                SELECT source_id, source_path, source_book, source_chapter, source_verse, content_hash
                FROM verse_text ORDER BY source_id, source_path, source_order
            """):
                repeated[tuple(labels)].append(digest)
        expected = {labels: hashes for labels, hashes in repeated.items() if len(hashes) > 1}
        index = GLOSSARY.with_name("source-occurrences.json")
        actual = {tuple(labels): hashes for labels, hashes in json.loads(index.read_text(encoding="utf-8"))}
        self.assertEqual(actual, expected)
