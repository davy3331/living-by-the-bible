"""Map source numbering and apply explicit verse-boundary evidence."""

from dataclasses import dataclass
import json
import re


# Numbering rules for the acceptance passages and their context.
SBLGNT_RANGES = {
    ("Mark", "6"): range(27, 36),
    ("1Tim", "5"): range(3, 17),
    ("Matt", "5"): range(34, 49),
    ("Matt", "18"): range(15, 36),
    ("John", "7"): range(50, 54),
    ("John", "8"): range(1, 14),
    ("Luke", "19"): range(1, 11),
    ("1Cor", "10"): range(23, 34),
}

# These pinned headings use ordinary or reused verse labels.
SWETE_PSALM_HEADINGS = {
    (22, 32): "Ψαλμὸς",
    (23, 6): "Ψαλμὸς",
    (113, 9): "Ἁλληλουιά",
    (114, 26): "Ἁλληλουιά",
    (115, 9): "Ἁλληλουιά",
    (146, 10): "Ἀλληλουιά",
    (147, 11): "Αλληλουιά",
    (150, 9): "Ἁλληλουιά",
}


@dataclass(frozen=True)
class Mapping:
    book: str
    chapter: str | None
    verse: str | None
    status: str
    canon_status: str = "catholic"
    addition_id: str | None = None
    kind: str = "text"
    note: str | None = None
    evidence_url: str | None = None


def load_boundary_evidence(root):
    path = root / "data/canon/boundary-evidence.json"
    entries = json.loads(path.read_text(encoding="utf-8"))
    evidence = {}
    for entry in entries:
        for source_verse, targets in entry["source_verses"].items():
            key = (entry["source"], entry["source_book"], entry["source_chapter"], source_verse)
            if key in evidence or not targets or len(targets) != len(set(targets)):
                raise ValueError(f"Invalid boundary evidence for {key}.")
            evidence[key] = (entry, targets)
    return evidence


def book_index(canon):
    index = {}
    for book in canon["books"]:
        for source, locations in book["sources"].items():
            for location in locations:
                index.setdefault((source, location["code"]), []).append((book, location))
    return index


def in_chapter_range(chapter, location):
    bounds = location.get("chapter_range")
    return bounds is None or chapter.isdecimal() and bounds[0] <= int(chapter) <= bounds[1]


def addition_index(canon):
    by_code = {}
    for entry in canon["additions"]:
        for code in entry["swete_codes"]:
            by_code.setdefault(code, []).append((entry["id"], re.compile(entry["label_pattern"])))
    return by_code


def catholic_reference(source, row, index, additions, exclusions, boundaries):
    chapter, verse = row.chapter, row.verse
    for book, location in index.get((source, row.book), ()):
        if in_chapter_range(chapter, location):
            break
    else:
        for entry in exclusions:
            if (source == "swete" and row.book == entry.get("swete_code", entry["code"])
                    and in_chapter_range(chapter, entry)):
                return (Mapping(entry["code"], None, None, "outside_canon", entry["canon_status"]),)
        raise ValueError(f"Unclassified label {source} {row.book}.{chapter}.{verse}.")

    book_id = book["id"]
    kind = row.kind
    addition = None
    if source == "swete":
        addition = next((name for name, pattern in additions.get(row.book, ())
                         if pattern.fullmatch(f"{chapter}.{verse}")), None)
        chapter, verse, kind = _swete_reference(row, book, addition)
    elif source == "tahot":
        chapter, verse = _tahot_reference(row, book_id)
    elif int(verse) not in SBLGNT_RANGES.get((book_id, chapter), ()):
        chapter, verse = None, None

    key = (source, row.book, row.chapter, row.verse)
    if key in boundaries:
        entry, targets = boundaries[key]
        target_chapter = entry["catholic_chapter"]
        if entry["status"] == "boundary_verified" and (target_chapter, targets, kind) != (chapter, [verse], "text"):
            raise ValueError(f"Checked boundary evidence disagrees with the numbering rule for {key}.")
        return tuple(Mapping(book_id, target_chapter, target, entry["status"], addition_id=addition,
                             kind=kind, note=entry["note"], evidence_url=entry["evidence_url"])
                     for target in targets)
    status = "numbering_mapped" if verse is not None else "chapter_only" if chapter is not None else "unverified"
    return (Mapping(book_id, chapter, verse, status, addition_id=addition, kind=kind),)


def _tahot_reference(row, book):
    chapter, verse = row.hebrew_chapter, row.hebrew_verse
    if book in {"Joel", "Mal"} or book == "Exod" and chapter == "21":
        return chapter, verse
    if book == "Ps" and chapter in {"9", "10", "23", "114", "115", "116", "147", "150"}:
        return chapter, verse
    return None, None


def _swete_reference(row, book, addition):
    code, chapter, verse, kind = row.book, row.chapter, row.verse, row.kind
    if code == "27":
        return _psalm_reference(row)
    if code == "19":
        target, mapped_verse = _esther_reference(chapter, verse, addition)
        return target, mapped_verse, kind
    if code in {"54", "55", "58", "59"}:
        # The two Greek forms use different verse boundaries.
        target = "13" if code in {"54", "55"} else "14"
        opening_numbered = code in {"54", "55", "59"} and verse in {"1", "2"}
        return target, verse if opening_numbered else None, kind
    if code in {"56", "57"} and addition == "Dan.3":
        return "3", verse if code == "57" and verse in {"24", "25"} else None, kind
    if code == "52":
        return "6", verse if 1 <= int(verse) <= 7 else None, "heading" if verse == "0" else kind
    if code == "39":
        if chapter == "2" and int(verse) >= 28:
            return "3", str(int(verse) - 27), kind
        return "4" if chapter == "3" else chapter, verse, kind
    if code == "47":
        if chapter == "4":
            return "3", str((19, 20, 21, 23, 24, 22)[int(verse) - 1]), kind
        return chapter, verse if (chapter, verse) == ("3", "18") else None, kind
    if code == "2" and chapter == "21":
        return chapter, verse if verse in {"23", "24", "25"} else None, kind
    if code == "13" and chapter in {"20", "21"}:
        return str(41 - int(chapter)), None, kind
    if code == "34" and chapter == "0":
        return None, None, "prologue"
    for shift in book.get("verified_chapter_shifts", ()):
        start, end = shift["source_range"]
        if code == shift["code"] and start <= int(chapter) <= end:
            target = str(int(chapter) - start + shift["catholic_range"][0])
            opening_numbered = code == "33" and chapter == "16" and verse in {"1", "2", "3"}
            return target, verse if opening_numbered else None, kind
    return None, None, kind


def _esther_reference(chapter, verse, addition):
    if addition == "Esth.A":
        if verse == "3" or int(verse) >= 12:
            # The captivity and conspiracy material has different placement and boundaries.
            return None, None
        mapped_verse = {"1": "1a", "4": "1c", "10": "1i", "11": "1k"}.get(verse)
        return "1", mapped_verse
    if addition == "Esth.B":
        return "3", {"1a": "13a", "2a": "13b"}.get(verse)
    if addition == "Esth.C":
        return "4", {"1a1": "17m", "12a": "17n"}.get(verse)
    if addition == "Esth.D":
        return "5", "2a" if verse == "2b" else None
    if addition == "Esth.E":
        # Swete 8:1a includes material from Nova Vulgata 8:12c and 8:12d.
        return "8", None
    if addition == "Esth.F":
        if verse == "11":
            return None, None
        return "10", "3" + "abcdefghik"[int(verse) - 1]
    if chapter == "10" and verse in {"1a", "2a", "3a"}:
        return "10", verse[0]
    return None, None


def _psalm_reference(row):
    psalm = int(row.chapter)
    number = int(row.verse) if row.verse.isdecimal() else None
    heading = SWETE_PSALM_HEADINGS.get((psalm, number))
    kind = "heading" if heading and row.text.startswith(heading) else "text"
    mapped_verse = None
    if psalm == 9 and number is not None:
        target = 9 if number < 22 else 10
        mapped_verse = number if target == 9 else number - 21
    elif psalm == 113:
        target = 114 if kind == "heading" or number is not None and number <= 8 else 115
        if kind == "text" and number is not None:
            mapped_verse = number if target == 114 else number - 8
    elif psalm in {114, 115}:
        target = 116
        if kind == "text":
            if psalm == 114:
                mapped_verse = number
            else:
                # Source label 6 is absent. The numbering also moves the first vow.
                mapped_verse = {1: 10, 2: 11, 3: 12, 4: 13, 5: 15,
                         7: 16, 8: 17, 9: 18, 10: 19}.get(number)
    elif psalm in {146, 147}:
        target = 147
        if kind == "text" and number is not None:
            mapped_verse = number + (11 if psalm == 147 else 0)
    elif 10 <= psalm <= 112 or 116 <= psalm <= 145:
        target = psalm + 1
        if psalm == 22:
            mapped_verse = 1 if kind == "heading" else number
    else:
        target = psalm
        if psalm in {1, 150} and kind == "text":
            mapped_verse = number
    return str(target), str(mapped_verse) if mapped_verse is not None else None, kind
