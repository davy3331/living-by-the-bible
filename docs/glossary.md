# Glossary

Use these terms with the same meaning in code, documentation, and translations.

| Term | Meaning in this project |
|---|---|
| Authority label | One of five labels on every claim: `SCRIPTURE`, `CATHOLIC DOCTRINE`, `SCHOLARLY INTERPRETATION`, `AI INFERENCE`, `UNCERTAINTY`. |
| Claim | One statement in an answer, with one authority label and zero or more citations. |
| Citation | A structured pointer to local evidence: a verse row (with hash), a catalog doctrine entry, or a textual-variant record section. |
| Verification | The check by `verify_claim` that every citation matches local evidence exactly and that the label is supported. |
| Canon map | The list of the 73 books of the Catholic canon with names, order, chapter counts, and source codes (`data/canon/catholic.json`). |
| Catholic numbering | Chapter and verse numbers of the Nova Vulgata, used as the reference system. |
| Source numbering | The chapter and verse labels used inside one source file (TAHOT, SBLGNT, Swete). |
| Crosswalk | The mapping between source numbering and Catholic numbering. |
| `numbering_mapped` | A rule-based number mapping. Verse boundaries were not checked. |
| `boundary_verified` | A mapping whose verse boundaries were checked against evidence. |
| `boundary_differs` | A known case where the verse boundaries of the source and the Catholic numbering differ. |
| Coverage matrix | The machine-readable per-book report of available text, gaps, sources, and licenses (`docs/coverage-matrix.json`). |
| Witness | One source text of a passage (for example the Hebrew TAHOT text and the Greek Swete text of the same verse). |
| Context verses | Verses before and after a cited passage, retrieved to avoid isolated proof-texts. |
| Counter-passage | A passage that limits, balances, or challenges the main passages for a topic. |
| Reading aid | A short project-written English summary of a passage. It is labeled `AI INFERENCE` and is not a translation. |
| Doctrine catalog | Curated references to official Catholic paragraphs with project summaries (`data/curated/doctrine.json`). |
| Direct rule | A catalog teaching that directly addresses the specific act named in the case (for example revenge). |
| Textual authenticity | What the manuscript evidence supports. |
| Canonical status | Whether the Catholic Church receives a text as Scripture. |
| Doctrinal authority | The authority of a text or teaching within Catholic doctrine. |
| Offline mode | The default deterministic mode. It uses no language model and no network. |
| External provider | An optional language-model service. It is used only with `--allow-external`. |
| Safety triage | The first step. It detects descriptions of immediate danger and shows emergency guidance before any analysis. |

## Translation terms

The [translation glossary](../data/curated/translation/glossary.json) gives English defaults, conditions for alternatives, and source examples for domain terms in the curated passages and the fixed core vocabulary. It gives the base Strong numbers where TAHOT supplies them. A `draft` entry needs review before use in a reviewed translation. See the [translation style guide](translation-style.md).

The glossary audit resolves the primary and counter references in `data/curated/topics.json` against the pinned corpus at context zero. It includes all 61 distinct reference strings and the source groups selected by those references. For TAHOT, the audit joins the stored word references and text types to the checksum-verified word files. It checks each observed base Strong number against the glossary or [common defaults](../data/curated/translation/tahot-common-defaults.json). The common list records ordinary words, names, and grammatical words with a direct default in these passages. TAHOT codes at H9000 and above are grammar or typography tags and are outside lexical coverage. The test lists an unclassified number with its source labels.

For Greek, the coverage review reads each stored SBLGNT and Swete group selected by those same references. The manually selected lemma-to-form list is in each Greek entry's `source_forms` field. The review records words that carry a moral, legal, relational, or theological sense, such as terms for civil authority in Romans 13, household duties in 1 Timothy 5, Jesus' legal and moral instruction in Matthew 5 and 18, and the legal distinction in Swete Exodus 21. Common words used with an obvious meaning, such as ordinary motion, counting, and body-part terms, can use that meaning without a separate entry. Review new passage forms and any new sense of an existing term before adding a passage to the pilot.

Corpus evidence tests check each example. Hebrew examples must contain the listed Strong number or all of the numbers for a compound in adjacent words within one stored group. Where TAHOT supplies a headword, the glossary lemma must match it. The test reads the expanded tag for the exact disambiguated Strong number on the same word. An example without an exact expanded headword cannot verify the lemma. The test ignores cantillation and meteg and keeps vowel pointing. Greek examples declare reviewed inflected words or phrases as `source_forms`, keyed by the exact example reference. Every declared form must occur in that reference. Matching uses whole words, collapses case and diacritics, and keeps the iota subscript as iota. The test checks the declared forms against text. Morphological judgments in the form list are made by hand. An example prefix of `Swete` selects that source. Other Greek examples use SBLGNT, including its bracketed passage at John 7:53–8:11.
