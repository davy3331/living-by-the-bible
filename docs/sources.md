# Source and canon audit

## Reproduce the audit

From the repository root, use Python 3.12.

```sh
PYTHONPATH=src python3 -m livingbible fetch
PYTHONPATH=src python3 - <<'PY'
import json
from pathlib import Path
from livingbible.canon import audit_coverage

path = Path("data/canon/source-coverage.json")
observed = json.dumps(audit_coverage(Path.cwd()), indent=2) + "\n"
if path.read_text(encoding="utf-8") != observed:
    raise SystemExit("The coverage audit differs from the checked-in file.")
print("The coverage audit matches.")
PY
```

The [source lock](../sources.lock.json) lists the repository path, SHA-256, and role of every file. SHA-256 was calculated from the raw bytes served at each pinned commit. A separate run of `fetch` verified all 92 files before installing them in the ignored `data/raw/` cache. It rechecks each cached file on every run. The second command uses only local files and rechecks every text file before reading its reference labels.

The audit counts Swete labels after the importer applies the [verified supplement](../data/curated/swete-supplement.json). The raw file hashes cover the pinned files alone. For Wisdom 3:4–17 and Theodotion Bel 36–42, `word_provenance` records the origin of each text segment. The offsets count Unicode characters from zero and exclude the end position. The supplement also replaces eight damaged verses of Judith (1:1, 1:7, 6:4, 9:3, 11:1, 14:10, 16:16, 16:17) with the text of the printed edition. The importer stops if the pinned text of such a verse is not the expected damaged text.

Run `python3 -m unittest discover -s tests -v` after fetching to test the audit against the pinned files. Set `LIVINGBIBLE_AUDIT_ROOT` to test an alternate project root with its own lock, canon map, and cache.

## Local sources

| Source | Pinned commit | Files | License for text |
| --- | --- | --- | --- |
| STEPBible TAHOT | [`5de0a47f35f0fc13dfe1430d104e5db8a4285f9c`](https://github.com/STEPBible/STEPBible-Data/commit/5de0a47f35f0fc13dfe1430d104e5db8a4285f9c) | Four TAHOT TSV files and the README | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) |
| SBLGNT v1.2 | [`1c804c41b98a92f4d3be04260d2e03e4cf7654fc`](https://github.com/Faithlife/SBLGNT/commit/1c804c41b98a92f4d3be04260d2e03e4cf7654fc) | 27 Greek XML files, README, LICENSE, and About.md | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) |
| Swete Septuagint | [`26bad3eb42bba98471d154c954e36a6f30a0279d`](https://github.com/nathans/lxx-swete/commit/26bad3eb42bba98471d154c954e36a6f30a0279d) | 55 word-per-line Greek files, README, and COPYING-Code | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) |

### STEPBible TAHOT

Credit the *Translators Amalgamated Hebrew Old Testament* to STEPBible.org and Tyndale House Cambridge under CC BY 4.0. Include the [STEPBible Data source link](https://STEPBible.github.io/STEPBible-Data) and record changes made during processing. The pinned README and the header of each TAHOT file state the license. The headers also request that users refer to the official files as the source. GitHub reports no repository-level license. The four locked text files are the Gen–Deu, Jos–Est, Job–Sng, and Isa–Mal groups. The repository contains many other datasets. [Pinned README](https://github.com/STEPBible/STEPBible-Data/blob/5de0a47f35f0fc13dfe1430d104e5db8a4285f9c/README.md) · [Pinned TAHOT files](https://github.com/STEPBible/STEPBible-Data/tree/5de0a47f35f0fc13dfe1430d104e5db8a4285f9c/Translators%20Amalgamated%20OT%2BNT)

The Hebrew and Aramaic text uses a Leningrad/Masoretic base. The file headers describe choices that depart from the base, including Qere readings, selected restorations, and short Septuagint readings reconstructed in Hebrew. The text is a translator-oriented tagged edition. The reference field gives an English-system label and can include a Hebrew-system alternative in parentheses. [Pinned Gen–Deu header](https://github.com/STEPBible/STEPBible-Data/blob/5de0a47f35f0fc13dfe1430d104e5db8a4285f9c/Translators%20Amalgamated%20OT%2BNT/TAHOT%20Gen-Deu%20-%20Translators%20Amalgamated%20Hebrew%20OT%20-%20STEPBible.org%20CC%20BY.txt)

### SBLGNT

Credit the *SBL Greek New Testament*, edited by Michael W. Holmes. Copyright 2010 by the Society of Biblical Literature and Logos Bible Software. The README and LICENSE document CC BY 4.0. The pinned README dates v1.2 to 2023-07-10. A tag query returned no git tags, so the lock uses a commit SHA. [Pinned README](https://github.com/Faithlife/SBLGNT/blob/1c804c41b98a92f4d3be04260d2e03e4cf7654fc/README.md) · [Pinned license](https://github.com/Faithlife/SBLGNT/blob/1c804c41b98a92f4d3be04260d2e03e4cf7654fc/LICENSE) · [Edition and editor](https://github.com/Faithlife/SBLGNT/blob/1c804c41b98a92f4d3be04260d2e03e4cf7654fc/About.md)

The John XML contains text for 7:53 through 8:11 in double brackets. The Mark XML has a double-bracketed longer ending. The XML lacks Matthew 17:21, Matthew 18:11, Matthew 23:14, and Acts 8:37. These are examples of differences in reference labels across editions. The lock selects the text XML. Manuscript evidence and comparisons with critical editions remain unverified in this stage. [Pinned Greek XML](https://github.com/Faithlife/SBLGNT/tree/1c804c41b98a92f4d3be04260d2e03e4cf7654fc/data/sblgnt/xml)

### Swete Septuagint

Credit *The Old Testament in Greek According to the Septuagint*, edited by Henry Barclay Swete, digitized by Open Greek and Latin First1KGreek and converted by Nathan D. Smith for lxx-swete. The README assigns CC BY-SA 4.0 to the Greek text and annotations. The README identifies the First1KGreek revision as `eb81494731fd632f582c4b94634127bdbd596b43`. GitHub reports MIT for the repository, and the pinned COPYING-Code notice applies that license to the build code. Swete is a historical scholarly edition. [Pinned README](https://github.com/nathans/lxx-swete/blob/26bad3eb42bba98471d154c954e36a6f30a0279d/README.md) · [Pinned code notice](https://github.com/nathans/lxx-swete/blob/26bad3eb42bba98471d154c954e36a6f30a0279d/COPYING-Code) · [First1KGreek source](https://github.com/OpenGreekAndLatin/First1KGreek/tree/eb81494731fd632f582c4b94634127bdbd596b43/data/tlg0527)

The Creative Commons terms permit local copying and processing. When sharing covered text, retain the attribution and source and license links, and identify modifications. Shared adaptations of Swete text or annotations must follow the CC BY-SA 4.0 share-alike terms. Keep the original license and attribution with any Swete extracts. [CC BY 4.0 terms](https://creativecommons.org/licenses/by/4.0/) · [CC BY-SA 4.0 terms](https://creativecommons.org/licenses/by-sa/4.0/)

Theodotion Daniel ends at 12:4 in file `57`. Old Greek Daniel supplies text with source labels 12:5 through 12:13 in file `56`. The coverage audit checks for the absence of those labels in file `57` and their presence in file `56`. Exact verse alignment remains unverified. [Pinned Theodotion Daniel](https://github.com/nathans/lxx-swete/blob/26bad3eb42bba98471d154c954e36a6f30a0279d/data/57.Daniel_Theodotionis_versio.txt) · [Pinned Old Greek Daniel](https://github.com/nathans/lxx-swete/blob/26bad3eb42bba98471d154c954e36a6f30a0279d/data/56.Daniel_translatio_Graeca.txt)

## Canon and observed coverage

The [canon map](../data/canon/catholic.json) uses the book order in Catechism paragraph 120. It has 46 Old Testament and 27 New Testament entries, aliases, and source book codes. The [coverage audit](../data/canon/source-coverage.json) records the local path under `data/raw/` and the distinct text labels observed for each book and source. Counts can include headings or variant numbering. First and last labels are in file order. The audit displays them as book code, chapter label, and verse label separated by periods. Each source has its own numbering. Full Catholic verse coverage is unverified. [Catechism paragraph 120](https://www.vatican.va/content/catechism/en/part_one/section_one/chapter_two/article_3/iv_the_canon_of_scripture.html)

| Source | Catholic book entries with text | Verified book-level gaps |
| --- | ---: | --- |
| TAHOT | 39 of 46 Old Testament entries | Tobit, Judith, 1–2 Maccabees, Wisdom, Sirach, and Baruch. It also lacks the canonical additions to Esther and Daniel. Swete supplies texts for these entries and additions. |
| SBLGNT | 27 of 27 New Testament entries | The selected source covers the New Testament. Individual verse labels vary by edition. |
| Swete | 45 of 46 Old Testament entries | Ecclesiastes has no Greek file at this commit. TAHOT supplies the Hebrew book. The [Nova Vulgata Ecclesiastes](https://www.vatican.va/archive/bible/nova_vulgata/documents/nova-vulgata_vt_ecclesiastes_lt.html) provides a reference-only Latin edition. |

Swete Esdras B (`18`) contains Ezra in chapters 1–10 and Nehemiah in chapters 11–23. The opening of Swete chapter 11 corresponds to the opening of Nehemiah. Esdras A, 3–4 Maccabees, Psalms of Solomon, and Psalm 151 are outside this Catholic book or passage list. Odes is a separate mixed collection. It includes material from canonical books and the Prayer of Manasseh. The audit keeps Odes out of the Catholic book map and uses the named book files for canonical passages. [Pinned Swete text files](https://github.com/nathans/lxx-swete/tree/26bad3eb42bba98471d154c954e36a6f30a0279d/data) · [Nehemiah chapter 1](https://bible.usccb.org/bible/nehemiah/1) · [Nova Vulgata Old Testament index](https://press.vatican.va/archive/bible/nova_vulgata/documents/nova-vulgata_vetus-testamentum_lt.html)

### Additions in the locked Swete digitization

| Catholic portion | Observed Swete labels |
| --- | --- |
| Esther A | `19.prologue.1` through `19.prologue.17` |
| Esther B | `19.3.1a` through `19.3.7a` |
| Esther C | `19.4.1a` through `19.4.30a` with `19.4.1a1` in the position of the expected `19.4.11a` label |
| Esther D | `19.4.1b` through `19.4.16b` |
| Esther E | `19.8.1a` through `19.8.24a` |
| Esther F | Numeric labels `19.10.1` through `19.10.11`. The preceding suffix labels `19.10.1a` through `19.10.3a` contain the closing narrative before the addition. |
| Prayer of Azariah and Song of the Three Young Men, Daniel 3 | Old Greek file `56` contains 67 distinct labels in source range 3.24–90. Theodotion file `57` contains 65 in that range. Labels 3.71 and 3.72 are absent in file `57`. Text alignment at that point is unverified. |
| Susanna, Daniel 13 | Old Greek file `54` has 46 distinct labels in source chapter 1, including `54.1.35a`, `54.1.51a`, `54.1.62a`, and `54.1.62b`. Theodotion file `55` has 64. |
| Bel and the Dragon, Daniel 14 | Old Greek file `58` has 35 distinct labels in source chapter 1. Theodotion file `59` has 36. The supplement brings the total to 42. |
| Letter of Jeremiah, Baruch 6 | File `52` uses chapter label 0. It has 73 distinct labels including the opening label `52.0.0`. File `50` contains Baruch 1–5. |

Swete's introduction and the USCCB Esther introduction confirm the placement and identities of the six additions. Catholic references for Daniel and Baruch were checked against the Nova Vulgata and USCCB. The audit establishes the presence of the additions. Exact verse correspondences remain unverified. The digitization also assigns the heading before Psalm 150:1 the label `27.150.9`. The audit retains raw labels and excludes Psalm 151 from Catholic Psalms. [Swete on Esther](https://ccel.org/ccel/swete/greekot/greekot.iv.ii.html) · [USCCB Esther introduction](https://bible.usccb.org/bible/esther/0) · [Nova Vulgata Daniel](https://www.vatican.va/archive/bible/nova_vulgata/documents/nova-vulgata_vt_danielis_lt.html) · [USCCB Baruch 6](https://bible.usccb.org/bible/baruch/6)

## Chapter labels and verse boundaries

The canon map records the expected chapter count and the official reference for each of the 73 books. The baseline is the Nova Vulgata, which numbers Esther 1–10 and places the Greek additions within those chapters. The Nova Vulgata uses Hebrew Psalm numbers as its main labels. The audit compares every present Catholic book across the three corpora and lists missing books within each source's testament. It also checks the remaining Swete collections for internal label gaps and unusual verse boundaries. Those collections have no Catholic chapter-count baseline. [Nova Vulgata Old Testament](https://www.vatican.va/archive/bible/nova_vulgata/documents/nova-vulgata_vetus-testamentum_lt.html) · [Nova Vulgata New Testament](https://www.vatican.va/archive/bible/nova_vulgata/documents/nova-vulgata_novum-testamentum_lt.html)

Missing and extra refer to raw labels when compared with the Catholic chapter count. A skipped label is a missing number between two observed chapter numbers. For shared files, the audit checks each mapped book segment. For Psalms it also checks chapter 151. The TAHOT audit reads its English-system labels and reconstructs the Hebrew-system labels using the alternates in parentheses where provided. A reported English-to-Hebrew chapter change means one or more rows have different chapter numbers. It can affect part of a chapter.

A first verse label is flagged when it starts above 1 or sorts after a lower label in the same chapter. A last label is flagged when a higher label occurs earlier in the chapter. The audit also flags a skip between the last two distinct verse labels. It compares numeric parts first and suffixes second, and reads labels in file order. A starting label of 0 can be a heading. A boundary flag can reflect a heading, a numbering convention, an omission, or an error in the digitization. The audit does not determine the cause from the label alone.

For Wisdom, the openings of all five chapters labeled 16–20 in the Swete file match Nova Vulgata chapters 15–19 in order. Catholic Wisdom 15 is present under source label 16. The canon map records the offset for this range. Other numbering differences were checked against the sources listed below. A chapter count match leaves the exact content and verse correspondence unverified. [Pinned Swete Wisdom](https://github.com/nathans/lxx-swete/blob/26bad3eb42bba98471d154c954e36a6f30a0279d/data/33.Sapientia_Salomonis.txt) · [Nova Vulgata Wisdom 15–19](https://www.vatican.va/archive/bible/nova_vulgata/documents/nova-vulgata_vt_sapientiae_lt.html#15) · [Swete's comparison of Greek and Hebrew order](https://ccel.org/ccel/swete/greekot/greekot.iv.ii.html) · [Septuagint Psalm numbering](https://www.oca.org/liturgics/outlines/septuagint-numbering-psalms)

The list below uses the same entries as the source lock. Numbers in parentheses after book names identify source files. In the verse boundary lists, a period separates the chapter and verse labels.

<!-- chapter-discrepancies:start -->
- tahot chapter audit Gen has English-to-Hebrew chapter changes for some text (31 to 32).
- tahot chapter audit Exod has English-to-Hebrew chapter changes for some text (8 to 7, 22 to 21).
- tahot chapter audit Lev has English-to-Hebrew chapter changes for some text (6 to 5).
- tahot chapter audit Num has English-to-Hebrew chapter changes for some text (16 to 17, 26 to 25, 29 to 30).
- tahot chapter audit Deut has English-to-Hebrew chapter changes for some text (12 to 13, 22 to 23, 29 to 28).
- tahot chapter audit 1Sam has English-to-Hebrew chapter changes for some text (20 to 21, 23 to 24).
- tahot chapter audit 2Sam has English-to-Hebrew chapter changes for some text (18 to 19).
- tahot chapter audit 1Kgs has English-to-Hebrew chapter changes for some text (4 to 5).
- tahot chapter audit 2Kgs has English-to-Hebrew chapter changes for some text (11 to 12).
- tahot chapter audit 1Chr has English-to-Hebrew chapter changes for some text (6 to 5).
- tahot chapter audit 2Chr has English-to-Hebrew chapter changes for some text (2 to 1, 14 to 13).
- tahot chapter audit Neh has English-to-Hebrew chapter changes for some text (4 to 3, 9 to 10).
- tahot chapter audit Tob has no text entry and all 14 chapters are absent.
- tahot chapter audit Jdt has no text entry and all 16 chapters are absent.
- tahot chapter audit 1Macc has no text entry and all 16 chapters are absent.
- tahot chapter audit 2Macc has no text entry and all 15 chapters are absent.
- tahot chapter audit Job has English-to-Hebrew chapter changes for some text (41 to 40).
- tahot chapter audit Eccl has English-to-Hebrew chapter changes for some text (5 to 4).
- tahot chapter audit Song has English-to-Hebrew chapter changes for some text (6 to 7).
- tahot chapter audit Wis has no text entry and all 19 chapters are absent.
- tahot chapter audit Sir has no text entry and all 51 chapters are absent.
- tahot chapter audit Isa has English-to-Hebrew chapter changes for some text (9 to 8, 64 to 63).
- tahot chapter audit Jer has English-to-Hebrew chapter changes for some text (9 to 8).
- tahot chapter audit Bar has no text entry and all 6 chapters are absent.
- tahot chapter audit Ezek has English-to-Hebrew chapter changes for some text (20 to 21).
- tahot chapter audit Dan (Hebrew labels) labels show missing 13, 14.
- tahot chapter audit Dan has English-to-Hebrew chapter changes for some text (4 to 3, 5 to 6).
- tahot chapter audit Dan labels show missing 13, 14.
- tahot chapter audit Dan has no labels for chapters 13 and 14. Its chapter 3 also lacks the Greek prayer and song.
- tahot chapter audit Hos has English-to-Hebrew chapter changes for some text (1 to 2, 11 to 12, 13 to 14).
- tahot chapter audit Joel has English-to-Hebrew chapter changes for some text (2 to 3, 3 to 4).
- tahot chapter audit Joel labels show missing 4.
- tahot chapter audit Joel uses English 2:28–32 for Catholic chapter 3 and English chapter 3 for Catholic chapter 4. Its alternate Hebrew labels include chapter 4.
- tahot chapter audit Jonah has English-to-Hebrew chapter changes for some text (1 to 2).
- tahot chapter audit Mic has English-to-Hebrew chapter changes for some text (5 to 4).
- tahot chapter audit Nah has English-to-Hebrew chapter changes for some text (1 to 2).
- tahot chapter audit Zech has English-to-Hebrew chapter changes for some text (1 to 2).
- tahot chapter audit Mal has English-to-Hebrew chapter changes for some text (4 to 3).
- tahot chapter audit Mal labels show extra 4.
- tahot chapter audit Mal uses English chapter 4 for Catholic 3:19–24. Its alternate Hebrew labels have three chapters.
- sblgnt chapter audit Luke (Lu) skips verse numbers at the end of chapters (17.35 to 17.37).
- swete chapter audit Exod reorders passages across chapter labels 36–40 relative to the Hebrew order. For example, Greek 36:8b–40 corresponds to Hebrew 39:1–31.
- swete chapter audit Num (4) has unusual last verse labels in file order (6.26, 10.34).
- swete chapter audit Josh places the altar passage associated with Hebrew Joshua 8:30–35 in source chapter 9. Exact verse correspondence is unverified.
- swete chapter audit 1Sam (11) has unusual first verse labels in file order (13.2, 18.6).
- swete chapter audit 2Sam (12) has unusual last verse labels in file order (23.31a).
- swete chapter audit 1Kgs (13) has unusual first verse labels in file order (3.2).
- swete chapter audit 1Kgs (13) has unusual last verse labels in file order (2.46l).
- swete chapter audit 1Kgs reorders material across chapters 5–10 and swaps the chapters numbered 20 and 21 in the Catholic baseline. Source chapter 20 opens with Naboth's vineyard, and source chapter 21 opens with Ben-hadad's attack.
- swete chapter audit 1Chr (15) has unusual last verse labels in file order (16.43).
- swete chapter audit 2Chr (16) has unusual last verse labels in file order (4.22, 17.19).
- swete chapter audit Neh (18) has unusual last verse labels in file order (17.73).
- swete chapter audit Neh (18) skips verse numbers at the end of chapters (21.31 to 21.36).
- swete chapter audit Neh labels show missing 1, 2, 3, 4, 5, 6, 7, 8, 9, 10 and extra 14, 15, 16, 17, 18, 19, 20, 21, 22, 23.
- swete chapter audit Neh (18) uses source labels 11–23 for Catholic chapters 1–13.
- swete chapter audit Jdt (20) skips verse numbers at the end of chapters (9.13 to 9.19).
- swete chapter audit Esth (19) has unusual first verse labels in file order (5.3, 10.1a).
- swete chapter audit Esth (19) has unusual last verse labels in file order (4.16b, 8.17).
- swete chapter audit Esth labels show extra prologue.
- swete chapter audit Esth uses prologue for addition A and lettered or reused labels in chapters 3, 4, 8, and 10 for additions B–F.
- swete chapter audit Job (32) has unusual first verse labels in file order (16.35).
- swete chapter audit Job (32) has unusual last verse labels in file order (16.23).
- swete chapter audit Job (32) skips verse numbers at the end of chapters (33.31 to 33.33).
- swete chapter audit Ps (27) has unusual first verse labels in file order (14.7, 15.5, 16.11, 22.32, 23.6, 24.10, 25.22, 26.12, 27.14, 28.9, 31.25, 32.11, 34.23, 36.13, 42.12, 49.21, 71.24, 72.20, 73.28, 77.21, 78.72, 81.17, 85.14, 86.17, 89.53, 90.17, 92.15, 93.5, 94.23, 95.11, 96.13, 97.12, 98.9, 99.9, 100.5, 102.29, 103.22, 104.35, 105.45, 108.14, 109.31, 110.7, 111.10, 112.10, 113.9, 114.26, 115.9, 116.10, 117.2, 118.29, 119.176, 120.7, 121.8, 122.9, 123.4, 124.8, 126.6, 127.5, 128.6, 129.8, 130.8, 131.3, 132.18, 133.3, 134.3, 135.21, 136.26, 137.9, 138.8, 140.14, 142.8, 143.12, 144.15, 145.21, 146.10, 147.11, 148.9, 149.14, 150.9, 151.6).
- swete chapter audit Ps (27) has unusual last verse labels in file order (14.5, 22.6, 25.12, 27.9, 31.11, 42.5, 71.20, 73.23, 78.13, 81.8, 86.7, 88.53, 89.17, 90.16, 92.5, 94.11, 96.12, 97.9, 99.5, 102.22, 109.7, 112.9, 114.9, 116.2, 119.7, 122.4, 124.5, 126.5, 130.3, 132.3, 136.9, 137.8, 140.10, 145.10, 147.9, 149.9, 150.6).
- swete chapter audit Ps labels show extra 151.
- swete chapter audit Ps combines Catholic Psalms 9 and 10 as source 9, uses source 10–112 for Catholic 11–113, combines 114 and 115 as source 113, splits Catholic 116 across source 114 and 115, uses source 116–145 for Catholic 117–146, and splits Catholic 147 across source 146 and 147. Source 151 is outside the Catholic Psalter.
- swete chapter audit Prov (29) has unusual last verse labels in file order (25.28).
- swete chapter audit Prov (29) skips verse numbers at the end of chapters (22.26 to 22.28).
- swete chapter audit Prov labels show missing 30, 31.
- swete chapter audit Prov moves material between source chapters 15 and 16. Material from Catholic chapter 30 and from 31:1–9 occurs in source chapter 24. Material from Catholic 31:10–31 occurs at source 29:28–49.
- swete chapter audit Eccl has no text entry and all 12 chapters are absent.
- swete chapter audit Song (31) has unusual first verse labels in file order (7.12).
- swete chapter audit Wis (33) labels show skipped within the source range 15.
- swete chapter audit Wis labels show missing 15 and extra 20.
- swete chapter audit Wis (33) uses source labels 16–20 for Catholic chapters 15–19.
- swete chapter audit Sir (34) has unusual last verse labels in file order (30.13b).
- swete chapter audit Sir (34) skips verse numbers at the end of chapters (40.29 to 40.31).
- swete chapter audit Sir labels show extra 0.
- swete chapter audit Sir uses chapter 0 for the separate prologue. The openings of chapters 30–36 match the corresponding Nova Vulgata chapter openings.
- swete chapter audit Jer (49) has unusual first verse labels in file order (2.2, 7.2, 17.5).
- swete chapter audit Jer (49) has unusual last verse labels in file order (23.8).
- swete chapter audit Jer reorders chapters and passages from source chapter 25 through 51. Source 25–31 includes the foreign-nation oracles, source 32 resumes Catholic chapter 25, and source 39–50 follows material in Catholic 32–43. Source 51 includes material in Catholic 44 and 45. See Swete's detailed comparison for chapter and verse subdivisions.
- swete chapter audit Bar labels show missing 6 and extra 0.
- swete chapter audit Bar uses the separate Letter of Jeremiah file 52 at source chapter 0 for Catholic Baruch 6.
- swete chapter audit Dan labels show missing 13, 14.
- swete chapter audit Dan keeps Susanna and Bel and the Dragon in separate files. Source chapter 1 in files 54 and 55 is Catholic Daniel 13. Source chapter 1 in files 58 and 59 is Catholic Daniel 14.
- swete chapter audit Joel labels show missing 4.
- swete chapter audit Joel uses source 2:28–32 for Catholic chapter 3 and source chapter 3 for Catholic chapter 4.
- swete chapter audit Zech (46) skips verse numbers at the end of chapters (11.16 to 11.18).
- swete chapter audit Mal labels show extra 4.
- swete chapter audit Mal uses source chapter 4 for the closing portion of Catholic chapter 3. Verse order differs within that portion.
- swete chapter audit Esdras A (Greek 1 Esdras) (17) has unusual last verse labels in file order (5.70).
- swete chapter audit 3 Maccabees (25) has unusual first verse labels in file order (2.2).
- swete chapter audit Odes (28) labels show skipped within the source range 4.
- swete chapter audit Odes (28) has unusual first verse labels in file order (2.19, 3.43, iva.10, ivb.9, 5.20, 7.19, 8.20, 9.15, 10.51, 11.88, 12.55, 13.32, 14.79).
- swete chapter audit Odes (28) has unusual last verse labels in file order (3.10, iva.9, 5.10, 8.15, 11.55, 12.32).
- swete chapter audit Odes (28) uses labels iva and ivb for the two parts of Ode 4.
- swete chapter audit Psalms of Solomon (35) has unusual first verse labels in file order (2.8, 3.41, 4.16, 5.29, 6.22, 7.9, 8.9, 9.40, 10.20, 11.9, 12.9, 13.8, 14.11, 15.6, 16.15, 17.15, 18.51).
- swete chapter audit Psalms of Solomon (35) has unusual last verse labels in file order (3.16, 5.22, 6.9, 9.20, 10.9, 12.8, 14.6, 18.14).
<!-- chapter-discrepancies:end -->

## Official Catholic references

The official pages below were inspected directly. The lock records them as reference-only. Bulk reuse rights are unverified.

| Work | Verified use and reference |
| --- | --- |
| Catechism of the Catholic Church | The official English index links to doctrinal sections. Paragraph 120 gives the Catholic canon. Paragraphs 1750–1754 identify the sources of morality. [Official index](https://www.vatican.va/content/catechism/en.html) · [Paragraph 120](https://www.vatican.va/content/catechism/en/part_one/section_one/chapter_two/article_3/iv_the_canon_of_scripture.html) · [Sources of morality](https://www.vatican.va/content/catechism/en/part_three/section_one/chapter_one/article_4/i_the_sources_of_morality.index.html) |
| Dei Verbum | The Vatican English text gives the Second Vatican Council's teaching on divine revelation. Paragraph 12 addresses interpretation. [Official text](https://www.vatican.va/archive/hist_councils/ii_vatican_council/documents/vat-ii_const_19651118_dei-verbum_en.html) |
| Nova Vulgata | The official Latin index identifies the second typical edition and links to both testaments. [Official index](https://www.vatican.va/archive/bible/nova_vulgata/documents/nova-vulgata_index_lt.html) |

BHS, BHQ, the Dead Sea Scrolls, UBS6, Nestle–Aland, and the Göttingen Septuagint have the status `not consulted / unavailable` for this audit. The three local sources contain original-language text and some lexical glosses. The MVP has no full English Bible dataset.

## English translation references

On 2026-12-09, `livingbible fetch --translation-references` downloaded and verified all three USFM archives in `data/raw/translation-references/`. The [source lock](../sources.lock.json) records each exact URL, archive SHA-256, license evidence and attribution under `translation_references`. The primary eBible.org archive host returned HTTP 403 during verification. Both eBible downloads use `harmony.cx`, a site operated by the same distributor, and retain the requested edition IDs. These files are local translation references. The corpus import and CLI reading do not use them. [Distributor site information](https://harmony.cx/about.php)

- **WEB Catholic (`eng-web-c`).** The archive's `copr.htm` dedicates the text to the public domain and identifies “World English Bible” as an eBible.org trademark. The edition page gives the same terms. The archive preface and Genesis 2:4 distinguish this edition's use of `LORD` from the Classic edition, and note the use of `GOD` where applicable. [Edition and license](https://harmony.cx/details.php?id=eng-web-c)
- **Berean Standard Bible (`bsb`).** The publisher's download page identifies the USFM archive, which has 66 book files with BSB headers and no separate license file. The publisher's terms link to the CC0 1.0 dedication, effective April 30, 2023, and explicitly cover downloads from BereanBible.com. The Genesis 2:4 footnote identifies capital `LORD` and `GOD` as the forms for the divine name. Genesis 2:4 and Exodus 3:15 use `LORD`. Ezekiel 2:4 uses `Lord GOD`. [Download page](https://berean.bible/downloads.htm) · [Publisher terms](https://berean.bible/terms.htm)
- **Brenton (`eng-Brenton`).** The archive's `copr.htm` identifies Sir Lancelot Charles Lee Brenton, publication in 1851, and public domain status. The distributor's edition page confirms these facts. [Edition and license](https://harmony.cx/details.php?id=eng-Brenton)

### Book lists in the downloaded archives

These are USFM book IDs from `\id` headers in files containing verses, in archive order. Introductory and other non-book material is excluded. `ESG` is Greek Esther and `DAG` is Greek Daniel in the eBible files.

**WEB Catholic (73 books)**

```text
GEN EXO LEV NUM DEU JOS JDG RUT 1SA 2SA 1KI 2KI 1CH 2CH EZR NEH JOB PSA
PRO ECC SNG ISA JER LAM EZK HOS JOL AMO OBA JON MIC NAM HAB ZEP HAG ZEC
MAL TOB JDT ESG WIS SIR BAR 1MA 2MA DAG MAT MRK LUK JHN ACT ROM 1CO 2CO
GAL EPH PHP COL 1TH 2TH 1TI 2TI TIT PHM HEB JAS 1PE 2PE 1JN 2JN 3JN JUD REV
```

Baruch has chapter 6. Greek Esther includes embedded additions and Greek Daniel includes the prayer and song in chapter 3, and the narratives in chapters 13 and 14.

**Berean Standard Bible (66 books)**

```text
1CH 1CO 1JN 1KI 1PE 1SA 1TH 1TI 2CH 2CO 2JN 2KI 2PE 2SA 2TH 2TI 3JN ACT
AMO COL DAN DEU ECC EPH EST EXO EZK EZR GAL GEN HAB HAG HEB HOS ISA JAS JDG
JER JHN JOB JOL JON JOS JUD LAM LEV LUK MAL MAT MIC MRK NAM NEH NUM OBA PHM
PHP PRO PSA REV ROM RUT SNG TIT ZEC ZEP
```

The archive has the 39-book Protestant Old Testament and the 27-book New Testament. Its Esther ends at chapter 10 and its Daniel ends at chapter 12. It has no separate book or embedded verse text for the Catholic deuterocanonical books and Greek additions.

**Brenton (52 book IDs)**

```text
GEN EXO LEV NUM DEU JOS JDG RUT 1SA 2SA 1KI 2KI 1CH 2CH EZR JOB PSA PRO
ECC SNG ISA JER LAM EZK HOS JOL AMO OBA JON MIC NAM HAB ZEP HAG ZEC MAL
TOB JDT ESG WIS SIR BAR LJE SUS BEL 1MA 2MA 1ES MAN 3MA 4MA DAG
```

Brenton's `EZR` includes Nehemiah beginning at chapter 11. The archive has the seven Catholic deuterocanonical books, the Letter of Jeremiah (`LJE`), and the Greek additions to Esther and Daniel. It also has Greek 1 Esdras, Psalm 151, 3 and 4 Maccabees, and the Prayer of Manasseh. The archive has no Psalms of Solomon or whole collection corresponding to Swete's Odes. Some Odes have parallels in other books.

### Brenton and Swete alignment

The audit compared USFM chapter and verse markers with the stored Swete labels, and checked sample boundaries against the Greek text. A matching chapter and verse label alone cannot establish that the texts align.

| Material | Observed alignment |
| --- | --- |
| Tobit and Judith | Brenton and Swete both have Tobit 1–14 and Judith 1–16. Brenton Tobit 4:7a and 4:7b correspond in content to Swete 4:8 and 4:9. Judith has local differences, including the labels in chapters 9 and 15. |
| 1 and 2 Maccabees | All 921 distinct numbered Swete labels in 1 Maccabees and all 553 in 2 Maccabees are present in Brenton. Brenton also includes labels absent from the stored Swete groups, including 1 Maccabees 1:26 and 2 Maccabees 7:37. Full boundary alignment is unverified. |
| Wisdom and Sirach | Brenton Wisdom 16:1, 17:1, 18:1 and 19:1 begin the same material as Swete 17:1, 18:1, 19:1 and 20:1 respectively. Brenton Sirach 1:1 begins the preface, and 1:1h begins the material of Swete 1:1. A book-wide one-to-one match is unverified. |
| Baruch and Letter of Jeremiah | Brenton has Baruch 1–5 and a separate `LJE` chapter 1. Brenton LJE 1:1 is the opening heading that precedes Swete's numbered text in file 52. Brenton 1:2 corresponds to Swete 0:1, and Brenton 1:73 corresponds to Swete 0:72. |
| Greek Esther | Brenton includes the opening dream, the first decree, the prayers, Esther's audience, the second decree, and the closing explanation and colophon. They use labels within chapters 1, 3, 4, 5, 8 and 10, with letter suffixes. Brenton 1:1 and 1:1b begin material that Swete stores in the prologue as verses 1 and 2. Brenton 4:17a and following and 5:1 and following use different boundaries from Swete's lettered groups in chapter 4. |
| Greek Daniel 3 | Brenton `DAG` has the prayer and song in chapter 3. Brenton 3:24–26 and 3:91–97 correspond at the sampled boundaries to Swete's Theodotion (file 57). The middle of the song includes differences. For example, the nights and days line is Brenton 3:71 and Swete Theodotion 3:67. The Old Greek (file 56) is a separate witness, and alignment to it is unverified. |
| Susanna and Bel and the Dragon | Brenton has separate `SUS` and `BEL` files, each with chapter 1. Brenton Susanna 1:1–64 has the same labels as the Swete Theodotion file 55, with matching opening and closing material. Brenton Bel begins with Astyages, as does Swete Theodotion file 59. Brenton and the supplemented Theodotion text both end at verse 42. The Old Greek file 58 starts with different material at 1:1. Similar labels between these witnesses do not establish boundary alignment. |

For the pilot, use Brenton as a second comparison only after checking the wording and boundaries at the specific source group. Record an unavailable comparison when the boundary or witness cannot be verified. This audit does not extend the Catholic crosswalk or establish complete verse coverage of the Swete digitization.
