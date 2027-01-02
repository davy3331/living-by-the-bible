# Living by the Bible

A local, command-line study and decision-support tool. You describe a personal dilemma. The tool organizes evidence from Scripture in the original languages (Hebrew, Aramaic, and Greek) and from official Catholic teaching, and shows you options and questions. It does not speak for God, does not act as a priest, and does not give binding moral verdicts. You make the decision.

The project goals and rules are in [`bible-north-star.md`](bible-north-star.md).

## What it does

1. **Safety triage first.** If the text describes immediate danger (for example self-harm or violence), the tool shows emergency guidance before any analysis.
2. **Facts and duties.** It lists recognized topics, stakeholders, constraints, vulnerable people, and details that could change the analysis.
3. **Scriptural evidence.** It quotes the original-language text from local pinned sources, with surrounding context verses and counter-passages.
4. **Catholic teaching.** It cites Catechism (CCC) and Dei Verbum paragraph numbers with project-written summaries and links to vatican.va.
5. **Options and next steps**, with the moral considerations for each option.
6. **Audit.** Every claim has one authority label and is checked against local evidence. Claims that fail the check are removed and reported.

Authority labels: `SCRIPTURE`, `CATHOLIC DOCTRINE`, `SCHOLARLY INTERPRETATION`, `AI INFERENCE`, `UNCERTAINTY`. See [`docs/glossary.md`](docs/glossary.md).

## Requirements

- Python 3.12 or later. The core runtime and the tests use only the standard library.
- `fetch` uses the network to obtain sources. A socket guard blocks connections during retrieval and deliberation. An optional provider can connect after offline deliberation finishes.

## Setup

```sh
git clone https://github.com/davy3331/living-by-the-bible
cd living-by-the-bible
export PYTHONPATH=src
python3 -m livingbible fetch     # download the 92 pinned source files and verify SHA-256 hashes
python3 -m livingbible import    # build data/corpus.sqlite (SQLite FTS5)
```

Optionally install it as a command: `pip install -e .` (then use `livingbible ...`).

## Use

```sh
python3 -m livingbible ask "My employer asks me to work overtime. Should I agree?"
python3 -m livingbible ask --file case.txt         # Scripture reading
python3 -m livingbible ask --full --file case.txt  # complete analysis
python3 -m livingbible ask --json < case.txt       # complete analysis and reading as JSON
python3 -m livingbible lookup "Mark 6:31"
python3 -m livingbible lookup "Matthew 5:9"          # SBLGNT with a numbering notice
python3 -m livingbible lookup "1 John 1:1" --json    # includes the same-label fallback flag
python3 -m livingbible lookup "sblgnt:Jn 8:1-3"
python3 -m livingbible search ἀγάπη
python3 -m livingbible history list                 # only if you used --save
```

Use one quoted argument, `--file`, or standard input to provide the case. Combining a positional case with `--file` exits with code 2.

The default Scripture reading shows one primary passage, a counter-passage when available, and up to three Catholic teaching references. It explains how the passage was selected and ends with an orientation and the facts that could change it.

Real outputs for the five acceptance scenarios are in [`examples/`](examples/):

| File | Case |
|---|---|
| `scenario-A.txt` | Overwork, family duty, health, and guilt |
| `scenario-B.txt` | Exodus 21:24 and Matthew 5:38–42; defense of one's family |
| `scenario-C.txt` | Textual authenticity of John 7:53–8:11 |
| `scenario-D.txt` | A friend's deception, forgiveness, and restitution |
| `scenario-E.txt` | A job abroad and care for an elderly mother |

Each example also has a `-full.txt` file from `ask --full`.

## Privacy

- The default mode is offline and deterministic. Your case text does not leave your computer.
- History is off by default. `--save` stores the session in `history.sqlite` in `$LIVINGBIBLE_HOME` or `~/.local/share/livingbible/` (file mode 0600). The corpus database cannot be used for history. Use `history delete` or `history purge` to remove stored sessions.
- With `--provider anthropic --allow-external`, the tool finishes offline deliberation and prints a data-transmission notice before sending your case text and verified claims with their IDs to the Anthropic API. Install the optional provider with `pip install -e '.[anthropic]'`.
- Run `python3 -m livingbible ask --show-external-payload --provider anthropic --file case.txt` to preview the exact request. The JSON goes to standard output and the confirmation that nothing was sent goes to standard error. Preview works without the SDK, API credentials, or `--allow-external`. An urgent case shows only the safety response.

## Sources and licenses

- Hebrew/Aramaic Old Testament: TAHOT (STEPBible.org, Tyndale House Cambridge), CC BY 4.0.
- Greek New Testament: SBLGNT v1.2, CC BY 4.0.
- Greek Old Testament including the deuterocanonical books: Swete's Septuagint (lxx-swete), CC BY-SA 4.0.
- [Swete supplement](data/curated/swete-supplement.json) (Wisdom 3:4–17, Theodotion Bel 36–42, and eight repaired verses of Judith). License wording is “public-domain-source; project transcription CC-BY-SA-4.0”. Transcribed by the Living by the Bible project from public-domain archive.org scans (University of Toronto, Robarts Library; Wellesley College Library for one page) of Swete's printed edition.
- Catholic documents are referenced by paragraph number and link; their text is not copied.

Code is MIT. Project documentation and curated data are CC BY 4.0. The project translation is CC BY-SA 4.0. Details: [`NOTICE.md`](NOTICE.md), [`docs/sources.md`](docs/sources.md), [`docs/coverage-matrix.json`](docs/coverage-matrix.json).

## Project translation (in progress)

P0 defines the [style guide](docs/translation-style.md), [term glossary](data/curated/translation/glossary.json), and [record checks](docs/schema.md#project-translation-records). The [pilot list](data/curated/translation/pilot.json) identifies the source groups to translate. All 409 pilot groups now have a project translation with the review status `reviewed`, after an independent review of each batch and a round-trip test through Chinese and Spanish (see the [pilot report](docs/translation-pilot-report.md)). The default reading shows the project translation when all displayed verses in a passage or surrounding-verses block have matching records. It labels the translation and notes `AI INFERENCE` and shows the review status and CC BY-SA 4.0 license. Contributors can download the three [pinned comparison editions](docs/sources.md#english-translation-references) with `livingbible fetch --translation-references`.

## Development

```sh
PYTHONPATH=src python3 -m livingbible check-data
PYTHONPATH=src python3 -m unittest discover -s tests -v
```

`check-data` validates the curated JSON, doctrine links and audits, and passage references. Use `--project-root DIR` to select a project directory and `--db PATH` to select a corpus database. If the database is missing, the command reports that it skipped passage resolution.

GitHub Actions runs two jobs on Ubuntu with Python 3.12.

- `fixtures` runs unit tests with the small source fixtures. Tests that require the full corpus are skipped.
- `full-corpus` runs `fetch`, `import`, and `check-data`, then runs the full suite, including acceptance scenarios A–E. The strict runner fails on any skip and records the Git commit, source lock SHA-256, and Python and SQLite versions.

To run the full suite locally, build the corpus using the setup commands above, then run `PYTHONPATH=src python3 scripts/run_tests_strict.py`. The last recorded local run is in [`docs/test-log.txt`](docs/test-log.txt).

## Known limitations

- Topic, reference, and care-subject detection use deterministic English rules that can miss unusual wording.
- **English translation coverage.** The project translation records are empty until the pilot is written. The tool shows original-language text, word-level English glosses (TAHOT), and short project-written reading aids labeled `AI INFERENCE`. See the [translation plan](docs/english-translation-plan.md) for the pilot and later phases.
- **Unverified verse numbering.** When a Catholic verse lacks a mapped row, `lookup` and `ask` can show text with the same chapter and verse label from the preferred source. The output identifies the source and states that its numbering and verse boundaries are unverified. Chapters with known differences are excluded. See [the fallback rules](docs/retrieval.md#same-label-fallback).
- **Psalm numbering.** Most Psalm verses lack verified verse alignment. For Catholic-numbered references with only chapter alignment, the tool reports the gap and suggests available source references. For example, `Psalms 82:3` suggests `tahot:Psa 82:3` and `swete:27 81:3`. The equivalence of those verse labels is unverified.
- **Curated rules and topics.** Topic recognition uses English keywords and phrases. Unusual wording can miss a topic or match a wrong one. A direct rule can exist even when the curated list has no match.
- **Safety triage** uses English rules that can miss emergencies. The rules also treat some ordinary questions as urgent, such as asking whether it is wrong to read news about a shooting. They allow any number of intervening words between an auxiliary and a danger word within a sentence and recognize present passive forms with `being` or `getting`. When there are no signs of actual danger, the hypothetical exception allows either an empty phrase or a generic actor with optional adverbs between the hypothetical marker and the danger word. Words that start with a capital letter never count as adverbs. Questions about defending dependents require a generic actor for the exception. Use `--i-am-safe` to continue when you are safe.
- Care-subject detection can miss some phrasings. When it cannot identify the person who needs care, it uses "the family member who needs care".
- **Comparison editions not consulted:** NA28, UBS6, BHS, BHQ, the Dead Sea Scrolls, and the Göttingen Septuagint.
- **External summaries.** The model must refer to evidence only by existing claim IDs in square brackets, such as `[C3]`. The tool removes summaries that contain unknown IDs, book names or abbreviations, restricted source terms, any digit outside a claim ID, or spelled-out number patterns that could be references. The evidence audit records the reason. A displayed summary is labeled `AI INFERENCE`. Its meaning is unverified against the sources, and the verified claims take precedence. Provider tests use simulated responses. Live behavior is unverified.
- The curated doctrine catalog is small (selected CCC and Dei Verbum paragraphs).

See [`docs/citation-audit.md`](docs/citation-audit.md) for the manual citation check.

## Future work (priority order)

1. A larger curated question index, so that common questions get relevant passages ([`docs/reading-design.md`](docs/reading-design.md)).
2. An independent evaluation set for answer meaning and passage relevance (new dilemmas, pairs that differ in one decisive fact, relevance of counter-evidence), written by a reviewer who did not write the rules.
3. Verse-level Psalm alignment between Hebrew, Septuagint, and Nova Vulgata numbering.
4. A project English translation from the original languages, with English editions as references only (plan and workload estimate: [`docs/english-translation-plan.md`](docs/english-translation-plan.md); phases need owner approval).
5. A larger, audited doctrine catalog. The theft topic uses Scripture alone. CCC 2401, 2408, and 2409 are missing from the local catalog. Verify those paragraphs before adding them with the existing CCC 2412.
6. Better topic recognition (lemma-based matching; optional model assistance with the same verification rules).
7. Textual-variant data beyond the SBLGNT apparatus.
8. A live, opt-in test of the external provider.
9. A safety notice for input that is not in English, because safety triage and topic matching support English only (agy).
10. Provider hardening: treat a timeout as "data may have been sent", and check the returned summary with safety triage (agy).
11. Create the history directory with mode 0700, so that SQLite side files are private (agy).
12. Before wide public promotion: a safety evaluation set reviewed by a crisis-support professional, with measured false-negative and false-positive rates. Until then the safety triage rules are frozen (north star version 1.4).

See [`docs/agent-feedback-round2.md`](docs/agent-feedback-round2.md) for more suggestions and open owner decisions.

## Project documents

- [`bible-north-star.md`](bible-north-star.md): mission and principles.
- [`docs/master-implementation-prompt.md`](docs/master-implementation-prompt.md): the original brief.
- [`docs/agent-feedback-round1.md`](docs/agent-feedback-round1.md): feedback from Codex, Antigravity (agy), and Claude Code.
- [`docs/agent-feedback-round2.md`](docs/agent-feedback-round2.md): feedback after the MVP from Codex, Claude Code, and Antigravity (agy), the catch-up review results, and the round-3 outcome.
- [`docs/schema.md`](docs/schema.md), [`docs/retrieval.md`](docs/retrieval.md), [`docs/deliberation.md`](docs/deliberation.md): design.
