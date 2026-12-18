# Plan and workload estimate: a project English translation (round 5)

**P0 status (2026-12-09).** Style, glossary, record format, reference-edition gate and offline checks are implemented. The glossary has 457 entries for the fixed core and curated passages, including the round-two corpus-word audit. The production record set is empty. P1 is pending.

**P1 status (2026-12-10, round 8).** All 409 pilot source groups have a `reviewed` record; each batch passed a final independent review. The round-trip test is done: meaning changed in 3.9 % of verses through Chinese and 2.4 % through Spanish. The reading shows the project translation. Measured cost: about 103,000 input tokens (97 % cached), 817 output tokens, and 0.31 session-minutes per verse for translation, review, and fix. See the [pilot report](translation-pilot-report.md). The estimates in section 3 were made before this measurement.

**P2 status (2026-12-10, round 9).** P2 and P3 are approved by the owner. Claude Code translates and agy reviews (Codex is not used, north star version 1.8). Batches P2-01 (Philemon, Jude, 2 John, 3 John, Titus; 124 groups) and P2-02 (2 Peter, 1 Thessalonians; 150 groups) are `reviewed`: each passed an agy review after one fix round and a fresh agy fix review. New Testament records: 610 of 7,939 SBLGNT groups (336 from the pilot, 274 from P2). Section 7 gives the measured cost and the estimate in 5-hour quota windows.

**Status:** P0 and P1 approved by the owner (round 6, 2026-12-09). P2 and P3 approved by the owner (round 9, 2026-12-10).
**Anchor:** `bible-north-star.md` version 1.6, section 5 ("English reading layer"), NS-1, NS-2, NS-3, NS-8, section 8 (language standard).

## 1. Owner direction (2026-12-09)

- Do not import an existing English Bible. The project uses the Hebrew Old Testament and the Greek New Testament because they are the earliest available texts.
- If the workload is not large, an AI agent translates the text itself. It may consult authoritative English editions as references.
- When the ancient-language text and an English edition do not agree, the ancient-language text takes precedence.
- The English follows the controlled-language rule: simple, direct, unambiguous; no idioms, metaphors, or slang added by the translator; technical terms kept accurate and consistent.
- Final goal: people can query the system in other languages.

## 2. Size of the work (measured from the local corpus, 2026-12-09)

| Part | Source in the fixed corpus | Verse rows |
|---|---|---|
| Old Testament, Hebrew/Aramaic (39 books) | TAHOT | 23,272 |
| New Testament, Greek (27 books) | SBLGNT | 7,939 |
| Deuterocanonical books (Tobit, Judith, 1-2 Maccabees, Wisdom, Sirach, Baruch) | Swete | 4,064 |
| Greek additions to Esther and Daniel | Swete | about 490 source rows (the exact verse count depends on the crosswalk) |
| **Total for the 73-book canon** | | **about 35,800 verse rows** |

This is about 0.8 to 0.9 million English words, the size of a complete Catholic Bible.

What helps: TAHOT already contains English word glosses for every Hebrew word (CC BY 4.0). They anchor the Old Testament translation to the Hebrew text. SBLGNT and Swete in the local database have no word glosses.

## 3. Estimate

The estimate counts one translation pass and one independent review pass per chapter, with a fix pass for the findings. A chapter is the unit of work (about 1,330 chapters including the deuterocanon).

| Phase | Scope | Verses | Agent work (estimate) | Size |
|---|---|---|---|---|
| P0. Rules and schema | Style guide, term glossary (about 300-500 fixed terms: divine names, covenant words, units, money, offices), reference-edition gate, database table and provenance, `check-data` rules | 0 | 1 stage, 1-2 review rounds | Small |
| P1. Pilot | The 59 curated passages and their context verses, which the reading shows today | about 600 | 1 stage; round-trip test (English to another language and back) to measure meaning loss | Small |
| P2. New Testament | SBLGNT | 7,939 | about 260 chapters; about 15-25 agent-hours; about 10-15 million model tokens | Medium |
| P3. Old Testament and deuterocanon | TAHOT and Swete | about 27,800 | about 1,070 chapters; about 50-90 agent-hours; about 35-50 million model tokens | Large |
| Owner or human sample check | Random sample per book (for example 2-5 %) | about 700-1,800 | Human time; cannot be replaced by an agent | Medium |

All numbers in this table except the verse counts are estimates, not measurements. The P1 pilot gives the first measured cost per verse; the P2 and P3 numbers must be corrected after P1.

**Conclusion.** The complete translation is **not a small workload**. P0 and P1 are small and give direct value to the reading (the passages that users see get a real translation instead of a summary). P2 is medium. P3 is large. The recommendation is to approve P0 and P1 now, then decide P2 and P3 with the measured pilot numbers.

## 4. How the principles apply

1. **Ancient text first.** Each English verse is made from the locally stored original verse (same row, same content hash). The record keeps the source ID, revision, and content hash of the original verse (NS-2). An English edition never changes the meaning of the original. If the translator follows an English edition for a hard reading, the translation note says so.
2. **Reference editions.** Only editions with verified reuse rights may be stored or sent to an agent as files (for example public-domain editions such as the Douay-Rheims Challoner revision, the American Standard Version, or the World English Bible; each must pass the license gate, NS-8). Copyrighted editions (for example NABRE, RSV-2CE, NRSV) are not copied into the repository or into prompts. The translation must not copy the wording of any copyrighted edition.
3. **Controlled English and the metaphors of the text.** The rule "no metaphors" applies to the translator's own words. Metaphors that are in the original text are content and are kept (for example "The LORD is my shepherd" stays a shepherd image). When a literal image is not clear, the translation keeps it and a separate note, labeled `AI INFERENCE`, gives the plain meaning. This keeps the translation faithful and still easy to translate by machine.
4. **Consistent terms.** One key term in the original gets one English term where the context allows it, recorded in the term glossary (`docs/glossary.md` or a new data file). Exceptions are recorded with the reason.
5. **Labels.** The project translation is AI-made. It is labeled `AI INFERENCE` with the kind "project translation", not `SCRIPTURE`. The `SCRIPTURE` label stays on the original-language text (NS-3). This keeps the current rule that the original language is the cited evidence.
6. **Licenses of the result.** A translation made from the Swete digital text is an adaptation of CC BY-SA 4.0 data, so the deuterocanon translation must be shared under CC BY-SA 4.0. Translations made from TAHOT and SBLGNT need attribution (CC BY 4.0). The project-written English can be CC BY-SA 4.0 as one license for all parts. This is a license decision with public effect, so it needs owner approval (NS-8).
7. **Other languages.** A consistent, plain English translation helps machine translation of the reading output. For questions in other languages, a separate small step is still needed: the question is translated to English (locally or by an opt-in model), and the output can be translated back. The translation layer alone does not make a non-English question match the index.

## 5. Decisions (round 6, 2026-12-09)

1. **Phases.** P0 and P1 are approved (owner). P2 and P3 are decided after the measured P1 cost (owner).
2. **License.** The project translation is licensed CC BY-SA 4.0 for all parts (owner). Attribution to TAHOT (CC BY 4.0), SBLGNT (CC BY 4.0), and Swete (CC BY-SA 4.0) is kept.
3. **Divine name.** Follow the convention of English Bible translations (owner). The term glossary fixes the forms, for example YHWH = "the LORD"; Adonai YHWH = "the Lord GOD"; Adonai = "the Lord"; Elohim (for the God of Israel) = "God". The glossary decides; a reference edition never overrides it.
4. **Reference editions.** The owner asked Claude Code, Codex, and Antigravity (agy) to decide together. The three agents gave independent answers first, then confirmed a common proposal (record: `.mal/T-mvp/R6/ref-editions/`, not published). Result:
   - Reference set: **World English Bible, Catholic edition** (eBible.org `eng-web-c`, public domain, uses "LORD", 73 books in Catholic order, includes the Greek parts of Esther and Daniel) for all books; **Berean Standard Bible** (CC0 1.0 since 2023-04-30) for the Hebrew/Aramaic Old Testament and the Greek New Testament; **Brenton English Septuagint** (1851, public domain, eBible.org `eng-Brenton`) for the deuterocanon and the Greek additions (the Swete parts).
   - Each verse is compared with two references where both cover it: Old and New Testament = WEB Catholic + BSB; Swete parts = WEB Catholic + Brenton. Where only one reference covers a passage (or Brenton does not align with Swete), one reference is allowed and the record says so. (Codex amendment, accepted by Claude Code.)
   - Not in the set: WEB Classic and WEB British (same family; Classic uses "Yahweh"), American Standard Version ("Jehovah", 66 books), Young's Literal Translation, King James Version (Crown rights in the United Kingdom), all copyrighted editions. Douay-Rheims (Challoner) is not in the set now. It can be proposed later only to explain Catholic terms, after an exact digital file passes the license gate, and never to decide a reading (its base is the Latin Vulgate).
   - Before the license gate: verify from the downloaded files the YHWH form and book list of BSB and the book list and verse alignment of Brenton.
   - "World English Bible" is a trademark. The project translation never uses that name.
   - Reference files stay in `data/raw/` (not committed), are pinned in `sources.lock.json` with role `reference`, URL, download date, and SHA-256, and are never shown to the user as Scripture.
5. **Workflow rules.** (a) Draft each verse from the original text (TAHOT word glosses allowed) without the references. (b) Then compare with the references. (c) Change the draft only when the original supports the change. (d) When a reference decided a hard reading, write a translation note that names the reference and the reason. (e) An automated check flags a project verse that is identical to a reference verse and is longer than 8 words.

## 6. Owner decision on generic persons (round 7)

- Wording for generic persons: **literal** (owner, 2026-12-09). The translation keeps the grammatical form of the original (for example "brothers", "man") and does not use inclusive wording (for example "brothers and sisters", "person") as a replacement. A `generic person` translation note marks each place where the original refers to all people. Rules: `docs/translation-style.md`.

## 7. P2 and P3 with Claude Code: measured cost and estimate (round 9)

Workflow per batch: Claude Code drafts from the original and saves the drafts, then generates the reference text (WEB Catholic and BSB) and compares; it adds glossary entries and names; `check-data` must pass; two to three fresh agy sessions review the batch in parts; Claude Code checks each finding against the original and fixes it; a fresh agy session checks the fixes.

Measured in the round-9 Claude Code session (usage fields of the session log; one session, model claude-opus-5-5):

| Work | Groups | Output tokens | Cache-read input tokens | Cache-write input tokens |
| --- | --- | --- | --- | --- |
| P2-02 (drafts, comparison, glossary, records, fixes after the review) | 150 | about 42,000 | about 4.0 million | about 90,000 |
| Whole round-9 session (setup of the batch tools, P2-01, P2-02, contract, documents) | 274 | about 102,000 | about 8.8 million | about 248,000 |

The agy reviews (P2-01: 2 parts and 1 fix review; P2-02: 2 parts and 1 fix review) use the agy quota, not the Claude Code quota.

Size of a 5-hour window. The provider does not publish the window size in tokens. The project logs show one earlier Claude Code session (round 1) that used about 200,000 output tokens and about 24.7 million cache-read tokens in about 3 hours without reaching a limit. This estimate uses that session as the lower bound of one window. With the measured rate (about 280 output tokens and 27,000 cache-read tokens per group in a long session, plus round overhead for the handoff, tests and documents), one window holds about 550 to 800 New Testament groups. Old Testament groups are about 1.3 times more expensive (longer verses, TAHOT word data, Hebrew glossary entries with Strong numbers), so one window holds about 420 to 620 groups.

| Phase | Groups still without a record | Windows (estimate) |
| --- | --- | --- |
| P2 New Testament (SBLGNT) | 7,329 | about 11 (range 9 to 14) |
| P3 Old Testament and deuterocanon (TAHOT, Swete deuterocanon, Greek additions) | about 27,750 | about 55 (range 45 to 66) |
| **Total** | about 35,100 | **about 65 (range 55 to 80)** |

These numbers are estimates from a lower bound, not measurements of the window. If a window is larger than the lower bound, fewer windows are needed. The next rounds record the groups completed per window and correct this table. The agy reviews need about 3 calls per 150 groups (about 150 calls for P2 and about 560 calls for P3) on the agy quota. A human sample check (section 3) is not included.

## 8. Measured throughput with Codex and shared review, and updated estimate (round 23, 2026-12-13)

Workflow from round 23 (north star version 2.2): Codex (`gpt-6.3-astra`, low effort) writes the draft, the comparison step, and the fixes. A deterministic lint runs before the review, and Codex fixes its findings first (pre-review lint pass). The independent review of each batch is done either by a Claude Code review subagent or by `agy` (`gemini-4-neon-medium`); Claude Code checks every `agy` finding against the original before the fix and checks every fix.

Measured in rounds 22-23:

| Item | Value |
| --- | --- |
| Codex tokens per group (draft, comparison, lint fix, fix) | about 1,200 to 1,850 |
| `agy` review, per part of about 60 records | about 150 s; about 55,000-60,000 tokens; about 0.3 percentage points of the weekly Gemini limit |
| Claude Code review subagent, per batch of about 120 records | about 110,000 tokens |
| Batches finished in the round-23 Claude Code window | 14 batches (P2-46 to P2-59: Luke 6-24 and all of John, 1,745 groups) reviewed and committed; P2 is complete (7,939 SBLGNT groups, all reviewed) |
| Pre-review lint pass, first use (P2-50 to P2-52) | 8 to 13 records per batch corrected before the review; review MAJOR findings fell from 13-19 glossary verses per batch to about 5 |
| Corrected turn-2 rule for `hard reading` notes (from P2-56) | review MAJOR findings per batch: P2-53 19, P2-54 9 (old prompt); P2-56 to P2-59: 5, 3, 8, 4 |

Estimate in 5-hour Claude Code windows (an estimate, not a measurement of the window):

| Phase | Groups still without a reviewed record (2026-12-13) | Windows |
| --- | --- | --- |
| P2 New Testament | 0 (complete, round 23) | 0 |
| P3 tooling (Hebrew and Greek Old Testament prep, glossary with Strong numbers, lint and review sheet for Hebrew) | - | 1 to 2 |
| P3 Old Testament and deuterocanon | about 27,750 | about 35 (range 28 to 45), at about 800 groups per window with shared review |
| **Total** | about 27,750 | **about 37 (range 29 to 47)** |

## 9. P3 (Old Testament) with routine review by agy: measured cost and updated estimate (round 24, 2026-12-13)

Workflow from round 24 (north star version 2.3): Codex (`gpt-6.3-astra`, low effort) writes the draft, the comparison step, the lint fix, and the review fix. `agy` (`gemini-4-neon-medium`) does every routine batch review. Claude Code verifies each `agy` finding against the Hebrew, decides disputed cases (often by widening a glossary condition instead of adding a `term exception` note), checks every fix, and integrates. Claude Code no longer runs routine review subagents.

P3 tooling (round 24): source profile by corpus source; Hebrew prompts; Hebrew glossary entries keyed by the TAHOT Strong number and headword (the same data that `check-data` uses); divine-name lint as an error; the TAHOT word glosses as a reading aid in the draft.

| Item | Value (P3-01 to P3-04: Ruth, Genesis 1-25; 778 groups) |
| --- | --- |
| Codex tokens per group (draft, comparison, review fix; lint fix not included) | about 1,260 to 1,900 |
| `agy` review per part of about 60-65 Hebrew records | about 3 minutes; about 50,000-55,000 tokens |
| `agy` review findings per batch of about 230 groups | about 7-14 MAJOR, about 8-13 MINOR; about half of the MAJOR findings were glossary conditions that were too narrow in the new Hebrew glossary (resolved by Claude Code) |
| New Hebrew glossary entries | about 150-250 per batch at the start; the number falls as the glossary grows |

Estimate in 5-hour Claude Code windows (an estimate, not a measurement of the window). With routine review by `agy`, Claude Code work per batch of about 230 groups is a short verification and integration. The expected throughput is about 2,000-2,500 groups per window. The weekly `agy` limit is a second limit: about 0.3-0.5 percentage points per review part, so about 15,000-20,000 groups per week.

| Phase | Groups still without a reviewed record (after P3-04) | Windows |
| --- | --- | --- |
| P3 Hebrew Old Testament (TAHOT) | about 22,400 | about 10 (range 8 to 14) |
| P3 deuterocanon and Greek additions (Swete), including its tooling | about 4,500 | about 3 (range 2 to 4) |
| Open-item cleanup and S11 question index | - | about 2 |
| **Total** | about 26,900 | **about 15 (range 12 to 20)** |

## 10. P3 Swete tooling: selection, reference crosswalk, and source defects (round 25, 2026-12-13)

Claude Code prepared the Swete batch tooling (milestone M10) while Codex and `agy` continued the Hebrew batches. The tools are in the working directory of the stage (not in the product code). The decisions below are recommended decisions; they follow the owner rule in the north star (section 5): TAHOT is the base for the Hebrew books, and Swete is the source for the deuterocanon and the Greek additions.

**Selection (4,340 source groups).** Tobit (Swete 21), Judith (20), 1 and 2 Maccabees (23, 24), Wisdom (33), Sirach with its prologue (34), Baruch 1-5 (50), the Letter of Jeremiah as Baruch 6 (52), the Greek additions to Esther A-F (19; only the addition rows), and the Greek additions to Daniel: the Prayer of Azariah and the Song of the Three (Theodotion Daniel 3:24-90, code 57), Susanna (Theodotion, 55), and Bel and the Dragon (Theodotion, 59). The Daniel additions use the Theodotion text because the Catholic tradition (Vulgate) follows it; the Old Greek text is used only where the Theodotion file has no text (see the defects below).

**Reference crosswalk.** References are World English Bible Catholic edition (eng-web-c) and Brenton (eng-Brenton). Book codes and chapter rules: Letter of Jeremiah = eng-web-c Baruch 6 and Brenton LJE 1; Susanna and Bel = eng-web-c Daniel 13 and 14, Brenton SUS and BEL; Wisdom: Swete chapters 16-20 are Catholic chapters 15-19 (the verified shift in the canon map). The Swete file labels the Esther additions as prologue:N (A), 3:Na (B), 4:Na (C), 4:Nb (D), 8:Na (E), and 10:N (F; the Hebrew-parallel verses 10:1-3 have the labels 10:1a-3a). They are aligned with the Brenton labels 1:1-1:1s, 3:13a-g, 4:17a-z, 5:1-5:2b, 8:12a-x, and 10:3a-l; for C, D, and E the verse counts differ, so the alignment is by relative position and is marked approximate. eng-web-c numbers the Esther additions differently, so these 105 groups are compared with Brenton only and carry a `reference coverage` note (section 5, "one reference is allowed and the record says so"). With these rules, all other selected groups align with both references except about 85 verse labels that one reference does not have (mostly Sirach 30-36, where Brenton keeps the Greek chapter order, and Tobit 4:8-18 in Brenton).

**Defects of the pinned Swete files (found by comparing the Swete verse count per chapter with both references).**
1. Wisdom 3: the row of 3:4 joins the first words of 3:4 and the last words of 3:17, and the file has no text for 3:5-3:16. The record translates only the printed words and states the defect in a `reference coverage` note. No text is added from another edition (NS-1). Wisdom 3:5-3:16 stays a documented gap of the English layer (NS-9).
2. Bel and the Dragon (Theodotion): the file ends inside verse 36 and has no verses 37-42. Verse 36 translates only the printed words with a note; verses 37-42 are translated from the Old Greek text of the same Swete edition (code 58) with a note. This follows the existing canon-map pattern for Theodotion Daniel 12:5-13.
3. The canon map records both defects in `known_source_gaps`. Wisdom has no alternative code. Reporting these defects upstream still requires owner approval.
4. Assessment of a defect-free source (round 28, 2026-12-18; recommendation, waiting for the owner decision). The defects are digitization defects, not defects of the Swete edition: the printed edition has Wisdom 3:5-16 (volume 2) and Theodotion Bel 37-42 (volume 3). First1KGreek (`OpenGreekAndLatin/First1KGreek`, `data/tlg0527/tlg033` and `tlg059`, CC BY-SA 4.0), the digital source of the same Swete text, has the same two gaps (checked on 2026-12-18), so it cannot fill them. The fork `sleeptillseven/LXX-Swete` has no verified license, no correction of these two books, and no change since 2020. Another edition is not recommended: Rahlfs-Hanhart and Göttingen are protected (NS-8, and section 5 of the north star lists them only as comparison authorities), the CCAT Rahlfs 1935 file requires a user declaration and limits redistribution, and a different edition would mix text forms in one book (NS-1, NS-4). Recommended path: fill the gaps from the same edition, from the public-domain scans on archive.org (`oldtestamentingr02swetuoft`, `oldtestamentingr03swetuoft`, status NOT_IN_COPYRIGHT). The project would add a small supplement source (scan identifier, page, file checksum, two independent transcriptions compared character by character, and a check by Claude Code against the page image), and then remove the two `known_source_gaps` entries. This adds text that is not in the pinned file, so it is a corpus decision for the owner (north star section 5, "Do not silently substitute data"). It does not block M9; it fits the Wisdom and Bel batches of M10. Until the owner decides, rules 1 and 2 above stay in force.
