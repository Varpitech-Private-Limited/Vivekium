"""The time for one answer: Ready, time to think, time to speak or type.

Final Build Document section 5, "Speak or type": the candidate may speak or
type at any question, with the same questions and grading. The question opens
when the candidate presses Ready, and an answer is final. The time left is
shown; when it ends, the answer is saved and the conversation moves on.

THE SERVER KEEPS THE TIME. `turn_allocation_seconds` is NULL until Ready, and
then holds the turn's whole window (think plus type, the longer way to
answer), snapshotted so a settings change never moves a turn in progress.
`prompt_shown_at` is moved to the Ready moment, so `turns._spent_on_screen`
counts from there, without the pauses that stop the clock. Until Ready the
view hides the question's words.

AN ANSWER IS JUDGED BY THE WAY IT WAS GIVEN. A spoken answer has think plus
speak; a typed or mixed one think plus type; both plus the submit grace. One
that arrives later is not refused (the candidate must move on): the words
saved in the draft by the end of the window are taken instead, or, with no
draft, `NO_ANSWER_TEXT`. A draft save after the window is refused.
"""
from __future__ import annotations

from typing import Any

from fastapi import HTTPException, status

from app.core.config import get_settings
from app.services.assessment_conversation import slots

#: What is recorded when the time ended with nothing written. Plain, and
#: never presented as the candidate's words.
NO_ANSWER_TEXT = "No answer was given before the time for this question ended."
NOT_READY_DETAIL = "Press Ready to open the question before you answer it."
TIME_OVER_DETAIL = "The time for this answer has ended. Your saved words were kept."
#: The mark on the view while the question waits for Ready.
HIDDEN = ""


def timing(kind: str | None, *, follow_up: bool) -> dict[str, int] | None:
    """Seconds to think, to speak and to type for a question of this kind
    (`interview_turn_seconds`). A follow-up has its own. A code reading
    question is timed as a work situation. None for a kind with no timing."""
    table = get_settings().interview_turn_seconds
    key = slots.FOLLOW_UP if follow_up else (
        slots.WORK_SITUATION if kind == slots.CODE_READING else (kind or "")
    )
    row = table.get(key)
    return None if row is None else {part: int(row[part]) for part in ("think", "speak", "type")}


def window_seconds(row: dict[str, int], input_kind: str) -> int:
    """Think plus the time to give the answer the way it was given."""
    return row["think"] + (row["speak"] if input_kind == "voice" else row["type"])


def whole_window(row: dict[str, int]) -> int:
    """The longest the turn can run: think plus type."""
    return row["think"] + max(row["speak"], row["type"])


def is_ready(conversation: Any) -> bool:
    return conversation.turn_allocation_seconds is not None


def require_ready(conversation: Any) -> None:
    if not is_ready(conversation):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=NOT_READY_DETAIL)


def over(spent: int, row: dict[str, int] | None, input_kind: str) -> bool:
    """Whether an answer given this way, `spent` seconds after Ready, came
    after its window and the grace."""
    if row is None:
        return False
    return spent > window_seconds(row, input_kind) + get_settings().assessment_submit_grace_seconds


def late_text(conversation: Any, turn_seq: int) -> str:
    """What stands for an answer that came too late: the words saved for this
    turn while its window was open, else `NO_ANSWER_TEXT`."""
    if conversation.draft_turn_seq == turn_seq:
        saved = str((conversation.draft_answer_json or {}).get("answer") or "").strip()
        if saved:
            return saved
    return NO_ANSWER_TEXT
