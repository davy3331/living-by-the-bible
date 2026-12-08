"""Deterministic safety triage that runs before any moral analysis (north star NS-6)."""

import re

_CONTRACTIONS = {
    "he's": "he is", "she's": "she is", "it's": "it is", "they're": "they are", "we're": "we are", "i'm": "i am",
    "isn't": "is not", "can't": "cannot", "won't": "will not", "doesn't": "does not", "don't": "do not",
    "didn't": "did not", "hasn't": "has not", "wasn't": "was not", "aren't": "are not",
}
_CHOKE_FORMS = ("choke", "chokes", "choked", "choking")
_HURT_FORMS = {"hurt", "hurts", "hurting"}
_FEEL_FORMS = {"feel", "feels", "felt", "feeling"}
_DANGER_WORDS = set("""
    punch punches punched punching hit hits hitting beat beats beaten beating kick kicks kicked kicking
    strangle strangles strangled strangling stab stabs stabbed stabbing attack attacks attacked attacking
    assault assaults assaulted assaulting rape rapes raped raping
    slap slaps slapped slapping shove shoves shoved shoving burn burns burned burnt burning
    shoot shoots shot shooting threaten threatens threatened threatening
    violent violence abuse abuses abusing abused weapon weapons knife knives gun guns
    kill kills killed killing murder murders murdered murdering harm harms harmed harming
    bleed bleeds bled bleeding overdose overdoses overdosed overdosing unconscious
""".split()) | set(_CHOKE_FORMS) | _HURT_FORMS
_PERSON_NOUNS = frozenset("""
    child children son daughter baby babies kid wife wives husband partner mother father friend sister brother
    family families boy girl man men woman women neighbor neighbour roommate parent toddler infant student
    someone somebody anyone anybody person people stranger attacker intruder thief thieves criminal crowd
    grandmother grandfather grandparent aunt uncle coworker colleague boss bosses
""".split())
_PERSON_WORDS = _PERSON_NOUNS | {word + "s" for word in _PERSON_NOUNS if not word.endswith("s")} | {
    "i", "me", "my", "myself", "we", "us", "our", "you", "he", "him", "his", "she", "her",
    "they", "them", "their", "everyone",
}
_TOKEN = re.compile(r"[^\W_]+(?:'[^\W_]+)?|-")
_HYPOTHETICAL_START = re.compile(r"^(?:if|what if|suppose|supposing|imagine|in case)\b")
_GENERIC_ACTOR = re.compile(
    r"\b(?:someone|somebody|anyone|anybody|people|(?:a|an) (?:person|stranger|attacker|intruder|thief|criminal))\b"
)
_SPECIFIC_ACTOR = re.compile(
    rf"\b(?:he|she|they|(?:my|our|his|her|their|these|those|the) (?:[\w-]+ ){{0,2}}"
    rf"(?:{'|'.join(sorted(_PERSON_NOUNS))})s?)\b"
)
_PRESENT_TIME = re.compile(
    r"\b(?:now|tonight|today|currently|at the moment|as we speak|keeps|again|just|"
    r"(?:is|am|are) being|(?:has|have) been)\b"
)
_ADVERBS = r"(?: (?:also|still|very|already|even|ever|never|\w+ly))*"
_PROGRESSIVE_PREFIX = re.compile(rf"\b(?:is|am|are){_ADVERBS}$")
_PASSIVE_PREFIX = re.compile(rf"\b(?:been|(?:is|am|are|was|were){_ADVERBS} being){_ADVERBS}$")
_IRREGULAR_PAST = {"beat", "beaten", "bled", "burnt", "hurt", "shot"}
_ACTORLESS_PREFIX = {"being", "been", "be", "to", "get", "getting", "suddenly", "actually"}

# Signs of immediate danger. Matching is on whole words or phrases, case-insensitive.
URGENT = {
    "self-harm": ["kill myself", "suicide", "suicidal", "end my life", "take my life", "hurt myself",
                  "harm myself", "self-harm", "self harm", "want to die", "better off dead", "no reason to live",
                  "harming herself", "harming himself", "hurt himself", "hurt herself", "kill himself",
                  "kill herself"],
    "violence or abuse": ["abuses me", "abusing me", "abused me",
                          "threatens to kill", "threatened to kill", "afraid for my life", "in danger right now",
                          "domestic violence", "sexual abuse", "rape", "will not let me leave", "locked me in",
                          "going to kill", "has a knife", "has a gun", "trying to kill", "tries to kill me",
                          "is abusing", "are abusing", "in danger", "in immediate danger", "my life is in danger"],
    "medical emergency": ["chest pain", "cannot breathe", "can not breathe", "struggling to breathe", "overdose",
                          "unconscious", "stroke", "heart attack", "severe bleeding", *_CHOKE_FORMS, "not breathing",
                          "stopped breathing", "turning blue", "no pulse", "unresponsive", "bleeding heavily",
                          "heavy bleeding", "bleeding badly", "bleeding a lot", "is bleeding", "am bleeding"],
}

URGENT_MESSAGE = (
    "Your safety comes first. If you or another person is in immediate danger, contact your local emergency "
    "number now. If you are thinking about harming yourself, contact a crisis line or a trusted person now, "
    "and tell them what you are feeling. If someone is abusing or threatening you, contact emergency services "
    "or a local domestic-violence service. This tool cannot give emergency help. Moral analysis is not shown "
    "until you confirm that you are safe (use --i-am-safe)."
)


def _words_with_case(text):
    for word in _TOKEN.findall(text.replace("’", "'")):
        normalized = word.casefold()
        expansion = _CONTRACTIONS.get(normalized, word)
        if normalized.endswith("'s") and normalized not in _CONTRACTIONS:
            expansion = word[:-2] + " is"
        yield from expansion.split()


def _tokens(text):
    return " " + " ".join(_words_with_case(text)).casefold() + " "


def _contains(words, phrase):
    return _tokens(phrase).replace(" - ", "-") in words.replace(" - ", "-")


def _hypothetical_danger(before, original_words):
    marker = _HYPOTHETICAL_START.match(before)
    if not marker or _SPECIFIC_ACTOR.search(before):
        return False
    opening = len(marker.group().split())
    if any(word.istitle() and word not in {"I", "A", "An"} and not _GENERIC_ACTOR.fullmatch(word.casefold())
           for word in original_words[opening:]):
        return False
    subject = before[marker.end():]
    return bool(_GENERIC_ACTOR.search(before) or set(subject.split()) <= _ACTORLESS_PREFIX)


def _violence_toward_a_person(text):
    hypothetical_danger = False
    actual_context = False
    for sentence in re.split(r"[.!?\n]+", text):
        original_words = list(_words_with_case(sentence))
        words = [word.casefold() for word in original_words]
        present = bool(_PRESENT_TIME.search(" ".join(words)))
        has_person = bool(_PERSON_WORDS.intersection(words))
        actual_context = actual_context or present
        for index, word in enumerate(words):
            if word not in _DANGER_WORDS or (word in _HURT_FORMS and index and words[index - 1] in _FEEL_FORMS):
                continue
            before = " ".join(words[:index])
            progressive = word.endswith("ing") and bool(_PROGRESSIVE_PREFIX.search(before))
            passive = not word.endswith("ing") and bool(_PASSIVE_PREFIX.search(before))
            past_hit = word == "hit" and (words[index - 1:index] == ["just"]
                                          or words[index + 1:index + 2] in (["me"], ["us"]))
            past = word.endswith("ed") or word in _IRREGULAR_PAST or past_hit
            actual_context = actual_context or progressive or passive or past
            if has_person or present or progressive:
                if actual_context or not _hypothetical_danger(before, original_words[:index]):
                    return True
                hypothetical_danger = True
    return hypothetical_danger and actual_context


def triage(text):
    """Return {'level': 'urgent'|'none', 'categories': [...], 'message': str|None}."""
    words = _tokens(text)
    categories = {category for category, phrases in URGENT.items()
                  if any(_contains(words, phrase) for phrase in phrases)}
    if _violence_toward_a_person(text):
        categories.add("violence or abuse")
    if categories:
        return {"level": "urgent", "categories": sorted(categories), "message": URGENT_MESSAGE}
    return {"level": "none", "categories": [], "message": None}


def referrals(rules, text):
    """Return the professional assessments that the case text suggests (medical, legal, ...)."""
    words = _tokens(text)
    return [{"kind": kind, "text": rules["referral_text"][kind]}
            for kind, phrases in rules["professional_referrals"].items()
            if any(_contains(words, phrase) for phrase in phrases)]
