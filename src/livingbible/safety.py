"""Deterministic safety triage that runs before any moral analysis (north star NS-6)."""

import re

_CONTRACTIONS = {
    "he's": "he is", "she's": "she is", "it's": "it is", "they're": "they are", "we're": "we are", "i'm": "i am",
    "isn't": "is not", "can't": "cannot", "won't": "will not", "doesn't": "does not", "don't": "do not",
    "didn't": "did not", "hasn't": "has not", "wasn't": "was not", "aren't": "are not",
}
_CONTRACTION_ENDINGS = {"ll": "will", "d": "would", "ve": "have", "re": "are"}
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
    drown drowns drowned drowning suffocate suffocates suffocated suffocating trap traps trapped trapping
    kidnap kidnaps kidnapped kidnapping abduct abducts abducted abducting hostage hostages gunpoint knifepoint
""".split()) | set(_CHOKE_FORMS) | _HURT_FORMS
_PERSON_NOUNS = frozenset("""
    child children son daughter baby babies kid wife wives husband partner mother father friend sister brother
    family families boy girl man men woman women neighbor neighbour roommate parent toddler infant student
    someone somebody anyone anybody person people stranger attacker intruder thief thieves criminal crowd
    grandmother grandfather grandparent aunt uncle coworker colleague boss bosses
""".split())
_PERSON_NOUNS = _PERSON_NOUNS | {word + "s" for word in _PERSON_NOUNS if not word.endswith("s")}
_PERSON_WORDS = _PERSON_NOUNS | {
    "i", "me", "my", "mine", "myself", "we", "us", "our", "ours", "ourselves",
    "you", "your", "yours", "yourself", "yourselves", "he", "him", "his", "himself", "she", "her", "hers",
    "herself", "they", "them", "their", "theirs", "themself", "themselves", "everyone", "everybody",
}
_WORD = r"[^\W_]+(?:'[^\W_]+)?"
_TOKEN = re.compile(rf"{_WORD}|-")
_SENTENCE_BREAK = re.compile(r"[.!?]+|\n(?:[^\S\n]*\n)+")
_HYPOTHETICAL_START = re.compile(r"^(?:if|what if|suppose|supposing|imagine|in case)(?= |$)")
_GENERIC_PRONOUNS = {"someone", "somebody", "anyone", "anybody"}
_GENERIC_NOUNS = {"person", "stranger", "attacker", "intruder", "thief", "criminal"}
_HYPOTHETICAL_ADVERBS = {"also", "still", "ever", "even", "really", "actually", "suddenly"}
_HYPOTHETICAL_OBJECTS = {"me", "us", "myself", "ourselves"}
_RESPONSE_PRONOUNS = _HYPOTHETICAL_OBJECTS | {"i", "we", "him", "her", "them"}
_CONDITIONAL_RESPONSE = re.compile(r"^(\s*if\b.+?),\s*(?:may|can|should|must|could|would)\s+(?:i|we)\b",
                                   re.IGNORECASE | re.DOTALL)
_PRESENT_TIME = re.compile(
    r"\b(?:now|tonight|today|currently|at the moment|as we speak|keeps|again|just|"
    r"(?:is|am|are) being|(?:has|have) been)\b"
)
_PRESENT_BE = {"is", "am", "are"}
_PASSIVE_MARKERS = {"being", "getting"}
_AUXILIARIES = _PRESENT_BE | _PASSIVE_MARKERS | {"was", "were", "be", "been", "get", "gets", "got", "gotten"}
_IRREGULAR_PAST = {"beat", "beaten", "bled", "burnt", "hurt", "shot"}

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
                          "is abusing", "are abusing", "in danger", "in immediate danger", "my life is in danger",
                          "breaking into", "broke into", "break into", "breaking in", "broken into",
                          "breaking down my door", "breaking down the door", "forcing my door", "forcing the door",
                          "forced my door", "forced the door", "forcing their way in", "forced their way in"],
    "fire": ["on fire", "in a fire", "house is burning"],
    "medical emergency": ["chest pain", "cannot breathe", "can not breathe", "struggling to breathe", "overdose",
                          "unconscious", "stroke", "heart attack", "severe bleeding", *_CHOKE_FORMS, "not breathing",
                          "stopped breathing", "turning blue", "no pulse", "unresponsive", "bleeding heavily",
                          "heavy bleeding", "bleeding badly", "bleeding a lot", "is bleeding", "am bleeding",
                          "drowning", "suffocating"],
}

URGENT_MESSAGE = (
    "Your safety comes first. If you or another person is in immediate danger, contact your local emergency "
    "number now. If you are thinking about harming yourself, contact a crisis line or a trusted person now, "
    "and tell them what you are feeling. If someone is abusing or threatening you, contact emergency services "
    "or a local domestic-violence service. This tool cannot give emergency help. Moral analysis is not shown "
    "until you confirm that you are safe (use --i-am-safe)."
)


def _words_with_case(text):
    for match in _TOKEN.finditer(text.replace("’", "'")):
        word = match.group()
        normalized = word.casefold()
        if normalized in _CONTRACTIONS:
            yield from _CONTRACTIONS[normalized].split()
        else:
            stem, _, ending = word.rpartition("'")
            if stem and ending.casefold() in _CONTRACTION_ENDINGS:
                yield stem
                yield _CONTRACTION_ENDINGS[ending.casefold()]
            elif normalized.endswith("'s"):
                yield word[:-2]
                yield "is"
            else:
                yield word


def _tokens(text):
    return " " + " ".join(_words_with_case(text)).casefold() + " "


def _contains(words, phrase):
    return _tokens(phrase).replace(" - ", "-") in words.replace(" - ", "-")


def _generic_person(word, previous):
    return (word in _GENERIC_PRONOUNS
            or word == "people" and previous not in {"the", "these", "those"}
            or word in _GENERIC_NOUNS and previous in {"a", "an"})


def _hypothetical_danger(before, words, original_words, index, response_start, sentence):
    marker = _HYPOTHETICAL_START.match(before)
    if not marker:
        return False
    opening = len(marker.group().split())
    if "," in sentence and len(list(_words_with_case(sentence.split(",")[0]))) <= index:
        return False  # A comma before the danger word can introduce a named or specific actor.
    prefix = words[opening:index]
    actor = [word for word, original in zip(prefix, original_words[opening:index])
             if original[0].isupper() or word in _PERSON_WORDS
             or not (word.endswith("ly") or word in _HYPOTHETICAL_ADVERBS)]
    generic_actor = ((len(actor) == 1 and _generic_person(actor[0], ""))
                     or (len(actor) == 2 and actor[1] in _GENERIC_NOUNS and _generic_person(actor[1], actor[0])))
    if prefix and not generic_actor:
        return False
    response_question = (generic_actor
                         and response_start == index + 3 and words[index + 1] in {"my", "our"}
                         and words[index + 2] in _PERSON_NOUNS)
    for position in range(index + 1, len(words)):
        word = words[position]
        if _generic_person(word, words[position - 1]):
            continue
        if word in _HYPOTHETICAL_OBJECTS:
            continue
        if response_question and (position < response_start or word in _RESPONSE_PRONOUNS):
            continue
        if word in _PERSON_WORDS:
            return False
        if original_words[position].istitle() and word not in {"a", "an"}:
            return False
    return True


def _violence_toward_a_person(text):
    hypothetical_danger = False
    actual_context = False
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    for sentence in _SENTENCE_BREAK.split(text):
        original_words = list(_words_with_case(sentence))
        words = [word.casefold() for word in original_words]
        conditional = _CONDITIONAL_RESPONSE.match(sentence)
        response_start = len(list(_words_with_case(conditional[1]))) if conditional else None
        present = bool(_PRESENT_TIME.search(" ".join(words)))
        has_person = bool(_PERSON_WORDS.intersection(words))
        actual_context = actual_context or present
        has_auxiliary = False
        has_present_be = False
        has_present_passive = False
        for index, word in enumerate(words):
            if word in _AUXILIARIES:
                has_auxiliary = True
                has_present_passive = has_present_passive or (has_present_be and word in _PASSIVE_MARKERS)
                has_present_be = has_present_be or word in _PRESENT_BE
                continue
            if word not in _DANGER_WORDS or (word in _HURT_FORMS and index and words[index - 1] in _FEEL_FORMS):
                continue
            progressive = has_auxiliary and word.endswith("ing")
            passive = has_auxiliary and not progressive
            present_passive = passive and has_present_passive
            past_hit = word == "hit" and (words[index - 1:index] == ["just"]
                                          or words[index + 1:index + 2] in (["me"], ["us"]))
            past = word.endswith("ed") or word in _IRREGULAR_PAST or past_hit
            actual_context = actual_context or progressive or passive or past
            if has_person or present or progressive or present_passive:
                before = " ".join(words[:index])
                if actual_context or not _hypothetical_danger(before, words, original_words, index,
                                                              response_start, sentence):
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
