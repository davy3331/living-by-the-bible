# Design: the Scripture reading (round 4)

**Status:** Confirmed by the project owner on 2026-12-09 (round 5). Stage S10 implemented section 3 (commit cddd20f, accepted 2026-12-09).
**Anchor:** `bible-north-star.md` version 1.4, section 2 ("Interaction model").

## 1. Owner direction

> Build `ask` like a Takashima Ekidan (I Ching interpretation) skill. Similar to interpreting a hexagram: retrieve relevant Scripture passages based on the question asked, and provide guidance.

## 2. What we take from a Takashima reading, and what we do not take

A Takashima Ekidan reading has a fixed structure. The person asks one sincere question. A hexagram is cast. The reading shows the primary hexagram (text, image, and Takashima's general judgment), the moving line (the decisive factor), and the changed hexagram (where the matter goes). It then applies the text to the question and ends with a clear orientation: advance, hold, avoid, or change.

We take:
- **One question per reading.** The reading is about the question that the user asked, not a general essay.
- **A fixed, short reading structure** that the user can learn and recognize (section 3).
- **Classic text first, then the traditional commentary, then the application.** In this project: original-language Scripture, then Catholic teaching, then the application to the question.
- **A clear orientation at the end**, with the conditions that would change it.

We do not take:
- **Random selection (casting).** Passages are selected by relevance to the question. The same question with the same data gives the same passages. Reasons:
  1. The owner asked for passages "based on the question asked".
  2. NS-5 forbids selecting verses without context and counter-evidence. A random verse is a proof-text by chance.
  3. The interpretive framework is Catholic (north star section 4). Catholic teaching rejects divination (Catechism of the Catholic Church 2115-2117; verify the paragraph text before it is added to the local catalog, NS-1). Opening the Bible at random to receive an answer is a form of this.
- **Predictions of outcomes.** A hexagram reading predicts how a matter ends. This tool does not predict events and does not promise divine protection (NS-6). The "where this leads" part of the reading is a moral consequence (what each choice does to the persons involved), not a forecast.
- **A binding verdict.** The orientation is a reasoned leaning, labeled `AI INFERENCE`. The user decides (north star section 1).

## 3. The reading structure

| Takashima reading | Scripture reading | Label |
|---|---|---|
| The question, asked sincerely | **1. Your question.** The question restated in one sentence, and the facts the tool recognized. Missing facts that could change the reading. | `AI INFERENCE`, `UNCERTAINTY` |
| Primary hexagram: text and image | **2. The passage.** One primary passage, selected for this question. Original-language text with exact reference and provenance, an English reading aid, and the surrounding verses. | `SCRIPTURE`, `AI INFERENCE` (reading aid) |
| Takashima's general judgment | **3. What the passage means in its setting.** Context, genre, and who is addressed. | `AI INFERENCE`, `SCHOLARLY INTERPRETATION` |
| Moving line: the decisive factor | **4. The key point for your question.** The one element of the passage that touches the decisive point of the question (the competing duties). | `AI INFERENCE` |
| Changed hexagram: where the matter goes | **5. The other side.** A second passage that limits, balances, or questions the first reading (counter-evidence, NS-5). | `SCRIPTURE`, `AI INFERENCE` |
| Traditional commentary | **6. Catholic teaching.** At most three Catechism paragraphs that apply directly. Not a list of every paragraph of the topic. | `CATHOLIC DOCTRINE` |
| Application to the matter asked | **7. Application.** What the passages and teaching suggest for this question: object, intention, circumstances (CCC 1750-1756). | `AI INFERENCE` |
| Advance / hold / avoid / change | **8. Orientation.** One of: *act*, *wait*, *hold back*, *change course*, with one sentence of reasons, and the facts that would change the orientation. A reminder that the user decides. | `AI INFERENCE` |
| (none) | **9. What the reading did not consult.** Corpus gaps and uncertainty (NS-1, NS-9). | `UNCERTAINTY` |

The safety triage (NS-6) still runs first. If it finds immediate danger, emergency guidance comes before the reading.

The current long analysis (seven deliberation steps) stays available, for example as `ask --full`. The reading becomes the default output of `ask`.

The primary passage, counter-passage, and displayed surrounding verses can each show a project translation. Each block needs a record with a matching original hash for every displayed source group. The translation follows the original text and shows its review statuses and notes. The reading aid remains available as a project summary. The evidence audit includes the translation's original-language citations. The footer adds the translation license and source attribution when a translation appears.

In JSON, a selected passage can have a `translation` claim and a `context_translation` claim. Each has the label `AI INFERENCE`, kind `project translation`, a license, and a `review_status` array. The `verses`, `citations`, and `record_keys` arrays follow the same order. The `context` list retains all verified context rows for the selected witness. Each citation in `context_translation` matches a row's `citation` in that list and identifies a verse shown in the text context block. Each entry in `notes` identifies its verse, note kind, status, and record key. The reading includes `translation_attribution` when any of these claims is present.

## 4. The main gap: relevance for any question

Today, passages come from 19 curated topics that are matched by English keywords. A question outside these topics gets unrelated passages. Example (run on 2026-12-08): "My coworker takes credit for my work. Should I confront him or stay quiet?" matched only the topic `work` and returned passages and options about overwork and rest. The reading model depends on relevance, so this gap comes first.

| Option | What it is | Offline | Effort | Owner decision needed |
|---|---|---|---|---|
| A. Larger curated question index | Extend the topic index into an index of common life questions (for example 60-100 entries: truth and lies, credit and envy, debt, forgiveness, family duty, anger, money, work conflicts). Each entry has a primary passage, a counter-passage, a key point, and at most three CCC paragraphs. | Yes | L (curation and checking) | No |
| B. English Bible search layer | A project English translation, made from the original-language text by an AI agent, with authoritative English editions as references only (owner decision, 2026-12-09: no existing English Bible is imported). Use it for keyword search and for reading aids. The original language stays the cited evidence. Plan and workload: `docs/english-translation-plan.md`. | Yes | L (pilot: S) | Yes (phases P0-P3) |
| C. Model-proposed passages (opt-in) | With `--allow-external`, a model proposes references for the question. The local verifier keeps only references that resolve in the corpus, and the reading shows the original text from the corpus. | No (opt-in) | M | Yes (open decision 5, data flow) |

Recommendation: **A now**, because it keeps the offline path complete and every passage curated and checked. **B next**, after the owner approves the translation phases, because it lets the offline path reach questions that no curated entry covers. **C later**, as an opt-in improvement with the existing verification rules.

## 5. How quality is measured

The main quality measure becomes a **reading evaluation set** (README future work item 2): new questions, written by a person who did not write the index, each with the passages that a careful reader would expect and the passages that would be wrong. Measured values: is the primary passage relevant, is the counter-passage relevant, does the orientation follow from the cited evidence. This replaces the safety evaluation set as the next evaluation priority (north star version 1.4 change log).

## 6. Stage plan

- **S10: Reading output.** New default output of `ask` in the structure of section 3, built from the existing deliberation result (no new data). Acceptance scenarios A-E keep their required citations and labels. `ask --full` keeps the old output.
- **S11: Question index, first part.** Extend the curated index (option A) with about 30 common questions, each checked by `livingbible check-data`. Add a small reading evaluation set of new questions written separately from the index.
- **S13 and S14: Project translation pilot.** S13 prepares the pilot list and adds reading display. S14 adds the pilot records and measures translation cost.
- **Later.** Further translation phases depend on the pilot results and owner approval. Opt-in model-proposed passages remain an option.
