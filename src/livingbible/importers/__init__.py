"""Read verse groups from the three pinned source formats."""

from dataclasses import dataclass
from itertools import groupby
import re
from xml.etree import ElementTree

from ..canon import SBLGNT_REFERENCE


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


def swete(stream, expected_book):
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
