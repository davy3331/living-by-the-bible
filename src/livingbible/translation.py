"""Read and check project translation records without network access."""

from collections import defaultdict
from contextlib import closing
from datetime import date
from functools import lru_cache
from hashlib import sha256
import json
import re
import sqlite3
from unicodedata import combining, normalize
from zipfile import BadZipFile, ZipFile

from .canon import load_canon
from .db import fixture_inputs
from .importers import TAHOT_WORD_REFERENCE
from .retrieval import lookup
from .sources import gated_translation_references, load_lock, sha256_file, translation_reference_path

_FIXED = {"label": "AI INFERENCE", "kind": "project translation", "license": "CC BY-SA 4.0"}
_SOURCE_LABELS = ("source_id", "source_path", "source_book", "source_chapter", "source_verse")
RECORD_KEY_FIELDS = (*_SOURCE_LABELS, "source_occurrence")
_NOTE_KINDS = ("hard reading", "original image", "generic person", "term exception",
               "reference coverage", "textual uncertainty", "unit or name")
_REVIEW_STATUSES = ("draft", "in review", "reviewed")
_HEX = re.compile(r"[0-9a-f]+")
_STRONG = re.compile(r"(?<![A-Za-z0-9])H[0-9]{4}(?:[A-Z]+)?(?![A-Za-z0-9])")
_TAHOT_HEADWORD = re.compile(r"(H[0-9]{4}[A-Z]*)=([^={}\\/]+)=")
_HEBREW_ACCENTS = re.compile(r"[\u0591-\u05af\u05bd]")
_LORD_GOD = re.compile(r"\bLord\s+GOD\b")
_TRANSLATION_DIR = ("data", "curated", "translation")


def load_records(root):
    """Yield a location and record, or raise an error for an unreadable file."""
    folder = root.joinpath(*_TRANSLATION_DIR, "records")
    for path in sorted(folder.glob("*.json")):
        try:
            content = path.read_bytes()
        except OSError as exc:
            raise ValueError(f"{path.name}: {exc}") from exc
        yield from _parse_records(path.name, content)


def _parse_records(name, content):
    try:
        records = json.loads(content.decode("utf-8"))
    except ValueError as exc:
        raise ValueError(f"{name}: {exc}") from exc
    if not isinstance(records, list):
        raise ValueError(f"{name}: expected a list of translation records.")
    for index, record in enumerate(records, 1):
        yield f"translation/records/{name} record {index}", record


def _record_key(record):
    key = tuple(record.get(field) for field in RECORD_KEY_FIELDS)
    if all(_text(label) for label in key[:-1]) and type(key[-1]) is int and key[-1] > 0:
        return key
    return None


def load_display_records(root):
    """Index records once for a reading. Ignore ambiguous or unusable records.

    The caller must not change the result: identical file content reuses it.
    """
    folder = root.joinpath(*_TRANSLATION_DIR, "records")
    try:
        return _display_index(tuple((path.name, path.read_bytes()) for path in sorted(folder.glob("*.json"))))
    except (OSError, ValueError):
        # check-data reports the file error. A reading can still show the original text.
        return {}


@lru_cache(maxsize=1)
def _display_index(files):
    records, seen = {}, set()
    for name, content in files:
        for _, record in _parse_records(name, content):
            key = _record_key(record) if isinstance(record, dict) else None
            if key is None:
                continue
            if key in seen:
                records.pop(key, None)
            elif _display_fields_valid(record):
                records[key] = record
            seen.add(key)
    return records


def _display_fields_valid(record):
    notes = record.get("notes")
    return (all(record.get(field) == value for field, value in _FIXED.items())
            and _digest(record.get("content_hash"), 64)
            and _text(record.get("english")) and record.get("review_status") in _REVIEW_STATUSES
            and isinstance(notes, list)
            and all(isinstance(note, dict) and note.get("kind") in _NOTE_KINDS
                    and _text(note.get("text")) for note in notes))


def _text(value):
    return isinstance(value, str) and bool(value.strip())


def _digest(value, length):
    return isinstance(value, str) and len(value) == length and _HEX.fullmatch(value) is not None


def _date(value):
    try:
        return date.fromisoformat(value).isoformat() == value
    except (TypeError, ValueError):
        return False


def _words(text):
    text = text.casefold().replace("'", "").replace("’", "")
    return tuple(re.findall(r"[^\W_]+", text))


def reference_verses(path):
    """Read public-domain verse text from the pinned USFM archive."""
    with ZipFile(path) as archive:
        for member in archive.namelist():
            if not member.lower().endswith((".usfm", ".sfm")):
                continue
            text = archive.read(member).decode("utf-8-sig")
            book = re.search(r"^\\id\s+(\w+)", text, re.MULTILINE)
            if not book:
                continue
            text = re.sub(r"\\(f|x|vp)\s.*?\\\1\*", "", text, flags=re.DOTALL)
            text = re.sub(r"\\\+?w\s+([^|\\]*)(?:\|[^\\]*)?\\\+?w\*", r"\1", text)
            text = re.sub(r"\\ref\s+([^|\\]*)(?:\|[^\\]*)?\\ref\*", r"\1", text)
            text = re.sub(r"^\\(?:s\d*|ms\d*|r|d|qa|cl|sp|rem)\b(?:(?!\\[cv]\s)[^\n])*",
                          "", text, flags=re.MULTILINE)
            markers = re.split(r"\\([cv])\s+(\S+)", text)
            chapter = ""
            for marker, label, body in zip(markers[1::3], markers[2::3], markers[3::3]):
                if marker == "c":
                    chapter = label
                elif chapter:
                    body = re.sub(r"\\\+?[\w-]+(?:\*|[ \t]?)", "", body)
                    verse = " ".join(body.split())
                    if verse:
                        yield book[1], chapter, label, verse


def _compared_editions(record, editions, report):
    compared = set()
    refs = record.get("references_compared")
    if not isinstance(refs, list):
        report("references_compared must be a list")
        return compared
    for ref in refs:
        edition_id = ref.get("edition_id") if isinstance(ref, dict) else None
        if not _text(edition_id) or edition_id not in editions:
            report(f"references_compared must name a gated edition, got {edition_id!r}")
        elif ref.get("sha256") != editions[edition_id]["sha256"]:
            report(f"reference SHA-256 mismatch for {edition_id}")
        elif edition_id in compared:
            report(f"duplicate reference edition {edition_id}")
        else:
            compared.add(edition_id)
    return compared


def _record_fields(record, editions, report):
    for field, value in _FIXED.items():
        if record.get(field) != value:
            report(f"{field} must be {value!r}")
    for field in (*_SOURCE_LABELS, "english"):
        if not _text(record.get(field)):
            report(f"{field} must be a nonempty string")
    occurrence = record.get("source_occurrence")
    if type(occurrence) is not int or occurrence < 1:
        report("source_occurrence must be a positive integer")
    for field, length in (("content_hash", 64), ("source_revision", 40)):
        if not _digest(record.get(field), length):
            report(f"{field} must contain {length} lowercase hexadecimal digits")
    english = record.get("english")
    if _text(english) and "world english bible" in " ".join(_words(english)):
        report("english contains the name World English Bible")
    translator = record.get("translator")
    if (not isinstance(translator, dict) or not _text(translator.get("agent"))
            or not _date(translator.get("date"))):
        report("translator must give an agent and an ISO date (YYYY-MM-DD)")
    if record.get("review_status") not in _REVIEW_STATUSES:
        report("invalid review_status")

    compared = _compared_editions(record, editions, report)
    notes = record.get("notes")
    if not isinstance(notes, list):
        report("notes must be a list")
        return
    for index, note in enumerate(notes, 1):
        if not isinstance(note, dict):
            report(f"note {index} must be an object")
            continue
        kind = note.get("kind")
        if kind not in _NOTE_KINDS:
            report(f"invalid note kind for note {index}: {kind!r}")
        if not _text(note.get("text")):
            report(f"note {index} needs nonempty text")
        if kind == "hard reading" or "reference_edition" in note:
            edition = note.get("reference_edition")
            if not _text(edition) or edition not in compared:
                report(f"note {index} reference_edition must name a verified comparison")


def _hebrew_headword(text):
    return _HEBREW_ACCENTS.sub("", normalize("NFD", text.strip()))


def _tahot_word_data(lines):
    """Index base Strong numbers and headwords by the exact stored word keys."""
    words = {}
    for line in lines:
        if not TAHOT_WORD_REFERENCE.match(line):
            continue
        fields = line.split("\t", 12)
        if len(fields) < 5:
            continue
        word_key = tuple(fields[0].split("=", 1))
        tagged = set(_STRONG.findall(fields[4]))
        headwords = {number[:5]: set() for number in tagged}
        if len(fields) > 11:
            for number, headword in _TAHOT_HEADWORD.findall(fields[11]):
                if number in tagged:
                    headwords[number[:5]].update(_hebrew_headword(form) for form in headword.split(",")
                                                 if form.strip())
        words[word_key] = headwords
    return words


def _tahot_file_words(root, row, lock, extracts=None):
    source_path = row["source_path"]
    pin = next((entry for entry in lock["sources"]["tahot"]["files"]
                if entry["path"] == source_path and entry["sha256"] == row["file_hash"]), None)
    if pin is None:
        raise ValueError(f"no source file pin for TAHOT {source_path}")
    if extracts is not None:
        parts = extracts.get(("tahot", source_path), [])
        if not parts:
            raise ValueError(f"missing TAHOT fixture data for {source_path}")
        words = {}
        for part in parts:
            words.update(_tahot_word_data(part.payload.decode("utf-8-sig").splitlines()))
        return words
    path = root / "data" / "raw" / "tahot" / source_path
    if not path.is_file() or sha256_file(path) != row["file_hash"]:
        raise ValueError(f"missing or invalid TAHOT word data for {source_path}. Run livingbible fetch")
    with path.open(encoding="utf-8-sig") as stream:
        return _tahot_word_data(stream)


def _row_word_data(root, row, lock, cache, extracts=None):
    path = row["source_path"]
    if path not in cache:
        cache[path] = _tahot_file_words(root, row, lock, extracts)
    provenance = row["word_provenance"]
    if isinstance(provenance, str):
        provenance = json.loads(provenance)
    return [cache[path][word["reference"], word["text_type"]] for word in provenance]


def _missing_divine_names(words, english):
    if any("H3068" in word for word in words) and not re.search(r"\bLORD\b", english):
        yield "H3068", "LORD"
    if not any("H3069" in word for word in words):
        return
    # Use the adjacency of the titles in the original, in either order.
    positions = [index for index, word in enumerate(words) if "H3069" in word]
    paired = [any("H0136" in neighbor
                  for neighbor in words[max(0, index - 1):index + 2]) for index in positions]
    if any(paired) and not _LORD_GOD.search(english):
        yield "H3069 with Adonai", "Lord GOD"
    if not all(paired) and not re.search(r"\bGOD\b", _LORD_GOD.sub("", english)):
        yield "standalone H3069", "GOD"


def _source_occurrences(root):
    path = root.joinpath(*_TRANSLATION_DIR, "source-occurrences.json")
    if not path.exists() and not root.joinpath(*_TRANSLATION_DIR, "glossary.json").exists():
        return {}
    return {tuple(labels): hashes for labels, hashes in json.loads(path.read_text(encoding="utf-8"))}


def _occurrence_rows(db, labels, repeated):
    cursor = db.cursor()
    cursor.row_factory = sqlite3.Row
    # The unary + stops SQLite from sorting with the (source_id, source_path, source_order) index,
    # which scans a complete source file. SQLite then uses the source_reference index.
    rows = cursor.execute("""
        SELECT * FROM verses WHERE source_id = ? AND source_path = ? AND source_book = ?
                               AND source_chapter = ? AND source_verse = ?
        ORDER BY +source_order
    """, labels).fetchall()
    if repeated is None:
        return dict(enumerate(rows, 1))

    full_hashes = repeated.get(labels)
    if full_hashes is None:
        return {1: rows[0]} if len(rows) == 1 else {}
    occurrences, matches = defaultdict(list), defaultdict(list)
    for occurrence, digest in enumerate(full_hashes, 1):
        occurrences[digest].append(occurrence)
    for row in rows:
        matches[row["content_hash"]].append(row)
    return {occurrence: row for digest, positions in occurrences.items()
            if len(positions) == len(matches[digest])
            for occurrence, row in zip(positions, matches[digest])}


def _find_source_group(db, labels, occurrence, digest, repeated):
    full_hashes = repeated.get(labels) if repeated is not None else None
    if full_hashes and occurrence <= len(full_hashes) and digest != full_hashes[occurrence - 1]:
        return None, True
    return _occurrence_rows(db, labels, repeated).get(occurrence), False


class SourceGroups:
    """Resolve stable source group keys from corpus rows or their citations."""

    def __init__(self, db, root):
        self.db = db
        mode = db.execute("SELECT mode FROM corpus").fetchone()[0]
        self.repeated = _source_occurrences(root) if mode == "fixtures" else None

    def key(self, row):
        labels = tuple(row[field] for field in _SOURCE_LABELS)
        for occurrence, candidate in _occurrence_rows(self.db, labels, self.repeated).items():
            if (candidate["source_order"] == row["source_order"]
                    and candidate["content_hash"] == row["content_hash"]):
                return (*labels, occurrence)
        return None


def find_display_record(groups, records, row):
    """Return the translation for the exact group and content hash, if present."""
    record = records.get(groups.key(row))
    if record and record["content_hash"] == row["content_hash"]:
        return record
    return None


def _check_rows(root, database, records, lock, problems):
    word_cache = {}
    with closing(sqlite3.connect(database.absolute().as_uri() + "?mode=ro", uri=True)) as db:
        db.row_factory = sqlite3.Row
        is_fixture = db.execute("SELECT mode FROM corpus").fetchone()[0] == "fixtures"
        repeated = _source_occurrences(root) if is_fixture else None
        extracts = None
        for origin, record, key in records:
            *labels, occurrence = key
            digest = record.get("content_hash")
            row, hash_mismatch = _find_source_group(db, tuple(labels), occurrence, digest, repeated)
            if hash_mismatch or (row is not None and digest != row["content_hash"]):
                problems.append(f"{origin}: content_hash does not match the corpus row.")
            if row is None:
                if not hash_mismatch:
                    problems.append(f"{origin}: no corpus row for source_id, source_path, source_book, "
                                    f"source_chapter, source_verse and source_occurrence {key!r}.")
                continue
            if record.get("source_revision") != row["revision"]:
                problems.append(f"{origin}: source_revision does not match the corpus row.")
            if row["content_hash"] != sha256(row["text"].encode("utf-8")).hexdigest():
                problems.append(f"{origin}: stored corpus text does not match its content_hash.")
            english = record.get("english")
            if row["source_id"] != "tahot" or not _text(english):
                continue
            try:
                if is_fixture and extracts is None:
                    extracts = fixture_inputs(root, lock["sources"])
                words = _row_word_data(root, row, lock, word_cache, extracts)
                for strong, form in _missing_divine_names(words, english):
                    problems.append(f"{origin}: TAHOT YHWH ({strong}) requires {form}.")
            except (OSError, ValueError, KeyError) as exc:
                problems.append(f"{origin}: could not check TAHOT divine-name data: {exc}.")


def _greek_tokens(text):
    plain = "".join(c for c in normalize("NFD", text.casefold()) if not combining(c))
    return re.findall(r"[α-ω]+", plain)


def greek_form_present(text, form):
    """Check a reviewed whole word or phrase, with case and diacritics folded."""
    words, expected = _greek_tokens(text), _greek_tokens(form)
    return bool(expected) and any(words[i:i + len(expected)] == expected for i in range(len(words)))


def _contains_tahot_lemma(words, expected):
    for index in range(len(words)):
        adjacent = words[index:index + len(expected)]
        if not expected.keys() <= set().union(*adjacent):
            continue
        for number, lemma in expected.items():
            forms = set().union(*(word.get(number, ()) for word in adjacent))
            if _hebrew_headword(lemma) not in forms:
                break
        else:
            return bool(expected)
    return False


def _glossary_reference(entry, example):
    if example.startswith("Swete "):
        return "swete:" + example.removeprefix("Swete ")
    source = "tahot" if entry["source_language"] == "he" else "sblgnt"
    return f"{source}:{example}"


def _psalm_title_rows(db, example):
    """TAHOT rows of a Psalm title (verse 0). Lookup treats titles as headings, not verse text."""
    match = re.fullmatch(r"Psa (\d+):0", example)
    if not match:
        return []
    cursor = db.cursor()
    cursor.row_factory = sqlite3.Row
    return [dict(row) for row in cursor.execute(
        "SELECT * FROM verses WHERE source_id = 'tahot' AND source_book = 'Psa'"
        " AND source_chapter = ? AND source_verse = '0'"
        " AND EXISTS (SELECT 1 FROM crosswalk WHERE verse_id = verses.id AND kind = 'heading')", (match[1],))]


def check_glossary(root, database):
    """Check documented glossary evidence and classify every curated TAHOT Strong number."""
    folder = root.joinpath(*_TRANSLATION_DIR)
    entries = json.loads((folder / "glossary.json").read_text(encoding="utf-8"))
    defaults = json.loads((folder / "tahot-common-defaults.json").read_text(encoding="utf-8"))
    lock = load_lock(root)
    canon = load_canon(root)
    topics = json.loads((root / "data" / "curated" / "topics.json").read_text(encoding="utf-8"))
    cache, problems = {}, []
    with closing(sqlite3.connect(database.absolute().as_uri() + "?mode=ro", uri=True)) as db:
        for entry in entries:
            lemma = entry["lemma"]
            examples = entry["source_examples"]
            if not examples:
                problems.append(f"{lemma}: no source examples.")
            if entry["source_language"] == "grc" and set(examples) != set(entry.get("source_forms", {})):
                problems.append(f"{lemma}: source_forms must correspond to every source example.")
                continue
            if entry["source_language"] == "he":
                strong_numbers = entry["strong_numbers"]
                parts = lemma.split()
                if not strong_numbers or len(parts) != len(strong_numbers):
                    problems.append(f"{lemma}: expected one headword per Strong number.")
                    continue
                expected = dict(zip(strong_numbers, parts, strict=True))
            for example in examples:
                try:
                    rows = lookup(db, canon, _glossary_reference(entry, example), context=0)["matches"]
                    if not rows and entry["source_language"] == "he":
                        rows = _psalm_title_rows(db, example)
                except ValueError as exc:
                    problems.append(f"{lemma}: {example}: {exc}")
                    continue
                if entry["source_language"] == "he":
                    found = any(_contains_tahot_lemma(_row_word_data(root, row, lock, cache), expected)
                                for row in rows)
                else:
                    forms = entry["source_forms"].get(example, [])
                    found = bool(forms) and all(any(greek_form_present(row["text"], form) for row in rows)
                                                for form in forms)
                if not found:
                    evidence = "TAHOT Strong number and headword" if entry["source_language"] == "he" else "source form"
                    problems.append(f"{lemma}: no matching {evidence} in {example}.")
        curated = {reference for topic in topics for kind in ("primary_passages", "counter_passages")
                   for reference in topic[kind]}
        covered = {number for entry in entries for number in entry.get("strong_numbers", [])}
        observed = {}
        for reference in sorted(curated):
            for row in lookup(db, canon, reference, context=0)["matches"]:
                if row["source_id"] != "tahot":
                    continue
                label = f"{row['source_book']} {row['source_chapter']}:{row['source_verse']}"
                for number in set().union(*_row_word_data(root, row, lock, cache)):
                    # TAHOT codes from H9000 are grammar and typography tags.
                    if number < "H9000":
                        observed.setdefault(number, set()).add(label)
        for number in sorted(observed.keys() - covered - defaults.keys()):
            problems.append(f"{number} has no glossary entry or common default: "
                            f"{', '.join(sorted(observed[number]))}.")
        for number in sorted(defaults.keys() - (observed.keys() - covered)):
            problems.append(f"{number}: common-default entry is unused or already in the glossary.")
    return problems

def check_translations(root, database=None, *, notices=None):
    """Return problems in records, corpus links, and local reference archives."""
    problems = []
    loaded = []
    try:
        loaded.extend(load_records(root))
    except (OSError, ValueError) as exc:
        problems.append(f"Translation records: {exc}")
    # A project root used only for curated passage checks may omit the source lock.
    if not loaded and not (root / "sources.lock.json").exists():
        return problems
    try:
        lock = load_lock(root)
        editions = gated_translation_references(lock)
    except (OSError, ValueError) as exc:
        return [*problems, f"Translation source lock: {exc}"]

    records, seen, candidates = [], set(), {}
    for origin, record in loaded:
        if not isinstance(record, dict):
            problems.append(f"{origin}: expected an object.")
            continue

        def report(message):
            problems.append(f"{origin}: {message}.")

        _record_fields(record, editions, report)
        key = _record_key(record)
        if key is not None:
            if key in seen:
                report(f"duplicate corpus row {key!r}")
            seen.add(key)
            records.append((origin, record, key))
        english = record.get("english")
        if _text(english):
            normalized = _words(english)
            if len(normalized) > 8:
                candidates.setdefault(normalized, []).append(origin)

    if records and database is not None and database.is_file():
        try:
            _check_rows(root, database, records, lock, problems)
        except (OSError, ValueError, sqlite3.Error) as exc:
            problems.append(f"Translation corpus database: {exc}")

    missing_archives = []
    for edition_id, entry in editions.items():
        path = translation_reference_path(root, edition_id)
        if not path.exists():
            missing_archives.append(edition_id)
            continue
        try:
            if sha256_file(path) != entry["sha256"]:
                problems.append(f"Translation reference {edition_id}: local file SHA-256 mismatch. Run fetch.")
                continue
            if candidates:
                reported = set()
                for book, chapter, verse, text in reference_verses(path):
                    for origin in candidates.get(_words(text), []):
                        if origin not in reported:
                            problems.append(f"{origin}: english is identical to {edition_id} "
                                            f"{book} {chapter}:{verse} after normalization.")
                            reported.add(origin)
        except (OSError, ValueError, BadZipFile) as exc:
            problems.append(f"Translation reference {edition_id}: {exc}")
    if notices is not None and missing_archives:
        editions_list = ", ".join(missing_archives)
        notices.append(f"Translation reference archives unavailable ({editions_list}). "
                       "Copy checks for these editions were skipped. "
                       "Run livingbible fetch --translation-references to download them.")
    return problems
