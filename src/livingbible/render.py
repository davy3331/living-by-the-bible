"""Render a deliberation result as plain English text with six sections (answer contract)."""

import textwrap

from .reading import displayed_context

SECTIONS = [
    ("facts", "1. Question and relevant facts"),
    ("scripture", "2. Scriptural evidence"),
    ("catholic_teaching", "3. Catholic teaching"),
    ("ethical_analysis", "4. Ethical analysis"),
    ("adversarial_check", "4b. Counter-evidence and other interpretations"),
    ("options", "5. Practical options and a reasoned recommendation"),
    ("evidence_audit", "6. Evidence audit and limitations"),
]

DISCLAIMER = ("This tool does not speak for God, does not act as a priest, and does not give binding moral verdicts. "
              "It organizes evidence to help you form your own conscience. You make the decision.")
SUMMARY_NOTICE = ("Model summary (AI INFERENCE). It is not verified against the sources. "
                  "If it differs from the verified claims, the verified claims take precedence.")


def _wrap(text, indent="  "):
    return textwrap.fill(text, width=100, initial_indent=indent, subsequent_indent=indent + "  ",
                         break_long_words=False, break_on_hyphens=False)


def _claim_line(claim, *, show_id=False):
    prefix = f"[{claim['id']}] " if show_id else ""
    text = f"{prefix}[{claim['label']}] {claim['text']}"
    if not any(c.get("fallback") == "same_label" for c in claim.get("citations", ())):
        return _wrap(text)
    lines = text.split("\n")
    return "\n".join([_wrap(lines[0]), *(_wrap(line, "    ") for line in lines[1:])])


def supplement_details(row):
    details = []
    for span in row.get("word_provenance", ()):
        if "supplement_id" in span:
            details.append(("{part} from {supplement_id}, scan {scan}, printed page "
                            "{printed_page}, image SHA-256 {image_sha256}").format(**span))
        elif "pinned_reference" in span:
            details.append("{part} from pinned row {pinned_reference}".format(**span))
    return details


def _scripture_audit(claims):
    verses, sources = {}, {}
    for claim in claims:
        for c in claim["citations"]:
            if c["kind"] != "scripture":
                continue
            reference = "{source_id}:{source_book} {source_chapter}:{source_verse}".format(**c)
            verses[reference, c["content_hash"], c["url"], c["license"]] = supplement_details(c)
            source = c["source_id"], c["edition"], c["revision"]
            sources[source] = None
    lines = []
    if verses:
        lines.append(_wrap("Cited verses with full SHA-256 content hashes, licenses, and source file URLs:"))
        for (ref, digest, url, license_id), details in verses.items():
            lines.append(f"    - {ref}  {digest}  {license_id}  {url}")
            lines.extend(_wrap(detail, "      ") for detail in details)
        lines.append(_wrap("Scripture source revisions:"))
    for source_id, edition, revision in sources:
        lines.append(_wrap(f"- {source_id}: {edition}, revision {revision}", "    "))
    return lines


def _model_summary_lines(summary):
    if not summary:
        return []
    source = f"Written by the model {summary.get('model')}."
    if summary.get("fallback_used"):
        source += f" The selected model {summary.get('requested_model')} was not used (server-side fallback)."
    return [SUMMARY_NOTICE, source, _claim_line(summary), ""]


def render_text(result):
    lines = ["LIVING BY THE BIBLE — study and decision support", DISCLAIMER, ""]
    safety = result["safety"]
    if safety["level"] == "urgent":
        lines += ["SAFETY FIRST", _wrap(safety["message"]), ""]
        if not result["analysis_shown"]:
            return "\n".join(lines) + "\n"
    claims = result["claims"]
    summary = result.get("model_summary")
    for key, title in SECTIONS:
        lines += [title, "-" * len(title)]
        if key == "facts":
            facts = result["facts"]
            topics = ", ".join(f"{t['id']} ({', '.join(t['matched_keywords'])})" for t in facts["matched_topics"])
            lines.append(_wrap(f"Topics recognized: {topics or 'none'}"))
            if facts["explicit_references"]:
                lines.append(_wrap("Passages you named: " + ", ".join(facts["explicit_references"])))
            for name in ("stakeholders", "constraints", "vulnerable_people", "proposed_actions",
                         "intentions_and_feelings"):
                if facts[name]:
                    lines.append(_wrap(f"{name.replace('_', ' ').capitalize()}: " + "; ".join(facts[name])))
            if facts["missing_details"]:
                lines.append(_wrap("[UNCERTAINTY] Details that could change the analysis:"))
                lines += [_wrap("- " + q, "    ") for q in facts["missing_details"]]
        if key in ("scripture", "adversarial_check"):
            for p in result["scripture"]:
                if p["available"] and p.get("gloss_aid") and (p["role"] == "counter") == (key == "adversarial_check"):
                    lines.append(_wrap(f"[SCHOLARLY INTERPRETATION] Word-by-word English glosses for {p['reference']} "
                                       f"from STEPBible TAHOT (CC BY 4.0), taken from the same retrieved rows: "
                                       f"{p['gloss_aid']}"))
        if key == "options":
            for n, option in enumerate(result["options"], 1):
                lines.append(_wrap(f"Option {n} [AI INFERENCE]: {option['title']}. Benefits: {option['benefits']} "
                                   f"Costs: {option['costs']} Fits when: {option['fits_when']}"))
        lines += [_claim_line(c, show_id=bool(summary)) for c in claims if c["section"] == key]
        if key == "evidence_audit":
            audit = result["audit"]
            lines.append(_wrap(f"Claims verified against the local database and catalog: {audit['claims_verified']}. "
                               f"Claims removed because verification failed: {len(audit['claims_removed'])}."))
            for removed in audit["claims_removed"]:
                lines.append(_wrap(f"- removed {removed['id']}: {'; '.join(removed['errors'])}", "    "))
            lines.append(_wrap("[UNCERTAINTY] Not consulted: " + "; ".join(audit["not_consulted"]) + "."))
            lines.append(_wrap("[UNCERTAINTY] " + audit["corpus_note"]))
            lines.extend(_scripture_audit(claims))
            lines.append(_wrap("Doctrine links:"))
            for d in result["doctrine"]:
                lines.append(_wrap(f"- {d['document']} {d['paragraph']}: {d['url']}", "    "))
            if reason := audit.get("model_summary_removed_reason"):
                lines.append(_wrap(f"The model summary was removed. {reason}"))
            lines.append(_wrap(f"Network used during analysis: {'yes' if audit['network_used'] else 'no'}. "
                               f"Mode: {result['mode']}."))
        lines.append("")
    lines.extend(_model_summary_lines(summary))
    return "\n".join(lines) + "\n"


def _reading_translation(lines, passage, item, emit_claim):
    if item not in passage:
        return
    claim = passage[item]
    label = f"[{claim['label']}]"
    title = (f"Surrounding verses, project translation {label}" if item == "context_translation"
             else f"{label} Project translation of {passage['reference']}")
    statuses = ", ".join(claim["review_status"])
    emit_claim(claim, rendered=_wrap(f"{title} ({claim['license']}; review status: {statuses}): {claim['text']}"))
    for note in claim["notes"]:
        lines.append(_wrap(f"[{note['label']}] Translation note [{note['verse_label']}] "
                           f"({note['note_kind']}): {note['text']}"))


def _reading_passage(lines, passage, emit_claim, *, context=()):
    emit_claim(passage["scripture"])
    _reading_translation(lines, passage, "translation", emit_claim)
    for witness in passage.get("other_witnesses", ()):
        name = witness["source"].replace(" (", " ").removesuffix(")")
        status = ", ".join(witness["alignment_status"]) or "unverified"
        lines.append(_wrap(f"The {name} witness is also available in the full analysis (alignment {status})."))
    lines.extend(_wrap("[UNCERTAINTY] " + notice) for notice in passage["notices"])
    if passage["note_reference"] and passage["note_reference"] != passage["reference"]:
        note_scope = "reading aid and setting note cover" if passage["setting"] else "reading aid covers"
        lines.append(_wrap(f"The curated {note_scope} {passage['note_reference']}."))
    if passage["aid"]:
        emit_claim(passage["aid"])
    else:
        lines.append(_wrap("[UNCERTAINTY] No curated reading aid is available for this passage."))
    if passage["gloss_aid"]:
        lines.append(_wrap(f"[SCHOLARLY INTERPRETATION] Word-by-word English glosses for {passage['reference']} "
                           f"from STEPBible TAHOT (CC BY 4.0), taken from the same retrieved rows: "
                           f"{passage['gloss_aid']}"))
    if context:
        claim = {"citations": [row["citation"] for row in context]}
        text = " ".join(f"[{row['label']}] {row['text']}" for row in context)
        emit_claim(claim, rendered=_wrap("Surrounding verses [SCRIPTURE]: " + text))
        _reading_translation(lines, passage, "context_translation", emit_claim)


def render_reading(result):
    if not result["analysis_shown"]:
        return render_text(result)
    lines = ["LIVING BY THE BIBLE — Scripture reading", DISCLAIMER, ""]
    if result["safety"]["level"] == "urgent":
        lines += ["SAFETY FIRST", _wrap(result["safety"]["message"]), ""]
    reading = result["reading"]
    claims = result["claims"]
    summary = result.get("model_summary")
    facts = result["facts"]
    primary, counter = reading["primary"], reading["counter"]
    items = {c["item"]: c for c in reading["claims"]}
    printed_claims = []

    def emit_claim(claim, *, rendered=None):
        printed_claims.append(claim)
        lines.append(_claim_line(claim, show_id=bool(summary)) if rendered is None else rendered)

    def heading(title):
        if lines[-1]:
            lines.append("")
        lines.extend((title, "-" * len(title)))

    def inference(item, *, wrap=True):
        if item in items:
            claim = items[item]
            emit_claim(claim, rendered=_claim_line(claim) if wrap else f"  [AI INFERENCE] {claim['text']}")

    heading("1. Your question")
    lines.append(_wrap(reading["question"]))
    topic = reading["topic"]
    if topic:
        keywords = ", ".join(topic["matched_keywords"])
        lines.append(_wrap(f"Recognized topic: {topic['id']} (keywords: {keywords})."))
    else:
        lines.append(_wrap("Recognized topic: none."))
    if facts["explicit_references"]:
        lines.append(_wrap("Passages you named: " + ", ".join(facts["explicit_references"])))
    lines.extend(_wrap("[UNCERTAINTY] " + detail) for detail in facts["missing_details"][:3])

    heading("2. The passage")
    if primary:
        if primary["reference"] in facts["explicit_references"]:
            lines.append(_wrap("Selected because you named this passage."))
        elif topic:
            lines.append(f"  Selected because your question matched the topic {topic['id']} (keywords: {keywords}).")
        _reading_passage(lines, primary, emit_claim, context=displayed_context(primary, counter))
    else:
        lines.append(_wrap("[UNCERTAINTY] " + reading["passage_notice"]))

    heading("3. What the passage means in its setting")
    if primary and primary["setting"]:
        emit_claim(primary["setting"])
    else:
        lines.append(_wrap("[UNCERTAINTY] No curated context note is available for this reading."))
    for claim in reading["variant_claims"]:
        emit_claim(claim)

    heading("4. The key point for your question")
    if "key_point" in items:
        inference("key_point")
    else:
        lines.append(_wrap("[UNCERTAINTY] No curated key point is available for this reading."))

    heading("5. The other side")
    if counter:
        _reading_passage(lines, counter, emit_claim)
        if counter["setting"]:
            emit_claim(counter["setting"])
    else:
        lines.append(_wrap("[UNCERTAINTY] " + reading["counter_notice"]))

    heading("6. Catholic teaching")
    if not reading["doctrine"]:
        lines.append(_wrap("[UNCERTAINTY] No topic-specific doctrine was selected for this reading."))
    for entry in reading["doctrine"]:
        lines.append(_wrap(f"[CATHOLIC DOCTRINE] {entry['document']} {entry['paragraph']}: {entry['summary']}"))
        lines.append(_wrap(entry["url"], "    "))

    heading("7. Application")
    prefixes = ("Object (what is chosen): ", "Intention and feelings stated: ", "Circumstances: ")
    for claim in claims:
        if claim["section"] == "ethical_analysis" and claim["text"].startswith(prefixes):
            emit_claim(claim)
    inference("application")
    referrals = {referral["text"] for referral in result["referrals"]}
    for claim in claims:
        if claim["section"] == "options" and claim["text"] in referrals:
            emit_claim(claim)

    heading("8. Orientation")
    inference("orientation", wrap=False)
    inference("changes_if")
    lines.append(_wrap("This is a reasoned leaning, not a command. You decide."))
    for claim in claims:
        if claim["section"] == "options" and claim["text"].startswith("The final decision belongs to your conscience: "):
            emit_claim(claim)

    heading("9. What this reading did not consult")
    audit = result["audit"]
    lines.append(_wrap("[UNCERTAINTY] Not consulted: " + "; ".join(audit["not_consulted"]) + "."))
    lines.append(_wrap("[UNCERTAINTY] " + audit["corpus_note"]))
    unavailable = [p for p in result["scripture"] if p["role"] == "explicit" and not p["available"]]
    for passage in unavailable:
        notice = passage["alignment_notice"] or f"The local corpus could not resolve {passage['reference']}."
        lines.append(_wrap("[UNCERTAINTY] " + notice))
    lines.append(_wrap(f"Claims verified against the local database and catalog: {audit['claims_verified']}. "
                       f"Claims removed because verification failed: {len(audit['claims_removed'])}."))
    lines.append(_wrap(f"Additional reading claims verified: {len(reading['claims'])}. "
                       f"Reading claims removed: {len(reading['claims_removed'])}."))
    lines.extend(_scripture_audit(printed_claims))
    doctrine_links = {(c["document"], c["paragraph"]): c["url"] for claim in printed_claims
                      for c in claim.get("citations", ()) if c["kind"] == "doctrine"}
    if doctrine_links:
        lines.append(_wrap("Doctrine links for the doctrine claims printed outside section 6:"))
        lines += [_wrap(f"- {document} {paragraph}: {url}", "    ")
                  for (document, paragraph), url in doctrine_links.items()]
    if summary:
        lines.append(_wrap("The claim IDs in the model summary refer to the complete analysis."))
    if attribution := reading.get("translation_attribution"):
        lines.append(_wrap(attribution))
    lines.append("  Run `ask --full` for the complete analysis with all passages, options, and doctrine.")
    lines.extend(["", *_model_summary_lines(summary)])
    return "\n".join(lines) + "\n"
