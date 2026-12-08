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
