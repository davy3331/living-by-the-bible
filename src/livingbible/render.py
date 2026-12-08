"""Render a deliberation result as plain English text with six sections (answer contract)."""

import textwrap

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


def _wrap(text, indent="  "):
    return textwrap.fill(text, width=100, initial_indent=indent, subsequent_indent=indent + "  ",
                         break_long_words=False, break_on_hyphens=False)


def _claim_line(claim):
    return _wrap(f"[{claim['label']}] {claim['text']}")


def render_text(result):
    lines = ["LIVING BY THE BIBLE — study and decision support", DISCLAIMER, ""]
    safety = result["safety"]
    if safety["level"] == "urgent":
        lines += ["SAFETY FIRST", _wrap(safety["message"]), ""]
        if not result["analysis_shown"]:
            return "\n".join(lines) + "\n"
    claims = result["claims"]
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
        lines += [_claim_line(c) for c in claims if c["section"] == key]
        if key == "evidence_audit":
            audit = result["audit"]
            lines.append(_wrap(f"Claims verified against the local database and catalog: {audit['claims_verified']}. "
                               f"Claims removed because verification failed: {len(audit['claims_removed'])}."))
            for removed in audit["claims_removed"]:
                lines.append(_wrap(f"- removed {removed['id']}: {'; '.join(removed['errors'])}", "    "))
            lines.append(_wrap("[UNCERTAINTY] Not consulted: " + "; ".join(audit["not_consulted"]) + "."))
            lines.append(_wrap("[UNCERTAINTY] " + audit["corpus_note"]))
            lines.append(_wrap("Sources and links:"))
            for p in result["scripture"]:
                for w in p.get("witnesses", []):
                    lines.append(_wrap(f"- {p['reference']}: {w['edition']}, revision {w['revision'][:12]}, "
                                       f"{w['license']}, {w['url']}", "    "))
            for d in result["doctrine"]:
                lines.append(_wrap(f"- {d['document']} {d['paragraph']}: {d['url']}", "    "))
            lines.append(_wrap(f"Network used during analysis: {'yes' if audit['network_used'] else 'no'}. "
                               f"Mode: {result['mode']}."))
        lines.append("")
    if result.get("model_summary"):
        title = "Model-written summary (optional external provider)"
        lines += [title, "-" * len(title), _claim_line(result["model_summary"]), ""]
    return "\n".join(lines) + "\n"
