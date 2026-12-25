"""What Miti reads of a Vivekium AI interview (`composition_json.format`
`ai_interview_v1`, docs/architecture/AI_INTERVIEW_DESIGN.md section 6).

* Each main question is graded on its main answer and its one extra turn
  answer together, from `assessment_answers.answer_json`, never from the raw
  message: an injected passage is neutralised before any model reads it. The
  stored message keeps the original for the transcript.
* The conduct penalty. Each candidate message the engine labelled `abusive` or
  `injection` lowers the OVERALL one grade word, at most two, never below Not
  Matching. Read from `assessment_messages.answer_label`, never from
  proctoring: tab, fullscreen and clipboard events never change a grade.
"""
from __future__ import annotations

import uuid
from collections import Counter
from typing import Any, Mapping

from sqlalchemy import func, select

from app.services import conversation_guardrails

__all__ = [
    "FORMAT",
    "LABEL_ABUSIVE",
    "LABEL_INJECTION",
    "MAX_CONDUCT_STEPS",
    "QUESTION_TYPE",
    "Conduct",
    "answer_text",
    "conduct",
    "is_interview",
    "issued",
    "report_word",
]

FORMAT = "ai_interview_v1"
#: `candidate_questions.question_type` of a main interview question.
QUESTION_TYPE = "interview"
LABEL_ABUSIVE = "abusive"
LABEL_INJECTION = "injection"
VIOLATION_LABELS: tuple[str, ...] = (LABEL_ABUSIVE, LABEL_INJECTION)
#: The most the overall is lowered, whatever the count.
MAX_CONDUCT_STEPS = 2
#: `answer_json[NEEDS_REVIEW]`: the classifier, not the pattern screen, read an
#: injection attempt in this answer. Never a confirmed violation, so no penalty
#: and no warning; either way a person reads the report.
#: REVIEW_SPAN_REMOVED: its words were removed and the rest is graded.
#: REVIEW_NOT_ASSESSED: the answer is held: only the marker is stored, and the
#: question takes the lowest grade, so an attempt never helps a score.
NEEDS_REVIEW = "needs_review"
REVIEW_SPAN_REMOVED = "span_removed"
REVIEW_NOT_ASSESSED = "not_assessed"
HELD_REASON = "The answer contained text that tried to direct the AI, so it was not graded on its content."

#: What an AI interview question left unanswered reads as in the report.
UNANSWERED_REASON = "No answer was given to this question."
#: What one whose judgement could not run reads as.
NOT_ASSESSED_REASON = "This answer could not be graded, so it carries no result."
NOT_ASSESSED = "Not assessed"
_NOT_MATCHING = "Not Matching"

_STEP_WORDS = {1: "one step", 2: "two steps"}
_CAUSE = {
    LABEL_ABUSIVE: "abusive language was used",
    LABEL_INJECTION: "there was an attempt to manipulate the AI",
}


def is_interview(conversation: Any) -> bool:
    composition = getattr(conversation, "composition_json", None) or {}
    return isinstance(composition, Mapping) and composition.get("format") == FORMAT


def issued(conversation: Any, questions: Any) -> list[Any]:
    """The main questions of the plan: the two reserves (ordinals above the
    plan's total until one is moved into a position) were never asked."""
    total = int((conversation.composition_json or {}).get("total") or 0)
    return [question for question in questions if 1 <= question.ordinal <= total]


def report_word(record: Any) -> tuple[str, str | None]:
    """(grade word, reason) the grading stored for one shown question, as every
    reader shows it. No answer row is an unanswered question, which grades Not
    Matching; a stored None is "Not assessed"."""
    if record is None:
        return _NOT_MATCHING, UNANSWERED_REASON
    stored = getattr(record, "ai_evaluation_json", None) or {}
    word = stored.get("grade_word") or NOT_ASSESSED
    reason = stored.get("reason") or (NOT_ASSESSED_REASON if word == NOT_ASSESSED else None)
    return word, reason


def _neutral(text: Any) -> str:
    return conversation_guardrails.inspect_answer(str(text or "")).sanitized.strip()


def answer_text(record: Any) -> tuple[str, str]:
    """(main answer, extra turn answer) as a model may read them: neutralised.
    Both empty when the question has no answer row."""
    answer = dict(getattr(record, "answer_json", None) or {}) if record is not None else {}
    return _neutral(answer.get("main")), _neutral(answer.get("extra"))


class Conduct:
    """How many confirmed violations, and what they do to the overall."""

    def __init__(self, counts: Mapping[str, int] | None = None) -> None:
        self.counts = Counter({label: int(n) for label, n in (counts or {}).items() if n})

    @property
    def steps(self) -> int:
        return min(sum(self.counts.values()), MAX_CONDUCT_STEPS)

    def note(self) -> str | None:
        """The reason in words, or None when nothing was lowered."""
        if not self.steps:
            return None
        causes = " and ".join(_CAUSE[label] for label in VIOLATION_LABELS if self.counts[label])
        return (
            f"The overall result was lowered {_STEP_WORDS[self.steps]} because {causes} "
            "during the interview."
        )


async def conduct(session: Any, conversation_id: uuid.UUID) -> Conduct:
    """The confirmed violations of one conversation, from the stored labels."""
    from app.models.assessment import AssessmentMessage

    rows = (
        await session.execute(
            select(AssessmentMessage.answer_label, func.count())
            .where(
                AssessmentMessage.conversation_id == conversation_id,
                AssessmentMessage.speaker == "candidate",
                AssessmentMessage.answer_label.in_(VIOLATION_LABELS),
            )
            .group_by(AssessmentMessage.answer_label)
        )
    ).all()
    return Conduct({str(label): int(count) for label, count in rows})
