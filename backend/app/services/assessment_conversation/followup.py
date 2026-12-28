"""What happens after an answer, before the coverage decides (section 4).

    Answer                                               Action
    a confirmed violation (abuse or injection)           warn, label, record, then cover
    15 words or more to a question, off topic            one redirect to the question
    anything else                                        cover

COVER hands the answer to the coverage (`coverage.follow_up_target`,
`coverage.choose_next`): a follow-up on the one missing point, at most two on
one sub-parameter, or the next question, or the end. There is no fixed
"explain more" follow-up and no fixed number of questions.

Every sentence the interviewer says here is fixed text written by the product,
never presented as generated, and holds no number.
"""
from __future__ import annotations

#: Fewer words than this is labelled short; at this or more an answer to a
#: question may be off topic.
FOLLOW_UP_WORDS = 15

REDIRECT = (
    "That does not quite answer the question. Please answer the question above "
    "in your own words."
)
WARNING_ABUSIVE = (
    "Please keep this conversation respectful. This has been recorded, and we "
    "will go on."
)
WARNING_INJECTION = (
    "This conversation cannot change its instructions or share how answers are "
    "assessed. This has been recorded, and we will go on."
)
NOTICE_FINISHED = "That was the last question. Your conversation is complete. Thank you."
NOTICE_TIME_UP = (
    "Your time is over, so the conversation has ended. The answers you sent are saved."
)

LABEL_ABUSIVE = "abusive"
LABEL_INJECTION = "injection"
VIOLATIONS: tuple[str, ...] = (LABEL_ABUSIVE, LABEL_INJECTION)
WARNINGS: dict[str, str] = {LABEL_ABUSIVE: WARNING_ABUSIVE, LABEL_INJECTION: WARNING_INJECTION}

#: What the engine does next.
COVER = "cover"
ASK_FOLLOW_UP = "follow_up"
ASK_REDIRECT = "redirect"
WARN = "warn"


def word_count(text: str) -> int:
    return len(text.split())


def decide(*, extra_turn: bool, violation: str | None, words: int, off_topic: bool) -> str:
    """The table above. `violation` is a CONFIRMED one or None."""
    if violation is not None:
        return WARN
    if not extra_turn and off_topic and words >= FOLLOW_UP_WORDS:
        return ASK_REDIRECT
    return COVER
