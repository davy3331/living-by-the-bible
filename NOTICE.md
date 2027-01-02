# Notices and licenses

## Licenses in this repository

| Material | License |
|---|---|
| Source code (`src/`, `tests/`) | MIT (see `LICENSE`) |
| Project-written documentation, curated summaries, rules, and reading aids (`docs/`, `data/curated/`, `data/canon/`, `bible-north-star.md`) | CC BY 4.0, except quoted third-party material |
| Project English translation records (`data/curated/translation/records/`) | CC BY-SA 4.0 |
| Test fixtures (`data/fixtures/`) | The license of each source (see below and `data/fixtures/README.md`) |
| Example sessions (`examples/`) | CC BY-SA 4.0, because they quote Swete text |

The raw corpora and the populated SQLite database are **not** in this repository. `livingbible fetch` downloads the pinned files from their publishers, and `livingbible import` builds the database locally.

## Biblical text sources

- *Translators Amalgamated Hebrew Old Testament* (TAHOT) by STEPBible.org and Tyndale House Cambridge. Source: https://STEPBible.github.io/STEPBible-Data — pinned commit `5de0a47f35f0fc13dfe1430d104e5db8a4285f9c` of https://github.com/STEPBible/STEPBible-Data — license CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/). Includes word-level English glosses.
- *SBL Greek New Testament* (SBLGNT) v1.2, edited by Michael W. Holmes. Copyright 2010 by the Society of Biblical Literature and Logos Bible Software. Pinned commit `1c804c41b98a92f4d3be04260d2e03e4cf7654fc` of https://github.com/Faithlife/SBLGNT — license CC BY 4.0.
- *The Old Testament in Greek According to the Septuagint*, edited by Henry Barclay Swete. Digitized by Open Greek and Latin First1KGreek and converted by Nathan D. Smith for lxx-swete. Pinned commit `26bad3eb42bba98471d154c954e36a6f30a0279d` of https://github.com/nathans/lxx-swete — text license CC BY-SA 4.0 (https://creativecommons.org/licenses/by-sa/4.0/); the repository's conversion code is MIT. Share Swete text and adaptations under CC BY-SA 4.0.
- [Swete supplement](data/curated/swete-supplement.json) (Wisdom 3:4–17, Theodotion Bel 36–42, and eight repaired verses of Judith). License wording is “public-domain-source; project transcription CC-BY-SA-4.0”. Transcribed by the Living by the Bible project from public-domain archive.org scans (University of Toronto, Robarts Library; Wellesley College Library for one page) of Swete's printed edition.

## Project English translation and comparison editions

The project translation adapts the pinned TAHOT, SBLGNT, and Swete texts credited above and uses [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). Each translation record identifies the source group and revision. Its label is `AI INFERENCE` and its kind is `project translation`.

- World English Bible, Catholic Book Order (`eng-web-c`), distributed by eBible.org. The text is in the public domain. “World English Bible” is a trademark of eBible.org and is reserved for the unmodified edition. [Publisher notice](https://harmony.cx/details.php?id=eng-web-c)
- Berean Standard Bible, produced by Bible Hub, Discovery Bible, OpenBible.com and the Berean Bible Translation Committee. The text is dedicated to the public domain under CC0 1.0 as of April 30, 2023. [Publisher terms](https://berean.bible/terms.htm)
- English Septuagint by Sir Lancelot Charles Lee Brenton, published in 1851 and distributed digitally by eBible.org as `eng-Brenton`. The translation is in the public domain. [Distributor notice](https://harmony.cx/details.php?id=eng-Brenton)

These English editions are local references for translation only. Their archive URLs and checksums are listed in [sources.lock.json](sources.lock.json).

## Catholic documents (reference only)

The *Catechism of the Catholic Church* and *Dei Verbum* are copyrighted by Libreria Editrice Vaticana. This project does not copy their text. `data/curated/doctrine.json` contains paragraph numbers, official URLs on https://www.vatican.va/, and short project-written summaries that were checked against the official paragraphs. Read the official text at the linked pages.

## Scholarly references (not consulted as local data)

BHS, BHQ, the Dead Sea Scrolls, Nestle–Aland (NA28), UBS6, and the Göttingen Septuagint are named in the project brief as comparison authorities. They are not part of this project's data and were not consulted, except where a document explicitly cites a specific consulted source.
