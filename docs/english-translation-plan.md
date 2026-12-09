# Plan and workload estimate: a project English translation (round 5)

**Status:** Estimate for an owner decision. No translation work has started.
**Anchor:** `bible-north-star.md` version 1.4, section 5 ("English reading layer"), NS-1, NS-2, NS-3, NS-8, section 8 (language standard).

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

## 5. Owner decisions needed

1. Approve P0 and P1 (small), and decide P2 and P3 after the pilot numbers.
2. The license of the project translation (recommendation: CC BY-SA 4.0 for all parts).
3. Form of the divine name (for example "the LORD" for YHWH, as in most Catholic editions) and inclusive or literal wording for generic persons.
4. Which public-domain English editions may be used as references (each passes the license gate).
