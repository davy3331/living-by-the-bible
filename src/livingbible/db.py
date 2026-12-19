"""Build a local SQLite database from checksum-verified inputs."""

import argparse
from contextlib import closing
from dataclasses import dataclass
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
import sqlite3
import sys
from tempfile import NamedTemporaryFile

from .canon import load_canon
from .crosswalk import addition_index, book_index, catholic_reference, load_boundary_evidence
from .importers import sblgnt, swete, tahot
from .sources import load_lock, sha256_file, source_url


SCHEMA = """
PRAGMA user_version = 3;
PRAGMA foreign_keys = ON;
CREATE TABLE corpus (
    mode TEXT NOT NULL CHECK (mode IN ('full', 'fixtures'))
);
CREATE TABLE source_files (
    source_id TEXT NOT NULL,
    source_path TEXT NOT NULL,
    edition TEXT NOT NULL,
    revision TEXT NOT NULL,
    license TEXT NOT NULL,
    license_url TEXT NOT NULL,
    attribution TEXT NOT NULL,
    publisher TEXT NOT NULL,
    repository TEXT NOT NULL,
    url TEXT NOT NULL,
    file_hash TEXT NOT NULL,
    PRIMARY KEY (source_id, source_path)
);
CREATE TABLE verse_text (
    id INTEGER PRIMARY KEY,
    source_id TEXT NOT NULL,
    source_path TEXT NOT NULL,
    source_book TEXT NOT NULL,
    source_chapter TEXT NOT NULL,
    source_verse TEXT NOT NULL,
    source_block INTEGER NOT NULL,
    source_order INTEGER NOT NULL,
    hebrew_chapter TEXT,
    hebrew_verse TEXT,
    language TEXT NOT NULL,
    text TEXT NOT NULL CHECK (length(text) > 0),
    glosses TEXT NOT NULL,
    word_provenance TEXT NOT NULL,
    content_hash TEXT NOT NULL,
    FOREIGN KEY (source_id, source_path) REFERENCES source_files,
    UNIQUE (source_id, source_path, source_order)
);
CREATE INDEX source_reference ON verse_text (source_id, source_book, source_chapter, source_verse);
CREATE INDEX hebrew_reference ON verse_text (source_id, source_book, hebrew_chapter, hebrew_verse);
CREATE TABLE crosswalk (
    verse_id INTEGER NOT NULL REFERENCES verse_text(id),
    alignment_order INTEGER NOT NULL,
    book_id TEXT NOT NULL,
    catholic_chapter TEXT,
    catholic_verse TEXT,
    status TEXT NOT NULL CHECK (status IN ('numbering_mapped', 'boundary_verified', 'boundary_differs',
                                         'chapter_only', 'unverified', 'outside_canon')),
    canon_status TEXT NOT NULL,
    addition_id TEXT,
    kind TEXT NOT NULL,
    alignment_note TEXT,
    alignment_evidence_url TEXT,
    PRIMARY KEY (verse_id, alignment_order),
    UNIQUE (verse_id, catholic_chapter, catholic_verse),
    CHECK ((status IN ('numbering_mapped', 'boundary_verified', 'boundary_differs')
            AND catholic_chapter IS NOT NULL AND catholic_verse IS NOT NULL)
        OR (status = 'chapter_only' AND catholic_chapter IS NOT NULL AND catholic_verse IS NULL)
        OR (status IN ('unverified', 'outside_canon')
            AND catholic_chapter IS NULL AND catholic_verse IS NULL)),
    CHECK ((status IN ('boundary_verified', 'boundary_differs')
            AND alignment_note IS NOT NULL AND alignment_evidence_url IS NOT NULL)
        OR (status NOT IN ('boundary_verified', 'boundary_differs')
            AND alignment_note IS NULL AND alignment_evidence_url IS NULL))
);
CREATE INDEX catholic_reference ON crosswalk (book_id, catholic_chapter, catholic_verse)
    WHERE catholic_verse IS NOT NULL;
CREATE INDEX addition_reference ON crosswalk (addition_id) WHERE addition_id IS NOT NULL;
CREATE VIEW verses AS
    SELECT v.*, f.edition, f.revision, f.license, f.license_url, f.attribution,
           f.publisher, f.repository, f.url, f.file_hash
    FROM verse_text v JOIN source_files f USING (source_id, source_path);
CREATE VIEW catholic_lookup AS
    SELECT v.*, x.book_id, x.catholic_chapter, x.catholic_verse, x.status AS alignment_status,
           x.alignment_note, x.alignment_evidence_url, x.kind, x.addition_id
    FROM verses v JOIN crosswalk x ON x.verse_id = v.id
    WHERE x.catholic_verse IS NOT NULL;
CREATE VIRTUAL TABLE verse_fts USING fts5(
    text, glosses, content='verse_text', content_rowid='id', tokenize='unicode61 remove_diacritics 2'
);
"""


@dataclass(frozen=True)
class Fixture:
    offset: int
    payload: bytes
    book: str


def fixture_inputs(root, sources):
    """Check extract hashes and their link to the pinned parent file."""
    folder = root / "data" / "fixtures"
    manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
    result = {}
    for item in manifest:
        source_id, source_path = item["source"], item["source_path"]
        source = sources[source_id]
        entry = next(f for f in source["files"] if f["path"] == source_path)
        path = folder / item["fixture"]
        payload = path.read_bytes()
        if (item["offset"] < 0 or item["length"] != len(payload)
                or item["revision"] != source["revision"] or item["file_sha256"] != entry["sha256"]
                or item["sha256"] != sha256(payload).hexdigest()):
            raise ValueError(f"Invalid fixture manifest entry for {path.name}.")
        result.setdefault((source_id, source_path), []).append(
            Fixture(item["offset"], payload, item["book"])
        )
    for extracts in result.values():
        extracts.sort(key=lambda extract: extract.offset)
        for left, right in zip(extracts, extracts[1:]):
            if left.offset + len(left.payload) > right.offset:
                raise ValueError("Fixture extracts overlap.")
    return result


def _read_verses(source_id, source_path, stream, fragment_book=None, *, root=None):
    if source_id == "tahot":
        return tahot(stream)
    if source_id == "sblgnt":
        return sblgnt(stream, fragment_book)
    if source_id == "swete":
        return swete(stream, Path(source_path).name.split(".")[0].lstrip("0"), root=root)
    raise ValueError(f"Unsupported source {source_id}.")


def _file_verses(root, source_id, entry, extracts):
    source_path = entry["path"]
    if extracts is not None:
        for block, fragment in enumerate(extracts, 1):
            stream = StringIO(fragment.payload.decode("utf-8-sig"))
            for row in _read_verses(source_id, source_path, stream, fragment.book):
                yield block, row
        return

    path = root / "data" / "raw" / source_id / source_path
    if not path.is_file() or sha256_file(path) != entry["sha256"]:
        raise ValueError(f"Missing or invalid source file {path}. Run fetch.")
    with path.open(encoding="utf-8-sig") as stream:
        for row in _read_verses(source_id, source_path, stream, root=root):
            yield 0, row


def _insert_verses(db, root, sources, canon, fixtures):
    index = book_index(canon)
    additions = addition_index(canon)
    boundaries = load_boundary_evidence(root)
    for source_id, source in sources.items():
        for entry in source["files"]:
            if entry["kind"] != "text":
                continue
            source_path = entry["path"]
            extracts = None if fixtures is None else fixtures.get((source_id, source_path), [])
            if extracts == []:
                continue
            db.execute("INSERT INTO source_files VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", (
                source_id, source_path, source["edition"], source["revision"], source["license"],
                source["license_url"], source["attribution"], source["publisher"], source["repository"],
                source_url(source, entry), entry["sha256"],
            ))
            order = 0
            for order, (block, row) in enumerate(_file_verses(root, source_id, entry, extracts), 1):
                mappings = catholic_reference(source_id, row, index, additions,
                                              canon["swete_other"], boundaries)
                verse = db.execute("""
                    INSERT INTO verse_text (
                        source_id, source_path, source_book, source_chapter, source_verse,
                        source_block, source_order,
                        hebrew_chapter, hebrew_verse, language, text, glosses, word_provenance, content_hash
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""", (
                    source_id, source_path, row.book, row.chapter, row.verse, block, order,
                    row.hebrew_chapter, row.hebrew_verse, row.language, row.text, row.glosses,
                    json.dumps(row.word_provenance, ensure_ascii=False, separators=(",", ":")),
                    sha256(row.text.encode("utf-8")).hexdigest(),
                ))
                db.executemany("INSERT INTO crosswalk VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", (
                    (verse.lastrowid, position, mapping.book, mapping.chapter, mapping.verse,
                     mapping.status, mapping.canon_status, mapping.addition_id, mapping.kind,
                     mapping.note, mapping.evidence_url)
                    for position, mapping in enumerate(mappings)
                ))
            if not order:
                raise ValueError(f"No text found in {source_id} {source_path}.")


def import_corpus(root: Path, destination: Path, *, fixtures: bool = False) -> None:
    """Build a replacement database and install it after the transaction succeeds."""
    sources = load_lock(root)["sources"]
    canon = load_canon(root)
    extracts = fixture_inputs(root, sources) if fixtures else None
    destination.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=destination.parent, suffix=".sqlite", delete_on_close=False) as temporary:
        path = Path(temporary.name)
        temporary.close()
        with closing(sqlite3.connect(path)) as db, db:
            db.executescript(SCHEMA)
            db.execute("INSERT INTO corpus VALUES (?)", ("fixtures" if fixtures else "full",))
            _insert_verses(db, root, sources, canon, extracts)
            db.execute("INSERT INTO verse_fts(verse_fts) VALUES ('rebuild')")
        path.replace(destination)


def run_import(root):
    try:
        import_corpus(root, root / "data" / "corpus.sqlite")
    except (OSError, ValueError, sqlite3.Error) as exc:
        print(f"Import failed. {exc}", file=sys.stderr)
        return 1
    print("Imported pinned text files into data/corpus.sqlite.")
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description="Import pinned text files into SQLite.")
    parser.add_argument("--project-root", type=Path, default=Path.cwd(),
                        help="Directory containing sources.lock.json. Defaults to the current directory.")
    return run_import(parser.parse_args(argv).project_root)


if __name__ == "__main__":
    raise SystemExit(main())
