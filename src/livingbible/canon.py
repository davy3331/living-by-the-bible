"""Catholic book names and an offline audit of the pinned text files."""

from collections import defaultdict
from itertools import groupby
import json
from pathlib import Path
import re
from xml.etree import ElementTree

from .sources import load_lock, sha256_file


TAHOT_ROW = re.compile(r"^([A-Za-z0-9]+)\.(\d+)\.(\d+)(?:\((\d+)\.(\d+)\))?#\S+\t[^\t\r\n]+")
SBLGNT_REFERENCE = re.compile(r".+ (\d+):(\d+)")
VERSE_LABEL = re.compile(r"(\d+)(.*)")


def load_canon(root: Path) -> dict:
    return json.loads((root / "data" / "canon" / "catholic.json").read_text(encoding="utf-8"))


def resolve_book(canon: dict, name: str) -> dict | None:
    normalized = " ".join(name.casefold().split())
    for book in canon["books"]:
        names = (book["id"], book["name"], *book["aliases"])
        if normalized in (" ".join(alias.casefold().split()) for alias in names):
            return book
    return None


def _text_references(source_id: str, path: Path) -> tuple[dict, dict]:
    references = defaultdict(list)
    hebrew_references = defaultdict(list)
    if source_id == "sblgnt":
        book = ElementTree.parse(path).getroot()
        current = None
        for node in book.iter():
            if node.tag == "verse-number":
                match = SBLGNT_REFERENCE.fullmatch(node.attrib["id"])
                if match is None:
                    raise ValueError(f"Invalid SBLGNT reference in {path.name}.")
                current = match.groups()
            elif node.tag == "w" and current and (node.text or "").strip():
                references[book.attrib["id"]].append(current)
                current = None
        return references, hebrew_references

    swete_code = path.name.split(".")[0].lstrip("0")
    with path.open(encoding="utf-8-sig") as stream:
        for line in stream:
            if source_id == "tahot":
                match = TAHOT_ROW.match(line)
                if match is None:
                    continue
                code, chapter, verse, hebrew_chapter, hebrew_verse = match.groups()
                hebrew_references[code].append((hebrew_chapter or chapter, hebrew_verse or verse))
            else:
                if not line.strip():
                    continue
                label, _ = line.split(maxsplit=1)
                code, chapter, verse = label.split(".")
                if code != swete_code:
                    raise ValueError(f"Unexpected Swete label {label} in {path.name}.")
            references[code].append((chapter, verse))
    return references, hebrew_references


def _inventory(root: Path, sources: dict) -> tuple[dict, dict]:
    inventory = {}
    hebrew_references = {}
    for source_id, source in sources.items():
        inventory[source_id] = {}
        for file in source["files"]:
            if file["kind"] != "text":
                continue
            relative_path = Path(source_id) / file["path"]
            path = root / "data" / "raw" / relative_path
            if sha256_file(path) != file["sha256"]:
                raise ValueError(f"SHA-256 mismatch for {relative_path}. Run fetch to repair the cache.")
            references, alternate = _text_references(source_id, path)
            if not references:
                raise ValueError(f"No text labels found in {relative_path}.")
            for code, labels in references.items():
                if code in inventory[source_id]:
                    raise ValueError(f"Duplicate book code {code} for {source_id}.")
                inventory[source_id][code] = (relative_path.as_posix(), labels)
            hebrew_references.update(alternate)
    return inventory, hebrew_references


def _select_chapters(labels: list, chapter_range: list | None) -> list:
    if chapter_range:
        start, end = chapter_range
        return [(chapter, verse) for chapter, verse in labels
                if chapter.isdecimal() and start <= int(chapter) <= end]
    return labels


def _location(inventory: dict, mapping: dict, pattern: str | None = None) -> dict:
    code = mapping["code"]
    path, all_labels = inventory[code]
    labels = _select_chapters(all_labels, mapping.get("chapter_range"))
    if pattern:
        matcher = re.compile(pattern)
        labels = [(chapter, verse) for chapter, verse in labels
                  if matcher.fullmatch(f"{chapter}.{verse}")]
    if not labels:
        raise ValueError(f"No matching text labels in {path} for {mapping}.")
    return {
        **mapping,
        "cache_path": path,
        "reference_count": len(set(labels)),
        "chapter_label_count": len({chapter for chapter, _ in labels}),
        "first_reference": ".".join((code, *labels[0])),
        "last_reference": ".".join((code, *labels[-1])),
    }


def _verify_source_gap(inventory: dict, gap: dict) -> dict:
    files = inventory[gap["source"]]
    _, source_labels = files[gap["code"]]
    start, end = gap["verse_range"]
    labels = {(gap["chapter"], str(verse)) for verse in range(start, end + 1)}
    if labels.intersection(source_labels) or (
        "alternative_code" in gap and labels.difference(files[gap["alternative_code"]][1])
    ):
        raise ValueError(f"The pinned files do not confirm the book's source gap {gap}.")
    return {**gap, "verse_alignment": "unverified"}


def _verse_key(label: str) -> tuple:
    if match := VERSE_LABEL.fullmatch(label):
        return int(match[1]), match[2]
    return -1, label


def chapter_label_findings(labels: list, expected_count: int | None) -> dict:
    """Check ordered source labels using an optional Catholic chapter count."""
    chapters = defaultdict(list)
    for (chapter, verse), _ in groupby(labels):
        chapters[chapter].append(verse)
    numbers = sorted(int(chapter) for chapter in chapters if chapter.isdecimal() and int(chapter))
    gaps = set(range(min(numbers), max(numbers))) - set(numbers) if numbers else set()
    expected = {str(number) for number in range(1, expected_count + 1)} if expected_count else set()
    runs = [chapter for chapter, _ in groupby(chapter for chapter, verse in labels)
            if chapter.isdecimal() and int(chapter)]
    first = {}
    last = {}
    terminal_jumps = {}
    for chapter, verses in chapters.items():
        opening = _verse_key(verses[0])
        closing = _verse_key(verses[-1])
        if opening[0] not in (0, 1) or opening > min(map(_verse_key, verses)):
            first[chapter] = verses[0]
        if closing[0] < 0 or closing < max(map(_verse_key, verses)):
            last[chapter] = verses[-1]
        previous = next((verse for verse in reversed(verses[:-1]) if verse != verses[-1]), None)
        if previous is not None and closing[0] - _verse_key(previous)[0] > 1:
            terminal_jumps[chapter] = (previous, verses[-1])
    return {
        "missing": sorted(expected - chapters.keys(), key=int),
        "extra": sorted(chapters.keys() - expected, key=_verse_key) if expected_count else [],
        "skipped": [str(chapter) for chapter in sorted(gaps)],
        "chapter_order": runs if any(int(a) >= int(b) for a, b in zip(runs, runs[1:])) else [],
        "first": first,
        "last": last,
        "terminal_jumps": terminal_jumps,
    }


def _chapter_notes(prefix: str, findings: dict) -> list[str]:
    notes = []
    fields = ("missing", "extra", "skipped", "chapter_order")
    terms = ("missing", "extra", "skipped within the source range", "nonascending chapter runs")
    differences = [f"{term} {', '.join(findings[field])}"
                   for field, term in zip(fields, terms) if findings[field]]
    if differences:
        notes.append(f"{prefix} labels show " + " and ".join(differences) + ".")
    for boundary in ("first", "last"):
        if findings[boundary]:
            labels = ", ".join(f"{chapter}.{verse}" for chapter, verse in findings[boundary].items())
            notes.append(f"{prefix} has unusual {boundary} verse labels in file order ({labels}).")
    if findings["terminal_jumps"]:
        labels = ", ".join(f"{chapter}.{first} to {chapter}.{last}"
                           for chapter, (first, last) in findings["terminal_jumps"].items())
        notes.append(f"{prefix} skips verse numbers at the end of chapters ({labels}).")
    return notes


def _book_chapter_notes(source: str, book: dict, inventory: dict, hebrew: dict) -> list[str]:
    mappings = book["sources"][source]
    notes = []
    chapters = []
    prefix = f"{source} chapter audit {book['id']}"
    for mapping in mappings:
        code = mapping["code"]
        _, all_labels = inventory[code]
        chapter_range = None if book["id"] == "Ps" else mapping.get("chapter_range")
        labels = _select_chapters(all_labels, chapter_range)
        chapters.extend(dict.fromkeys(chapter for chapter, _ in labels))
        notes.extend(_chapter_notes(f"{prefix} ({code})", chapter_label_findings(labels, None)))
        if source == "tahot":
            alternate = hebrew[code]
            findings = chapter_label_findings(alternate, book["chapter_count"])
            notes.extend(_chapter_notes(f"{prefix} (Hebrew labels)", findings))
            pairs = {(int(chapter), int(other_chapter))
                     for (chapter, _), (other_chapter, _) in zip(labels, alternate)
                     if chapter != other_chapter}
            if pairs:
                shifts = ", ".join(f"{primary} to {alternate}" for primary, alternate in sorted(pairs))
                notes.append(f"{prefix} has English-to-Hebrew chapter changes for some text ({shifts}).")
    if chapters:
        chapter_labels = [(chapter, "1") for chapter in dict.fromkeys(chapters)]
        findings = chapter_label_findings(chapter_labels, book["chapter_count"])
        findings["skipped"] = []
        findings["chapter_order"] = []
        notes.extend(_chapter_notes(prefix, findings))
    elif book["testament"] == ("NT" if source == "sblgnt" else "OT"):
        notes.append(f"{prefix} has no text entry and all {book['chapter_count']} chapters are absent.")
    return notes


def audit_coverage(root: Path) -> dict:
    """Count distinct text labels in verified files in source order."""
    canon = load_canon(root)
    sources = load_lock(root)["sources"]
    inventory, hebrew = _inventory(root, sources)
    assigned_codes = {source: set() for source in sources}
    chapter_ranges = defaultdict(list)
    chapter_discrepancies = {source: [] for source in sources}
    books = []
    for book in canon["books"]:
        row = {"id": book["id"], "sources": {}}
        if alternatives := book.get("verified_alternatives"):
            row["verified_alternatives"] = alternatives
        if gaps := book.get("known_source_gaps"):
            row["known_source_gaps"] = [_verify_source_gap(inventory, gap) for gap in gaps]
        for source_id in sources:
            mappings = book["sources"][source_id]
            assigned_codes[source_id].update(mapping["code"] for mapping in mappings)
            for mapping in mappings:
                if book["id"] != "Ps" and "chapter_range" in mapping:
                    chapter_ranges[source_id, mapping["code"]].append(mapping["chapter_range"])
            row["sources"][source_id] = {
                "present": bool(mappings),
                "locations": [_location(inventory[source_id], mapping) for mapping in mappings],
            }
            notes = chapter_discrepancies[source_id]
            notes.extend(_book_chapter_notes(source_id, book, inventory[source_id], hebrew))
            prefix = f"{source_id} chapter audit {book['id']}"
            notes.extend(f"{prefix} {note}" for note in
                         book.get("chapter_numbering_notes", {}).get(source_id, []))
        for shift in book.get("verified_chapter_shifts", []):
            source_id, code = shift["source"], shift["code"]
            _, labels = inventory[source_id][code]
            observed = {int(chapter) for chapter, _ in labels if chapter.isdecimal()}
            start, end = shift["source_range"]
            first, last = shift["catholic_range"]
            if (not set(range(start, end + 1)) <= observed
                    or not 1 <= first <= last <= book["chapter_count"]
                    or end - start != last - first):
                raise ValueError(f"Chapter labels do not support the documented range for {book['id']}.")
            row.setdefault("verified_chapter_shifts", []).append(shift)
            chapter_discrepancies[source_id].append(
                f"{source_id} chapter audit {book['id']} ({code}) uses source labels "
                f"{start}–{end} for Catholic chapters {first}–{last}."
            )
        books.append(row)

    swete_other = []
    for entry in canon["swete_other"]:
        code = entry.get("swete_code", entry["code"])
        assigned_codes["swete"].add(code)
        location = _location(inventory["swete"], {**entry, "code": code})
        location["code"] = entry["code"]
        swete_other.append(location)
        if "swete_code" not in entry:
            _, labels = inventory["swete"][code]
            chapter_discrepancies["swete"].extend(_chapter_notes(
                f"swete chapter audit {entry['name']} ({code})",
                chapter_label_findings(labels, None),
            ))
            if note := entry.get("chapter_numbering_note"):
                chapter_discrepancies["swete"].append(f"swete chapter audit {entry['name']} ({code}) {note}")
    for source_id, codes in assigned_codes.items():
        unassigned = inventory[source_id].keys() - codes
        if unassigned:
            raise ValueError(f"Unclassified book codes for {source_id}: {sorted(unassigned)}.")
    for (source_id, code), ranges in chapter_ranges.items():
        _, labels = inventory[source_id][code]
        covered = {str(chapter) for start, end in ranges for chapter in range(start, end + 1)}
        outside = [(chapter, verse) for chapter, verse in labels if chapter not in covered]
        if outside:
            prefix = f"{source_id} chapter audit file {code} outside the mapped chapter ranges"
            extras = sorted({chapter for chapter, _ in outside}, key=_verse_key)
            chapter_discrepancies[source_id].append(f"{prefix} has extra labels {', '.join(extras)}.")
            chapter_discrepancies[source_id].extend(_chapter_notes(
                prefix, chapter_label_findings(outside, None),
            ))

    additions = []
    for entry in canon["additions"]:
        additions.append({
            "id": entry["id"],
            "name": entry["name"],
            "presence": "verified",
            "verse_alignment": "unverified",
            "locations": [
                _location(inventory["swete"], {"code": code}, entry["label_pattern"])
                for code in entry["swete_codes"]
            ],
        })

    return {
        "completeness": "unverified",
        "revisions": {key: item["revision"] for key, item in sources.items()},
        "licenses": {key: item["license"] for key, item in sources.items()},
        "chapter_discrepancies": chapter_discrepancies,
        "books": books,
        "additions": additions,
        "swete_other": swete_other,
    }
