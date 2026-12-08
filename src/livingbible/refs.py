"""Parse verse references without assuming a crosswalk for unchecked labels."""

from bisect import bisect_left
from dataclasses import dataclass
from functools import lru_cache
import re

from .canon import resolve_book


_CHAPTER = r"(?:[0-9]{1,3}|[a-z]+)"
_VERSE = r"[0-9]{1,3}(?:[a-z]+[0-9]{0,2})?"
_LOCATION = (
    rf"\s+(?P<chapter>{_CHAPTER})\s*:\s*"
    rf"(?P<verse>{_VERSE})(?:\s*[-–—]\s*(?:(?P<end_chapter>{_CHAPTER})\s*:\s*)?"
    rf"(?P<end_verse>{_VERSE}))?"
)
_REFERENCE = re.compile(r"(?:(?P<source>[a-z]+):)?(?P<book>.+?)" + _LOCATION, re.IGNORECASE | re.ASCII)
_SOURCES = frozenset({"sblgnt", "swete", "tahot"})
_LABEL = re.compile(r"([0-9]+)([a-z]*[0-9]*)", re.IGNORECASE | re.ASCII)
_ORDINALS = {"first": "1", "1st": "1", "i": "1", "1": "1",
             "second": "2", "2nd": "2", "ii": "2", "2": "2",
             "third": "3", "3rd": "3", "iii": "3", "3": "3"}
_ROMAN_ORDINALS = {"i", "ii", "iii"}
_TITLE_WORDS = {"book", "epistle", "letter", "gospel"}
_TITLE_DESCRIPTION = {"epistle", "epistles", "letter", "letters", "according"}
_NUMBERED_DESCRIPTIONS = {("epistle", "of"), ("general", "epistle", "of"), ("letter", "of")}
_GOSPEL_PREFIXES = ("gospel of ", "gospel according to ")
_IGNORED_TITLE_WORDS = {"st", "saint", "the", "apostle", "holy"}
_REFERENCE_VERBS = {"read", "consult", "study", "apply", "see", "look", "compare", "consider"}
_PROSE_STARTERS = _REFERENCE_VERBS | {"is", "how", "what", "does", "did", "can", "should", "why", "please"}
_BOOK_WORD = re.compile(r"\w+")


@dataclass(frozen=True)
class Reference:
    book: str
    start: tuple[str, str]
    end: tuple[str, str]
    source_id: str | None = None


@lru_cache(maxsize=512)
def label_key(label):
    """Sort 2 before 10 and preserve suffixes such as 1a1."""
    match = _LABEL.fullmatch(label)
    return (int(match[1]), match[2].lower(), match[2]) if match else (-1, label, label)


def location_key(location):
    chapter, verse = location
    return label_key(chapter), label_key(verse)


def book_names(canon):
    """Return the canon book names and abbreviations accepted without a source prefix."""
    return {name for book in canon["books"] for name in (book["id"], book["name"], *book["aliases"])}


def base_book_names(canon):
    """Return book names and aliases with a leading canon ordinal omitted."""
    return {re.sub(r"^[123]\s*", "", name) for name in book_names(canon)}


def _resolve_book_title(canon, title_words):
    positions, words = zip(*title_words) if title_words else ((), ())
    name = " ".join(words)
    entry = resolve_book(canon, name)
    if entry:
        return entry
    for prefix in _GOSPEL_PREFIXES:
        if name.startswith(prefix):
            entry = resolve_book(canon, name.removeprefix(prefix))
            return entry if entry and entry["id"] in {"Matt", "Mark", "Luke", "John"} else None
    known_bases = {word.casefold() for word in base_book_names(canon)}
    for start in range(1, len(words)):
        base = " ".join(words[start:])
        if base in known_bases:
            ordinal = next((i for i in reversed(range(max(0, start - 6), start))
                            if words[i] in _ORDINALS and (words[i] not in _ROMAN_ORDINALS
                                                        or positions[start] - positions[i] == 1)), None)
            if ordinal is None:
                return None
            if (_TITLE_DESCRIPTION.intersection(words[max(0, start - 3):start])
                    and words[ordinal + 1:start] not in _NUMBERED_DESCRIPTIONS):
                return None
            return resolve_book(canon, f"{_ORDINALS[words[ordinal]]} {base}")
    return None


def parse_reference(canon, reference):
    """Accept a Catholic book name or a source ID and its exact book code."""
    match = _REFERENCE.fullmatch(reference.strip())
    if not match:
        raise ValueError(f"Invalid verse reference {reference!r}.")
    source = match["source"]
    book = match["book"]
    chapter, verse = match["chapter"], match["verse"]
    end_chapter = match["end_chapter"] or chapter
    end_verse = match["end_verse"] or verse
    if source:
        source = source.lower()
        if source not in _SOURCES:
            raise ValueError(f"Unknown source {source!r}.")
    else:
        title_words = [(i, word) for i, word in enumerate(_BOOK_WORD.findall(book.casefold()))
                       if word not in _IGNORED_TITLE_WORDS]
        name = " ".join(word for _, word in title_words)
        if name == "letter of jeremiah":
            if chapter != end_chapter or chapter not in {"1", "6"}:
                raise ValueError("The Letter of Jeremiah is one chapter, also cited as Baruch 6.")
            chapter, end_chapter = "6", "6"
            entry = resolve_book(canon, "baruch")
        else:
            entry = _resolve_book_title(canon, title_words)
        if entry is None:
            raise ValueError(f"Unknown Catholic book {book!r}.")
        book = entry["id"]
        verse, end_verse = verse.lower(), end_verse.lower()
        for label in (chapter, end_chapter):
            if not label.isdecimal() or not 1 <= int(label) <= entry["chapter_count"]:
                raise ValueError(f"Chapter {label!r} is outside {entry['name']}.")
        if min(label_key(verse)[0], label_key(end_verse)[0]) < 1:
            raise ValueError("Catholic verse numbers start at 1.")
    for label in (chapter, end_chapter, verse, end_verse):
        if label.startswith("0") and label[1:2].isdecimal():
            raise ValueError(f"Unexpected leading zero in label {label!r}.")
    if chapter != end_chapter and not (chapter.isdecimal() and end_chapter.isdecimal()):
        raise ValueError("A range across chapters requires numeric chapter labels.")
    if location_key((chapter, verse)) > location_key((end_chapter, end_verse)):
        raise ValueError("The end of the range precedes its start.")
    return Reference(book, (chapter, verse), (end_chapter, end_verse), source)


@lru_cache(maxsize=8)
def _scanner(names):
    patterns = [r"[\W_]+".join(map(re.escape, name.split()))
                for name in sorted(names, key=lambda name: (-len(name), name))]
    ignore = "|".join(sorted(_IGNORED_TITLE_WORDS))
    named_book = rf"(?:{'|'.join(patterns)})(?:[\W_]+(?:{ignore})\b)*\.?" if patterns else r"(?!)"
    source_book = r"(?:" + "|".join(sorted(_SOURCES)) + r"):[a-z0-9]+"
    return re.compile(rf"(?<![\w:])(?:(?P<source_book>{source_book})|{named_book})" + _LOCATION
                      + r"(?!\w|\s*[-–—]\s*(?:[0-9]|[a-z]+\s*:))", re.IGNORECASE)


def _description_start(text, words, index, start, lower_bound):
    preceding = []
    edge = start
    significant_count = 0
    for location in range(index - 1, -1, -1):
        word = words[location]
        gap = text[word.end():edge]
        if word.start() < lower_bound or any(char in gap for char in "!?;:\n"):
            break
        preceding.append(word)
        edge = word.start()
        significant_count += word.group().casefold() not in _IGNORED_TITLE_WORDS
        if significant_count == 7:
            break
    significant = [(i, word.group().casefold()) for i, word in enumerate(preceding)
                   if word.group().casefold() not in _IGNORED_TITLE_WORDS]
    for i, word in significant[:6]:
        if word in _ORDINALS and (word not in _ROMAN_ORDINALS or i == 0):
            while i + 1 < len(preceding) and preceding[i + 1].group().casefold() in _IGNORED_TITLE_WORDS:
                i += 1
            return preceding[i].start()
    if _TITLE_DESCRIPTION.intersection(word for _, word in significant[:3]):
        i = next(i for i, word in reversed(significant[:3]) if word in _TITLE_DESCRIPTION or word == "gospel")
        while i + 1 < len(preceding) and preceding[i + 1].group().casefold() in _IGNORED_TITLE_WORDS:
            i += 1
        return preceding[i].start()
    if len(significant) >= 2:
        (i, word), (j, prior) = significant[:2]
        if word == "of" and prior in _TITLE_WORDS:
            return preceding[j].start()
        if (prior in _REFERENCE_VERBS and preceding[i].group().istitle() and word not in _PROSE_STARTERS
                and not text[preceding[i].end():start].strip(" .\t")):
            return preceding[i].start()
    return start


def reference_spans(canon, text):
    """Find the start and end offsets of lookup references in prose."""
    scanner = _scanner(tuple(sorted(book_names(canon) | base_book_names(canon))))
    words = list(_BOOK_WORD.finditer(text))
    offsets = [word.start() for word in words]
    lower_bound = 0
    for match in scanner.finditer(text):
        start = match.start()
        if not match["source_book"]:
            start = _description_start(text, words, bisect_left(offsets, start), start, lower_bound)
        yield start, match.end()
        lower_bound = match.end()


def reference_candidates(canon, text):
    """Find lookup reference syntax in prose."""
    for start, end in reference_spans(canon, text):
        yield text[start:end]
