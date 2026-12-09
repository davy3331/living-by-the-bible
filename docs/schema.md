# Local corpus database

Use Python 3.12 with SQLite FTS5. Run these commands from the repository root.

```sh
PYTHONPATH=src python3 -m livingbible fetch
PYTHONPATH=src python3 -m livingbible import
PYTHONPATH=src python3 -m livingbible.coverage
```

The import module uses the pinned files in `data/raw/`. It verifies each text file against `sources.lock.json` and builds `data/corpus.sqlite` offline. A failed build leaves an existing database intact. Re-running the import replaces the corpus database. The coverage command reads the database and writes [coverage-matrix.json](coverage-matrix.json). The repository excludes the downloaded files and the database from Git.

The module command `PYTHONPATH=src python3 -m livingbible.db` also runs the import.

## Text and provenance

| SQL object | Purpose |
| --- | --- |
| `corpus` | Records whether the import used all pinned text files or a fixture subset. |
| `source_files` | Stores each pinned file's URL, SHA-256, edition, revision, publisher, license and attribution. |
| `verse_text` | Stores each imported text group, its exact source labels, original file order, language, SHA-256 of the stored UTF-8 text, and any TAHOT word glosses, word provenance or Hebrew numbering. |
| `verses` | Joins each text group to its complete provenance. |
| `crosswalk` | Records Catholic references, alignment status, evidence, canon status and addition IDs. One source text group can have multiple Catholic references when a boundary differs. |
| `catholic_lookup` | Returns source text and provenance for Catholic verse lookups, with alignment status and any note and evidence URL. |
| `verse_fts` | Indexes original text and the TAHOT word glosses using SQLite's Unicode tokenizer. Join its `rowid` to `verses.id` for provenance. |

A text group may be a verse, a heading, or part of a verse. Keep the original source labels when citing an edition. The database preserves repeated Swete labels as separate groups in source order. The TAHOT importer groups consecutive words that share both English and Hebrew labels. A verse split between the two numbering systems can therefore have more than one group. To retrieve context across chapters, filter by source ID, file path, source book and `source_block`, then use `source_order` to select neighboring rows. A full import uses block 0 for each file. A fixture import gives each separate excerpt its own block so unrelated ranges cannot appear as adjacent context. Source labels are strings so suffixes, headings and nonnumeric chapters survive import.

TAHOT text comes from the main original-language word column. Import removes segmentation slashes and backslashes, joins the words, and removes artificial spaces after maqaf. Language codes come from the source morphology. The word glosses retain source order and are lexical aids. SBLGNT import keeps the XML word text, prefixes, suffixes and bracket marks. The John 7:53–8:11 brackets start in 7:53 and end in 8:11. Swete import joins consecutive token lines with spaces. It preserves characters and source numbering from the locked digitization, including transcription defects. The content hash covers the stored text after these transformations. The file hash covers the unchanged input.

The `verses.word_provenance` column contains a JSON array in source order. Each TAHOT entry stores the source word reference, the full `text_type` marker and the `start` and `end` positions in `verses.text`. Positions count Unicode code points from zero and exclude the end position. These positions let a citation identify the specific words marked `X` for reconstructed Hebrew, including Genesis 4:8. The `meaning_variants` and `spelling_variants` strings retain the source columns verbatim, including the readings and their markers. For example, Daniel 2:4 word 10 retains its `Q(K)` marker, its Ketiv reading, and its Leningrad spelling. SBLGNT and Swete rows use an empty array.

Use `catholic_lookup` for Catholic-reference lookup. For example, this query returns source text groups that overlap Psalm 10:9, with their boundary notes.

```sql
SELECT source_id, source_book, source_chapter, source_verse, text, url,
       alignment_status, alignment_note, alignment_evidence_url
FROM catholic_lookup
WHERE book_id = 'Ps' AND catholic_chapter = '10' AND catholic_verse = '9'
ORDER BY source_id, source_order;
```

## Crosswalk evidence

The Catholic chapter and verse baseline is the Nova Vulgata. A `numbering_mapped` row has a rule-based Catholic chapter and verse number with unchecked boundaries. A `boundary_verified` row has checked boundaries and an explicit entry in the [boundary evidence list](../data/canon/boundary-evidence.json). A `boundary_differs` row has a recorded difference and returns the entire source text group for each affected Catholic label. The lookup gives its status, note, and evidence URL so callers can disclose the difference when citing the text. The evidence addresses verse divisions between editions.

A `chapter_only` row has a chapter or Psalm number and an unresolved verse. An `unverified` row keeps its precise source reference and, when applicable, its addition ID. An `outside_canon` row records a collection or passage outside the Catholic book list. Odes has a separate mixed-collection canon status. Use `addition_id` to retrieve all text for an addition and keep each edition's order and labels.

The Python lookup API may return an `unverified` text row for a Catholic request with a matching source label. The returned row includes `"fallback": "same_label"`. The original alignment retains its status and its null Catholic chapter and verse. The flag exists only in the lookup result. The SQLite view and the coverage matrix report stored alignments. See the [fallback rules](retrieval.md#same-label-fallback).

The Python lookup result and `lookup --json` use `missing` for labels absent from the local source. The `withheld` object maps labels blocked by a recorded numbering difference to explicit source references. The `alignment_notice` field explains the numbering difference.

| Material | Coverage and evidence |
| --- | --- |
| Psalms | The crosswalk handles combined and divided numbering, including Swete 9, 113–115 and 146–147. Swete Psalm 9:29 overlaps Nova Vulgata 10:8 and 10:9. TAHOT Psalm 10:8 has the same overlap. Swete 150:9 is a heading, and Swete Psalm 151 is outside the Catholic Psalter. [Nova Vulgata Psalms](https://www.vatican.va/archive/bible/nova_vulgata/documents/nova-vulgata_vt_psalmorum_lt.html) · [Greek and Hebrew Psalm numbering](https://www.oca.org/liturgics/outlines/septuagint-numbering-psalms) |
| Esther | All six additions have an ID. Swete 4:1a1 is part of addition C and has a numbering mapping to Catholic 4:17m. Swete 4:2b is part of addition D and has a numbering mapping to Catholic 5:2a. Swete 8:1a overlaps Catholic 8:12c and 8:12d. The separate colophon and uncertain boundaries keep their original source labels. [Nova Vulgata Esther](https://www.vatican.va/archive/bible/nova_vulgata/documents/nova-vulgata_vt_esther_lt.html) · [USCCB Esther introduction](https://bible.usccb.org/bible/esther/0) |
| Daniel | The prayer and song are searchable as `Dan.3`. Old Greek and Theodotion remain separate. Susanna and Bel and the Dragon map to chapters 13 and 14, with numbering mappings for some openings. The Old Greek opening of Bel differs from Theodotion, so it has a chapter mapping and its own source verse. Missing Theodotion labels 3:71–72 and 12:5–13 have Old Greek source labels as alternatives, with boundary alignment unverified. [USCCB Daniel 3](https://bible.usccb.org/bible/daniel/3) · [USCCB Daniel 14](https://bible.usccb.org/bible/daniel/14) · [Source audit](sources.md) |
| Baruch | The Letter of Jeremiah in Swete file 52, chapter 0, maps to Catholic Baruch 6. The crosswalk maps the numbering of opening verses 1–7. The unnumbered opening has its own source label 0. The USCCB English Bible numbers the opening differently. [Nova Vulgata Baruch](https://www.vatican.va/archive/bible/nova_vulgata/documents/nova-vulgata_vt_baruch_lt.html#6) · [USCCB Baruch 6](https://bible.usccb.org/bible/baruch/6) |
| Joel and Malachi | TAHOT records both English and Hebrew labels. Swete Joel 2:28–32 maps to Catholic 3:1–5 and Swete Joel 3 maps to Catholic 4. In both Swete and TAHOT, Joel 2:16 overlaps Catholic 2:15 and 2:16. Swete Malachi 4:4, 4:5 and 4:6 map by numbering to Catholic 3:23, 3:24 and 3:22. Swete Malachi 3:7 overlaps Catholic 3:6 and 3:7. [Nova Vulgata Joel](https://www.vatican.va/archive/bible/nova_vulgata/documents/nova-vulgata_vt_ioel_lt.html) · [Nova Vulgata Malachi](https://www.vatican.va/archive/bible/nova_vulgata/documents/nova-vulgata_vt_malachiae_lt.html) |
| Other audited shifts | Swete Wisdom 16–20 and Esdras B 11–23 use the chapter shifts recorded in S1. Wisdom 16:1–3 also has verse numbering mappings. Swete 3 Kingdoms chapters 20 and 21 are assigned to Catholic 1 Kings 21 and 20. Other unresolved shifts and unusual verse boundaries remain in the anomaly register. [Source audit](sources.md) · [USCCB Wisdom 15](https://bible.usccb.org/bible/wisdom/15) |
| Scenario passages | The crosswalk covers selected passages and surrounding verses in TAHOT Exodus 21 and SBLGNT Mark, 1 Timothy, Matthew, John, Luke and 1 Corinthians. Greek Exodus 21:23–25 has the matching verse numbers in the pinned Swete data. Edition-specific textual readings and critical apparatus are outside these numbering checks. [Nova Vulgata Exodus](https://www.vatican.va/archive/bible/nova_vulgata/documents/nova-vulgata_vt_exodus_lt.html) · [Nova Vulgata New Testament](https://www.vatican.va/archive/bible/nova_vulgata/documents/nova-vulgata_novum-testamentum_lt.html) |

The matrix reports local text availability for each of the 73 books. Each file lists `numbering_mapped`, `boundary_verified` and `boundary_differs` separately. A local entry in `verified_alternatives` requires `boundary_verified` for the given Catholic verse in both sources. A reference-only entry identifies an external edition for consultation. Each chapter's label list uses commas and inclusive numeric ranges, such as `1-7,9,10a`. Coverage counts source text groups once, even if they overlap multiple Catholic labels. A numerical gap reports a missing source label. Its Catholic verse status is unverified unless independently checked. The matrix carries every S1 chapter anomaly with a status and keeps any remaining lock-file source notes. Full Catholic verse completeness remains unverified.

## Fixtures and verification

The [fixture manifest](../data/fixtures/manifest.json) identifies byte ranges from the pinned files. The [fixture attribution](../data/fixtures/README.md) gives source credits and processing details. Offline fixture tests require only the repository. When the raw cache is present, tests compare fixture bytes with their original ranges, run the documented import and coverage commands in a temporary project root, and compare the results with the S1 audit and checked-in matrix.

## Project translation records

`data/curated/translation/records/` contains one UTF-8 JSON array per source book or group of records. Each object describes one original text group. P0 provides an empty array. `livingbible.translation.load_records(root)` reads local files in filename order and yields each record with its file location. The loader and checks run offline and open the corpus database in read-only mode.

| Required field | Value |
| --- | --- |
| `source_id`, `source_path`, `source_book`, `source_chapter`, `source_verse` | Source ID, locked file path, and exact string book, chapter, and verse labels from `verses`. Use strings even when labels contain only digits. |
| `source_occurrence` | Positive integer starting at 1. Count only groups with the same five source labels, in the order they occur in the original file. A group with unique labels has occurrence 1. |
| `source_revision`, `content_hash` | Original repository commit and stored SHA-256 from the `revision` and `content_hash` columns of the same `verses` row. The hash is computed from the UTF-8 bytes of the stored original text. |
| `english` | Nonempty English translation of the same source group. |
| `notes` | Array of objects with `kind` and nonempty `text`. A hard reading also requires `reference_edition`, an ID in this record's verified comparisons. All translation notes carry the AI INFERENCE authority label. |
| `references_compared` | Array of objects with `edition_id` and `sha256`. These values identify the exact gated USFM archive in `sources.lock.json`. Record the editions actually compared. Use a coverage note to explain an unavailable or unaligned second reference. |
| `translator` | Object with a nonempty `agent` and a valid `date` in `YYYY-MM-DD` format. |
| `review_status` | `draft`, `in review`, or `reviewed`. |
| `label`, `kind`, `license` | `AI INFERENCE`, `project translation`, `CC BY-SA 4.0`. |

The record key is the five source labels plus `source_occurrence`. The original hash confirms the exact group for that key. The check uses database order only to sort groups with identical labels in the full import. A fixture may omit earlier groups. The [occurrence index](../data/curated/translation/source-occurrences.json) lists the original hashes in order for each repeated label in the pinned full corpus, so a fixture can resolve a record by the original occurrence and hash. A fixture can verify repeated identical text only when it contains all copies of that hash for the label. The full-corpus test checks the index against the pinned database. Rebuild the index from the new full import if the corpus pins change.

[The pilot list](../data/curated/translation/pilot.json) is a JSON array of record keys and original content hashes. It includes every witness and context row that deliberation retrieves by default for the primary and counter-passages in `topics.json`. Each source group appears once. Entries are sorted by the five source labels in table order and then by occurrence. The original text stays in the corpus. After a topic change, run `PYTHONPATH=src python3 scripts/build_pilot_list.py` with the full corpus database and include the regenerated file.

Allowed note kinds are `hard reading`, `original image`, `generic person`, `term exception`, `reference coverage`, `textual uncertainty`, and `unit or name`. See the [style guide](translation-style.md) for their use.

`check-data` checks required fields, duplicate source groups, edition IDs and archive hashes, and the project name rule. It checks the row labels, original hash, and divine name when the database is present. TAHOT stores word references and text types in SQLite but leaves Strong numbers in the source file. The check uses those keys to join to the Strong column of the checksum-verified TAHOT file or the verified TAHOT fixture extracts. The `H3068` family requires the whole word `LORD`. When `H3069` is next to Adonai in either order, the check requires `Lord GOD`. A standalone `H3069` requires `GOD` outside that compound title.

For each present and verified reference archive, the copy check compares English verse text after removing USFM markup and notes, folding case and normalizing punctuation and whitespace. A match anywhere in an edition is reported for a text longer than eight words. This includes editions the record did not list. When an archive is missing, `check-data` reports the edition on standard error and continues with record metadata, pinned comparison hashes, and any available archives. The copy check measures exact normalized verse matches and cannot establish that a rendering is independent.
