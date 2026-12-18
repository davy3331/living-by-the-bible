"""Report text availability and known gaps from an imported corpus."""

import argparse
from collections import defaultdict, namedtuple
from contextlib import closing
from itertools import groupby, permutations
import json
from pathlib import Path
import sqlite3
from tempfile import NamedTemporaryFile

from .canon import load_canon
from .sources import load_lock


CoverageRow = namedtuple("CoverageRow", (
    "source path code chapter verse book target_chapter target_verse status addition kind "
    "verse_id alignment_note alignment_evidence_url"
))


def _spans(labels):
    """Encode consecutive decimal labels as inclusive ranges."""
    numbers = sorted(int(label) for label in labels if label.isdecimal())
    spans = []
    for _, run in groupby(enumerate(numbers), key=lambda item: item[1] - item[0]):
        values = [value for _, value in run]
        spans.append(str(values[0]) if len(values) == 1 else f"{values[0]}-{values[-1]}")
    spans.extend(sorted(label for label in labels if not label.isdecimal()))
    return ",".join(spans)


def _location(rows, info):
    source_id, path, code = rows[0][:3]
    chapters = defaultdict(set)
    numeric_alignments = {"numbering_mapped": defaultdict(set), "boundary_verified": defaultdict(set)}
    chapter_only = defaultdict(set)
    differences = []
    for row in rows:
        chapters[row.chapter].add(row.verse)
        if row.status in numeric_alignments:
            numeric_alignments[row.status][row.target_chapter].add(row.target_verse)
        elif row.status == "chapter_only":
            chapter_only[row.chapter].add(row.target_chapter)
        elif row.status == "boundary_differs":
            differences.append({
                "source_chapter": row.chapter, "source_verse": row.verse,
                "catholic_chapter": row.target_chapter, "catholic_verse": row.target_verse,
                "note": row.alignment_note, "evidence_url": row.alignment_evidence_url,
            })
    return {
        "source_book": code,
        "cache_path": f"{source_id}/{path}",
        "url": info["url"],
        "file_sha256": info["file_hash"],
        "rows": len({row.verse_id for row in rows}),
        "source_label_count": sum(map(len, chapters.values())),
        "available_source_verses": {chapter: _spans(labels) for chapter, labels in chapters.items()},
        **{status: {chapter: _spans(labels) for chapter, labels in mapping.items()}
           for status, mapping in numeric_alignments.items()},
        "boundary_differs": differences,
        "chapter_only": {chapter: sorted(targets, key=int) for chapter, targets in chapter_only.items()},
        "unverified_catholic_rows": sum(row.status == "unverified" for row in rows),
    }


def _locations(rows, files):
    return [_location(list(entries), files[key[:2]])
            for key, entries in groupby(rows, key=lambda row: row[:3])]


def _local_alternatives(rows_by_source):
    aligned = defaultdict(lambda: defaultdict(set))
    for source, rows in rows_by_source.items():
        for row in rows:
            if row.status == "boundary_verified" and row.kind == "text":
                aligned[source][row.target_chapter, row.target_verse].add(f"{source}/{row.path}")

    alternatives = []
    for source, target in permutations(aligned, 2):
        shared = aligned[source].keys() & aligned[target].keys()
        if not shared:
            continue
        chapters = defaultdict(set)
        for chapter, verse in shared:
            chapters[chapter].add(verse)
        alternatives.append({
            "source": source, "use": "local",
            "basis": "shared_boundary_verified",
            "alternative_for": [target],
            "boundary_verified": {chapter: _spans(chapters[chapter])
                                  for chapter in sorted(chapters, key=int)},
            "cache_paths": sorted({path for reference in shared for path in aligned[source][reference]}),
        })
    return alternatives


def _missing_label_ranges(rows):
    labels = defaultdict(set)
    for _, _, code, chapter, verse, *_ in rows:
        if chapter.isdecimal() and verse.isdecimal():
            labels[code, chapter].add(int(verse))
    return [
        {"source_book": code, "source_chapter": chapter, "labels": _spans(missing),
         "meaning": "missing_source_labels; Catholic verse alignment unverified"}
        for (code, chapter), verses in labels.items()
        if (missing := {str(verse) for verse in range(1, max(verses) + 1) if verse not in verses})
    ]


def _known_gaps(book, source, rows, mode):
    if mode == "fixtures":
        return []
    labels = {(code, chapter, verse) for _, _, code, chapter, verse, *_ in rows}
    gaps = []
    for gap in book.get("known_source_gaps", []):
        if gap["source"] != source:
            continue
        code, chapter = gap["code"], gap["chapter"]
        first, last = gap["verse_range"]
        expected = {(code, chapter, str(v)) for v in range(first, last + 1)}
        alternate = set()
        if "alternative_code" in gap:
            alternate = {(gap["alternative_code"], chapter, str(v)) for v in range(first, last + 1)}
        if expected & labels or not alternate <= labels:
            raise ValueError(f"The imported rows do not confirm the audited gap {gap}.")
        gaps.append({**gap, "verse_alignment": "unverified"})
    return gaps


def _anomalies(audit):
    statuses = {}
    for source, findings in audit["chapter_discrepancies"].items():
        entries = []
        for finding in findings:
            if "has no text entry" in finding:
                status = "source_gap"
            elif source == "tahot" and "English-to-Hebrew chapter changes" in finding:
                status = "source_alias_imported"
            elif source == "swete" and (any(fragment in finding for fragment in (
                    "uses source labels 11–23", "uses source labels 16–20",
                    "file 52 at source chapter 0", "keeps Susanna and Bel",
                    "uses source 2:28–32", "uses source chapter 4 for the closing portion",
                    "combines Catholic Psalms 9 and 10", "uses prologue for addition A",
                ))):
                status = "mapped_with_limits"
            elif source == "swete" and any(
                f"chapter audit {name} (" in finding
                for name in ("Esdras A", "3 Maccabees", "Odes", "Psalms of Solomon")
            ):
                status = "outside_canon"
            else:
                status = "unverified"
            entries.append({"finding": finding, "status": status})
        statuses[source] = entries
    return statuses


def _addition_gaps(addition_id, rows, mode):
    if not rows or mode != "full" or addition_id != "Dan.3":
        return []
    labels = {(code, verse) for _, _, code, _, verse, *_ in rows}
    if any(("57", v) in labels or ("56", v) not in labels for v in ("71", "72")):
        raise ValueError("The imported rows do not confirm the audited Daniel 3 label gap.")
    return [{"source": "swete", "source_book": "57", "source_chapter": "3",
             "missing_source_labels": "71-72", "alternative_source_book": "56",
             "verse_alignment": "unverified"}]


def coverage_matrix(db, root: Path) -> dict:
    canon = load_canon(root)
    lock = load_lock(root)["sources"]
    audit = json.loads((root / "data/canon/source-coverage.json").read_text(encoding="utf-8"))
    mode = db.execute("SELECT mode FROM corpus").fetchone()[0]
    columns = "source_id source_path url file_hash revision license".split()
    pinned = {(source, entry["path"]): (metadata["revision"], entry["sha256"], metadata["license"])
              for source, metadata in lock.items() for entry in metadata["files"]}
    files = {}
    for row in db.execute(f"SELECT {', '.join(columns)} FROM source_files"):
        info = dict(zip(columns, row))
        if pinned.get((row[0], row[1])) != (info["revision"], info["file_hash"], info["license"]):
            raise ValueError("The database source metadata differs from the source lock.")
        files[row[0], row[1]] = info
    by_book = defaultdict(list)
    by_addition = defaultdict(list)
    records = db.execute("""
        SELECT v.source_id, v.source_path, v.source_book, v.source_chapter, v.source_verse,
               x.book_id, x.catholic_chapter, x.catholic_verse, x.status, x.addition_id, x.kind,
               v.id, x.alignment_note, x.alignment_evidence_url
        FROM verse_text v JOIN crosswalk x ON x.verse_id = v.id
        ORDER BY v.source_id, v.source_path, v.source_order, x.alignment_order
    """)
    for row in records:
        record = CoverageRow(*row)
        by_book[record.book, record.source].append(record)
        if record.addition:
            by_addition[record.addition].append(record)

    books = []
    for book in canon["books"]:
        book_id = book["id"]
        sources = {}
        for source, metadata in lock.items():
            rows = by_book[book_id, source]
            applicable = book["testament"] == ("NT" if source == "sblgnt" else "OT")
            availability = ("outside_source_scope" if not applicable else
                            "fixture_subset" if mode == "fixtures" else
                            "present" if rows else "absent")
            sources[source] = {
                "availability": availability,
                "license": metadata["license"],
                "available_rows": len({row.verse_id for row in rows}),
                "local_files": _locations(rows, files),
                "missing_portions": {
                    "whole_book": availability == "absent",
                    "known_gaps": _known_gaps(book, source, rows, mode),
                    "canonical_additions": [entry["id"] for entry in canon["additions"]
                                            if mode == "full" and source == "tahot"
                                            and entry["id"].split(".")[0] == book_id],
                    "internal_source_label_gaps": _missing_label_ranges(rows) if mode == "full" else [],
                    "catholic_verse_completeness": "unverified" if applicable else "out_of_scope",
                },
            }
        local_alternatives = _local_alternatives({source: by_book[book_id, source] for source in sources})
        books.append({
            "id": book_id,
            "name": book["name"],
            "catholic_chapter_count": book["chapter_count"],
            "sources": sources,
            "verified_alternatives": [*local_alternatives, *book.get("verified_alternatives", [])],
        })

    additions = [{
        "id": entry["id"],
        "name": entry["name"],
        "availability": "present" if by_addition[entry["id"]] else "unverified",
        "absent_from": ["tahot"] if mode == "full" else [],
        "locations": _locations(by_addition[entry["id"]], files),
        "known_gaps": _addition_gaps(entry["id"], by_addition[entry["id"]], mode),
        "verse_completeness": "unverified",
    } for entry in canon["additions"]]
    return {
        "schema_version": 3,
        "mode": mode,
        "completeness": "unverified",
        "revisions": {source: metadata["revision"] for source, metadata in lock.items()},
        "books": books,
        "additions": additions,
        "swete_other": [{
            "id": entry["code"],
            "name": entry["name"],
            "canon_status": entry["canon_status"],
            "local_files": _locations(by_book[entry["code"], "swete"], files),
        } for entry in canon["swete_other"]],
        "anomalies": _anomalies(audit),
        "source_notes": {source: [note for note in metadata["discrepancies"]
                                  if note not in audit["chapter_discrepancies"][source]]
                         for source, metadata in lock.items()},
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description="Generate the coverage matrix from SQLite.")
    parser.add_argument("--project-root", type=Path, default=Path.cwd())
    root = parser.parse_args(argv).project_root
    database = root / "data/corpus.sqlite"
    with closing(sqlite3.connect(f"{database.resolve().as_uri()}?mode=ro", uri=True)) as db:
        report = coverage_matrix(db, root)
    path = root / "docs/coverage-matrix.json"
    with NamedTemporaryFile(dir=path.parent, mode="w", encoding="utf-8",
                            delete_on_close=False) as temporary:
        json.dump(report, temporary, indent=2, ensure_ascii=False)
        temporary.write("\n")
        temporary.close()
        Path(temporary.name).replace(path)
    print(f"Wrote coverage for {len(report['books'])} Catholic books to docs/coverage-matrix.json.")


if __name__ == "__main__":
    main()
