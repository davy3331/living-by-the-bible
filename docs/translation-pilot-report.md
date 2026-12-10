# Translation pilot (P1) report

**Status (2026-12-10, round 8):** all 409 pilot source groups have a project translation record with `review_status` `reviewed`. Each batch passed a final independent review by fresh agy sessions (B4 directly; B1, B2 and B3 after one fix round and a focused fix review). The round-trip test is done (section 6). From round 8 the owner decided that Codex is not used: Claude Code leads development and agy reviews. This report contains only measured numbers. Section 5 marks the projections.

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
| B1 | 2 | 29, then 19 | round 3 (agy): FAIL, 1 MAJOR; fixed; fix review PASS |
| B2 | 1 | 28 | round 2 (agy): FAIL, 6 MAJOR; fixed; fix review PASS |
| B3 | 1 | 38 | round 2 (agy): FAIL, 10 MAJOR; fixed; fix review PASS |
| B4 | 1 | 24 | round 2 (agy): PASS, 0 MAJOR |

Final review (round 8): 11 fresh agy sessions (gemini-4-neon-medium, text review without tools) checked the batches in parts of 35-48 records. Each part held the original text, the first draft, the final English, the notes, the glossary entries for the verses of the part, and the previous review and fix report. Claude Code checked each MAJOR finding against the stored original before the fix. The 17 MAJOR findings were: 9 supplied words without square brackets, 2 wording changes that the original does not support (John 8:9 "standing"; 1 Timothy 4:10 dropped γάρ), 3 glossary departures without a listed alternative, 3 `hard reading` notes without a named edition, and 4 glossary entries (προσποιέομαι and ἀδύνατος defaults, the λόγος "account" condition, a misaccented duplicate σέμνος). Claude Code applied the fixes and four note corrections. A fresh agy session checked the fix diff: PASS (`.mal/T-mvp/S14/final/`).

The B1 reviews added general rules to `docs/translation-style.md`: discourse connectors, square brackets for supplied words, no supplied tense, notes for masculine generic forms, notes for glossary alternatives, explicit numerals and appositions, and fixed expressions with the interpretation in a note. B2 to B4 were fixed after these rules were added.

Independence: the drafts were saved before the comparison. The copy check (an identical verse longer than eight words) passes for all records. Similarity of a faithful literal rendering to a literal reference (BSB) is not by itself a defect (contract decision, round 7).

## 3. Result

- Records: 409, all `reviewed`. `check-data` passes, including original hashes, divine-name forms, and the copy check against the three reference editions.
- Notes: 235 `generic person`, 155 `term exception`, 109 `original image`, 79 `textual uncertainty`, 9 `hard reading`, 12 `unit or name`, 7 `reference coverage`.
- Glossary: 882 entries (one duplicate removed); 25 are `draft`. The final reviews checked the 424 draft entries whose examples name a pilot verse; these lost the draft status. The other 25 draft entries name only verse ranges or verses outside the pilot, so no review checked them.
- Name list: 27 names, one English spelling each (`data/curated/translation/names.json`).
- The reading shows the translation with the label `AI INFERENCE`, the license, and the review status.

## 4. Measured cost

Source (round 7): the Codex session logs (`turn.completed` usage) of the 14 sessions that finished: 4 translation, 5 review, 5 fix. Session time is the wall time of each session. Sessions ran in parallel, so the elapsed time was shorter. The four final reviews stopped without usage data and are not included.

| Work | Sessions | Session minutes | Input tokens | Of which cached | Output tokens | Reasoning tokens (as reported) |
|---|---|---|---|---|---|---|
| Translation | 4 | 46.3 | 14,202,438 | 13,864,064 | 107,955 | 18,242 |
| Review | 5 | 24.9 | 5,439,012 | 5,034,112 | 65,008 | 36,179 |
| Fix | 5 | 56.6 | 22,650,955 | 22,063,360 | 161,099 | 47,501 |
| **Total** | 14 | 127.8 | 42,292,405 | 40,961,536 | 334,062 | 101,922 |
| **Per verse (409)** | | 0.31 | 103,404 | 100,150 | 817 | 249 |

Round 8 (agy, text review without tools; usage as reported by agy, not comparable one to one with the Codex numbers because agy received compact evidence instead of reading files):

| Work | Calls | Session minutes | Input tokens | Output tokens (as reported) | Of which thinking tokens |
|---|---|---|---|---|---|
| Final review and fix review | 12 | 19.7 | 359,623 | 194,097 | 187,864 |
| Round-trip test (2 languages) | 24 | 32.6 | 336,512 | 336,838 | 204,944 |

The fixes after the final review were made by Claude Code; their token use is not recorded.

About 97 % of the input tokens are cached input: each tool call sends the session context again. Codex reports reasoning tokens in a separate field. This report does not verify whether they are part of the output count.

## 5. What the numbers mean for P2 and P3 (projection, not a measurement)

Linear projection with the measured per-verse numbers. The projection includes one review and one fix cycle per verse, as in this pilot. It does not include the final review and the round-trip test of round 8 (section 4, second table) or a human sample check.

| Phase | Verses | Input tokens | Output tokens | Session hours |
|---|---|---|---|---|
| P2 New Testament | 7,939 | about 0.82 billion (about 0.80 billion cached) | about 6.5 million | about 41 |
| P3 Old Testament and deuterocanon | about 27,800 | about 2.9 billion (about 2.8 billion cached) | about 23 million | about 143 |

The plan (section 3) estimated 10-15 million tokens for P2. That estimate did not count the repeated context of the tool calls. The output tokens of the projection (about 6.5 million) are in the same order as the old estimate. The input tokens are about 50 times higher. The projected session time for P2 (about 41 hours) is about two times the old estimate (15-25 agent hours).

Quality signal: the first review of each batch found 24 to 38 MAJOR problems per 100 verses. Most were rule problems (supplied words without brackets, missing notes, dropped connectors). Some were meaning problems (for example a lost preposition or a changed subject). A single translation pass is not enough. The review and fix cycle is necessary and costs more than the translation itself.

## 6. Round-trip test

Method: the final English of all 409 records went to Chinese and to Spanish in fresh agy sessions (4 parts per language). Other fresh sessions translated the Chinese and the Spanish back to English without seeing the original English. A third set of sessions compared each back-translation with the original English per verse: `same` (only wording differs), `minor` (a lost nuance, connector, or image), or `changed` (a different actor, object, negation, tense, number, or added or lost content). Evidence: `.mal/T-mvp/S14/RT/run8-zh/`, `run8-es/` (all 24 calls SUCCESS; all 409 IDs present in each comparison).

| Language | same | minor | changed |
|---|---|---|---|
| Chinese | 218 (53 %) | 175 (43 %) | 16 (3.9 %) |
| Spanish | 345 (84 %) | 54 (13 %) | 10 (2.4 %) |

Causes of `minor` and `changed` (Chinese / Spanish): term 59 / 29, connector 64 / 1, addition 22 / 3, image or metaphor 20 / 8, grammar or tense 17 / 16, omission 6 / 4, pronoun or referent 2 / 3, other 1 / 0.

Claude Code checked samples of the `changed` items against the original (Swete Exodus 21:26-27, 1 Corinthians 13:5, 10:22, 2 Thessalonians 3:10, Matthew 5:22, 18:28). In each sample the English agrees with the original; the change came from the step through the other language. The test shows English terms that lose meaning in translation: "liable to" (Matthew 5:21-22, read as "guilty"), "fellow slave" (Matthew 18:28-33, read as "companion" in Chinese), "testing" (Matthew 6:13, read as "temptation"), "bruise" (Exodus 21:25), "revelries" (Galatians 5:21). Connectors are the main loss through Chinese. These are candidates for glossary notes in a later round; no record was changed because of the round-trip test.

## 7. Open items

1. Decided (round 9): the owner approved P2 and P3. Claude Code translates and agy reviews. The cost with this setup and the estimate in 5-hour windows are in [the plan, section 7](english-translation-plan.md).
2. Optional: review the term candidates from section 6 and add glossary notes where a plainer English term keeps the meaning of the original.
