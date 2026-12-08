# Agent feedback on the Master Implementation Prompt (round 1, 2026-12-08)

The project owner asked Claude Code, Codex, and Antigravity (`agy`) to give feedback and optimizations instead of strictly following the ChatGPT-drafted brief. Each agent answered independently, from the same question and the same two documents. Raw answers are kept in `.mal/T-mvp/feedback/` (not published).

- Codex: `gpt-6.2-sol` (medium), session `01a25406-d9be-7e53-9a8d-78d564e90f4d`.
- agy: `gemini-4-neon-medium`, conversation `a11cfd16-d07b-4e1b-8908-6f15d599f535`.
- Claude Code: Opus 5.5 (the coordinating session), written before reading the other two answers.

## Points of agreement (all three agents)

| # | Topic | Finding | Adopted change |
|---|---|---|---|
| 1 | Licenses | GitHub metadata differs from the brief. STEPBible has no repository-level license (the CC BY 4.0 notice is in README and file headers). lxx-swete reports MIT, which covers code; its README assigns CC BY-SA 4.0 to the Greek text. | Verify rights per file. Pin by commit SHA and SHA-256 in `sources.lock.json`. Do not commit raw corpora or a populated database. Record share-alike duties. |
| 2 | SBLGNT version | No git tags exist. The README documents v1.2. | Pin an audited commit. Record the commit evidence for "v1.2". |
| 3 | Repository size | STEPBible-Data is about 750 MB. | Fetch only the required TAHOT files at a pinned commit. |
| 4 | English reading layer | The corpus is Hebrew/Aramaic/Greek. English dilemmas cannot be matched by FTS over Greek/Hebrew alone. | Add a curated English topic index (topic -> passages, counter-passages, doctrine). Use licensed word glosses that sources contain. Label project-written English summaries. A full English Bible is an **open owner decision**. |
| 5 | Doctrine rights | vatican.va texts are copyrighted. | Curated doctrine catalog: document, paragraph, URL, topic tags, project-written summary checked against the paragraph, optional very short quotation. No bulk scraping. |
| 6 | Safety | The brief has no acute-crisis rule. | Deterministic safety triage before deliberation (self-harm, abuse, immediate danger) that gives emergency and professional-help guidance first. |
| 7 | Offline mode | A mock provider is not useful. | The offline deterministic path is a complete product path: topic matching, retrieval with context, rule-based object/intention/circumstances worksheet, counter-evidence, conditional options, evidence audit. The model provider is optional and opt-in. |
| 8 | Tests | String matching invites hard-coding. | Property tests on structured output: references resolve, hashes match, labels valid, context present, counter-evidence present, disclosures present, zero network calls offline. Add paraphrased and changed-fact variants of A–E. |
| 9 | Staging | Phase 3 of the brief is too large to review. | Five stages (see `.mal` contract; summarized in the north star). |
| 10 | Crosswalk scope | A verified 73-book verse crosswalk is a large scholarly task. | Full 73-book canon registry and per-book coverage matrix in MVP. Verified verse crosswalk first for Psalms, Esther, Daniel, Baruch 6 / Letter of Jeremiah, Malachi/Joel numbering, and scenario books. Other mappings are labeled `unverified`. |

## Points with different recommendations

| Topic | Codex | agy | Claude Code | Decision for round 1 |
|---|---|---|---|---|
| Label for inferences | Rename `AI INFERENCE` to `APPLICATION INFERENCE`, because deterministic rules are not "AI". | Keep five labels; mark `AI INFERENCE` unused in offline mode. Normalize `OFFICIAL CATHOLIC TEACHING` to `CATHOLIC DOCTRINE`. | Keep owner's labels. | Keep the owner's five labels. Define `AI INFERENCE` as "an inference produced by this software, by rules or by a model". Record the rename as a proposal for the owner. |
| Modules | 4 modules | 6 modules, two databases | — | Small package with clear modules; private history in a separate SQLite file from the corpus. |
| Owner gate after source audit | — | Owner approves license resolutions before import | — | No blocking gate if the verified licenses match the brief (CC BY 4.0, CC BY-SA 4.0). Stop only if a license blocks local indexing. |

## Additional Claude Code points

- Scenario E needs a concrete case where neither Scripture nor the Catechism gives a direct rule.
- History is opt-in and deletable. External provider is disabled by default and prints a data-transmission notice when enabled.
- Add `docs/glossary.md` to keep terms consistent for translation.

## Open decisions for the project owner

1. Should the MVP add a full open-license English Bible (for example the World English Bible, Catholic edition, public domain) as a reading and search aid? Round 1 does not add it.
2. Should the label `AI INFERENCE` be renamed to `APPLICATION INFERENCE`?
3. Project license: round 1 uses MIT for code and CC BY 4.0 for project-written documentation; third-party data keeps its own license.
