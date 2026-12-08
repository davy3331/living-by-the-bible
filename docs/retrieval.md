# Local evidence retrieval

Use Python 3.12 with SQLite FTS5 and JSON functions. From the repository root, run the pinned fetch and offline import in the [schema instructions](schema.md). The retrieval API reads the imported database locally.

```sh
PYTHONPATH=src python3 - <<'PY'
from contextlib import closing
from pathlib import Path
import sqlite3

from livingbible.canon import load_canon
from livingbible.doctrine import load_doctrine, load_variants
from livingbible.retrieval import lookup
from livingbible.verify import scripture_citation, verify_claim

root = Path.cwd()
uri = (root / "data/corpus.sqlite").as_uri() + "?mode=ro"
with closing(sqlite3.connect(uri, uri=True)) as db:
    canon = load_canon(root)
    reference = "John 7:53–8:11"
    result = lookup(db, canon, reference, context=2)
    variants = load_variants(root)
    claim = {"label": "SCRIPTURE", "citations": [
        scripture_citation(row) for row in result["matches"]
    ]}
    errors = verify_claim(db, load_doctrine(root), claim, reference=reference, canon=canon)
    print("Unresolved labels", result["missing"])
    print("Citation errors", errors)
    for variant_id in result["variant_ids"]:
        print(variants[variant_id]["textual_authenticity"]["summary"])
PY
```

## Reference forms and context

- `1 Timothy 5:8`, `Matthew 5:38-42`, and `John 7:53–8:11` use the Catholic baseline and the aliases in the [canon map](../data/canon/catholic.json). `Esther 4:17m` shows a verse suffix.
- `First John 1:1`, `2nd Kings 2:1`, and `III John 1:1` use ordinal book names. The scanner also recognizes longer forms such as `First Epistle of St. John 1:1`. Ordinary words before a reference can be left unquoted. `ask` reports an unrecognized numbered book as uncertainty.
- `sblgnt:Lu 17:35-37`, `tahot:Gen 4:8`, and `swete:27 9:29` use exact source codes and labels. TAHOT's primary source labels use its English numbering. The alternate Hebrew numbering is available on each row where supplied.
- `lookup_addition(db, canon, "Esth.C")` returns the source groups for the named addition. `Dan.13` returns both Greek forms of Susanna when they are available.
- `search(db, "Cain")` and `search(db, "Ζακχαῖος")` use FTS5 over original text and available TAHOT word glosses. Each whitespace-delimited word is treated literally, and all words must match. The topic index supplies a separate English route to relevant evidence.

Each matched verse or context group keeps its source labels, language, edition, revision, license, URL, file hash, content hash, and crosswalk records. One group can have several Catholic alignments. Context follows source order within the same file, source book, and imported block. The default is two groups before and after each match. Separate fixture excerpts stay separate. The `variant_ids` field links to the local variant record when a match or its context includes part of the bracketed passage.

Catholic lookup uses the imported crosswalk and can use the same-label fallback for missing labels. Source lookup can retrieve text with `unverified` or `chapter_only` alignment. Chapter and verse numbers sort numerically, and suffixes sort alphabetically with uppercase first for otherwise equal suffixes. A requested range uses inclusive label bounds.

When a Catholic Psalm verse is missing and the local crosswalk has only chapter alignment, `lookup` returns an `alignment_notice`. It explains the verse alignment gap and suggests source references where their labels are available. The notice leaves verse equivalence unverified.

A source segment pairs an eligible start row with the first eligible end row before the next start in the same file and import block. Each occurrence in a single-verse lookup pairs with itself. Each segment reports its inclusive `start_order` and `end_order`. Direct matches must meet both the source-order interval and the requested label bounds. The segment reports out-of-range labels inside its interval in `interrupting_labels`, with each label's chapter, verse, and source order. One pair with all anchors paired has status `exact`. Multiple pairs or any unpaired anchor give every segment status `ambiguous_label`. Each unpaired anchor forms its own segment. The flat `matches` list combines the direct matches.

Heading-only groups remain available through source rows and context. They are excluded from the anchors, ambiguity checks, and direct matches. A label listed in `missing` has no direct match across the segments. It may reflect a verse division, an edition difference, an excerpt boundary, a crosswalk gap, or a row outside the paired intervals. For an intermediate chapter in a range, the gap report extends to the last observed label. See the [crosswalk evidence and coverage notes](schema.md).

## Same-label fallback

For each requested Catholic verse, a mapped crosswalk row takes precedence. If it is missing, lookup can return an `unverified` text row from the same Catholic book whose source chapter and verse labels match exactly. It uses SBLGNT for the New Testament, TAHOT for Hebrew Old Testament books, and Swete for deuterocanonical books. A missing row in the preferred source remains missing.

The fallback excludes Psalms, Esther, Daniel, Baruch (including the Letter of Jeremiah), Malachi, and Joel. The exclusion list in the crosswalk code covers chapter anomalies in the canon audit and coverage matrix. Lookup also scans the database for repeated source labels, nonnumeric labels such as verse suffixes, differences between source and Hebrew or Catholic labels, recorded boundary differences, and chapter-only alignments. It excludes all chapter labels involved, even if the affected source is outside the source priority for the book. Lookup caches the scan per connection and refreshes it after database changes. Existing mapped rows remain available. The preferred source must have a single whole-book mapping to that Catholic book. Headings and additions are excluded.

In lookup JSON, each fallback match has `"fallback": "same_label"` and keeps its original `unverified` alignment and source provenance. In text output, each fallback match has a disclosure such as “Numbering not verified: this is the SBLGNT verse with the same chapter and verse label. Verse boundaries were not checked.” Context uses source order. An explicit source reference uses its own edition's labels directly.

`ask` applies the same rule to explicit references and topic passages. Its `UNCERTAINTY` claim names the book and lists only the verse labels that used the fallback. Each fallback `SCRIPTURE` citation keeps its full source provenance and has `"fallback": "same_label"` in JSON. Text output marks each fallback verse with “(numbering not verified)”.

When a recorded chapter or book numbering difference blocks the fallback, `withheld` maps each available same-label verse from the preferred source in the requested range to an explicit source reference. For a source split across multiple parts, lookup skips parts mapped to a different Catholic chapter when it suggests source references. A lookup of `1 Kings 17:24-19:1` lists available chapter 18 labels as withheld. A lookup of `Daniel 3:23-26` lists `3:23` as withheld and gives `tahot:Dan 3:23` as the source reference.

Lookup's `missing` list records unresolved Catholic labels, including withheld labels. The `ask` evidence audit reports withheld labels with the numbering reason and source references. It reports gaps within a withheld chapter as absent from the preferred source. For example, `Mark 6:56-8:1` reports `7:16` as absent and the other Mark 7 labels as withheld. An explicit source lookup uses source numbering to retrieve the text.

## Curated references

The [Catholic doctrine catalog](../data/curated/doctrine.json) uses paragraph IDs `CCC` for the *Catechism of the Catholic Church* and `DV` for *Dei Verbum*. Each entry has a project-written summary, topic tags, the official Vatican page, and the source inspection date. The official text remains reference-only. The catalog contains no copied paragraph text or direct quotations. It covers selected conscience, virtue, truthfulness, and family paragraphs. It includes every paragraph in the other ranges specified for S3. The English index form of the economic activity page supplies CCC 2436. The Vatican English archive supplies CCC 2840–2845.

Run `PYTHONPATH=src python3 -m livingbible fetch --audit-doctrine` from the repository root to refresh the [doctrine audit](../data/curated/doctrine-audit.json). This fetch mode reads the official pages and locates the paragraph numbers. It records the retrieval date, page SHA-256, paragraph-location result, and catalog summary SHA-256. The manual comparison record identifies the reviewer, session, date, and result. A complete refresh retains that record when the URL, page hash, and summary hash still match. A partial refresh preserves prior records for failed checks and defers updates that would remove an existing manual comparison. The audit publishes updates atomically.

Offline tests check those records for every current catalog entry. Comparing the meaning of a summary with the official paragraph still requires reading the source. The audit stores metadata and hashes, with the official text kept out of the repository.

The [English topic index](../data/curated/topics.json) associates each topic with keywords, primary passages, passages that add limits or competing duties, and links to doctrine entries. Use `load_topics(root)` and `match_topics(index, case_text)` to get candidates. Matching uses whole English words and phrases. Both passage lists use the reference syntax above. Full-corpus tests check every reference and every doctrine link. Some topic passages require source references because the Catholic alignment is still unverified.

The [John variant record](../data/curated/variants.json) reports what was observed in the pinned John XML and README, the manuscript history summarized by the NABRE editorial note, Catholic canonical reception, and doctrinal use. Individual manuscripts and critical editions such as NA28 and UBS6 have the status `not consulted / unavailable`.

## Citation verification

Use `scripture_citation(row)` and `doctrine_citation(entry)` to construct structured citations. Use `variant_citation(record, "textual_authenticity")` with `variants=load_variants(root)` for the recorded scholarly evidence. The variant's Catholic sections are reference notes. Doctrine claims require direct citations to catalog entries, such as *Dei Verbum* 11 and 12. *Misericordia et misera* 1 remains an unverified reference outside the catalog.

The verifier requires an allowed label and validates each citation against local evidence. For Scripture it checks the source location, imported block and source order, text, SHA-256, provenance, and alignment. A fallback citation requires `canon` and must resolve to the same row through Catholic lookup's fallback. Pass the requested reference as `verify_claim(db, catalog, claim, reference=reference, canon=canon)` to require that Scripture citations match an occurrence in a direct segment. For doctrine it checks the document, paragraph, official URL, retrieval date, and project summary.

The optional model summary filter treats common English cardinal and ordinal words as potential reference numbers. It rejects adjacent number words and capitalized words followed by a number word. An article followed by an ordinal, as in “The first option,” is allowed.

These checks validate references and evidence metadata. Interpreting a passage, judging whether it supports a claim, and deciding how it applies to a particular case require further reasoning.

## Catechism edition basis

The official English Catechism on vatican.va is a translation of the 1994 edition. The 1997 Latin typical edition (editio typica) is the definitive text, and it changed some paragraphs. Each doctrine entry has an `edition_basis` field that states which text the summary was checked against.

- CCC 2483 was checked against the Latin typical edition. The 1994 English text defines a lie with a condition about a person's right to know the truth. The Latin typical edition does not contain this condition. The summary follows the Latin typical edition.
- The other entries were checked against the official English text only. A full check of every entry against the Latin typical edition is future work.
