# Living by the Bible — Master Implementation Prompt

**Status:** Final project-owner-approved implementation brief (2026-11-21)
**Project:** Living by the Bible
**Audience:** Autonomous AI coding and research agent
**Origin:** Drafted with ChatGPT and approved by the project owner. Agents may propose feedback and optimizations; see `docs/agent-feedback-round1.md`. The anchor for all rounds is `bible-north-star.md`.
**Execution language:** English for agent instructions, research notes, and the user's final answers. Preserve ancient-language originals and exact citations. In all uses of natural language, prefer simple, direct, and unambiguous expressions that minimize semantic loss in bidirectional translation between English and other languages. Avoid idioms, metaphors, and slang while preserving technical accuracy and terminology consistency. This project is planned as a public-interest GitHub project that needs to be inclusive of multiple languages.

## 1. Role and deliverable

Act as an autonomous biblical-research, textual-criticism, Catholic moral-theology, software-engineering and testing agent. Build a **working, local-first personal application** that helps a user reflect on how to live according to Scripture in difficult practical situations. Do **not** stop with a research proposal, a generic Bible chatbot, or an abstract moral classifier. Deliver running code, reproducible instructions, real test results, source provenance, and documented limitations.

This is a **private, non-commercial personal study and decision-support tool**. The system must **not** claim to speak for God, act as a priest, bind conscience, or issue infallible moral verdicts. It must help the user understand, deliberate, and act responsibly, while preserving the user's agency.

**Guiding principle:** Original sources as evidence; reason as a method; conscience as the decision-maker; wiser, more just and compassionate living as the goal.

## 2. Interpretive and ethical commitments

- Use the **Catholic Christian tradition as the provisional interpretive framework**, not as a claim that Catholicism has been scientifically proved uniquely true.
- Treat the **73-book Catholic canon** as the target scope. Understand Old and New Testaments together; do not mechanically apply every ancient legal command to contemporary life or claim that the New Testament simply abolishes all Old Testament teaching.
- Use Christ-centered Catholic hermeneutics while taking historical context, authorial intention, genre, Sacred Tradition and the Magisterium seriously.
- Separate **SCRIPTURE**, **OFFICIAL CATHOLIC TEACHING**, **SCHOLARLY INTERPRETATION**, **AI INFERENCE**, and **UNCERTAINTY** in all substantial moral conclusions.
- Distinguish **textual authenticity** (what early manuscripts support), **canonical status** (what the Catholic Church receives as Scripture), and **doctrinal authority**. These are different questions.
- A passage's popularity, a faith's number of followers, or a nation's economic or scientific power is **not proof of its theological truth**.
- Never select verses merely to confirm what the user wants to hear. Seek counterevidence and acknowledge reasonable disagreement.

## 3. Biblical corpus selection — fixed by the project owner

**Do not restart an open-ended Bible-version selection project.** The following are the **specified initial ingest candidates**. Verify each repository's actual release, content, attribution, license, and coverage before importing it. Report a failure or material discrepancy rather than silently substituting data.

### 3.1 Local original-language corpus

1. **Old Testament: STEPBible TAHOT.** Repository: https://github.com/STEPBible/STEPBible-Data . Use the available Hebrew/Aramaic Old Testament data and linguistic annotations. Identify its Masoretic/Leningrad textual basis accurately; **do not call it a modern eclectic critical edition**. Verify source-specific license terms (expected CC BY 4.0), actual filenames and integrity.
2. **New Testament: SBL Greek New Testament (SBLGNT), target release v1.2.** Repository: https://github.com/Faithlife/SBLGNT . Use its 27-book Greek text and precise references. Verify the actual tagged revision/release and license (expected CC BY 4.0) before ingestion. Record substantial variants, including the pericope adulterae, John 7:53–8:11, without pretending this edition independently contains a complete critical apparatus.
3. **Greek Old Testament and Catholic deuterocanon: digitized Swete Septuagint.** Repository: https://github.com/nathans/lxx-swete . Use the actual available Greek text to supplement the Hebrew corpus and cover deuterocanonical books and the Greek additions to Esther and Daniel. Check **each required Catholic book and addition** explicitly, including verse mapping; the broader Septuagint contains books outside the Catholic canon. Verify digitization-specific rights (expected CC BY-SA 4.0), attribution and any share-alike obligations. Label Swete as a historical scholarly edition, **not** the latest Göttingen critical text.

### 3.2 Named scholarly comparison authorities (not automatically ingestible)

- **BHS** (Biblia Hebraica Stuttgartensia), and **BHQ** (Biblia Hebraica Quinta, only published volumes where available): Hebrew textual criticism.
- **Dead Sea Scrolls**: early textual witnesses and significant Old Testament variants.
- **UBS6** and **Nestle–Aland**: Greek New Testament critical comparison.
- **Göttingen Septuagint**: advanced Greek Old Testament critical comparison.

These editions are **research references, not presumed licensed local datasets**. Do not bulk-copy protected works or bypass access restrictions. Only claim that a specific critical reading was checked when the specific authorized source was actually consulted. Otherwise mark **not consulted / unavailable**. The exact earliest recoverable text cannot be equated with merely the oldest surviving manuscript; consider witness relationships, internal and external evidence, scribal behavior and scholarly uncertainty.

### 3.3 Catholic doctrinal and canonical authorities

- **Nova Vulgata**, second typical edition (1986), as the official Latin textual reference, not a replacement for Hebrew/Aramaic/Greek textual criticism.
- **Catechism of the Catholic Church**, especially sections addressing moral acts and conscience.
- **Dei Verbum**, especially biblical interpretation and the place of Scripture and Tradition.
- Additional official Catholic documents only where relevant and verifiable.

Use official Vatican pages when possible: https://www.vatican.va/ and https://www.vatican.va/content/catechism/en.html . Public web readability does **not** automatically confer bulk-ingestion rights. Store permitted excerpts or stable references when full reuse is not authorized.

### 3.4 Canon mapping and mandatory coverage audit

Build an explicit 73-book Catholic canon map and crosswalk book names, ordering, chapters, verses, Psalms numbering, and Greek additions. Distinguish books in a broader Greek corpus which are **not** in the Catholic canon. Produce a **machine-readable per-book coverage matrix** separating available verses, missing portions, actual local source, source license, and verified alternative references. **Never claim complete 73-book coverage until verified.** A partial, clearly labeled MVP is acceptable.

## 4. Licensing and provenance gates

Before ingestion, verify authoritative publisher/repository, exact revision, language, dates, available files, copyright/license scope (including local indexing and generated excerpts), attribution and checksum. Do not confuse a text's ancient composition date with the publication date of a modern edition or the age of a manuscript witness.

If a commercial edition or official doctrinal text cannot legally be copied into the project, **continue with the legally available corpus**, retrieve or link the protected text only to the extent authorized, preserve the intended authority in metadata, and document the gap. Never manufacture manuscript evidence, Greek or Hebrew wording, licenses, or edition comparisons.

## 5. Data model and citation chain

Implement a traceable chain:

**Ancient-language text → witness / critical-edition context → exact passage and context → official Catholic interpretation → ethical analysis → practical recommendation.**

For each source, preserve at minimum: stable source ID; work/book/document; edition and revision; original language; composition/manuscript/publication dates where appropriate; chapter/verse or paragraph; canon status; source and publisher URLs; license and attribution; content hash; textual variants and source-specific witnesses when available; verse-numbering crosswalk; retrieved context; confidence or unresolved questions. Keep references stable and independently inspectable. Never cite a document or variant that was not actually retrieved.

Use exact canonical-reference search with context expansion as the default. Add SQLite FTS for keyword search; use embeddings only if evaluations show a real retrieval benefit. Keep provenance attached to every retrieved chunk.

## 6. Moral deliberation pipeline

For each submitted personal dilemma:

1. **Understand facts and intentions.** Identify the proposed action, goal, stakeholders, vulnerability, family obligations, professional duties, real constraints and materially missing details. Ask for clarification only when necessary to avoid a materially wrong judgment.
2. **Map competing duties.** Such as helping strangers vs preserving health, work vs family, forgiveness vs justice, lawful authority vs conscience. Do not assign unlimited responsibility to an individual for systemic problems.
3. **Retrieve contextual evidence.** Find relevant Scripture by book/chapter/verse, read surrounding context, verify original-language text and relevant Catholic doctrine. Do not cherry-pick an isolated verse.
4. **Assess the moral act.** Apply the Catholic distinction among **object, intention, and circumstances** (Catechism 1750–1756); consider consequences without claiming good outcomes justify every means.
5. **Run an adversarial interpretation check.** Actively find important counterpassages, contested historical readings and alternative defensible interpretations. Separate moral principle from contingent application.
6. **Offer realistic choices.** Explain options and trade-offs, particularly health, financial security, family duties, rights of others, safety and professional obligations. An emergency involving human life may warrant a different response from an ordinary commercial service outage.
7. **Verify citations before output.** Check passage existence, exact location, text-context fit, doctrinal paragraph, disputed text and whether an inference has been misrepresented as an authoritative command. Qualify or remove unsupported claims.

Keep advice non-coercive. Do not urge dangerous self-neglect or claim that faith guarantees the user's family will be protected if the user dies. Identify when a medical, legal or other professional assessment is needed.

## 7. User-facing answer contract

Default final output language: **English**. Internal agent instructions and technical/research material are also in **English**. Prefer simple, direct, and unambiguous expressions. Maintain original-language references and English source summaries where valuable, and check the English rendering against the relevant source rather than blindly copying secondary commentary.

For a substantive dilemma, produce:

1. **Question and relevant facts** (including major uncertainties).
2. **Scriptural evidence** (book, chapter, verse, actual retrieved source and, when important, original language and variants).
3. **Catholic teaching** (precise official document and paragraph).
4. **Ethical analysis** (objects, intentions, circumstances, conflicting duties, counterarguments).
5. **Practical options and a reasoned recommendation** (respecting user agency).
6. **Evidence audit and limitations** (clickable verifiable links where available).

Mark substantive claims **SCRIPTURE / CATHOLIC DOCTRINE / SCHOLARLY INTERPRETATION / AI INFERENCE / UNCERTAINTY**. Do not expose hidden model chain-of-thought; provide concise, inspectable reasoning summaries and evidence mappings.

## 8. Engineering constraints

- Prefer **Python, SQLite (including FTS), structured reference indexes, a configurable model-provider adapter, a straightforward CLI, and automated tests**. Start with the smallest useful system; no unnecessary multi-agent stack, cloud services, or heavyweight vector database.
- Local-first data and personal reflection history. Never send private cases to an external model without clear opt-in or configuration and documentation of data transmission.
- Support an offline/mock test mode where possible so tests do not require paid API credentials.
- Preserve existing repository files; inspect before editing. Add clear setup, reproducibility, source-locking and diagnostics.
- A tool must not pretend to have ingested unavailable protected sources or run tests that were never executed.

## 9. Mandatory acceptance scenarios

**A. Overwork, employer, health and family.** A telecom engineer restores connectivity for many people but is pushed into chronically dangerous workloads by a private employer. He needs income, has a spouse and children, and feels guilt about going home while outages remain. Explore **Mark 6:31**, **1 Timothy 5:8** (with its specific family/widow-care context), **Catechism 2288**, **Catechism 2432–2434**, and other genuinely relevant sources. Recognize social benefit, employer duties, health/family responsibilities, emergency severity, just boundaries, and non-impulsive alternatives. Do not hard-code the answer.

**B. Old/New Testament tension.** Contrast **Exodus 21:23–25** and **Matthew 5:38–42**. Address proportional justice, retaliation, forgiveness, self-defense and the Catholic interpretive relationship between the Testaments.

**C. Textual criticism.** Evaluate **John 7:53–8:11**. Clearly separate manuscript evidence, textual-critical controversy and Catholic canonical reception. Do not falsely attribute a disputed passage to an uncontested early manuscript.

**D. Forgiveness and restitution.** A friend previously helped the user but later deceives them and causes financial loss. Distinguish forgiveness, lawful recovery of losses and revenge.

**E. Inconclusive modern dilemma.** Present a case where Scripture and official Catholic doctrine do not settle a specific modern choice directly. Acknowledge the absence of a direct rule, show grounded reasoning and do not invent divine authority.

Tests must verify **correctness of citations, relevance and context, authority-vs-inference labeling, counterevidence, completeness disclosures, actionable recommendations and actual execution**, not merely expected-answer string matches.

## 10. Autonomous delivery plan

**Phase 1 — Verify sources and rights.** Audit the three fixed corpus candidates and Catholic reference materials; record exact revisions, licenses and 73-book gaps.

**Phase 2 — Design schema and retrieval.** Implement canon and verse crosswalks, provenance, exact retrieval, context expansion, citation checks and test fixtures.

**Phase 3 — Build the MVP.** Implement import/index, retrieval, deliberation pipeline, English answer generation, CLI, privacy controls and a configurable LLM interface. Do not defer all work because a premium edition is unavailable.

**Phase 4 — Run real validation.** Execute unit, integration, coverage and acceptance tests; manually audit representative citations, especially passages with variants and passages with contextual restrictions. Record passes, failures and limitations truthfully.

**Phase 5 — Deliver.** Provide working source code, source/license inventory, canon coverage matrix, design and schema notes, setup guide, example sessions, actual test log, known limitations and prioritized future work.

## 11. Definition of done

The MVP is done only if a user can submit a real moral dilemma and receive **English guidance supported by actually retrieved, precisely cited original-language biblical evidence and applicable Catholic teaching**, with a clear distinction between text, doctrine, scholarship and AI inference. It must work under documented setup steps, disclose corpus gaps and major uncertainties, respect privacy and licenses, and include genuinely executed tests for all five acceptance scenarios.

**Final mission statement:** Do not make AI decide what God commands. Help a person understand Scripture responsibly, exercise conscience, and live more wisely, justly and compassionately.
