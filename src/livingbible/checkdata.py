"""Check the curated data against the canon, doctrine audit, and optional corpus."""

from contextlib import closing
from datetime import date
from hashlib import sha256
import json
import re
import sqlite3

from .canon import load_canon
from .importers import load_swete_supplement
from .refs import parse_reference, reference_spans
from .retrieval import lookup
from .topics import ORIENTATIONS
from .translation import check_translations


_REQUIRED_FILES = {
    "deliberation-rules.json", "doctrine-audit.json", "doctrine.json",
    "passage-notes.json", "topics.json", "variants.json", "swete-supplement.json",
}
# Detect a location left over after the shared scanner finds references in prose.
_LOCATION_IN_PROSE = re.compile(r"[0-9]\s*:|(?<![0-9]):\s*[0-9]")
_LOCATION_CONTINUATION = re.compile(r"\s*[-–—−:/]|\.[0-9]")
_COMMA_CONTINUATION = re.compile(r"(?:\s*,\s*[0-9]+\w*)+")
_RELATIVE_REFERENCE = re.compile(r"(\(\s*|\b(?:that|including|see|compare)\s+)(?=[0-9]+\s*:\s*[0-9])")


def _index(records, filename, fields, problems):
    indexed = {}
    if not isinstance(records, list):
        problems.append(f"{filename}: expected a list of records.")
        return indexed
    for number, record in enumerate(records, 1):
        try:
            key = tuple(record[field] for field in fields)
            if key in indexed:
                problems.append(f"{filename}: duplicate record {key!r}.")
            else:
                indexed[key] = record
        except (KeyError, TypeError):
            problems.append(f"{filename}: record {number} has an invalid identity.")
    return indexed


def _audit_checks(catalog, audited, problems):
    for key in audited.keys() - catalog.keys():
        problems.append(f"doctrine-audit.json: unexpected audit record {key!r}.")
    for key, entry in catalog.items():
        record = audited.get(key)
        if record is None:
            problems.append(f"doctrine-audit.json: missing audit record for {key!r}.")
            continue
        try:
            retrieved = date.fromisoformat(record["retrieved_on"])
            comparison = record["summary_comparison"]
            current = (
                record["url"] == entry["url"]
                and retrieved >= date.fromisoformat(entry["retrieved_on"])
                and re.fullmatch(r"[0-9a-f]{64}", record["page_sha256"])
                and record["paragraph_located"] is True
                and record["summary_sha256"] == sha256(entry["summary"].encode("utf-8")).hexdigest()
                and comparison["reviewer"]
                and comparison["session_id"]
                and date.fromisoformat(comparison["date"]) <= retrieved
                and comparison["result"] == "pass"
            )
        except (KeyError, TypeError, ValueError, AttributeError):
            current = False
        if not current:
            problems.append(f"doctrine-audit.json: audit record for {key!r} is not current and passing.")


def _topic_references(topics, catalog, problems):
    for (topic_id,), topic in topics.items():
        origin = f"topics.json ({topic_id!r})"
        for field in ("primary_passages", "counter_passages"):
            passages = topic.get(field)
            if not isinstance(passages, list) or not passages:
                problems.append(f"{origin}: {field} must be a nonempty list.")
                continue
            for reference in passages:
                yield origin, reference
        links = topic.get("doctrine")
        if not isinstance(links, list) or (not links and topic_id != "theft"):
            problems.append(f"{origin}: expected doctrine links.")
            continue
        for link in links:
            if (not isinstance(link, list) or len(link) != 2 or not isinstance(link[0], str)
                    or type(link[1]) is not int or tuple(link) not in catalog):
                problems.append(f"{origin}: unknown doctrine link {link!r}.")


def _prose_references(value, origin, canon, problems, *, book=None):
    if isinstance(value, dict):
        for key, child in value.items():
            yield from _prose_references(child, f"{origin}.{key}", canon, problems, book=book)
    elif isinstance(value, list):
        for number, child in enumerate(value, 1):
            yield from _prose_references(child, f"{origin}[{number}]", canon, problems, book=book)
    elif isinstance(value, str):
        if book:
            value = _RELATIVE_REFERENCE.sub(lambda match: f"{match[0]}{book} ", value)
        offset = 0
        spans = list(reference_spans(canon, value))
        for number, (start, end) in enumerate(spans):
            for _ in _LOCATION_IN_PROSE.finditer(value, offset, start):
                problems.append(f"{origin}: unrecognized passage reference in {value!r}.")
            # A comma continuation stops where the next reference (for example "1 Corinthians 13:4") starts.
            limit = spans[number + 1][0] if number + 1 < len(spans) else len(value)
            continuation = _COMMA_CONTINUATION.match(value[:limit], end)
            offset = continuation.end() if continuation else end
            if not continuation and _LOCATION_CONTINUATION.match(value, end):
                problems.append(f"{origin}: malformed passage reference in {value!r}.")
            else:
                yield origin, value[start:offset]
        for _ in _LOCATION_IN_PROSE.finditer(value, offset):
            problems.append(f"{origin}: unrecognized passage reference in {value!r}.")


def _note_references(notes, canon, problems):
    if not isinstance(notes, list):
        problems.append("passage-notes.json: expected a list of records.")
        return
    for number, note in enumerate(notes, 1):
        origin = f"passage-notes.json (record {number})"
        if not isinstance(note, dict):
            problems.append(f"{origin}: expected a passage note.")
            continue
        reference = note.get("reference")
        yield origin, reference
        book = None
        if isinstance(reference, str):
            try:
                parsed = parse_reference(canon, reference)
            except ValueError:
                pass  # The main reference check reports this error.
            else:
                book = f"{parsed.source_id}:{parsed.book}" if parsed.source_id else parsed.book
        prose = {key: value for key, value in note.items() if key != "reference"}
        yield from _prose_references(prose, origin, canon, problems, book=book)


def _reading_references(topics, canon, problems):
    text_fields = ("key_point", "orientation_reason", "author")
    fields = {*text_fields, "orientation", "changes_if", "doctrine", "label"}
    for (topic_id,), topic in topics.items():
        if "reading" not in topic:
            continue
        origin = f"topics.json ({topic_id!r}).reading"
        block = topic["reading"]
        if not isinstance(block, dict):
            problems.append(f"{origin}: expected an object.")
            continue
        if block.keys() != fields:
            problems.append(f"{origin}: expected exactly these fields: {', '.join(sorted(fields))}.")
        for field in text_fields:
            if not isinstance(block.get(field), str) or not block[field].strip():
                problems.append(f"{origin}: {field} must be nonempty text.")
        reason = block.get("orientation_reason")
        if isinstance(reason, str) and re.search(r"[.!?]\s+\S", reason.strip()):
            problems.append(f"{origin}: orientation_reason must be one sentence.")
        if block.get("label") != "AI INFERENCE":
            problems.append(f"{origin}: label must be AI INFERENCE.")
        if block.get("orientation") not in ORIENTATIONS:
            problems.append(f"{origin}: invalid orientation {block.get('orientation')!r}.")
        changes = block.get("changes_if")
        if (not isinstance(changes, list) or not 1 <= len(changes) <= 3
                or not all(isinstance(change, str) and change.strip() for change in changes)):
            problems.append(f"{origin}: changes_if must contain one to three nonempty strings.")
        doctrine = block.get("doctrine")
        topic_doctrine = topic.get("doctrine")
        # The existing theft topic has no doctrine links.
        minimum = 0 if topic_id == "theft" and topic_doctrine == [] else 1
        if not isinstance(doctrine, list):
            problems.append(f"{origin}: doctrine must be a list.")
        else:
            if not minimum <= len(doctrine) <= 3:
                problems.append(f"{origin}: doctrine must contain {minimum} to three links.")
            for link in doctrine:
                if (not isinstance(link, list) or len(link) != 2 or not isinstance(link[0], str)
                        or type(link[1]) is not int):
                    problems.append(f"{origin}: invalid doctrine link {link!r}.")
                elif not isinstance(topic_doctrine, list) or link not in topic_doctrine:
                    problems.append(f"{origin}: doctrine link {link!r} is not in the topic.")
        for field in ("key_point", "orientation_reason", "changes_if"):
            yield from _prose_references(block.get(field), f"{origin}.{field}", canon, problems)


def _resolution_checks(database, canon, references, problems):
    with closing(sqlite3.connect(database.absolute().as_uri() + "?mode=ro", uri=True)) as db:
        for origin, reference in references:
            try:
                evidence = lookup(db, canon, reference, context=0)
            except ValueError as exc:
                problems.append(f"{origin}: {reference!r} cannot be resolved. {exc}")
                continue
            if not evidence["matches"] or evidence["missing"] or evidence["withheld"]:
                problems.append(f"{origin}: {reference!r} does not resolve to a complete passage.")
                continue
            for row in evidence["matches"]:
                if not any(m["canon_status"] == "catholic" and m["kind"] == "text" for m in row["alignments"]):
                    problems.append(f"{origin}: {reference!r} has no Catholic text alignment for "
                                    f"{row['source_id']}:{row['source_book']} "
                                    f"{row['source_chapter']}:{row['source_verse']}.")


def check_data(root, database=None, *, notices=None):
    """Return a list of problems and whether the supplied corpus exists."""
    folder = root / "data" / "curated"
    files = _REQUIRED_FILES | {path.name for path in folder.glob("*.json")}
    data, problems = {}, []
    for filename in sorted(files):
        try:
            if filename == "swete-supplement.json":
                load_swete_supplement(folder / filename)
                continue
            data[filename] = json.loads((folder / filename).read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            problems.append(f"{filename}: {exc}")

    identity = ("document_id", "paragraph")
    catalog = _index(data.get("doctrine.json", []), "doctrine.json", identity, problems)
    audited = _index(data.get("doctrine-audit.json", []), "doctrine-audit.json", identity, problems)
    if "doctrine.json" in data and "doctrine-audit.json" in data:
        _audit_checks(catalog, audited, problems)

    topics = _index(data.get("topics.json", []), "topics.json", ("id",), problems)
    references = list(_topic_references(topics, catalog, problems))

    corpus_available = database is not None and database.exists()
    problems.extend(check_translations(root, database if corpus_available else None, notices=notices))
    try:
        canon = load_canon(root)
    except (OSError, ValueError) as exc:
        return [*problems, f"Catholic canon: {exc}"], corpus_available

    references.extend(_prose_references(data.get("deliberation-rules.json"),
                                        "deliberation-rules.json", canon, problems))
    references.extend(_note_references(data.get("passage-notes.json", []), canon, problems))
    references.extend(_reading_references(topics, canon, problems))
    parsed = []
    for origin, reference in references:
        if not isinstance(reference, str):
            problems.append(f"{origin}: invalid passage reference {reference!r}.")
            continue
        try:
            parse_reference(canon, reference)
        except ValueError as exc:
            problems.append(f"{origin}: {exc}")
        else:
            parsed.append((origin, reference))

    if corpus_available:
        try:
            _resolution_checks(database, canon, parsed, problems)
        except sqlite3.Error as exc:
            problems.append(f"Corpus database: {exc}")
    return problems, corpus_available
