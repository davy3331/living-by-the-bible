"""Build a Scripture reading from the verified deliberation result."""

from .refs import location_key
from .translation import RECORD_KEY_FIELDS, SourceGroups, find_display_record, load_display_records
from .verify import verify_claim

_WITNESS_ORDER = ("sblgnt", "tahot", "swete")
_NO_TOPIC = ("No curated entry matched this question. "
             "The reading cannot select a passage that is known to be relevant.")
_NO_COUNTER = "No counter-passage was found in the curated index for this question."
_TRANSLATION_ATTRIBUTION = ("The project translation is licensed CC BY-SA 4.0 and is based on "
                            "the TAHOT, SBLGNT, and Swete texts credited in NOTICE.md.")


def _canonical_locations(citation):
    return {(a["book_id"], location_key((a["catholic_chapter"], a["catholic_verse"])))
            for a in citation["alignments"] if a["canon_status"] == "catholic" and a["kind"] == "text"
            and a["catholic_chapter"] and a["catholic_verse"]}


def _ranges(passage):
    """Use crosswalk book IDs even when the crosswalk has no Catholic verse labels."""
    catholic, source = {}, {}
    for witness in passage["witnesses"]:
        positions = {}
        for citation in witness["citations"]:
            for book, location in _canonical_locations(citation):
                catholic.setdefault(book, []).append(location)
            location = location_key((citation["source_chapter"], citation["source_verse"]))
            for alignment in citation["alignments"]:
                if alignment["canon_status"] == "catholic" and alignment["kind"] == "text":
                    positions.setdefault(alignment["book_id"], []).append(location)
        for book, locations in positions.items():
            source.setdefault(book, []).append((min(locations), max(locations)))
    return {book: ([(min(catholic[book]), max(catholic[book]))] if book in catholic else [], spans)
            for book, spans in source.items()}


def _overlaps(first, second):
    for book in first.keys() & second.keys():
        first_catholic, first_source = first[book]
        second_catholic, second_source = second[book]
        if first_catholic and second_catholic:
            first_ranges, second_ranges = first_catholic, second_catholic
        else:
            first_ranges, second_ranges = first_source, second_source
        if any(a[0] <= b[1] and b[0] <= a[1] for a in first_ranges for b in second_ranges):
            return True
    return False


def _shares_verses(selected, witness):
    """Compare the verses actually retrieved; use source ranges only when Catholic labels are missing."""
    mine = selected["locations"]
    theirs = set().union(*(_canonical_locations(c) for c in witness["citations"]))
    if mine and theirs:
        return bool(mine & theirs)
    return _overlaps(selected["ranges"], _ranges({"witnesses": [witness]}))


def _other_witnesses(selected, passages):
    """List other witnesses whose own retrieved verses overlap the selected passage (checked per witness)."""
    others = {}
    for passage in passages:
        for witness in passage["witnesses"]:
            source_id = witness["source_id"]
            if source_id == selected["source_id"] or not _shares_verses(selected, witness):
                continue
            name, statuses = others.setdefault(source_id, (witness["source"], set()))
            statuses.update(a["status"] for c in witness["citations"] for a in c["alignments"]
                            if a["canon_status"] == "catholic")
    return [{"source_id": source_id, "source": name, "alignment_status": sorted(statuses)}
            for source_id, (name, statuses) in others.items()]


def _passage(passage, claims, notices, swete_locations, *, with_context):
    """Select a witness whose text passed the original claim verification."""
    ref = passage["reference"]
    witnesses = {w["source_id"]: w for w in passage["witnesses"]}
    for source in _WITNESS_ORDER:
        if source not in witnesses:
            continue
        witness = witnesses[source]
        claim = next((c for c in claims if c["label"] == "SCRIPTURE"
                      and c["text"].startswith(f"{ref} — {witness['source']}:")), None)
        if claim:
            break
    else:
        return None

    context = []
    if with_context:
        surrounding = next((c for c in claims if c["label"] == "SCRIPTURE"
                            and c["text"].startswith(f"Surrounding verses of {ref} (")), None)
        if surrounding:
            context = [row for row in passage["context"] if row["source_id"] == source
                       and row["citation"] in surrounding["citations"]]

    swete_available = False
    if source == "tahot":
        # The JSON coverage flag retains its round 2 meaning. The reading lists overlapping witnesses.
        locations = [_canonical_locations(c) for c in claim["citations"]]
        swete_available = all(locations) and set().union(*locations) <= swete_locations

    return {
        "reference": ref,
        "source_id": source,
        "scripture": claim,
        "context": context,
        "aid": next((c for c in claims if c["text"].startswith(f"Reading aid for {ref} (")), None),
        "setting": next((c for c in claims if c["text"].startswith(f"Context of {ref}: ")), None),
        "note_reference": passage["note"]["reference"] if passage["note"] else None,
        "gloss_aid": passage["gloss_aid"] if source == "tahot" else None,
        "swete_available": swete_available,
        "notices": notices,
    }


def displayed_context(primary, counter):
    """Return the rows shown in the text context block."""
    def location(citation):
        return tuple(citation[field] for field in ("source_id", "source_path", "source_order"))

    selected = {location(citation) for passage in (primary, counter) if passage
                for citation in passage["scripture"]["citations"]}
    return [row for row in primary["context"] if location(row["citation"]) not in selected]


def _translation_block(groups, records, citations):
    if not citations:
        return None
    verses, statuses, keys, notes = [], {}, [], []
    for citation in citations:
        record = find_display_record(groups, records, citation)
        if record is None:
            return None
        label = f"{citation['source_chapter']}:{citation['source_verse']}"
        key = {field: record[field] for field in RECORD_KEY_FIELDS}
        authority = {field: record[field] for field in ("label", "kind", "license", "review_status")}
        statuses[record["review_status"]] = None
        keys.append(key)
        verses.append({"label": label, "text": record["english"]})
        notes.extend({**authority, "verse_label": label, "record_key": key,
                      "note_kind": note["kind"], "text": note["text"],
                      **({"reference_edition": note["reference_edition"]} if "reference_edition" in note else {})}
                     for note in record["notes"])
    return {
        "text": " ".join(f"[{verse['label']}] {verse['text']}" for verse in verses),
        "verses": verses, "citations": citations,
        "kind": record["kind"], "license": record["license"],
        "review_status": list(statuses), "record_keys": keys, "notes": notes,
    }


def build_reading(result, ctx, question, *, next_step, passage_notices, variant_claims):
    """Select from the finished result and verify the additional inference claims."""
    facts = result["facts"]
    claims = result["claims"]
    match = next(iter(facts["matched_topics"]), None)
    topic_id = match["id"] if match else None
    topic = ctx.topics.get(topic_id, {})
    curated = topic.get("reading", {})
    explicit = facts["explicit_references"]
    passages = [p for p in result["scripture"] if p["available"]]
    ranges = {p["reference"]: _ranges(p) for p in passages}
    verified_ids = {claim["id"] for claim in claims}
    swete_locations = {location for p in passages for witness in p["witnesses"]
                       if witness["source_id"] == "swete" for citation in witness["citations"]
                       for location in _canonical_locations(citation)}

    def select(passage, *, with_context=False):
        notices = [c["text"] for c in passage_notices[passage["reference"]] if c["id"] in verified_ids]
        return _passage(passage, claims, notices, swete_locations, with_context=with_context)

    primary_candidates = [p for ref in explicit for p in passages if p["reference"] == ref]
    primary_candidates += [p for p in passages if p["role"] == "primary" and p["topic"] == topic_id]
    primary = next((selected for p in primary_candidates
                    if (selected := select(p, with_context=True))), None)
    primary_ranges = ranges[primary["reference"]] if primary else {}
    counters = [p for p in passages if p["role"] == "counter"]
    counter = None
    for passage in sorted(counters, key=lambda p: p["topic"] != topic_id):
        if not _overlaps(primary_ranges, ranges[passage["reference"]]) and (counter := select(passage)):
            break
    for selected in (primary, counter):
        if selected:
            selected["other_witnesses"] = _other_witnesses(
                {"source_id": selected["source_id"], "ranges": ranges[selected["reference"]],
                 "locations": set().union(*(_canonical_locations(c) for c in selected["scripture"]["citations"]))},
                passages)

    selected_references = {p["reference"] for p in (primary, counter) if p}
    selected_variants = {vid for p in passages if p["reference"] in selected_references for vid in p["variant_ids"]}

    doctrine_by_key = {(d["document_id"], d["paragraph"]): d for d in result["doctrine"]}
    doctrine = [doctrine_by_key[tuple(key)] for key in curated.get("doctrine", topic.get("doctrine", []))
                if tuple(key) in doctrine_by_key][:3]

    reading = {
        "question": question if len(question) <= 300 else question[:297].rstrip() + "...",
        "topic": match,
        "primary": primary,
        "counter": counter,
        "doctrine": doctrine,
        "variant_claims": [claim for vid in sorted(selected_variants) for claim in variant_claims[vid]
                           if claim["id"] in verified_ids],
        "claims": [],
        "claims_removed": [],
        "passage_notice": None,
        "counter_notice": None if counter else _NO_COUNTER,
    }
    if primary is None:
        if not match and not explicit:
            reading["passage_notice"] = _NO_TOPIC
        else:
            reading["passage_notice"] = "No selected passage was available in the local corpus."

    def add_claim(item, text, **details):
        claim = {"id": f"R{len(reading['claims']) + len(reading['claims_removed']) + 1}",
                 "item": item, "section": "reading", "label": "AI INFERENCE",
                 "text": text, "citations": [], **details}
        errors = verify_claim(ctx.db, ctx.catalog, claim, variants=ctx.variants, canon=ctx.canon)
        if errors:
            reading["claims_removed"].append({"id": claim["id"], "errors": errors})
        else:
            reading["claims"].append(claim)
            return claim
        return None

    if curated:
        basis = topic["primary_passages"][0]
        key_point = curated["key_point"]
        if primary is None or primary["reference"] != basis:
            key_point = f"Key point from the topic's first curated passage ({basis}): {key_point}"
        add_claim("key_point", key_point)
    add_claim("application", "A practical first step: " + next_step)
    orientation = curated.get("orientation", "wait")
    reason = curated.get("orientation_reason")
    if reason is None:
        if not match and not explicit:
            reason = "There is no curated evidence for this question yet; gather the facts and seek counsel."
        elif not match:
            reason = "Read the passage in context and seek counsel before applying it to a decision."
        else:
            reason = "Clarify the facts and seek counsel before choosing how to apply this evidence."
    add_claim("orientation", f"Orientation: {orientation}. {reason}")
    if curated:
        add_claim("changes_if", "This would change if: " + " ".join(curated["changes_if"]))

    if records := load_display_records(ctx.root):
        groups = SourceGroups(ctx.db, ctx.root)

        def add_translation(passage, item, citations):
            if (block := _translation_block(groups, records, citations)) and (claim := add_claim(item, **block)):
                passage[item] = claim
                reading["translation_attribution"] = _TRANSLATION_ATTRIBUTION

        if primary:
            add_translation(primary, "translation", primary["scripture"]["citations"])
            add_translation(primary, "context_translation",
                            [row["citation"] for row in displayed_context(primary, counter)])
        if counter:
            add_translation(counter, "translation", counter["scripture"]["citations"])
    return reading
