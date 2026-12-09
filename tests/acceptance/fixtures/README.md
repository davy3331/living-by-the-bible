# Pre-S10 acceptance baselines

`scenarios-ef3ab2f.json` stores the SHA-256 hashes of the full text and canonical JSON for acceptance cases A–E at commit `ef3ab2f`.

1. Use `git archive ef3ab2f src data/canon data/curated sources.lock.json` to extract the baseline into a temporary directory.
2. From that directory, pipe each unchanged `CASES` input into `PYTHONPATH=src python3 -m livingbible ask --db <absolute-corpus-path>`. Use the pinned full corpus. The default text at that commit is the full report. Hash its exact standard output bytes and store the hexadecimal digest as `full_sha256`.
3. Run the same command with `--json`. Parse standard output, then serialize it with `json.dumps(result, sort_keys=True, ensure_ascii=False).encode("utf-8")`. Hash those bytes and store the hexadecimal digest as `json_sha256`. The current test removes the `reading` key before serialization because it was introduced in S10.

## Reading baseline before S13

`reading-7bfe525.json.gz` contains the exact CLI text and JSON output for three
questions. It was generated from a clean, detached checkout of
`7bfe525f88981dfb957956a081166b420489744a` using the pinned full corpus and
empty translation records. The gzip file contains a UTF-8 JSON object keyed
by question. Each value has the captured `text` and `json` strings from
`python3 -m livingbible ask`, with `--json` used for the second string.
