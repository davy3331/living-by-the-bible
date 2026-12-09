# Pinned text fixtures

These excerpts supply the passages used in the S2 tests and representative evidence for acceptance scenarios A–E. Each file is an unchanged byte range of a pinned source file. Several passages use more than one excerpt. The manifest records each source path, commit SHA, parent file SHA-256, zero-based byte offset, byte length, and excerpt SHA-256.

The SBLGNT excerpts start and end at verse boundaries. The importer removes paragraph tags from XML excerpts in memory so it can read fragments. TAHOT excerpts retain the original word rows. The importer joins those rows, removes the original word-field segmentation marks, and indexes the word glosses. The Swete excerpts retain their original token rows. The importer joins words with spaces and preserves the source labels.

## Attribution

- *Translators Amalgamated Hebrew Old Testament* (TAHOT) by STEPBible.org and Tyndale House Cambridge. [Source](https://STEPBible.github.io/STEPBible-Data) · [Pinned files](https://github.com/STEPBible/STEPBible-Data/tree/5de0a47f35f0fc13dfe1430d104e5db8a4285f9c/Translators%20Amalgamated%20OT%2BNT) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)
- *SBL Greek New Testament* v1.2, edited by Michael W. Holmes. Copyright 2010 by the Society of Biblical Literature and Logos Bible Software. [Pinned source and license notice](https://github.com/Faithlife/SBLGNT/tree/1c804c41b98a92f4d3be04260d2e03e4cf7654fc) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)
- *The Old Testament in Greek According to the Septuagint*, edited by Henry Barclay Swete. Digitized by Open Greek and Latin First1KGreek and converted by Nathan D. Smith for lxx-swete. [Pinned lxx-swete source](https://github.com/nathans/lxx-swete/tree/26bad3eb42bba98471d154c954e36a6f30a0279d) · [First1KGreek source](https://github.com/OpenGreekAndLatin/First1KGreek/tree/eb81494731fd632f582c4b94634127bdbd596b43/data/tlg0527) · [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/)

Keep these notices with copies of the excerpts. Share Swete text and annotations under CC BY-SA 4.0, including adaptations.

## English translation reference fixtures

The [translation reference manifest](translation-references/manifest.json) records the exact archive URL and SHA-256, member path and SHA-256, and excerpt SHA-256 for each fixture. Each fixture joins two unchanged byte ranges of one USFM member. The first range is the book identification line. The second range contains the chapter marker and two verses. Offsets start at zero in the uncompressed member.

- **WEB Catholic (`eng-web-c`), Matthew 1:1–2.** World English Bible, Catholic Book Order, distributed by eBible.org. The text is public domain. “World English Bible” is a trademark of eBible.org. [Edition and license](https://harmony.cx/details.php?id=eng-web-c)
- **Berean Standard Bible (`bsb`), Zechariah 12:1–2.** Produced by Bible Hub, Discovery Bible, OpenBible.com, and the Berean Bible Translation Committee. The publisher dedicated the text to the public domain under CC0 1.0. [Publisher terms](https://berean.bible/terms.htm)
- **Brenton English Septuagint (`eng-Brenton`), Genesis 1:1–2.** Translated by Sir Lancelot Charles Lee Brenton, published in 1851, and distributed digitally by eBible.org. The text is public domain. [Edition and license](https://harmony.cx/details.php?id=eng-Brenton)

The fixtures are for tests of the translation reference gate and copy check. Corpus import uses only the separate original-language manifest. The production copy check uses the downloaded full archives.
