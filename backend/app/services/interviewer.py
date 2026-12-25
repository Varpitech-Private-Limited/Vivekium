"""The deterministic repeat detector the question writer refuses a repeat with.

The interviewer's model-decided follow-ups and re-asks are gone (W-106): what
follows an answer is the fixed table in `assessment_conversation/followup.py`.
What stays is `is_semantic_repeat`, which the writer's style check uses so a
reworded question already asked is never asked again.
"""
from __future__ import annotations

from collections import Counter

import re
from typing import Any, Sequence

__all__ = ["is_semantic_repeat"]


def _tokens(text: str) -> set[str]:
    """Specific terms worth protecting: anything containing a digit or internal
    punctuation, plus anything capitalised MID-sentence.

    Deliberately crude -- it only has to catch 'Kafka', 'p99' and 'CI/CD'.

    The mid-sentence qualifier is load-bearing rather than fussy. Counting
    sentence-initial capitals would make "Describe how you tuned Kafka..."
    protect the word "describe", so the perfectly good rewrite "You mentioned
    throughput earlier, so: how did you tune Kafka consumer lag?" would be
    rejected for dropping a verb. Every legitimate rewrite reopens the sentence,
    so that rule would have refused essentially all of them and silently reduced
    this graph back to the stored text it replaced.
    """
    found: set[str] = set()
    # A new sentence starts the string or follows . ? ! : or a newline.
    for sentence in re.split(r"(?<=[.?!:])\s+|\n+", text):
        words = re.findall(r"[A-Za-z0-9][A-Za-z0-9./+#_-]*", sentence)
        for position, raw_word in enumerate(words):
            # TRAILING punctuation is the sentence's, not the term's. The
            # character class above has to allow '.' and '-' so that "3.5",
            # "CI/CD" and "end-to-end" survive as single tokens, which means it
            # also swallows the full stop on "load." -- and that made an
            # ordinary word look like a specific term, so "load." was demanded
            # of a rewrite that had written "load?".
            word = raw_word.rstrip(".,;:?!()-")
            if not word:
                continue
            specific = (
                any(ch.isdigit() for ch in word)
                or any(ch in "./+#_-" for ch in word)
                # Capitalised, not an all-caps shout, and not the word that
                # merely happens to open the sentence.
                or (
                    position > 0
                    and word[:1].isupper()
                    and not word.isupper()
                    and len(word) > 2
                )
            )
            if specific:
                found.add(word.lower())
    return found


# ── Repetition detection ─────────────────────────────────────────────────────
#
# DETERMINISTIC, AND IT HAS TO BE. Asking the same thing twice is the single
# most obvious tell that an interviewer is not listening, and it is most likely
# to happen exactly when the provider is degraded and the writer is falling back
# to stored text or to a thinner prompt. A model asked "is this a repeat?" is
# absent in precisely that moment, and its "no" would be indistinguishable from
# a real "no". Same reasoning as `answer_classification` settling gibberish
# without a model call.
#
# TWO SIGNALS, both cheap and both explainable:
#
#   * the SPECIFIC terms (`_tokens`): a rewording that keeps 'Kafka', 'p99' and
#     'CI/CD' and changes the verbs is the same question in new clothes;
#   * word SHINGLES: overlapping runs of content words, which catch a repeat
#     that carries no specific term at all ("tell me about a time you handled a
#     disagreement" asked twice with different filler).
#
# Neither alone is enough. Terms miss a purely behavioural question; shingles
# alone would fire on two different questions about the same narrow topic.

#: Length of a shingle, in content words. Three is the smallest run that carries
#: word order; at two, "handled the disagreement" and "the disagreement handled"
#: look alike, and any two questions in the same domain start to collide.
_SHINGLE_SIZE = 3

#: Below this many shingles a comparison is noise -- a six-word question has
#: four of them, and matching two of four is not evidence of anything.
#: Shingles a question must produce before the shingle comparison is trusted.
#:
#: Lowered from 4 on 2026-08-24. A short behavioural question reduces to three
#: or four content words, which yields ONE or TWO shingles, so the floor of four
#: meant the shingle path could never fire for exactly the questions most likely
#: to be reworded. With the openers now stripped, the identical-substance check
#: catches the common case; this floor governs the near-miss, and two shingles
#: of three consecutive content words each is already a strong signal.
_MIN_SHINGLES = 2
#: A word in this many earlier questions is shared context, not substance.
_SHARED_CONTEXT_COUNT = 3
#: The specific-term rule compares only questions naming at least this many terms.
_MIN_TERMS = 3

#: Share of shingles two questions must have in common. Set high on purpose: a
#: false positive here silently throws away a well-written adaptive question and
#: shows the candidate the stored one instead, which is the exact scripted feel
#: this module exists to remove.
REPEAT_SHINGLE_THRESHOLD = 0.5

#: Share of specific terms two questions must have in common. Unchanged from the
#: value this check has always used.
REPEAT_TERM_THRESHOLD = 0.8

#: Words that carry no topic. Stripped before shingling so that "could you tell
#: me about a time when you" does not make every behavioural question look like
#: every other one.
#:
#: THE OPENERS ARE THE POINT, and leaving one out is how a repeat slips through.
#: "Tell me about a disagreement with a peer" and "Describe a disagreement with
#: a peer" are the same question, and the second is exactly what a model returns
#: when told not to repeat itself. `tell` was stripped and `describe` was not,
#: so the two reduced to different content words and the identical-substance
#: check could not fire. Every verb a question can open with belongs here, or
#: the detector catches only the rewordings nobody would have written anyway.
_FILLER: frozenset[str] = frozenset(
    "a about an and any are as at be been but by can could describe did do does "
    "explain for from give had has have how i in into is it its me more of on "
    "one or our outline please recall share so tell than that the their them "
    "then there these they this to us walk was we were what when where which "
    "who why will with would you your".split()
)


def _content_words(text: str) -> list[str]:
    """Lower-cased words with the filler removed, in order.

    Order is kept because the shingles below depend on it; a bag of words would
    call a question and its inverse the same question.
    """
    kept: list[str] = []
    for raw in re.findall(r"[A-Za-z0-9][A-Za-z0-9./+#_-]*", str(text or "").lower()):
        word = raw.strip(".,;:?!()-")
        if word and word not in _FILLER:
            kept.append(word)
    return kept


def _shingles(words: Sequence[str]) -> set[tuple[str, ...]]:
    if len(words) < _SHINGLE_SIZE:
        return set()
    return {
        tuple(words[index : index + _SHINGLE_SIZE])
        for index in range(len(words) - _SHINGLE_SIZE + 1)
    }


def _overlap(left: set[Any], right: set[Any]) -> float:
    """Jaccard. Symmetric, so a longer rewrite of a short question is not
    treated differently from a shorter rewrite of a long one."""
    union = left | right
    return len(left & right) / len(union) if union else 0.0


def is_semantic_repeat(text: str, asked_before: Sequence[str] | None) -> bool:
    """Whether this question has, in substance, already been asked.

    Compared on substance rather than on the exact string, because a model told
    not to repeat itself will cheerfully reword the same question and return it.
    """
    asked = list(asked_before or ())
    # Words most earlier questions share are the interview's context (the
    # candidate's employer, project, pipeline), not what a question asks: a
    # question that names them again is not a repeat for doing so.
    shared = {
        word for word, count in Counter(w for q in asked for w in set(_content_words(q))).items()
        if count >= _SHARED_CONTEXT_COUNT
    }
    words = [w for w in _content_words(text) if w not in shared]
    if not words:
        return False
    terms = _tokens(text)
    shingles = _shingles(words)

    for previous in asked:
        earlier_words = [w for w in _content_words(previous) if w not in shared]
        if not earlier_words:
            continue
        if words == earlier_words:
            # Identical once the filler is gone. No threshold can argue with
            # this one and none should have to.
            return True
        # Two or one named terms (a project and a skill) are shared by most
        # questions about one skill; the term rule needs more to mean anything.
        if len(terms) >= _MIN_TERMS:
            earlier_terms = _tokens(previous)
            if len(earlier_terms) >= _MIN_TERMS and _overlap(terms, earlier_terms) > REPEAT_TERM_THRESHOLD:
                return True
        earlier_shingles = _shingles(earlier_words)
        if (
            len(shingles) >= _MIN_SHINGLES
            and len(earlier_shingles) >= _MIN_SHINGLES
            and _overlap(shingles, earlier_shingles) >= REPEAT_SHINGLE_THRESHOLD
        ):
            return True
    return False
