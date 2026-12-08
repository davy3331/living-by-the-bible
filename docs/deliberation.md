# Deliberation pipeline (offline mode)

The `ask` command runs a deterministic pipeline offline. A socket guard blocks connections during retrieval and deliberation. An optional external summary can be requested after the offline pipeline finishes.

## Steps

| Step | What the code does | Module |
|---|---|---|
| 0. Safety triage | Checks for urgent phrases immediately after reading the case, before corpus or provider setup. An urgent match returns the safety result in text or JSON. `--i-am-safe` allows analysis. | `safety.py` |
| 1. Facts and intentions | Finds topics (curated English index), named passages using the same reference grammar as `lookup`, people affected, constraints, the proposed action, stated intentions, and questions whose answers could change the analysis. | `deliberation/` |
| 2. Competing duties | Lists curated duty conflicts whose topics are all present. | `data/curated/deliberation-rules.json` |
| 3. Evidence | Retrieves named passages and topic passages with context verses, all source witnesses, provenance, alignment status, textual-variant records, and catalog doctrine. | `retrieval.py`, `doctrine.py` |
| 4. Moral act | Object, intention, and circumstances (CCC 1750–1756). | `deliberation/` |
| 5. Adversarial check | Counter-passages, curated counter-considerations, and an interpretive-framework disclosure. | `deliberation/` |
| 6. Options | Options with benefits and costs, a check against the curated direct-rule list, a recommendation, and professional referrals. When the case identifies a job offer that involves moving away and a relative who needs care, the options compare the job decision with the care arrangements. | `deliberation/` |
| 7. Verification | Every structured claim is checked by `verify.verify_claim`. The evidence audit records any claims removed and lists the cited verse references, their full SHA-256 content hashes, and the full source revisions. | `verify.py`, `render.py` |

## Labels

| Label | Meaning in this project |
|---|---|
| SCRIPTURE | Original-language text retrieved from the local corpus, with provenance and hash. |
| CATHOLIC DOCTRINE | A project-written summary of an official paragraph that is in the audited catalog, with the official URL. |
| SCHOLARLY INTERPRETATION | A cited scholarly summary (for example the textual-variant record). |
| AI INFERENCE | Text produced by this software: rule-based analysis, reading aids, options, the recommendation, and any model-written summary. |
| UNCERTAINTY | A gap, a limit, or a question that the sources do not settle. |

## Reading aids

The corpus has no English Bible. For English readers the output gives (a) STEPBible word-level English glosses for TAHOT passages and (b) short project summaries in `data/curated/passage-notes.json`. The summaries were written by Claude Code (an AI) in round 1 and are labeled `AI INFERENCE`. They are reading aids, not translations.

The SBLGNT text contains its own variant signs (for example `⸀` and `⸂ ⸃`). They mark places where the SBLGNT apparatus records a different reading. This project does not import that apparatus.

## Optional external provider

`--provider anthropic --allow-external` sends the case text and the verified claims with their IDs to the Anthropic API. The tool finishes offline deliberation and prints a data-transmission notice before the call. It needs `pip install anthropic` and credentials (`ant auth login`, or set `ANTHROPIC_API_KEY`).

The model must refer to evidence only by existing claim IDs in square brackets, such as `[C3]`. Its instructions prohibit Bible references, book or document names, chapter, verse or paragraph numbers, and statements about what a source says. The tool rejects unknown claim IDs, IDs outside square brackets, canon book names and abbreviations, restricted source terms, and numeric patterns that could be references. The check can reject ordinary words that also serve as book aliases. The audit records a rejection in `model_summary_removed_reason`.

The tool labels a displayed summary `AI INFERENCE`. The format check cannot establish that the summary is faithful to the sources. The text output identifies the verified claims by ID and tells the reader that they take precedence over the model summary. Tests use simulated provider responses.

## Known limits

- Topic matching uses keywords. It can miss a relevant topic or match a weakly related one.
- Safety triage is phrase-based. It can produce false positives (for example "he hit me with a lawsuit") and can miss indirect expressions of danger.
- Rules, options, and reading aids use curated text and limited fact matching. The direct-rule list covers selected acts. A direct rule can exist even when the list has no match.
- Relocation options name a relative when the text identifies that person as needing care. If the care need cannot be assigned to one person with confidence, the options use a general description.
