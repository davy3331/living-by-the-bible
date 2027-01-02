# Living by the Bible — North Star

**Status:** Anchor document. Version 2.7 (2027-01-02). Created in round 1.
**Purpose:** Keep every development round aligned with the same goals, principles, and scope.
**Rule:** A round may refine the plan. A round must not silently change this document. Record each change in the "Change log" section with the reason and the person who decided it.

## 1. Mission

Help a person understand Scripture responsibly, use their conscience, and live more wisely, justly, and compassionately.

The system does not decide what God commands. The system does not speak for God, act as a priest, bind conscience, or give infallible moral verdicts. The user makes the decision.

**Guiding principle:** Original sources are the evidence. Reason is the method. Conscience makes the decision. A wiser, more just, and more compassionate life is the goal.

## 2. Product

A local-first, private, non-commercial, personal study and decision-support tool.

- The user submits a practical moral dilemma.
- The tool returns English guidance supported by actually retrieved, precisely cited original-language biblical evidence and applicable Catholic teaching.
- Every substantive claim has one label: `SCRIPTURE`, `CATHOLIC DOCTRINE`, `SCHOLARLY INTERPRETATION`, `AI INFERENCE`, or `UNCERTAINTY`. `CATHOLIC DOCTRINE` is the same category that the brief also calls "official Catholic teaching". `AI INFERENCE` means an inference produced by this software, by deterministic rules or by a language model.
- The offline deterministic mode is a complete, useful path. A language model is optional and opt-in.
- The project is public on GitHub and is designed for multilingual users.

**Interaction model (owner decision, version 1.4).** `ask` gives a *Scripture reading*, built like a Takashima Ekidan (I Ching) reading: one question, then a short fixed structure. The structure is: the question; the passage selected for it (original text with provenance and a reading aid); its meaning in context; the key point for the question; the other side (a counter-passage); Catholic teaching; the application; an orientation (act, wait, hold back, or change course) with the facts that would change it; and what was not consulted. Passages are selected by relevance to the question, never at random (NS-5; Catholic teaching rejects divination). The reading does not predict events and does not bind conscience. Design: `docs/reading-design.md`.

**External model fallback (owner decision, version 1.4).** When the selected external model is unavailable or declines, the provider may switch to another model. The output names the model that answered.

## 3. Non-negotiable principles (NS-1 to NS-10)

Each round must check its work against these principles. Contracts cite them as `NS-x`.

| ID | Principle |
|---|---|
| NS-1 | **Truthful evidence.** Never invent a verse, a Hebrew/Aramaic/Greek wording, a manuscript reading, a license, a doctrinal paragraph, an edition comparison, or a test result. If a source was not consulted, say "not consulted / unavailable". |
| NS-2 | **Provenance on every chunk.** Each retrieved text keeps its source ID, edition, revision, license, URL, and content hash from import to final answer. |
| NS-3 | **Separate authority levels.** Scripture, official Catholic teaching, scholarly interpretation, AI inference, and uncertainty are always labeled and never merged. |
| NS-4 | **Separate three textual questions.** Textual authenticity (manuscript support), canonical status (Catholic reception as Scripture), and doctrinal authority are different questions. |
| NS-5 | **Context, not proof-texting.** Read surrounding context. Search for counter-passages and reasonable alternative interpretations. Do not select verses to confirm what the user wants to hear. |
| NS-6 | **User agency and safety.** Advice is non-coercive. Do not urge dangerous self-neglect. Do not promise divine protection. Say when a medical, legal, or other professional assessment is needed. If the user describes immediate danger, self-harm, or abuse, give emergency and professional-help guidance first, before any moral analysis. |
| NS-7 | **Privacy.** Personal cases stay local by default. No case text goes to an external model without explicit opt-in configuration and documented data flow. |
| NS-8 | **License compliance.** Import only data whose license permits it. Record attribution and share-alike duties. Store references or permitted excerpts for protected works. |
| NS-9 | **Honest coverage.** Never claim complete 73-book Catholic canon coverage until the coverage matrix verifies it. A partial, clearly labeled MVP is acceptable. |
| NS-10 | **Real verification.** Tests check citations, context, labeling, counter-evidence, disclosures, and actual execution. Never report a test that was not run. |

## 4. Interpretive framework

- The Catholic Christian tradition is the provisional interpretive framework. It is not presented as scientifically proven.
- Target scope: the 73-book Catholic canon. Read the Old and New Testaments together.
- Use Christ-centered Catholic hermeneutics with historical context, authorial intention, genre, Sacred Tradition, and the Magisterium (Dei Verbum 12).
- Moral acts are assessed by object, intention, and circumstances (Catechism of the Catholic Church 1750–1756). Good consequences do not justify every means.
- Popularity, number of followers, or national power is not evidence of theological truth.

## 5. Fixed corpus (do not restart version selection)

| Role | Source | Repository | Label rule |
|---|---|---|---|
| Hebrew/Aramaic Old Testament | STEPBible TAHOT | github.com/STEPBible/STEPBible-Data | Leningrad/Masoretic basis. Not a modern eclectic critical edition. |
| Greek New Testament | SBLGNT (target v1.2) | github.com/Faithlife/SBLGNT | No full critical apparatus. Record major variants such as John 7:53–8:11. |
| Greek Old Testament and deuterocanon | Swete Septuagint | github.com/nathans/lxx-swete | Historical scholarly edition. Not the Göttingen critical text. |
| Official Latin reference | Nova Vulgata (1986) | vatican.va | Reference only unless reuse rights are verified. |
| Doctrine | Catechism, Dei Verbum | vatican.va | Store stable references and permitted short excerpts. |

Comparison authorities (BHS, BHQ, Dead Sea Scrolls, UBS6, Nestle–Aland, Göttingen Septuagint) are research references. They are not local datasets. Never claim that they were checked unless an authorized source was actually consulted.

**Swete supplement (owner decision, version 2.4).** The pinned Swete digital files skip two printed pages of the same edition: Wisdom 3:4 (end) to 3:17 (start) (volume 2, page 608) and Theodotion Bel and the Dragon 36 (end) to 42 (volume 3, page 593). The project may fill only these two gaps with a small supplement transcribed from public-domain archive.org scans of Swete's printed edition (status NOT_IN_COPYRIGHT). Each verse records the scan identifier, the printed page, and the image checksum. Two independent transcriptions are compared character by character, and Claude Code checks the result against the page image. After this verification the two `known_source_gaps` entries are removed. No other edition is used.

**Judith repair (owner decision, version 2.7).** The same file may also replace damaged verses of Judith in the digital Swete text (missing lines, words out of order, unreadable signs, wrong letters) with the text of the printed Swete edition. The rules of the supplement apply: public-domain archive.org scans, scan identifier, printed page, and image checksum for each part, and two independent transcriptions. The importer also checks the hash of the damaged text that it replaces. The repaired verses are 1:1, 1:7, 6:4, 9:3, 11:1, 14:10, 16:16, and 16:17.

Each source must pass the license and provenance gate before import: publisher, exact revision (commit SHA), files, license scope, attribution, and checksum. Report discrepancies. Do not silently substitute data.

Known discrepancies found in round 1 (to be verified in Phase 1):
- STEPBible-Data has no repository-level license in GitHub metadata. The CC BY 4.0 notice is in the README and file headers. The repository is about 750 MB, so fetch only the required files.
- The SBLGNT repository has no git tags. "v1.2" must be confirmed from repository content and pinned by commit SHA.
- GitHub metadata for lxx-swete reports MIT (code). The README assigns CC BY-SA 4.0 to the Greek text. Share-alike duties apply to derived text data.

**English reading layer.** The fixed corpus has no English Bible. English retrieval uses a curated topic index, licensed word glosses that the sources contain, and project-written English summaries that are labeled as summaries. Owner decision (version 1.5): no existing English Bible is imported. The project may write its own English translation from the fixed original-language corpus. English editions are references only. The original-language text takes precedence in every conflict. The English follows section 8 (no idioms, metaphors, or slang added by the translator; metaphors of the original text are kept). The translation is labeled `AI INFERENCE` (project translation); `SCRIPTURE` stays on the original text. Purpose: support questions in other languages. Plan and workload estimate: `docs/english-translation-plan.md`. Owner decisions (version 1.6): phases P0 (rules and schema) and P1 (pilot, about 600 verses) are approved; P2 and P3 are decided after the measured P1 cost. The translation is licensed CC BY-SA 4.0. The divine name follows the convention of English Bible translations (for example "the LORD" for YHWH). The reference editions were chosen by Claude Code, Codex, and agy together at the owner's request: World English Bible Catholic edition, Berean Standard Bible, and Brenton's Septuagint, each only after the license gate. Owner decision (version 1.7): generic persons use the literal wording of the original (for example "brothers", "man"), with a translation note where the original refers to all people. Owner decision (version 1.9): P2 (New Testament) and P3 (Old Testament and deuterocanon) are approved. Rounds 9-14: Claude Code translated and `agy` reviewed each batch, with the same workflow as the pilot. From round 15 (version 2.0): `agy` translates and Claude Code reviews (section 9). From round 19 (version 2.1): Codex translates and Claude Code reviews; `agy` is not used (section 9). From round 23 (version 2.2): `agy` shares the independent review with Claude Code (section 9). From round 24 (version 2.3): `agy` does all routine batch reviews (section 9). From round 29 (version 2.4): `agy` uses Gemini Helium (Medium) (section 9). From round 30 (version 2.5): Claude Code writes the drafts, final records, and fixes while Codex has no credits (section 9). The estimate in 5-hour quota windows is in `docs/english-translation-plan.md` section 7.

## 6. Scope

**In scope (MVP):**
- Python package, SQLite with FTS5, structured reference indexes.
- Complete 73-book canon map and machine-readable per-book coverage matrix. Verse-numbering crosswalk verified first for Psalms, Esther and Daniel (with Greek additions), Baruch 6 (Letter of Jeremiah), Hebrew/English chapter differences, and the scenario books. Other mappings are labeled `unverified`.
- A curated English topic index and a curated Catholic doctrine catalog (paragraph references, official URLs, checked summaries, very short quotations only).
- A deterministic safety triage step before deliberation. Its rules are frozen at the round-3 conservative design (version 1.4). Change them only for a reported miss or an owner decision. No further stage tunes the heuristics.
- Exact reference retrieval with context expansion, keyword search, citation verification.
- A deliberation pipeline with the seven steps of the brief (facts, competing duties, evidence, moral act, adversarial check, options, citation verification).
- A configurable model-provider adapter with an offline deterministic mode, a CLI, local reflection history.
- Automated tests, including the five acceptance scenarios A–E.

**Out of scope (MVP):**
- Cloud services, user accounts, web hosting, heavyweight vector databases, multi-agent runtime inside the product.
- Embeddings, unless an evaluation shows a real retrieval benefit.
- Bulk copying of protected editions or official texts without verified rights.
- Commercial use.

## 7. Definition of done (MVP)

A user can follow documented setup steps, submit a real moral dilemma, and receive English guidance that:
1. cites actually retrieved original-language biblical evidence with exact references and provenance;
2. cites applicable Catholic teaching by document and paragraph;
3. labels text, doctrine, scholarship, inference, and uncertainty separately;
4. discloses corpus gaps and major uncertainties;
5. respects privacy and licenses;

and the repository contains genuinely executed tests for acceptance scenarios A–E with a real test log.

## 8. Language standard

English is the default for code, documentation, research notes, and answers. Use simple, direct, unambiguous sentences that translate well between languages. Avoid idioms, metaphors, and slang. Keep technical terms consistent (see the glossary in `docs/` when it exists). Preserve ancient-language originals and exact citations.

## 9. Development process

- Rounds 1-7: multi-round, staged work with the `multi-agent-lean` workflow: Codex plans, implements, and integrates; fresh Codex sessions review routine stages; Claude Code reviews selected milestone stages; Antigravity (`agy`) may give independent design feedback.
- From round 8 (owner decision, version 1.8): Codex is not used. Claude Code is responsible for architecture and leads development (planning, implementation, integration, verification). Antigravity (`agy`) does exploration and independent review. Each stage keeps an independent review by a fresh `agy` session; Claude Code does not accept its own work without that review.
- Round 1 stages: S1 source and canon audit; S2 schema, import, crosswalk, coverage matrix; S3 retrieval, citation verifier, doctrine catalog, topic index; S4 deliberation pipeline, offline mode, safety triage, privacy, CLI; S5 acceptance A–E, citation audit, documentation, release.
- Round 2 stages: S6 hardening from the Codex catch-up review of S4 and S5 (safety triage order and rules, model-summary filter, history isolation, honest wording, reference grammar, per-verse provenance in text output); S7 labeled fallback for Catholic references whose numbering is not verified.
- Round 3 stages: S8 fixes from the independent reviews of S6 round 10 and S7 round 3 (safety triage rule classes, withheld versus absent labels, external-summary filter); S9 contributor and privacy tooling (`ask` positional text, `check-data`, external payload preview, strict test runner, continuous-integration workflow).
- A stage that was reviewed by a substitute reviewer is reviewed again by the planned reviewer when it becomes available. Test inputs from an accepted commit are not edited to make a test pass.
- Round 4 stages: S10 reading output (the default `ask` output becomes the Scripture reading); S11 question index, first part, with a reading evaluation set of new questions.
- Round 6 stages: S12 translation rules and schema (P0); S13 translation pilot (P1); S11 stays next for the question index.
- Round 7 stages: the translation pilot (P1) runs as S13 (pilot list and display of the project translation in the reading) and S14 (pilot translation in batches by book, round-trip test, measured cost). The measured pilot is 409 source groups.
- Round 8 stages: S14 continues (final batch reviews by `agy`, round-trip test by separate `agy` sessions, pilot report); S11 stays next.
- Round 9 stages: S15 full New Testament translation (P2) in batches by book; P3 follows as a later stage; S11 stays open.
- From round 15 (owner decision, version 2.0): Antigravity (`agy`) is the primary developer. For S15 and P3, `agy` writes the translation drafts, the final records, and the fixes. Claude Code is responsible for architecture (workflow, tools, integration, verification) and does the review of each batch. Codex is not used. Claude Code does not accept a batch until it has reviewed the `agy` work against the original text. A batch that Claude Code translated before round 15 keeps its `agy` review; `agy` writes the fixes and Claude Code reviews them.
- From round 19 (owner decision, version 2.1): Codex is the primary developer, with model `GPT-6.3-Astra` and `low` reasoning effort. For S15 and P3, Codex writes the translation drafts, the final records, and the fixes, with the same batch workflow and tools as in rounds 15-18. Claude Code is responsible for architecture (workflow, tools, integration, verification) and does the review of each batch against the original text. `agy` is not used for development, exploration, or review until the owner decides otherwise. If the named Codex model is not available, Claude Code does not substitute another model without the owner's approval.
- From round 23 (owner decision, version 2.2): Codex (`GPT-6.3-Astra`, `low` effort) stays the primary developer. Claude Code keeps architecture and review. After the `agy` weekly quota reset (2026-12-12T21:51Z), `agy` (default model `gemini-4-neon-medium`) shares the independent review and verification of batches with Claude Code, so that the Claude Code quota is not the only limit. `agy` does not write translation drafts. Claude Code checks each `agy` finding against the original before the fix and checks every fix. Mechanical rule checks run as a deterministic lint before the review, and Codex fixes the lint findings before the review starts.
- From round 24 (owner decision, version 2.3): Codex (`GPT-6.3-Astra`, `low` effort) stays the primary developer. `agy` (`gemini-4-neon-medium`) does all routine independent batch reviews; Claude Code no longer runs routine review subagents. `agy` does not write translation drafts. Claude Code is responsible for architecture, the P3 tooling, disputed and difficult cases, spot checks, the verification of each `agy` finding that leads to a change, the check of every fix, and the final test and commit integration. The deterministic pre-review lint stays active. Verified commits are pushed after the tests pass. Each handoff records the milestones and the estimate of remaining 5-hour quota rounds.
- From round 29 (owner decision, version 2.4): the roles of version 2.3 stay. `agy` uses the model Gemini Helium (Medium), CLI model ID `gemini-helium-medium` (verified with `agy models` on 2026-12-19; `gemini-4-neon-medium` is no longer listed). The `agy` review input uses a compact glossary excerpt (full conditions only for the alternatives that the English of the matching records uses) and larger parts, to reduce token use; the full glossary stays the authority for the fixes. Codex credits were confirmed by the owner.
- From round 30 (owner decision, version 2.5): Codex has no credits, so Claude Code is the primary developer. For S15 and P3, headless Claude Code sessions (`claude -p`, model Claude Sonnet 5.5 `claude-sonnet-5-5`, `low` effort, no tools, a new session per call) write the translation drafts, the final records, and the fixes, with the same batch workflow, prompts, and tools (`run_cc_dev.sh` replaces `run_codex_dev.sh`). `agy` (`gemini-helium-medium`) keeps all routine independent batch reviews. The Claude Code session keeps architecture, disputed cases, the verification of each `agy` finding that leads to a change, the check of every fix, and the test and commit integration. Claude Code monitors its own quota and stops new batches early enough to write the handoff. When Codex credits return, the owner decides whether Codex resumes the developer role.
- From round 140 (owner instruction, version 2.6): the roles of version 2.5 stay, with three token rules. (1) Model tiers: the lighter model (Claude Sonnet, headless) writes drafts, final records, and routine fixes; the main Claude Code session (Claude Opus) handles complex verses, decides on major `agy` findings, and gives the final sign-off. (2) A round can contain 2 or 3 batches, or about 30-40 minutes of work, whichever comes first. A script estimates the use of the current 5-hour window before each batch, and a batch starts only if it fits below the lowest use at which a limit was measured. (3) Scripts correct or report mechanical defects (quotation marks, note format, glossary lemma in notes, name matching, copies of a reference edition) before any model review.
- Each round ends with a handoff file that names the current stage, open decisions, test status, and next steps.
- Outward actions (publishing, license decisions with legal impact) need the project owner's approval.

## 10. Change log

| Date | Change | Reason | Decided by |
|---|---|---|---|
| 2026-12-08 | Version 1 created from the project-owner-approved Master Implementation Prompt (2026-11-21). | Round 1 anchor. | Project owner (brief); drafted by Claude Code |
| 2026-12-08 | Version 1.1: safety triage (NS-6), label definitions, English reading layer, known discrepancies, bounded crosswalk scope, stage list. | Independent feedback from Codex, agy, and Claude Code (`docs/agent-feedback-round1.md`). The project owner authorized agents to propose optimizations. The core mission is unchanged. | Claude Code under the project owner's instruction |
| 2026-12-08 | Version 1.2: round-2 stages S6 and S7 in section 9; two process rules (re-review after a substitute reviewer; do not edit accepted test inputs). The contract Constraints now name the opt-in provider call in `ask` as the only network use outside `fetch`, which matches NS-7. Mission and principles are unchanged. | Codex catch-up review of S4 and S5 (`docs/agent-feedback-round2.md`). | Claude Code under the project owner's instruction |
| 2026-12-08 | Version 1.4: interaction model "Scripture reading" (section 2); external model fallback allowed with disclosure (section 2); safety triage rules frozen and the professional safety evaluation set moved out of the near-term plan (section 6); round-4 stages (section 9). Mission and principles are unchanged. NS-6 is unchanged: the triage still runs first. | Rounds 2-3 spent most work on safety heuristics while the core path returned unrelated passages for common questions. The owner judged this off-track and set the reading direction. | Project owner; drafted by Claude Code |
| 2026-12-09 | Version 1.5: English reading layer (section 5) is a project translation from the original languages, not an imported English Bible. Reading design confirmed. Mission and principles are unchanged. | The owner chose the Hebrew and Greek texts as the earliest texts and wants English wording that translates well into other languages. | Project owner; drafted by Claude Code |
| 2026-12-09 | Version 1.6: English reading layer (section 5): P0 and P1 approved, CC BY-SA 4.0 license for the translation, divine-name convention, reference editions; round-6 stages (section 9). Mission and principles are unchanged. | Owner replies to the round-5 decision items; the owner delegated the choice of reference editions to Claude Code, Codex, and agy, who agreed after independent answers. | Project owner (P0/P1, license, divine name); Claude Code, Codex, agy (reference editions) |
| 2026-12-08 | Version 1.3: round-3 stages S8 and S9 in section 9. Mission and principles are unchanged. | Independent Codex reviews closed the round-2 verification gaps and found defects (`docs/agent-feedback-round2.md` section 6). | Claude Code under the project owner's instruction |
| 2026-12-09 | Version 1.7: English reading layer (section 5): generic persons use the literal wording, with a `generic person` note where the original refers to all people; round-7 stages (section 9). Mission and principles are unchanged. | Owner reply to the open round-6 decision item. | Project owner; drafted by Claude Code |
| 2026-12-10 | Version 1.8: development process (section 9): Codex is no longer used; Claude Code leads architecture and development; `agy` does exploration and review; round-8 stages. Mission and principles are unchanged. | Codex quota is nearly exhausted. | Project owner; drafted by Claude Code |
| 2026-12-10 | Version 1.9: English reading layer (section 5): P2 and P3 approved; round-9 stages (section 9). Mission and principles are unchanged. | Owner reply in round 9 after the measured pilot cost. | Project owner; drafted by Claude Code |
| 2026-12-11 | Version 2.0: development process (section 9): `agy` is the primary developer (translation drafts, final records, fixes); Claude Code keeps architecture and does the review; Codex is not used. Section 5 points to section 9 for the translation roles. Mission and principles are unchanged. | Owner instruction at the start of round 15. | Project owner; drafted by Claude Code |
| 2026-12-12 | Version 2.1: development process (sections 5 and 9): Codex (`GPT-6.3-Astra`, `low` effort) is the primary developer; Claude Code keeps architecture and review; `agy` is not used. Mission and principles are unchanged. | `agy` quota is nearly exhausted. Owner instruction at the start of round 19. | Project owner; drafted by Claude Code |
| 2026-12-13 | Version 2.2: development process (sections 5 and 9): `agy` (`gemini-4-neon-medium`) shares the independent batch review with Claude Code after its quota reset; Codex fixes deterministic lint findings before review. Mission and principles are unchanged. | Claude Code quota was the only review limit. Owner instruction at the start of round 23 (optimizations #2 and #4). | Project owner; drafted by Claude Code |
| 2026-12-13 | Version 2.3: development process (sections 5 and 9): `agy` does all routine batch reviews; Claude Code keeps architecture, P3 tooling, disputed cases, spot checks, verification of findings and fixes, and integration. Mission and principles are unchanged. | Free the Claude Code 5-hour quota for architecture and integration. Owner instruction at the start of round 24. | Project owner; drafted by Claude Code |
| 2026-12-19 | Version 2.4: `agy` model Gemini Helium (Medium) (`gemini-helium-medium`) and compact review input (section 9); Swete supplement for the two missing printed pages (section 5). Mission and principles are unchanged. | `agy` quota restored and its model changed; the two Swete gaps are digitization defects (one skipped page each). Owner instruction at the start of round 29. | Project owner; drafted by Claude Code |
| 2026-12-19 | Version 2.5: development process (sections 5 and 9): Claude Code (headless sessions, `claude-sonnet-5-5`, `low` effort) is the primary developer for drafts, final records, and fixes; `agy` keeps the routine reviews. Mission and principles are unchanged. | Codex workspace is out of credits. Owner instruction at the start of round 30. | Project owner; model choice by Claude Code (quota control) |
| 2026-12-28 | Version 2.6: development process (section 9): model tiers, 2 or 3 batches per round with a quota estimate before each batch, and mechanical checks in scripts before model review. Mission and principles are unchanged. | Reduce the Claude Code quota use per batch; fixed costs per round were high with one batch. Owner instruction at the start of round 140. | Project owner; drafted by Claude Code |
| 2027-01-02 | Version 2.7: repair of eight damaged Judith verses from scans of the printed Swete edition (section 5). Mission and principles are unchanged. | The digital Swete text lost or changed words in these verses; the printed page shows them. Owner instruction at the start of round 150. | Project owner; drafted by Claude Code |
