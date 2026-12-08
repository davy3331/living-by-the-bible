"""Parse verse references without assuming a crosswalk for unchecked labels."""

from dataclasses import dataclass
from functools import lru_cache
import re

from .canon import resolve_book


_CHAPTER = r"(?:[0-9]{1,3}|[a-z]+)"
_VERSE = r"[0-9]{1,3}(?:[a-z]+[0-9]{0,2})?"
_REFERENCE = re.compile(
    rf"(?:(?P<source>[a-z]+):)?(?P<book>.+?)\s+(?P<chapter>{_CHAPTER})\s*:\s*"
    rf"(?P<verse>{_VERSE})(?:\s*[-–—]\s*(?:(?P<end_chapter>{_CHAPTER})\s*:\s*)?"
    rf"(?P<end_verse>{_VERSE}))?", re.IGNORECASE | re.ASCII,
)
_LABEL = re.compile(r"([0-9]+)([a-z]*[0-9]*)", re.IGNORECASE | re.ASCII)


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
        if source not in {"sblgnt", "swete", "tahot"}:
            raise ValueError(f"Unknown source {source!r}.")
    else:
        entry = resolve_book(canon, book)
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
