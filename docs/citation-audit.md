# Citation audit

Codex reran the automated audit on 2026-12-08 for the S6 examples. The manual checks below are from S5. Claude Code performed those checks and Antigravity reviewed them.

## Part 1: complete automated re-check

The S5 audit script checked each distinct Scripture citation in the regenerated examples A–E. It checked two properties for every cited verse row.

1. The citation's text, content hash, and source reference equal the row read directly from `data/corpus.sqlite` with SQL.
2. The cited text (whitespace removed) appears in the printed example file `examples/scenario-X.txt`.

| Scenario | Cited verse rows | Failures |
|---|---|---|
| A | 55 | 0 |
| B | 61 | 0 |
| C | 26 | 0 |
| D | 83 | 0 |
| E | 69 | 0 |
| Total | 294 | 0 |

The cited verse rows include context verses. S6 added counter-evidence in Scenario B. S6 also checked that the printed evidence audit includes each verse's source reference and full 64-character SHA-256 content hash, plus the full revision of each source used. See the [per-row audit table](citation-audit-table.md).

Limit of Part 1: it proves that the output quotes the local database exactly. It does not prove that the local database is the correct text of the edition. Part 2 checks this for a sample.

## Part 2: manual spot-check against the editions

The following passages were read by hand in the output, and their words were compared with the raw pinned source files (SBLGNT XML `<w>` elements, Swete text lines, TAHOT word rows), not with the database. Punctuation and whitespace were ignored. This is a sample, not a complete check.

| Scenario | Passage | Source | Result |
|---|---|---|---|
| A | Mark 6:31 | SBLGNT | Matches. |
| A | 1 Timothy 5:3, 5:8 | SBLGNT | Matches. |
| B | Exodus 21:24 | TAHOT (Hebrew) | Matches (Hebrew consonants compared; vowel and accent marks were not compared). |
| B | Exodus 21:24 | Swete (Greek) | Matches. |
| B | Matthew 5:38–39 | SBLGNT | Matches ("Ὀφθαλμὸν" capitalized at the start of the quotation in 5:38). |
| C | John 7:53–8:11 | SBLGNT | Matches. The output prints the passage with the SBLGNT double brackets (⟦ … ⟧). An `UNCERTAINTY` claim says that double brackets usually mark passages that editors judge to be later additions in Greek critical editions, and that this project did not check the SBLGNT introduction for the edition's own definition. |
| C | John 8:11 | SBLGNT | Reads "κρίνω". NA28 was not consulted for comparison. |
| D | Luke 19:8 | SBLGNT | Matches. |

Scenario E and the new Scenario B citations received the automated checks in Part 1.

## Doctrine references

The CCC and Dei Verbum paragraph numbers in `data/curated/doctrine.json` were checked against the official vatican.va pages during S3 (`livingbible fetch --audit-doctrine`). The vatican.va English CCC follows the 1994 edition. CCC 2483 was checked against the Latin typical edition (1997). Each entry records its `edition_basis`.

## Gaps

- NA28, UBS6, BHS, BHQ, and the Göttingen Septuagint were not consulted.
- Catholic-numbered Psalm references are not aligned for most verses; see README "Known limitations".
- No live test of the optional Claude API provider was run.
