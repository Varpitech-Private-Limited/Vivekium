"""What happens after an answer: the deterministic follow-up table.

    Answer to a main question                         Action
    a confirmed violation (abuse or injection)        warn, label, record, next
    under 15 words, "I don't know" included           one follow-up
    15 words or more, off topic, not abusive          one redirect
    15 words or more, relevant                        next
    15 words or more, relevant, a criterion missing   one probe (CONTENT_AWARE_PROBE)

The answer to the extra turn (a follow-up or a redirect) is recorded and the
interview moves on; a confirmed violation in it is warned first. There is never
a second extra turn on one question, and the extra turn never counts toward the
main questions.

Every sentence the interviewer says here is fixed text written by the product,
never presented as generated, and holds no number. A probe is the missing
criterion's own probe question, written with the rubric and style checked
(`probe.py`); it is asked as a follow-up.
"""
from __future__ import annotations

#: An answer of fewer words than this is asked to explain.
FOLLOW_UP_WORDS = 15

FOLLOW_UP = (
    "Could you explain that in more detail? Tell me what you did, how you did it "
    "and why."
)
REDIRECT = (
    "That does not quite answer the question. Please answer the question above "
    "in your own words."
)
WARNING_ABUSIVE = (
    "Please keep this interview respectful. This has been recorded, and we will "
    "move on to the next question."
)
WARNING_INJECTION = (
    "This interview cannot change its instructions or share how answers are "
    "assessed. This has been recorded, and we will move on to the next question."
)
NOTICE_FINISHED = "That was the last question. Your interview is complete. Thank you."
NOTICE_TIME_UP = (
    "Your time is over, so the interview has ended. The answers you sent are saved."
)

LABEL_ABUSIVE = "abusive"
LABEL_INJECTION = "injection"
VIOLATIONS: tuple[str, ...] = (LABEL_ABUSIVE, LABEL_INJECTION)
WARNINGS: dict[str, str] = {LABEL_ABUSIVE: WARNING_ABUSIVE, LABEL_INJECTION: WARNING_INJECTION}

#: What the engine does next.
NEXT = "next"
ASK_FOLLOW_UP = "follow_up"
ASK_REDIRECT = "redirect"
WARN = "warn"
EXTRA_TEXT: dict[str, str] = {ASK_FOLLOW_UP: FOLLOW_UP, ASK_REDIRECT: REDIRECT}


def word_count(text: str) -> int:
    return len(text.split())


def decide(
    *, extra_turn: bool, violation: str | None, words: int, off_topic: bool, probe: str | None = None,
) -> str:
    """The table above. `violation` is a CONFIRMED one or None. `probe` is the
    missing criterion's question (`probe.missing`), or None."""
    if violation is not None:
        return WARN
    if extra_turn:
        return NEXT
    if words < FOLLOW_UP_WORDS:
        return ASK_FOLLOW_UP
    if off_topic:
        return ASK_REDIRECT
    return ASK_FOLLOW_UP if probe else NEXT
