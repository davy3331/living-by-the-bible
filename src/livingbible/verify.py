"""Verify structured claims and citations against local evidence."""

from copy import deepcopy
from hashlib import sha256
import re

from .refs import base_book_names, book_names, location_key, parse_reference
from .retrieval import is_verse, lookup, source_rows


LABELS = frozenset({
    "SCRIPTURE", "CATHOLIC DOCTRINE", "SCHOLARLY INTERPRETATION", "AI INFERENCE", "UNCERTAINTY",
})
_SOURCE_REFERENCE = ("source_id", "source_path", "source_book", "source_chapter", "source_verse")
_SCRIPTURE_FIELDS = _SOURCE_REFERENCE + (
    "source_order", "source_block", "edition", "revision", "license", "license_url",
    "attribution", "publisher", "url",
    "file_hash", "content_hash", "language", "text", "hebrew_chapter", "hebrew_verse",
    "alignments", "word_provenance", "variant_ids",
)
_DOCTRINE_FIELDS = ("document_id", "document", "paragraph", "url", "retrieved_on", "summary")
_VARIANT_SECTIONS = ("textual_authenticity", "canonical_status", "doctrinal_authority")
_SOURCE_TERMS = re.compile(
    r"\b(?:CCC|Catechism|Dei\s+Verbum|DV|paragraphs?|paras?|verses?|chapters?|Scripture\s+says|"
    r"(?:the\s+)?Bible\s+says|(?:the\s+)?Church\s+teaches|Catholic\s+teaching\s+says|"
    r"sblgnt|swete|tahot)\b|§",
    re.IGNORECASE,
)
_BRACKETED_CLAIM_ID = re.compile(r"\[([Cc]\d+)\]")
_BARE_CLAIM_ID = re.compile(r"\b[Cc]\d+\b")
_CARDINAL_WORDS = (
    "zero|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|fifteen|"
    "sixteen|seventeen|eighteen|nineteen|twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety|hundred"
)
_ORDINAL_WORDS = (
    "first|second|third|fourth|fifth|sixth|seventh|eighth|ninth|tenth|eleventh|twelfth|thirteenth|"
    "fourteenth|fifteenth|sixteenth|seventeenth|eighteenth|nineteenth|twentieth"
)
_NUMBER_WORD = rf"\b(?:{_CARDINAL_WORDS}|{_ORDINAL_WORDS})\b"
_NUMBER_TOKEN = rf"(?:\d+|{_NUMBER_WORD})"
_REFERENCE_NUMBERS = re.compile(rf"{_NUMBER_TOKEN}\s*:\s*{_NUMBER_TOKEN}|\d{{3,}}|\(\s*\d+\s*\)",
                                re.IGNORECASE)
_NUMBER_WORD_PAIR = re.compile(
    rf"{_NUMBER_WORD}\s+{_NUMBER_WORD}|\b\d+[a-z]?\s+{_NUMBER_WORD}|{_NUMBER_WORD}\s+\d+[a-z]?\b", re.IGNORECASE)
_ORDINAL_WORD = re.compile(rf"{_ORDINAL_WORDS}", re.IGNORECASE)
_WORD_AND_NUMBER = re.compile(rf"\b([^\W\d_][\w’'-]*)\s+(?=(\d|{_NUMBER_WORD}))", re.IGNORECASE)


def summary_removal_reason(canon, summary, claims):
    """Apply the summary format rules. This check does not verify the meaning of the prose."""
    claim_ids = {claim["id"] for claim in claims}
    if any(claim_id not in claim_ids for claim_id in _BRACKETED_CLAIM_ID.findall(summary)):
        return "The summary contains an unknown claim ID."
    prose = _BRACKETED_CLAIM_ID.sub(" ", summary)
    if _BARE_CLAIM_ID.search(prose):
        return "The summary contains a claim ID outside square brackets."
    if _SOURCE_TERMS.search(prose):
        return "The summary contains a restricted source term."
    if any(character.isnumeric() for character in prose):  # Includes superscript and other Unicode digits.
        return "The summary contains a digit outside a claim ID."
    if _REFERENCE_NUMBERS.search(prose) or _NUMBER_WORD_PAIR.search(prose):
        return "The summary contains a restricted numeric pattern."
    names = book_names(canon) | base_book_names(canon)
    names.update(location["code"] for book in canon["books"] for locations in book["sources"].values()
                 for location in locations if not location["code"].isdecimal())
    aliases = [r"\s+".join(map(re.escape, name.split())) for name in sorted(names)]
    if aliases and re.search(r"(?<!\w)(?:" + "|".join(aliases) + r")(?!\w)", prose, re.IGNORECASE):
        return "The summary contains a Bible book name or abbreviation."
    for word, number in _WORD_AND_NUMBER.findall(prose):
        if word[0].isupper() and not (word.lower() in {"a", "an", "the"} and _ORDINAL_WORD.fullmatch(number)):
            return "The summary contains a capitalized word followed by a number."
    return None


def scripture_citation(row):
    citation = {"kind": "scripture", **{field: row[field] for field in _SCRIPTURE_FIELDS}}
    if row.get("fallback") == "same_label":
        citation["fallback"] = "same_label"
    return citation


def doctrine_citation(entry):
    return {"kind": "doctrine", **{field: entry[field] for field in _DOCTRINE_FIELDS}}


def variant_citation(record, section):
    if section not in _VARIANT_SECTIONS:
        raise ValueError(f"Unrecognized variant section {section!r}.")
    return {"kind": "variant", "variant_id": record["id"], "section": section,
            "retrieved_on": record["retrieved_on"], **deepcopy(record[section])}


def _matches_fallback(db, canon, row):
    chapter, verse = row["source_chapter"], row["source_verse"]
    book_ids = {a["book_id"] for a in row["alignments"]}
    for book in canon["books"]:
        if book["id"] in book_ids:
            reference = f"{book['id']} {chapter}:{verse}"
            matches = lookup(db, canon, reference, context=0)["matches"]
            if any(match["id"] == row["id"] and match.get("fallback") == "same_label" for match in matches):
                return True
    return False


def _scripture_label(db, canon, citation):
    location = tuple(citation.get(field) for field in _SOURCE_REFERENCE)
    if not all(isinstance(field, str) and field for field in location):
        return None
    for row in source_rows(db, *location):
        stored = scripture_citation(row)
        if citation.get("fallback") == "same_label":
            stored["fallback"] = "same_label"
        if citation == stored:
            if "fallback" in stored and not _matches_fallback(db, canon, row):
                return None
            digest = sha256(row["text"].encode("utf-8")).hexdigest()
            if digest != row["content_hash"]:
                return None
            if not is_verse(row):
                return None
            if any(a["canon_status"] == "catholic" and a["kind"] == "text" for a in row["alignments"]):
                return "SCRIPTURE"
            return "SOURCE TEXT"
    return None


def _citation_label(db, canon, catalog, variants, citation):
    if not isinstance(citation, dict):
        return None
    kind = citation.get("kind")
    if kind == "scripture":
        return _scripture_label(db, canon, citation)
    if kind == "doctrine":
        document, paragraph = citation.get("document_id"), citation.get("paragraph")
        if isinstance(document, str) and type(paragraph) is int:
            entry = catalog.get((document, paragraph))
            if entry and citation == doctrine_citation(entry):
                return "CATHOLIC DOCTRINE"
    if kind == "variant":
        identity, section = citation.get("variant_id"), citation.get("section")
        if isinstance(identity, str) and section in _VARIANT_SECTIONS:
            record = variants.get(identity)
            if (record and record[section]["label"] == "SCHOLARLY INTERPRETATION"
                    and citation == variant_citation(record, section)):
                return "SCHOLARLY INTERPRETATION"
    return None


def verify_claim(db, catalog, claim, *, variants=None, reference=None, canon=None):
    """Return validation errors. An empty list means the structured checks passed."""
    if not isinstance(claim, dict):
        return ["The claim must be an object."]
    label = claim.get("label")
    if not isinstance(label, str) or label not in LABELS:
        return ["The claim has a missing or invalid authority label."]
    citations = claim.get("citations", [])
    if not isinstance(citations, list):
        return ["The claim's citations must be a list."]
    canon = {"books": []} if canon is None else canon
    scope = None
    if reference is not None:
        if not isinstance(reference, str):
            return ["The requested reference must be a string."]
        try:
            scope = parse_reference(canon, reference)
        except ValueError as exc:
            return [str(exc)]
    bounds = (location_key(scope.start), location_key(scope.end)) if scope else None
    scoped = None
    if scope:
        segments = lookup(db, canon, reference, context=0)["segments"]
        scoped = [scripture_citation(row) for segment in segments for row in segment["matches"]]
    errors = []
    verified = set()
    for index, citation in enumerate(citations, 1):
        try:
            error, evidence_label = _check_citation(db, canon, catalog, variants or {}, citation, scope, bounds, scoped)
        except (ValueError, TypeError, KeyError, OverflowError):
            # Fabricated or malformed fields must produce a citation error, never stop verification.
            error, evidence_label = "is malformed.", None
        if error:
            errors.append(f"Citation {index} {error}")
        elif evidence_label:
            verified.add(evidence_label)
        else:
            errors.append(f"Citation {index} does not match local evidence.")
    if label not in {"AI INFERENCE", "UNCERTAINTY"} and label not in verified:
        errors.append(f"The claim requires verified {label} evidence.")
    return errors


def _check_citation(db, canon, catalog, variants, citation, scope, bounds, scoped):
    """Return (error, evidence label) for one citation."""
    if scope and isinstance(citation, dict) and citation.get("kind") == "scripture":
        if scope.source_id:
            chapter, verse = citation.get("source_chapter"), citation.get("source_verse")
            if (citation.get("source_id") != scope.source_id or citation.get("source_book") != scope.book
                    or not isinstance(chapter, str) or not isinstance(verse, str)
                    or not bounds[0] <= location_key((chapter, verse)) <= bounds[1]):
                return "is outside the requested reference.", None
        if citation not in scoped:
            return "is outside the direct matches for the requested reference.", None
    return None, _citation_label(db, canon, catalog, variants, citation)
