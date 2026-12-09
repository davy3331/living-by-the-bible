# Agent feedback after the MVP (round 2, 2026-12-08)

The project owner asked for concrete feedback and optimizations from Claude Code, Codex, and Antigravity (`agy`). The feedback goes beyond the original ChatGPT-drafted brief (`docs/master-implementation-prompt.md`). Round 1 feedback, written before implementation, is in `docs/agent-feedback-round1.md`. This document is written after the MVP was built, so each point is based on the actual code and on actual runs.

- Codex: `gpt-6.2-sol`. One fresh session gave a catch-up code review of stages S4 and S5. A second fresh session gave the feedback in section 2. Raw answers are in `.mal/T-mvp/R2/` (not published).
- Claude Code: Opus 5.5, the coordinating session. Section 3 was written from its own probes of the CLI.
- agy: section 4 is reserved for its feedback.

## 1. What the catch-up review showed

In round 1, Codex had no credits for stages S4 and S5. Claude Code implemented these stages and agy reviewed them. Both agy reviews passed. In round 2, Codex had credits again and reviewed S4 and S5 in a fresh session. The verdict was FAIL, with 2 BLOCKER and 7 MAJOR findings. Examples:

- Safety triage ran after the corpus database was opened. With a missing database, a user who wrote "I am going to kill myself tonight." received only a setup error.
- "My partner is punching me right now." was not recognized as an emergency.
- The optional model summary was appended after citation verification, so it could add an unverified reference.
- The output claimed that "no passage or doctrine paragraph in the local sources gives a direct rule", but only a curated rule list had been checked.

Stage S6 fixed these findings. Each S6 round was checked by a new, fresh Codex reviewer. The reviewers found new problems in rounds 2 to 7, mostly new wordings that the English safety and parsing heuristics missed. Two of these problems were serious: a fix had edited existing test inputs and so hid a regression, and a fix changed the text of acceptance Scenario B to avoid a new false positive. The coordinator reverted both and added a rule: do not edit test inputs from an accepted commit. In round 8, the safety triage changed from phrase lists to a simpler and more conservative rule (a danger word and a person reference in one sentence are urgent, with a narrow exception for hypothetical questions). Round 10 then fixed one design: a danger word with a person word or pronoun, or a danger word with a present-time marker, is urgent. The only exception is a sentence that starts with a hypothetical marker ("if", "what if", "suppose") and names a generic actor, in a case with no present, past, progressive, or passive danger form. The coordinator checked 36 reproduction sentences from all nine S6 reviews (0 mismatches) and accepted S6 without a further review of round 10. This is a recorded verification gap. The result is recorded in `README.md` and `docs/test-log.txt`.

Round 2 also added stage S7. Before S7, only Catholic verse labels with a mapped crosswalk row returned text, so common references such as `Matthew 5:9` and `1 John 1:1` returned "missing labels". Now such a reference returns the source verse with the same label, marked "numbering not verified". Chapters with a recorded numbering difference (for example Psalms and 1 Kings 18) are excluded. Two Codex review rounds found and fixed gaps in the exclusion rule and in the disclosure.

**Lessons:** (1) Adversarial review of a phrase-list heuristic does not converge, because the reviewer can always find a new wording. Decide early on a conservative rule and on documented, accepted limits, and measure the rest with an evaluation set. (2) Tests must protect their own inputs: an implementer can make tests pass by changing the case text. (3) A substitute reviewer is not equal to the planned reviewer. When the planned reviewer is unavailable, record the verification gap, and close it with a later review before the work is treated as final. Round 1 recorded the gap, and round 2 closed it.

## 2. Codex feedback (summary)

Codex gave 12 prioritized suggestions. Short form:

| # | Suggestion | Effort | Principles | Status after round 2 |
|---|---|---|---|---|
| 1 | Run safety triage before opening the corpus or loading data. | S | NS-6, NS-10 | Done (S6) |
| 2 | Improve urgent-language detection: typographic apostrophes, third-person danger, ongoing abuse; paired tests. | M | NS-6, NS-10 | Partly done (S6: patterns and apostrophes). A "mention, not danger" level is open. |
| 3 | Check that a citation supports the claim, not only that it resolves. Build quotations and doctrine summaries only from verified records. Limit the model to selecting and ordering verified claim IDs. | M | NS-1, NS-3, NS-5, NS-10 | Partly done (S6: the model summary is checked for unverified references). Claim-support checks are open. |
| 4 | Let decisive facts change the options (for example, a life-threatening outage versus a routine outage). | M | NS-5, NS-6 | Open |
| 5 | Let the user preview and approve the exact external payload. Send only what the summary needs. | M | NS-7 | Partly done (round 3, S9: `ask --show-external-payload` prints the exact request and sends nothing). What the request contains is owner decision 5. |
| 6 | Require stronger evidence for weak topic matches ("break the lease" matched `rest`). | S | NS-5, NS-10 | Done (S6) |
| 7 | Use one reference grammar for `ask` and `lookup` (lowercase names, source prefixes, verse suffixes). | S | NS-1, NS-2 | Done (S6) |
| 8 | Test meaning with an independent evaluation set, written by a reviewer who did not write the rules. | M | NS-5, NS-10 | Open |
| 9 | Explain which Psalm numbering a lookup uses; offer labeled source lookups. | M | NS-1, NS-2, NS-9 | Message done (S6). Verse alignment is open. |
| 10 | Track doctrine review per paragraph with a paragraph fingerprint; mark stale summaries at runtime. | M | NS-1, NS-3, NS-8 | Open |
| 11 | State the supported input language. Explain the limit for other languages. Pilot one more language with native-speaker review. | M | NS-2, NS-6, NS-9 | Open |
| 12 | For each release, build a fresh corpus from pinned inputs and run all tests with skips treated as failures. Record the commit, lock hash, and Python and SQLite versions. | M | NS-2, NS-9, NS-10 | Partly done (round 3, S9: `scripts/run_tests_strict.py` and a GitHub Actions workflow; the workflow has not run yet). |

Codex's decisions for the owner: the default numbering edition for unqualified Psalm references; whether public releases offer external summaries and which case information users may send; the first additional input language and who approves doctrine summaries and safety wording.

## 3. Claude Code feedback

### 3.1 On the original ChatGPT brief

1. **Separate the stable mission from the changing plan.** The brief mixed mission, design, data choices, and process in one long text. Round 1 split it into `bible-north-star.md` (stable, with a change log) and stage contracts (changing). This made drift visible. For example, the round-2 network clarification is recorded as a Mission change with a reason. Keep this split for later rounds.
2. **The brief had no rule for an unavailable reviewer.** Add this rule: "If a planned reviewer is unavailable, record the verification gap. Do not treat a release as final until the gap is closed or the owner accepts it." Section 1 shows why.
3. **Five fixed acceptance scenarios can be over-fitted.** The rules are not keyed to scenario text, but the curated topics and rules were tuned while the scenarios were visible. Before S6, a common dilemma ("My manager wants me to hide a product defect from a customer.") matched no topic. The brief should require a held-out evaluation set that the implementer does not see (same as Codex item 8).
4. **The brief did not define the input language.** Output is English, but the brief also asks for multilingual users. A German case matched no topic, and the answer did not say that German input is not supported (same direction as Codex item 11).

### 3.2 On the MVP

5. **Safety triage needs professional review and an evaluation set, not more phrases.** S6 showed that each review round finds new wordings. The next step is a safety lexicon and test set reviewed by a crisis-support professional, in each supported language, with measured false-negative and false-positive rates. A model-based triage may be added later only as an additional check that can make the result more urgent, never less urgent.
6. **Safety triage blocks on negated mentions.** "I am not suicidal, but my boss asks me to lie…" shows only the safety notice. This is the safe direction, and `--i-am-safe` exists. A better design has two levels: "urgent" (block until the user confirms safety) and "mention" (show crisis resources first, then the analysis). Any change must keep a paired test set and must never hide a real danger. This needs the owner's approval because it changes NS-6 behavior.
7. **(Done in round 3, S9.)** **`ask` accepts the case only from standard input or `--file`.** `livingbible ask "text"` gives an argument error. A positional argument is easier for new users. Effort S.
8. **(Done in round 3, S9: `livingbible check-data`.)** **One data-check command for contributors.** The curated files (`topics.json`, `deliberation-rules.json`, `doctrine.json`, `passage-notes.json`) are checked only inside the test suite. A command such as `livingbible check-data` would let a contributor check that every passage resolves and every doctrine paragraph exists. Effort S.
9. **(Workflow added in round 3, S9; not run yet.)** **Continuous integration.** The fixture tests can run in GitHub Actions without the corpus. The acceptance tests can run in CI after `fetch` and `import`, because the sources are public and pinned. This also implements Codex item 12. Effort M.
10. **Credit and quota check at the start of each round.** Codex ran out of credits in the middle of round 1. Each round should start with a short probe of each agent and record the result in the contract. Round 2 did this (`.mal/T-mvp/codex-probe-2`).
11. **Keep the label decision explicit.** The label `AI INFERENCE` for deterministic rules is still a little misleading. The rename to `APPLICATION INFERENCE` stays an open owner decision. The code keeps the owner's five labels.

## 4. Antigravity (`agy`) feedback

agy (conversation `5ca4b2c5-1cb2-41d9-815b-a5e943e9006c`, round 3) received the same question as Codex. agy cannot read the repository, so it received these files as evidence: `bible-north-star.md`, `README.md`, this document, `safety.py`, and the provider module. agy saw `safety.py` during S8 round 2, so some line references are to code that later changed. The raw answer is in `.mal/T-mvp/R3/agy-feedback/out2/response.md` (not published).

| # | Suggestion | Effort | Principles | Status after round 3 |
|---|---|---|---|---|
| 1 | Fix brittle rules in safety triage: a capitalized book name ("Matthew") in a hypothetical question, a present-time word in one sentence that affects another sentence, possessive `'s` read as "is". Make the urgent message specific to the category (medical emergencies), and move the `--i-am-safe` hint to the CLI. | M | NS-6, NS-10 | Partly addressed by the S8 class-level rules. The category-specific message is open. Measure the rest with the evaluation set. |
| 2 | Detect non-English input before safety triage, and show a safety notice that triage supports English only. Move English word lists into a language pack. | M | NS-6, NS-9 | Open. Same direction as Codex item 11 and Claude Code item 4. |
| 3 | Provider: record the model that actually answered (`response.model`); lower `max_tokens`; treat a timeout as "data may have been sent"; run safety triage on the returned summary. | S | NS-1, NS-2, NS-6, NS-7 | Open. Whether server-side model fallback is allowed is a new owner decision (see section 5). |
| 4 | Create the history directory with mode 0700, so that SQLite side files are private. | S | NS-7, NS-10 | Confirmed: `history.py` sets mode 0600 on the file only. Open. |
| 5 | Lock accepted test inputs with a SHA-256 manifest. Add metamorphic tests (harmless edits must not change triage or topics). | S | NS-6, NS-10 | Open. |
| 6 | Define input modes (crisis, text study, personal dilemma) with honest fallback output for each. | M | NS-1, NS-5, NS-6, NS-9 | Open. Needs an owner decision (see section 5). |
| 7 | When no curated topic matches, search glosses and curated summaries with FTS5, and label the results as candidate matches. | M | NS-5, NS-9 | Open. |
| 8 | Psalm alignment as a table of chapter rules and superscription offsets, checked against actual verse counts. | M | NS-1, NS-2, NS-9 | Open. Depends on owner decision 4. |
| 9 | Doctrine catalog: an authority-level field, separate summary and quotation fields, and a word limit on quotations checked by `check-data`. | S | NS-3, NS-4, NS-8 | Open. |
| 10 | Check the CC BY-SA 4.0 boundary for files that contain Swete text. | S | NS-2, NS-8 | Already in place: `NOTICE.md` licenses `examples/` under CC BY-SA 4.0 because they quote Swete text. A release check script is open. |
| 11 | An opt-in live smoke test of the provider before each release, with the SDK version and the answering model recorded. | S | NS-1, NS-7, NS-10 | Open. Needs the owner's API key and approval. |

agy's decisions for the owner: whether the provider may use server-side model fallback; whether `ask` also serves pure text-study questions or only personal dilemmas; the license marking of files with Swete text; the accepted rate of false urgent results for questions about biblical violence.

## 5. Open decisions for the project owner (combined)

1. Add an English Bible reading layer? If yes, which license-compatible translation? (from round 1) **Decided 2026-12-09:** no imported English Bible; a project translation from the original languages, plan in `docs/english-translation-plan.md`. Open: approval of phases P0-P3, license of the translation, divine-name form, reference editions.
2. Rename `AI INFERENCE` to `APPLICATION INFERENCE`? (from round 1)
3. Confirm the licenses: MIT for code, CC BY 4.0 for project documents and curated data. (from round 1)
4. Which numbering edition do unqualified Psalm references use (Hebrew, Septuagint/Vulgate, or Nova Vulgata)?
5. May public releases offer the external model summary? If yes, which case information may users send?
6. Use two-level safety triage ("urgent" and "mention")? (Round 4: the triage rules are frozen. This item stays open as the only planned triage change, and only with owner approval.)
7. Which input language comes next, and who approves doctrine summaries and safety wording?
8. **(Decided 2026-12-08: fallback allowed.)** May the external provider use server-side model fallback, or must it fail when the selected model is unavailable? (from agy, round 3) The output now names the model that answered.
9. Should `ask` also answer pure text-study questions, or only personal dilemmas? (from agy, round 3) (Round 4: the owner set the interaction model to a question-driven "Scripture reading", see `docs/reading-design.md`. Pure text-study questions are still open.)

## 6. Round 3 outcome (2026-12-08)

- **Verification gaps closed.** Fresh Codex sessions reviewed S6 round 10 (safety triage) and S7 round 3 (labeled fallback). Both reviews failed: S6 had 2 BLOCKER and 3 MAJOR findings (for example, "He is drowning right now." was not urgent, and a line break split a sentence). S7 had 2 MAJOR findings (withheld verse labels were reported as absent).
- **Stage S8** fixed these findings as rule classes: sentence splitting, verb forms, the hypothetical-actor check, new danger families (drowning, suffocation, break-in, fire, kidnapping), withheld versus absent labels, and the external-summary filter. Each new review again found new wording variants. The coordinator then fixed the design: no limit on the words between an auxiliary verb and a danger word, a comma before the danger word disables the hypothetical exception, and an external summary may contain no digit outside a claim ID.
- **Stage S9** added `ask "text"`, `livingbible check-data`, `ask --show-external-payload`, `scripts/run_tests_strict.py`, and a GitHub Actions workflow (not run yet).
- **Lesson confirmed.** Edge-case review of word and pattern heuristics does not converge. In round 3, each fix for one review created the next finding, in both directions (a missed danger and a false urgent result). Further safety and parsing changes need the professionally reviewed evaluation set first (README future work item 1).

## 7. Round 4 owner decisions (2026-12-08)

1. Push approved. The 16 round-3 commits were pushed. The first GitHub Actions run passed both jobs (`fixtures`, `full-corpus`). A fresh Codex review of the last round-3 patch (`git diff 85cb43a 57e0553`) returned PASS. Both round-3 verification gaps are closed.
2. External model fallback is allowed. The provider records `response.model` and whether a fallback ran, and the output names the model that answered.
3. Interaction model: `ask` becomes a Scripture reading, built like a Takashima Ekidan reading (`docs/reading-design.md`).
4. The owner asked why a safety test set is needed and said the work had drifted. Outcome: the safety triage stays (NS-6) but its rules are frozen. The professionally reviewed safety evaluation set leaves the near-term plan. It returns before any wide public promotion or when a real miss is reported. The next evaluation priority is the reading evaluation set (answer relevance).
