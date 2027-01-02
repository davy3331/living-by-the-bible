"""Read verse groups from the three pinned source formats."""

from dataclasses import dataclass
from hashlib import sha256
from itertools import groupby
import json
from pathlib import Path
import re
from unicodedata import normalize
from xml.etree import ElementTree

SBLGNT_REFERENCE = re.compile(r".+ (\d+):(\d+)")


TAHOT_WORD_REFERENCE = re.compile(r"^([A-Za-z0-9]+)\.(\d+)\.(\d+)(?:\((\d+)\.(\d+)\))?#\S+=\S+\t")


@dataclass(frozen=True)
class Verse:
    book: str
    chapter: str
    verse: str
    text: str
    language: str
    glosses: str = ""
    hebrew_chapter: str | None = None
    hebrew_verse: str | None = None
    kind: str = "text"
    word_provenance: tuple[dict, ...] = ()


def tahot(stream):
    def tokens():
        for line in stream:
            match = TAHOT_WORD_REFERENCE.match(line)
            if match is None:
                continue
            book, chapter, verse, hebrew_chapter, hebrew_verse = match.groups()
            marked_reference, word, _, gloss, _, grammar, meaning, spelling, *_ = line.split("\t")
            if not word and not (meaning or spelling):
                continue
            reference, text_type = marked_reference.split("=", 1)
            labels = (book, chapter, verse, hebrew_chapter or chapter, hebrew_verse or verse)
            word = word.replace("/", "").replace("\\", "").replace("־ ", "־")
            provenance = {"reference": reference, "text_type": text_type,
                          "meaning_variants": meaning, "spelling_variants": spelling}
            yield labels, word, gloss, grammar[:1], provenance

    for labels, group in groupby(tokens(), key=lambda token: token[0]):
        book, chapter, verse, hebrew_chapter, hebrew_verse = labels
        parts = []
        glosses = []
        languages = set()
        provenance = []
        position = 0
        for _, word, gloss, language, source_word in group:
            if word and parts and not parts[-1].endswith("־"):
                parts.append(" ")
                position += 1
            end = position + len(word)
            provenance.append({**source_word, "start": position, "end": end})
            if word:
                parts.append(word)
                glosses.append(gloss)
                if language in {"A", "H"}:
                    languages.add(language)
            position = end
        language = "he+arc" if languages == {"H", "A"} else "arc" if languages == {"A"} else "he"
        yield Verse(book, chapter, verse, "".join(parts), language, " ".join(glosses).strip(),
                    hebrew_chapter, hebrew_verse, "heading" if verse == "0" else "text",
                    tuple(provenance))


def sblgnt(stream, fragment_book=None):
    if fragment_book is None:
        root = ElementTree.parse(stream).getroot()
        book = root.attrib["id"]
    else:
        book = fragment_book
        fragment = re.sub(r"</?p>", "", stream.read())
        root = ElementTree.fromstring(f"<book>{fragment}</book>")

    reference = None
    parts = []
    words = 0
    for node in root.iter():
        if node.tag == "verse-number":
            if reference and words:
                yield Verse(book, *reference, " ".join("".join(parts).split()), "grc")
            match = SBLGNT_REFERENCE.fullmatch(node.attrib["id"])
            if match is None:
                raise ValueError(f"Invalid SBLGNT reference {node.attrib['id']!r}.")
            reference = match.groups()
            parts = []
            words = 0
        elif reference:
            if node.tag == "w":
                parts.append(node.text or "")
                words += bool(node.text)
            elif node.tag == "suffix":
                parts.append(node.text or " ")
            elif node.tag == "prefix":
                parts.append(node.text or "")
    if reference and words:
        yield Verse(book, *reference, " ".join("".join(parts).split()), "grc")


def _swete_rows(stream, expected_book):
    def tokens():
        for line in stream:
            if line.strip():
                label, word = line.split(maxsplit=1)
                book, chapter, verse = label.split(".")
                if book != expected_book:
                    raise ValueError(f"Unexpected Swete label {label}.")
                yield (book, chapter, verse), word.strip()

    for labels, group in groupby(tokens(), key=lambda token: token[0]):
        yield Verse(*labels, " ".join(word for _, word in group), "grc")


# Each range starts at the pinned row where a printed page was skipped.
_SWETE_PAGES = {
    "33": ("3", 4, 17, "oldtestamentingr02swetuoft", "608"),
    "59": ("1", 36, 42, "theoldtestamenti03swetuoft", "593"),
}

# Books with damaged verses that the supplement replaces as a whole.
_SWETE_REPAIRED = {"20"}


def load_swete_supplement(path):
    data = json.loads(path.read_text(encoding="utf-8"))
    try:
        return _validate_swete_supplement(data)
    except (KeyError, TypeError, AttributeError) as exc:
        raise ValueError(f"Malformed Swete supplement in {path}: {exc}") from exc


def _validate_swete_supplement(data):
    if (type(data.get("schema_version")) is not int or data["schema_version"] != 1
            or data.get("id") != "swete-supplement"):
        raise ValueError("Invalid Swete supplement id or schema version.")
    expected = {}
    for code, (chapter, first, last, scan, page) in _SWETE_PAGES.items():
        for number in range(first, last + 1):
            part = "end" if number == first else "full"
            if code == "33" and number == last:
                part = "start"
            expected[code, chapter, str(number)] = (part, scan, page)

    segments = {}
    for item in data["segments"]:
        key = item["source_code"], item["chapter"], item["verse"]
        if expected.pop(key, None) != (item["part"], item["scan"], item["printed_page"]):
            raise ValueError(f"Unexpected Swete supplement segment or part {key}.")
        scan = data["scans"][item["scan"]]
        if (not re.fullmatch("[0-9a-f]{64}", item["image_sha256"])
                or any(item[k] != scan[k] for k in ("printed_page", "leaf", "image_sha256"))):
            raise ValueError(f"Invalid Swete scan metadata for {key}.")
        text = normalize("NFC", item["text"])
        if not text.strip() or sha256(text.encode()).hexdigest() != item.get("text_sha256"):
            raise ValueError(f"Invalid Swete text_sha256 for {key}.")
        segments[key] = {**item, "text": text, "supplement_id": data["id"]}
    if expected:
        raise ValueError(f"Missing Swete supplement segments {list(expected)}.")
    _swete_repairs(data)
    return segments


def _swete_repairs(data):
    """Verses whose damaged pinned text is replaced from the printed edition: key -> (pinned hash, spans)."""
    repairs = {}
    for item in data["repairs"]["verses"]:
        key = item["source_code"], item["chapter"], item["verse"]
        parts = [segment["part"] for segment in item["segments"]]
        if key in repairs or key[0] in _SWETE_PAGES or parts not in (["full"], ["start", "end"]):
            raise ValueError(f"Unexpected Swete repair {key}.")
        spans = []
        for segment in item["segments"]:
            page = data["repairs"]["scans"][segment["scan"]]["pages"][segment["printed_page"]]
            text = segment["text"]
            if not re.fullmatch("[0-9a-f]{64}", page["image_sha256"]):
                raise ValueError(f"Invalid Swete scan metadata for {key}.")
            if (not text.strip() or text != normalize("NFC", text)
                    or sha256(text.encode()).hexdigest() != segment["text_sha256"]):
                raise ValueError(f"Invalid Swete text_sha256 for {key}.")
            spans.append((text, {
                "supplement_id": data["id"], "scan": segment["scan"],
                "printed_page": segment["printed_page"], "image_sha256": page["image_sha256"],
                "part": segment["part"], "text_sha256": segment["text_sha256"],
            }))
        repairs[key] = item["pinned_text_sha256"], spans
    if {key[0] for key in repairs} != _SWETE_REPAIRED:
        raise ValueError("Unexpected books in the Swete repairs.")
    return repairs


def _joined_verse(book, chapter, verse, parts):
    text = ""
    provenance = []
    for fragment, origin in parts:
        if text:
            text += " "
        provenance.append({**origin, "start": len(text), "end": len(text) + len(fragment)})
        text += fragment
    return Verse(book, chapter, verse, text, "grc", word_provenance=tuple(provenance))


def _repaired_rows(rows, repairs):
    for row in rows:
        repair = repairs.pop((row.book, row.chapter, row.verse), None)
        if repair is None:
            yield row
            continue
        pinned_hash, spans = repair
        if sha256(normalize("NFC", row.text).encode()).hexdigest() != pinned_hash:
            raise ValueError(f"Unexpected pinned Swete text at {row.book}.{row.chapter}.{row.verse}.")
        yield _joined_verse(row.book, row.chapter, row.verse, spans)
    if repairs:
        raise ValueError(f"Missing pinned Swete rows for repairs {list(repairs)}.")


def _supplemented_page(row, segments):
    chapter, first, last, _, _ = _SWETE_PAGES[row.book]
    pinned = {first: row.text}
    reference = ".".join((row.book, chapter, row.verse))
    if row.book == "33":
        start, end, extra = row.text.partition("καὶ ἄτιμον ἐπʼ ἐσχάτων τὸ γῆρας αὐτῶν·")
        if start != "καὶ γὰρ ἐν ὄψει ἀνθρώπων ἐὰν κολασθῶσιν, " or not end or extra:
            raise ValueError("Unexpected pinned Swete text at 33.3.4.")
        pinned = {first: start.rstrip(), last: end}
    elif not row.text.endswith("ἐν τῷ ῥοίζῳ τοῦ"):
        raise ValueError("Unexpected pinned Swete text at 59.1.36.")

    for number in range(first, last + 1):
        segment = segments[row.book, chapter, str(number)]
        parts = [(segment["text"], {k: segment[k] for k in (
            "supplement_id", "scan", "printed_page", "image_sha256", "part", "text_sha256"
        )})]
        if number in pinned:
            at_start = number == first
            parts.insert(0 if at_start else 1, (pinned[number], {
                "pinned_reference": reference, "part": "start" if at_start else "end",
            }))
        yield _joined_verse(row.book, chapter, str(number), parts)


def swete(stream, expected_book, *, root=Path(".")):
    rows = _swete_rows(stream, expected_book)
    # Fixture extracts can contain incomplete verses. Only join complete source files.
    if root is None or expected_book not in _SWETE_PAGES.keys() | _SWETE_REPAIRED:
        yield from rows
        return
    # A linked canon directory can share its curated inputs with another build.
    path = root / "data/curated/swete-supplement.json"
    if not path.exists() and (root / "data/canon").is_symlink():
        path = (root / "data/canon").resolve().parent / "curated" / path.name
    if expected_book in _SWETE_REPAIRED:
        repairs = _swete_repairs(json.loads(path.read_text(encoding="utf-8")))
        yield from _repaired_rows(rows, {k: v for k, v in repairs.items() if k[0] == expected_book})
        return
    segments = load_swete_supplement(path)
    chapter, first, _, _, _ = _SWETE_PAGES[expected_book]
    found = False
    for row in rows:
        if (row.book, row.chapter, row.verse) not in segments:
            yield row
            continue
        if found or row.verse != str(first):
            raise ValueError(f"Unexpected pinned Swete row {row.book}.{row.chapter}.{row.verse}.")
        yield from _supplemented_page(row, segments)
        found = True
    if not found:
        raise ValueError(f"Missing pinned Swete row {expected_book}.{chapter}.{first}.")
