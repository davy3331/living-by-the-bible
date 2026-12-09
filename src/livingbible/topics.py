"""Match English topics to curated passages and paragraph references."""

import re

from .doctrine import _load_records

ORIENTATIONS = ("act", "wait", "hold back", "change course")


def load_topics(root):
    return _load_records(root, "topics.json", lambda row: row["id"])


def _tokens(text):
    return " " + " ".join(re.findall(r"[^\W_]+", text.casefold())) + " "


def _singular(text):
    # Simple English plural folding ("workloads" -> "workload"); keeps short words unchanged.
    return " ".join(w[:-1] if len(w) > 4 and w.endswith("s") and not w.endswith("ss") else w
                    for w in re.findall(r"[^\W_]+", text.casefold()))


def match_topics(index, text):
    """Rank topics by the number of distinct matching terms or phrases."""
    words = _tokens(text) + _tokens(_singular(text))
    matches = []
    for topic in index.values():
        hits = [keyword for keyword in topic["keywords"] if _tokens(keyword) in words]
        if hits:
            matches.append({**topic, "matched_keywords": hits})
    return sorted(matches, key=lambda topic: (-len(topic["matched_keywords"]), topic["id"]))
