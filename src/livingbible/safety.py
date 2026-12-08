"""Deterministic safety triage that runs before any moral analysis (north star NS-6)."""

import re

# Signs of immediate danger. Matching is on whole words or phrases, case-insensitive.
URGENT = {
    "self-harm": ["kill myself", "suicide", "suicidal", "end my life", "take my life", "hurt myself",
                  "harm myself", "self-harm", "self harm", "want to die", "better off dead", "no reason to live"],
    "violence or abuse": ["hits me", "hit me", "beats me", "beat me", "abuses me", "abusing me", "abused me",
                          "threatens to kill", "threatened to kill", "afraid for my life", "in danger right now",
                          "domestic violence", "sexual abuse", "rape"],
    "medical emergency": ["chest pain", "cannot breathe", "can't breathe", "overdose", "unconscious", "stroke",
                          "heart attack", "severe bleeding"],
}

URGENT_MESSAGE = (
    "Your safety comes first. If you or another person is in immediate danger, contact your local emergency "
    "number now. If you are thinking about harming yourself, contact a crisis line or a trusted person now, "
    "and tell them what you are feeling. If someone is abusing or threatening you, contact emergency services "
    "or a local domestic-violence service. This tool cannot give emergency help. Moral analysis is not shown "
    "until you confirm that you are safe (use --i-am-safe)."
)


def _tokens(text):
    return " " + " ".join(re.findall(r"[^\W_]+(?:'[^\W_]+)?|-", text.casefold())) + " "


def _contains(words, phrase):
    return _tokens(phrase).replace(" - ", "-") in words.replace(" - ", "-")


def triage(text):
    """Return {'level': 'urgent'|'none', 'categories': [...], 'message': str|None}."""
    words = _tokens(text)
    categories = sorted(category for category, phrases in URGENT.items()
                        if any(_contains(words, phrase) for phrase in phrases))
    if categories:
        return {"level": "urgent", "categories": categories, "message": URGENT_MESSAGE}
    return {"level": "none", "categories": [], "message": None}


def referrals(rules, text):
    """Return the professional assessments that the case text suggests (medical, legal, ...)."""
    words = _tokens(text)
    return [{"kind": kind, "text": rules["referral_text"][kind]}
            for kind, phrases in rules["professional_referrals"].items()
            if any(_contains(words, phrase) for phrase in phrases)]
