# Deliberation pipeline (offline mode)

The `ask` command runs a deterministic pipeline. It does not need a language model, and it makes no network connection (a guard blocks sockets while the analysis runs).

## Steps

| Step | What the code does | Module |
|---|---|---|
| 0. Safety triage | Phrase matching for self-harm, violence or abuse, and medical emergencies. If found, only a safety notice is printed. `--i-am-safe` shows the analysis after the notice. | `safety.py` |
| 1. Facts and intentions | Finds topics (curated English index), named passages, people affected, constraints, the proposed action, stated intentions, and questions whose answers could change the analysis. | `deliberation/` |
| 2. Competing duties | Lists curated duty conflicts whose topics are all present. | `data/curated/deliberation-rules.json` |
| 3. Evidence | Retrieves named passages and topic passages with context verses, all source witnesses, provenance, alignment status, textual-variant records, and catalog doctrine. | `retrieval.py`, `doctrine.py` |
| 4. Moral act | Object, intention, and circumstances (CCC 1750–1756). | `deliberation/` |
| 5. Adversarial check | Counter-passages, curated counter-considerations, and an interpretive-framework disclosure. | `deliberation/` |
| 6. Options | Curated options with benefits and costs, a direct-rule check, a non-coercive recommendation with one practical next step, and professional referrals. | `deliberation/` |
| 7. Verification | Every claim is checked by `verify.verify_claim`. Failing claims are removed and listed in the evidence audit. | `verify.py` |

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

`--provider anthropic --allow-external` sends the case text and the verified claims to the Anthropic API and adds a short model-written summary labeled `AI INFERENCE` without citations. It needs `pip install anthropic` and credentials (`ant auth login`, or set `ANTHROPIC_API_KEY`). A data-transmission notice is printed first. This path is not exercised against the live API by the test suite.

## Known limits

- Topic matching uses keywords. It can miss a relevant topic or match a weakly related one.
- Safety triage is phrase-based. It can produce false positives (for example "he hit me with a lawsuit") and can miss indirect expressions of danger.
- Rules, options, and reading aids are curated text, not the result of reasoning about each case.
