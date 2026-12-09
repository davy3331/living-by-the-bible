"""Seven-step deliberation pipeline with a complete offline (deterministic) mode.

Every claim in the result carries exactly one authority label and is checked by
``verify.verify_claim`` before output. Claims that fail verification are removed
and listed in the evidence audit (north star NS-1, NS-3, NS-10).
"""

import json
import re

from ..canon import load_canon, resolve_book
from ..doctrine import load_doctrine, load_variants
from ..reading import build_reading
from ..refs import label_key, parse_reference, reference_candidates
from ..retrieval import is_verse, lookup, same_label_disclosure
from ..safety import referrals, triage
from ..topics import load_topics, match_topics
from ..verify import doctrine_citation, scripture_citation, variant_citation, verify_claim

MAX_TOPICS = 5
NOT_CONSULTED = [
    "BHS and BHQ (Hebrew critical editions)", "Dead Sea Scrolls", "Nestle-Aland (NA28) and UBS6",
    "Göttingen Septuagint", "Nova Vulgata full text (reference link only)",
]
SOURCE_NAMES = {"tahot": "TAHOT (Hebrew/Aramaic, Leningrad Codex basis)", "sblgnt": "SBLGNT (Greek New Testament)",
                "swete": "Swete Septuagint (Greek)"}
_RELATIVE_WORD = r"mother|father|parent|spouse|child|grandmother|grandfather|brother|sister|husband|wife|son|daughter"
_RELATIVE = re.compile(rf"\b(?:{_RELATIVE_WORD})\b")
_CARE_SUBJECT = re.compile(
    rf"^(?:my |our )?(?:(?:elderly|aging|older|young|sick|ill|disabled) )*"
    rf"(?P<relative>{_RELATIVE_WORD})(?: (?:lives|stays|resides) (?:nearby|(?:near|with) (?:me|us)) and)?$"
)
_CARE_KIND = r"(?:(?!(?:and|needs?|requires?)\b)[\w-]+ ){0,4}?(?:help|care|support|assistance)"
_CARE_SIGNAL = re.compile(
    rf"\b(?:(?P<no_need>(?:(?:does|do) not|doesn't|don't) need {_CARE_KIND}|"
    r"(?:is|remains) (?:independent|healthy))|"
    rf"(?P<need>(?:needs?|requires?) {_CARE_KIND}|has a need for {_CARE_KIND}|"
    r"has (?:[\w'-]+ )*?needs|requires (?:[\w'-]+ )*?care|"
    r"is (?:ill|sick|elderly|disabled)|depends? on (?:me|us))|"
    r"care for|look after)\b",
)
_CLAUSE_BREAK = re.compile(r"[.!?;,\n]+|\b(?:but|although|though|while|whereas|says?|said|reports?|reported|that)\b")
_PRONOUN_RELATIVES = {"he": {"father", "grandfather", "brother", "husband", "son"},
                      "she": {"mother", "grandmother", "sister", "wife", "daughter"}}


class Context:
    """Loaded curated data and the corpus connection."""

    def __init__(self, db, root):
        self.db, self.root = db, root
        self.canon = load_canon(root)
        self.catalog = load_doctrine(root)
        self.variants = load_variants(root)
        self.topics = load_topics(root)
        curated = root / "data" / "curated"
        self.rules = json.loads((curated / "deliberation-rules.json").read_text(encoding="utf-8"))
        self.notes = json.loads((curated / "passage-notes.json").read_text(encoding="utf-8"))


def _words(text):
    return " " + " ".join(re.findall(r"[^\W_]+(?:'[^\W_]+)?", text.casefold())) + " "


def _has(words, phrase):
    return _words(phrase) in words


def _sentences(text):
    return [s.strip() for s in re.split(r"(?<=[.?!])\s+|\n+", text) if s.strip()]


# Step 1 ---------------------------------------------------------------------------------------

def understand(ctx, text):
    words = _words(text)
    rules = ctx.rules
    stakeholders = sorted(name for name, terms in rules["stakeholders"].items()
                          if name != "self" and any(_has(words, term) for term in terms))
    constraints = sorted(name for name, terms in rules["constraints"].items() if any(_has(words, t) for t in terms))
    vulnerable = sorted({term for term in rules["vulnerability"] if _has(words, term)})
    sentences = _sentences(text)
    actions = [s for s in sentences if any(m in s.casefold() for m in rules["action_markers"])]
    intentions = [s for s in sentences if any(_has(_words(s), m) for m in rules["intention_markers"])]
    return {"stakeholders": stakeholders, "constraints": constraints, "vulnerable_people": vulnerable,
            "proposed_actions": actions, "intentions_and_feelings": intentions}


def explicit_references(ctx, text):
    """Keep the first spelling of parsed references and report rejected candidates."""
    found, unrecognized = {}, {}
    for candidate in reference_candidates(ctx.canon, text):
        try:
            ref = parse_reference(ctx.canon, candidate)
        except ValueError:
            unrecognized[candidate] = None
            continue
        found.setdefault(ref, candidate)
    return list(found.values()), list(unrecognized)


# Step 3 helpers -------------------------------------------------------------------------------

def _book_id(ctx, reference):
    if reference.source_id is None:
        return reference.book
    for book in ctx.canon["books"]:
        if any(entry["code"] == reference.book for entry in book["sources"].get(reference.source_id, [])):
            return book["id"]
    return reference.book


def _span(ctx, text):
    ref = parse_reference(ctx.canon, text)
    start = tuple(label_key(label)[0] for label in ref.start)
    end = tuple(label_key(label)[0] for label in ref.end)
    return _book_id(ctx, ref), start, end


def note_for(ctx, reference):
    """Return the reading-aid note whose range covers or overlaps the reference."""
    try:
        book, start, end = _span(ctx, reference)
    except (ValueError, TypeError):
        return None
    best = None
    for note in ctx.notes:
        n_book, n_start, n_end = _span(ctx, note["reference"])
        if n_book == book and n_start <= end and start <= n_end:
            covers = n_start <= start and end <= n_end
            size = (n_end[0] - n_start[0]) * 1000 + n_end[1] - n_start[1]
            key = (not covers, size)
            if best is None or key < best[0]:
                best = (key, note)
    return best[1] if best else None


def _short(row):
    return f"{row['source_chapter']}:{row['source_verse']}"


def retrieve_passage(ctx, reference, role, topic=None, context=2):
    result = lookup(ctx.db, ctx.canon, reference, context=context)
    passage = {"reference": reference, "role": role, "topic": topic, "available": bool(result["matches"]),
               "missing": result["missing"],
               "alignment_notice": result["alignment_notice"]}
    if result["withheld"]:
        passage["withheld"] = result["withheld"]
    if not result["matches"]:
        return passage
    sources = {}
    fallback_labels = []
    for row in result["matches"]:
        sources.setdefault(row["source_id"], []).append(row)
        if row.get("fallback") == "same_label":
            fallback_labels.append(_short(row))
            disclosure = same_label_disclosure(row["source_id"])
    if fallback_labels:
        book_id = parse_reference(ctx.canon, reference).book
        book = resolve_book(ctx.canon, book_id)["name"]
        passage["fallback_disclosure"] = f"Same-label fallback in {book} for {', '.join(fallback_labels)}. {disclosure}"
    statuses = sorted({a["status"] for row in result["matches"] for a in row["alignments"]
                       if a.get("canon_status") == "catholic"})
    glosses = " / ".join(row["glosses"] for row in result["matches"] if row.get("glosses"))
    return {
        **passage,
        "witnesses": [{"source_id": sid, "source": SOURCE_NAMES.get(sid, sid), "language": rows[0]["language"],
                       "edition": rows[0]["edition"], "revision": rows[0]["revision"], "license": rows[0]["license"],
                       "url": rows[0]["url"],
                       "verses": [{"label": _short(r), "text": r["text"]} for r in rows],
                       "citations": [scripture_citation(r) for r in rows]} for sid, rows in sources.items()],
        "context": [{"source_id": r["source_id"], "label": _short(r), "text": r["text"],
                     "citation": scripture_citation(r)} for r in result["context"] if is_verse(r)],
        "alignment_status": statuses,
        "variant_ids": result["variant_ids"],
        "gloss_aid": glosses or None,
        "note": note_for(ctx, reference),
    }


# Claims -------------------------------------------------------------------------------------

def _doctrine(ctx, key):
    entry = ctx.catalog.get(tuple(key))
    return doctrine_citation(entry) if entry else None


def _doctrine_claim(ctx, key, section):
    citation = _doctrine(ctx, key)
    entry = ctx.catalog.get(tuple(key))
    if not citation:
        return None
    return {"section": section, "label": "CATHOLIC DOCTRINE",
            "text": f"{entry['document']} {entry['paragraph']}: {entry['summary']}",
            "citations": [citation], "url": entry["url"]}


def _claim(section, label, text, citations=()):
    return {"section": section, "label": label, "text": text, "citations": list(citations)}


def initial_result(text, *, i_am_safe=False):
    safety = triage(text)
    return {"schema_version": 1, "mode": "offline-deterministic", "safety": safety,
            "analysis_shown": safety["level"] != "urgent" or i_am_safe, "reading": {}}


def _relocation_care(text):
    needs_care, no_care = set(), set()
    unknown = False
    previous_relatives = set()
    for clause in _CLAUSE_BREAK.split(text.casefold().replace("’", "'")):
        clause = " ".join(clause.split())
        if not clause:
            continue
        for signal in _CARE_SIGNAL.finditer(clause):
            before = clause[:signal.start()].strip()
            subject = _CARE_SUBJECT.fullmatch(before)
            relative = subject["relative"] if subject else None
            if signal["no_need"]:
                # A separate statement of independence can use a pronoun for the preceding subject.
                if not relative and len(previous_relatives) == 1:
                    possible = previous_relatives & _PRONOUN_RELATIVES.get(before, set())
                    relative = next(iter(possible), None)
                if relative:
                    no_care.add(relative)
            elif signal["need"] and relative:
                needs_care.add(relative)
            else:
                unknown = True
        previous_relatives = set(_RELATIVE.findall(clause))
    needs_care -= no_care
    if len(needs_care) == 1 and not unknown:
        return f"your {needs_care.pop()}'s care"
    if needs_care or unknown:
        return "care for the family member who needs care"
    return None


def _relocation_options(text, topic_ids):
    if not {"work", "family-duty"} <= set(topic_ids):
        return []
    words = _words(text)
    if not re.search(r"\b(?:job offer|offer of employment|offered\b(?: \w+){0,6} (?:job|position|role))\b", words):
        return []
    if not any(_has(words, phrase) for phrase in ("another country", "another city", "far away",
                                                  "relocate", "if i move", "move for work", "move abroad")):
        return []
    care = _relocation_care(text)
    if care is None:
        return []
    return [
        {"topic": "family-duty", "title": "Accept the job offer and move with a care plan",
         "benefits": "You can take the job while arranging regular help.",
         "costs": f"Distance can make it harder to coordinate {care} and respond in an emergency.",
         "fits_when": f"You have confirmed who can provide {care} on the days help is needed and as a backup."},
        {"topic": "family-duty", "title": "Decline the job offer and stay nearby",
         "benefits": f"You can assist with {care} in person.",
         "costs": "You may lose the income or career benefits of the new job.",
         "fits_when": f"Moving would put {care} at risk and you can manage on the income available locally."},
        {"topic": "work", "title": "Ask for a delayed move or remote work",
         "benefits": f"You have time to confirm an arrangement for {care} before deciding whether to move.",
         "costs": "The employer may refuse or offer different terms.",
         "fits_when": f"The job terms may be flexible and the extra time would help secure {care}."},
    ]


def deliberate(ctx, text, *, context=2, i_am_safe=False, result=None):
    """Run the pipeline and return a structured, verified result (a plain dict)."""
    if result is None:
        result = initial_result(text, i_am_safe=i_am_safe)
    if not result["analysis_shown"]:
        return result
    rules = ctx.rules
    claims = []

    # Step 1: facts and intentions.
    facts = understand(ctx, text)
    topics = match_topics(ctx.topics, text)[:MAX_TOPICS]
    topic_ids = [t["id"] for t in topics]
    refs, unrecognized = explicit_references(ctx, text)
    questions = [q for tid in topic_ids for q in rules["questions"].get(tid, [])][:6]
    facts["missing_details"] = questions
    facts["matched_topics"] = [{"id": t["id"], "matched_keywords": t["matched_keywords"]} for t in topics]
    facts["explicit_references"] = refs
    result["facts"] = facts
    if not topics and not refs:
        claims.append(_claim("facts", "UNCERTAINTY",
                             "The tool did not match this case to any topic in its curated index. The evidence below "
                             "is limited to general principles. Add more detail, or name a passage you want to study."))
    for reference in unrecognized:
        claims.append(_claim("facts", "UNCERTAINTY",
                             f"The reference {reference!r} was not recognized. Check the book name or use "
                             "an explicit source reference."))

    # Step 2: competing duties.
    duties = [d for d in rules["duty_conflicts"] if all(t in topic_ids for t in d["topics"])]
    result["duties"] = duties
    for duty in duties:
        claims.append(_claim("ethical_analysis", "AI INFERENCE",
                             f"Competing duties: {duty['duty_a']} / {duty['duty_b']}. {duty['note']}"))

    # Step 3: Scripture with context, doctrine, variants.
    passages, seen = [], set()

    def add_passage(ref, role, topic=None):
        parsed = parse_reference(ctx.canon, ref)
        if parsed in seen:
            return False
        passage = retrieve_passage(ctx, ref, role, topic, context)
        passages.append(passage)
        seen.add(parsed)
        return passage["available"]

    for ref in refs:
        add_passage(ref, "explicit")
    # Higher-ranked topics contribute more passages; lower-ranked topics contribute one.
    for rank, topic in enumerate(topics):
        for ref in topic["primary_passages"][:2 if rank < 2 else 1]:
            add_passage(ref, "primary", topic["id"])
    counter_topics = topics[:2]
    if not counter_topics and any(p.get("variant_ids") for p in passages):
        counter_topics = [ctx.topics["scripture-interpretation"]]
    for topic in counter_topics:
        for ref in topic["counter_passages"]:
            if add_passage(ref, "counter", topic["id"]):
                break
    result["scripture"] = passages
    passage_notices = {}
    for p in passages:
        first_claim = len(claims)
        if p["alignment_notice"]:
            claims.append(_claim("evidence_audit", "UNCERTAINTY", f"{p['reference']}. {p['alignment_notice']}"))
        if p.get("fallback_disclosure"):
            claims.append(_claim("evidence_audit", "UNCERTAINTY", p["fallback_disclosure"]))
        if p["missing"] and (p["available"] or p.get("withheld")):
            claims.append(_claim("evidence_audit", "UNCERTAINTY",
                                 f"{p['reference']}: these verse labels were not found in the local source: "
                                 f"{', '.join(p['missing'])}."))
        if not p["available"]:
            if not p["alignment_notice"]:
                claims.append(_claim("evidence_audit", "UNCERTAINTY",
                                     f"The local corpus could not resolve {p['reference']}. See "
                                     "docs/coverage-matrix.json for source coverage and verse alignment."))
            continue
        section = "adversarial_check" if p["role"] == "counter" else "scripture"
        for w in p["witnesses"]:
            lines = []
            has_fallback = any(c.get("fallback") == "same_label" for c in w["citations"])
            for verse, citation in zip(w["verses"], w["citations"]):
                marker = " (numbering not verified)" if citation.get("fallback") == "same_label" else ""
                lines.append(f"[{verse['label']}]{marker} {verse['text']}")
            separator = "\n" if has_fallback else " "
            evidence_text = f"{p['reference']} — {w['source']}:" + separator + separator.join(lines)
            claims.append(_claim(section, "SCRIPTURE", evidence_text, w["citations"]))
        if p["context"]:
            text_part = " ".join(f"[{c['source_id']} {c['label']}] {c['text']}" for c in p["context"])
            claims.append(_claim(section, "SCRIPTURE", f"Surrounding verses of {p['reference']} (context, not the "
                                 f"cited passage itself): {text_part}", [c["citation"] for c in p["context"]]))
        if p["note"]:
            claims.append(_claim(section, "AI INFERENCE",
                                 f"Reading aid for {p['reference']} (project summary, not a translation): "
                                 f"{p['note']['summary']}"))
            if p["note"]["context_note"]:
                claims.append(_claim(section, "AI INFERENCE", f"Context of {p['reference']}: {p['note']['context_note']}"))
        statuses = set(p["alignment_status"])
        if p.get("fallback_disclosure"):
            statuses.discard("unverified")
        if statuses - {"boundary_verified"}:
            claims.append(_claim("evidence_audit", "UNCERTAINTY",
                                 f"{p['reference']}: verse alignment status is {', '.join(sorted(statuses))}. "
                                 "Only 'boundary_verified' means that verse boundaries were checked."))
        passage_notices[p["reference"]] = [c for c in claims[first_claim:] if c["section"] == "evidence_audit"]

    variant_ids = sorted({v for p in passages if p["available"] for v in p["variant_ids"]})
    result["variants"] = []
    variant_claims = {}
    for vid in variant_ids:
        first_claim = len(claims)
        record = ctx.variants[vid]
        result["variants"].append(record)
        claims.append(_claim("scripture", "SCHOLARLY INTERPRETATION",
                             f"Textual authenticity of {record['passage']}: {record['textual_authenticity']['summary']}",
                             [variant_citation(record, "textual_authenticity")]))
        retrieved = [c for claim in claims if claim["label"] == "SCRIPTURE" for c in claim["citations"]]
        bracketed = [c for c in retrieved if vid in c["variant_ids"]
                     and ("⟦" in c["text"] or "⟧" in c["text"])]
        if bracketed:
            opening = any("⟦" in c["text"] for c in bracketed)
            closing = any("⟧" in c["text"] for c in bracketed)
            if opening and closing:
                observation = "marks the passage with double brackets (⟦ at the start and ⟧ at the end)."
            else:
                marker = "opening marker ⟦" if opening else "closing marker ⟧"
                observation = f"contains the {marker}. The other boundary was not in the retrieved range."
            claims.append(_claim("evidence_audit", "SCRIPTURE",
                                 f"Edition observation for {record['passage']}: the SBLGNT text retrieved here "
                                 + observation, bracketed))
            claims.append(_claim("evidence_audit", "UNCERTAINTY",
                                 "In Greek critical editions, double brackets usually mark passages that the editors "
                                 "regard as later additions. This project did not check the SBLGNT introduction for "
                                 "its own definition of the brackets."))
        dv11 = _doctrine(ctx, ("DV", 11))
        claims.append(_claim("catholic_teaching", "CATHOLIC DOCTRINE",
                             f"Canonical status of {record['passage']}: {record['canonical_status']['summary']}",
                             [dv11]))
        claims.append(_claim("catholic_teaching", "CATHOLIC DOCTRINE",
                             f"Doctrinal authority of {record['passage']}: {record['doctrinal_authority']['summary']}",
                             [dv11, _doctrine(ctx, ("DV", 12))]))
        claims.append(_claim("evidence_audit", "UNCERTAINTY",
                             "Textual authenticity, canonical status, and doctrinal authority are different questions. "
                             "Manuscript images and critical apparatus editions (NA28, UBS6) were not consulted."))
        variant_claims[vid] = claims[first_claim:]

    doctrine_keys = [("DV", 11), ("DV", 12)] if variant_ids else []
    for rank, topic in enumerate(topics):
        doctrine_keys.extend(tuple(k) for k in topic["doctrine"][:10 if rank < 2 else 3])
    testaments = {b["testament"] for ref in refs for b in ctx.canon["books"] if b["id"] == _span(ctx, ref)[0]}
    if len(testaments) > 1 or "retaliation" in topic_ids or "scripture-interpretation" in topic_ids:
        doctrine_keys.extend(tuple(k) for k in rules["testament_doctrine"])
    doctrine_keys.extend(tuple(k) for k in rules["always_doctrine"])
    # Direct rules (only when the case text names the specific act).
    words = _words(text)
    direct = [r for r in rules["direct_rules"] if any(_has(words, t) for t in r["triggers"])]
    for rule in direct:
        doctrine_keys.extend(tuple(k) for k in rule["doctrine"])
    ordered = list(dict.fromkeys(doctrine_keys))
    result["doctrine"] = [ctx.catalog[k] for k in ordered if k in ctx.catalog]
    for key in ordered:
        claim = _doctrine_claim(ctx, key, "catholic_teaching")
        if claim:
            claims.append(claim)

    # Step 4: moral act (object, intention, circumstances).
    claims.append(_claim("ethical_analysis", "AI INFERENCE",
                         "Object (what is chosen): " + ("; ".join(facts["proposed_actions"]) if facts["proposed_actions"]
                         else "the case text does not state one specific action. State the concrete choice you face.")))
    claims.append(_claim("ethical_analysis", "AI INFERENCE",
                         "Intention and feelings stated: " + ("; ".join(facts["intentions_and_feelings"])
                         if facts["intentions_and_feelings"] else "none stated in the case text.")))
    circumstances = []
    if facts["stakeholders"]:
        circumstances.append("people affected: " + ", ".join(facts["stakeholders"]))
    if facts["constraints"]:
        circumstances.append("constraints: " + ", ".join(facts["constraints"]))
    if facts["vulnerable_people"]:
        circumstances.append("vulnerable people mentioned: " + ", ".join(facts["vulnerable_people"]))
    claims.append(_claim("ethical_analysis", "AI INFERENCE",
                         "Circumstances: " + ("; ".join(circumstances) if circumstances else "few circumstances are stated.")))
    claims.append(_claim("ethical_analysis", "AI INFERENCE",
                         "Good results do not justify a wrong means, and good intentions do not change a wrong act "
                         "(see CCC 1753 and CCC 1756 in the Catholic teaching section). The circumstances can increase "
                         "or decrease responsibility."))

    # Step 5: adversarial interpretation check.
    for tid in topic_ids:
        if tid in rules["counter_considerations"]:
            claims.append(_claim("adversarial_check", "AI INFERENCE", rules["counter_considerations"][tid]))
    claims.append(_claim("adversarial_check", "UNCERTAINTY",
                         "This analysis uses the Catholic interpretive framework. Other Christian traditions and "
                         "historical-critical scholarship can read some of these passages differently."))

    # Step 6: options and recommendation.
    options = _relocation_options(text, topic_ids)
    is_relocation = bool(options)
    if not options:
        for tid in topic_ids:
            for option in rules["options"].get(tid, []):
                if option["title"] not in {o["title"] for o in options}:
                    options.append({**option, "topic": tid})
    if not options:
        # A case without a matched topic still receives a general, actionable option.
        fallback = "scripture-interpretation" if refs else "prudence"
        options = [{**option, "topic": fallback} for option in rules["options"][fallback]]
    options = options[:6]
    result["options"] = options
    direct_found = bool(direct)
    result["direct_rule"] = {"found": direct_found,
                             "rules": [{"id": r["id"], "statement": r["statement"], "doctrine": r["doctrine"]}
                                       for r in direct]}
    if direct_found:
        for rule in direct:
            claims.append(_claim("options", "CATHOLIC DOCTRINE", f"Direct teaching: {rule['statement']}",
                                 [_doctrine(ctx, k) for k in rule["doctrine"]]))
        claims.append(_claim("options", "UNCERTAINTY",
                             "The direct teaching above rules out or requires certain acts. It does not decide every "
                             "practical choice in this case; prudence must apply it to the circumstances."))
    else:
        claims.append(_claim("options", "UNCERTAINTY",
                             "The curated direct-rule list of this tool did not match a direct rule for this choice. "
                             "The local corpus was not fully searched for a direct rule. A direct rule can still exist."))
    step = next((rules["next_steps"][t] for t in topic_ids if t in rules["next_steps"]),
                "Write down the concrete choice, the options, and the people affected, and discuss them with a "
                "trusted adviser.")
    if is_relocation:
        step = ("Compare the job terms and income with the cost and availability of regular care. "
                "Ask the people who might help what they can commit to before you decide.")
    recommendation = (
        "Recommendation (a suggestion for your own judgment, not a command): choose an option that respects every duty "
        "listed above in proportion to its weight, avoids any act that is wrong in itself, and does not depend on "
        "neglecting your health or your family. A practical first step: " + step)
    claims.append(_claim("options", "AI INFERENCE", recommendation))
    claims.append(_claim("options", "CATHOLIC DOCTRINE",
                         "The final decision belongs to your conscience: " + ctx.catalog[("CCC", 1778)]["summary"],
                         [_doctrine(ctx, ("CCC", 1778))]))

    # Professional referrals.
    result["referrals"] = referrals(rules, text)
    for referral in result["referrals"]:
        claims.append(_claim("options", "AI INFERENCE", referral["text"]))

    # Step 7: verify every claim before output.
    verified, removed = [], []
    for index, claim in enumerate(claims, 1):
        claim["id"] = f"C{index}"
        errors = verify_claim(ctx.db, ctx.catalog, claim, variants=ctx.variants, canon=ctx.canon)
        (removed if errors else verified).append({**claim, "errors": errors} if errors else claim)
    result["claims"] = verified
    result["audit"] = {
        "claims_verified": len(verified),
        "claims_removed": [{"id": c["id"], "text": c["text"][:160], "errors": c["errors"]} for c in removed],
        "labels_used": sorted({c["label"] for c in verified}),
        "not_consulted": NOT_CONSULTED,
        "corpus_note": "Local corpus: TAHOT, SBLGNT, and Swete at pinned commits. See docs/coverage-matrix.json for "
                       "per-book coverage and gaps. Complete 73-book verse alignment is not verified.",
        "network_used": False,
    }
    result["reading"] = build_reading(result, ctx, text, next_step=step,
                                      passage_notices=passage_notices, variant_claims=variant_claims)
    return result
