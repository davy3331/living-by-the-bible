# Translation pilot (P1) report

**Status (2026-12-09, round 7):** all 409 pilot source groups have a project translation record. Every record has `review_status` `in review`. The final independent review of each batch and the round-trip test are **not done yet**. They are open because the planned reviewer (a fresh Codex session) ran out of credits and the substitute reviewer (agy) could not sign in. This report contains only measured numbers. Section 5 marks the projections.

## 1. Scope

The pilot list (`data/curated/translation/pilot.json`) has the source groups that the curated topic passages and their context verses use: 409 groups (336 SBLGNT, 66 TAHOT, 7 Swete Exodus 21). The plan estimated about 600 verses before the list was measured.

| Batch | Books | Groups |
|---|---|---|
| B1 | Matthew, Mark | 101 |
| B2 | Luke, John, Acts, Romans | 100 |
| B3 | 1 Corinthians, Galatians, Ephesians, Philippians, Colossians, 2 Thessalonians, 1 Timothy, 2 Timothy, James | 135 |
| B4 | TAHOT (Exodus, Leviticus, Numbers, Deuteronomy, Psalms, Proverbs) and Swete Exodus 21 | 73 |

## 2. Workflow that was run

1. A Codex session translated each batch. It saved all drafts before it opened a reference edition. Then it compared the drafts with two gated references (WEB Catholic and BSB; WEB Catholic and Brenton for Swete) and wrote the records.
2. A fresh Codex session reviewed each batch against the original text.
3. Another Codex session fixed the findings. It applied each finding as a general rule to the whole batch.

| Batch | Review rounds completed | MAJOR findings per round | Final review |
|---|---|---|---|
| B1 | 2 | 29, then 19 | round 3 not run |
| B2 | 1 | 28 | round 2 not run |
| B3 | 1 | 38 | round 2 not run |
| B4 | 1 | 24 | round 2 not run |

The B1 reviews added general rules to `docs/translation-style.md`: discourse connectors, square brackets for supplied words, no supplied tense, notes for masculine generic forms, notes for glossary alternatives, explicit numerals and appositions, and fixed expressions with the interpretation in a note. B2 to B4 were fixed after these rules were added.

Independence: the drafts were saved before the comparison. The copy check (an identical verse longer than eight words) passes for all records. Similarity of a faithful literal rendering to a literal reference (BSB) is not by itself a defect (contract decision, round 7).

## 3. Result

- Records: 409, all `in review`. `check-data` passes, including original hashes, divine-name forms, and the copy check against the three reference editions.
- Notes: 235 `generic person`, 155 `term exception`, 109 `original image`, 79 `textual uncertainty`, 12 `hard reading`, 12 `unit or name`, 7 `reference coverage`.
- Glossary: 883 entries; 450 are `draft`. A draft entry loses its draft status only after the batch review passes.
- Name list: 27 names, one English spelling each (`data/curated/translation/names.json`).
- The reading shows the translation with the label `AI INFERENCE`, the license, and the review status.

## 4. Measured cost

Source: the Codex session logs (`turn.completed` usage) of the 14 sessions that finished: 4 translation, 5 review, 5 fix. Session time is the wall time of each session. Sessions ran in parallel, so the elapsed time was shorter. The four final reviews stopped without usage data and are not included.

| Work | Sessions | Session minutes | Input tokens | Of which cached | Output tokens | Reasoning tokens (as reported) |
|---|---|---|---|---|---|---|
| Translation | 4 | 46.3 | 14,202,438 | 13,864,064 | 107,955 | 18,242 |
| Review | 5 | 24.9 | 5,439,012 | 5,034,112 | 65,008 | 36,179 |
| Fix | 5 | 56.6 | 22,650,955 | 22,063,360 | 161,099 | 47,501 |
| **Total** | 14 | 127.8 | 42,292,405 | 40,961,536 | 334,062 | 101,922 |
| **Per verse (409)** | | 0.31 | 103,404 | 100,150 | 817 | 249 |

About 97 % of the input tokens are cached input: each tool call sends the session context again. Codex reports reasoning tokens in a separate field. This report does not verify whether they are part of the output count.

## 5. What the numbers mean for P2 and P3 (projection, not a measurement)

Linear projection with the measured per-verse numbers. The projection includes one review and one fix cycle per verse, as in this pilot. It does not include the missing final review, the human sample check, or the round-trip test.

| Phase | Verses | Input tokens | Output tokens | Session hours |
|---|---|---|---|---|
| P2 New Testament | 7,939 | about 0.82 billion (about 0.80 billion cached) | about 6.5 million | about 41 |
| P3 Old Testament and deuterocanon | about 27,800 | about 2.9 billion (about 2.8 billion cached) | about 23 million | about 143 |

The plan (section 3) estimated 10-15 million tokens for P2. That estimate did not count the repeated context of the tool calls. The output tokens of the projection (about 6.5 million) are in the same order as the old estimate. The input tokens are about 50 times higher. The projected session time for P2 (about 41 hours) is about two times the old estimate (15-25 agent hours).

Quality signal: the first review of each batch found 24 to 38 MAJOR problems per 100 verses. Most were rule problems (supplied words without brackets, missing notes, dropped connectors). Some were meaning problems (for example a lost preposition or a changed subject). A single translation pass is not enough. The review and fix cycle is necessary and costs more than the translation itself.

## 6. Open items

1. Final independent review of B1 (round 3) and of B2, B3, B4 (round 2) by a fresh Codex session. After a PASS: set the records to `reviewed` and remove the draft status of the glossary entries that the review checked.
2. Round-trip test: English to Chinese and to Spanish and back, in separate sessions that do not see the original English, then a meaning comparison per verse. The prompts are ready (`.mal/T-mvp/S14/RT/`). It needs sessions that are independent of the translator.
3. The owner decides P2 and P3 with sections 4 and 5.
