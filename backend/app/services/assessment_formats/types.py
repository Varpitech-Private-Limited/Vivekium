"""The six question formats, their payload shapes and their answer shapes.

ONE VOCABULARY, PINNED THREE TIMES: here, by the database CHECK migration 0076
writes on `candidate_questions.question_type` and `assessment_answers.question_type`,
and by `tests/test_db_enum_parity.py`, which reads the CHECK back out of the
catalog and compares it with `QUESTION_TYPES`.

THE PAYLOAD HOLDS THE ANSWER KEY, SO IT NEVER LEAVES THE SERVER UNPROJECTED.
`candidate_view` is the only function that turns a stored payload into what a
candidate may see, and it is written as an allowlist per type: an MCQ's options
without the correct ids and in the candidate's own order, a fill-blank's
template without the accepted answers, a coding question's language and
starter code without the expected approach. A field added to a payload later is
absent from the candidate's view until somebody names it here, which is the
direction that fails safely.

ANSWER SHAPES are validated with pydantic at the API boundary
(`schemas/assessments.ConversationMessageIn`) and again here against the
question they answer, because an option id the payload does not contain is a
defect in the client, not a wrong answer.
"""
from __future__ import annotations

import hashlib
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

__all__ = [
    "EVIDENCE_BASED",
    "MCQ_SINGLE",
    "MCQ_MULTI",
    "FILL_BLANK",
    "CODING",
    "SHORT_ANSWER",
    "CASE_SINGLE",
    "CASE_LEVELS",
    "CaseOption",
    "CaseSinglePayload",
    "OBJECTIVE_TYPES",
    "TEXT_TYPES",
    "MCQ_OPTIONS_MIN",
    "MCQ_OPTIONS_MAX",
    "CODING_LANGUAGES",
    "McqOption",
    "McqSinglePayload",
    "McqMultiPayload",
    "FillBlank",
    "FillBlankPayload",
    "CodingPayload",
    "candidate_view",
    "option_order",
    "is_structured",
]

EVIDENCE_BASED = "evidence_based"
MCQ_SINGLE = "mcq_single"
MCQ_MULTI = "mcq_multi"
FILL_BLANK = "fill_blank"
CODING = "coding"
SHORT_ANSWER = "short_answer"
CASE_SINGLE = "case_single"

#: The hidden level of a case study option, best first (A8). Never sent to a
#: candidate while the paper is open.
CASE_LEVELS: tuple[str, ...] = ("strongest", "acceptable", "weak", "harmful")

#: Scored deterministically on submission, server-side (section 6.1).
OBJECTIVE_TYPES: frozenset[str] = frozenset({MCQ_SINGLE, MCQ_MULTI, FILL_BLANK, CASE_SINGLE})
#: Answered in prose. These go through the conversational machinery
#: (classification, re-asks, follow-ups, per-turn rewriting); the others are
#: delivered verbatim, because their answer key was written with them.
TEXT_TYPES: frozenset[str] = frozenset({EVIDENCE_BASED, SHORT_ANSWER})

MCQ_OPTIONS_MIN = 3
MCQ_OPTIONS_MAX = 6
MCQ_MULTI_MIN_OPTIONS = 4
MCQ_MULTI_MIN_CORRECT = 2

#: The languages the coding editor offers. A question's payload names one of
#: these (or a subset in `language_options`); the client never invents one.
CODING_LANGUAGES: tuple[str, ...] = (
    "python",
    "javascript",
    "typescript",
    "java",
    "go",
    "csharp",
    "cpp",
    "sql",
    "plaintext",
)

MAX_TEXT_ANSWER_CHARS = 10_000
MAX_CODE_CHARS = 20_000


# ── Payloads ─────────────────────────────────────────────────────────────────


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class McqOption(_Strict):
    id: str = Field(min_length=1, max_length=8)
    text: str = Field(min_length=1, max_length=500)


def _ids(options: list[McqOption]) -> list[str]:
    ids = [option.id for option in options]
    if len(set(ids)) != len(ids):
        raise ValueError("option ids must be unique")
    return ids


class CodeStimulus(_Strict):
    """Code the candidate reads before answering ("what does this print?")."""

    language: str = Field(min_length=1, max_length=40)
    text: str = Field(min_length=1, max_length=2000)


class CaseOption(McqOption):
    """One sensible choice, its hidden level, and what choosing it shows."""

    level: str
    shows: str = Field(min_length=1, max_length=600)

    @field_validator("level")
    @classmethod
    def _level_is_known(cls, value: str) -> str:
        if value not in CASE_LEVELS:
            raise ValueError(f"unknown case level {value!r}")
        return value


class CaseSinglePayload(_Strict):
    """A case question. The situation it belongs to is `assessment_cases`."""

    options: list[CaseOption] = Field(min_length=4, max_length=4)
    explanation: str = Field(min_length=1, max_length=1500)

    @model_validator(mode="after")
    def _one_strongest(self) -> "CaseSinglePayload":
        _ids(list(self.options))
        levels = [option.level for option in self.options]
        if levels.count("strongest") != 1:
            raise ValueError("exactly one option is the strongest")
        if len(set(levels)) < 3:
            raise ValueError("the options need at least three different levels")
        return self


class McqSinglePayload(_Strict):
    options: list[McqOption] = Field(min_length=MCQ_OPTIONS_MIN, max_length=MCQ_OPTIONS_MAX)
    correct_option_id: str
    code: CodeStimulus | None = None
    explanation: str = Field(default="", max_length=1500)

    @model_validator(mode="after")
    def _key_is_an_option(self) -> "McqSinglePayload":
        if self.correct_option_id not in _ids(self.options):
            raise ValueError("correct_option_id is not one of the options")
        return self


class McqMultiPayload(_Strict):
    options: list[McqOption] = Field(min_length=MCQ_MULTI_MIN_OPTIONS, max_length=MCQ_OPTIONS_MAX)
    correct_option_ids: list[str] = Field(min_length=MCQ_MULTI_MIN_CORRECT)
    #: The only scoring the product implements (section 2.3). Stored so a
    #: report written today still says how it was scored if a second rule is
    #: ever added.
    scoring: str = "partial"
    #: How many the candidate is told to select, or None for "select all that
    #: apply".
    select_count: int | None = None
    code: CodeStimulus | None = None
    explanation: str = Field(default="", max_length=1500)

    @model_validator(mode="after")
    def _keys_are_options(self) -> "McqMultiPayload":
        ids = _ids(self.options)
        if len(set(self.correct_option_ids)) != len(self.correct_option_ids):
            raise ValueError("correct_option_ids must be unique")
        if not set(self.correct_option_ids) <= set(ids):
            raise ValueError("correct_option_ids are not all options")
        if len(self.correct_option_ids) >= len(ids):
            raise ValueError("every option cannot be correct")
        if self.scoring != "partial":
            raise ValueError("scoring must be 'partial'")
        if self.select_count is not None and self.select_count != len(self.correct_option_ids):
            raise ValueError("select_count must equal the number of correct options")
        return self


class FillBlank(_Strict):
    index: int = Field(ge=0)
    accepted: list[str] = Field(min_length=1, max_length=20)
    case_sensitive: bool = False

    @field_validator("accepted")
    @classmethod
    def _accepted_are_words(cls, value: list[str]) -> list[str]:
        cleaned = [item.strip() for item in value if item and item.strip()]
        if not cleaned:
            raise ValueError("a blank needs at least one accepted answer")
        return cleaned


#: The blank marker in a template. Three underscores, as the specification
#: writes it; each occurrence is one blank, in order.
BLANK_MARKER = "___"


class FillBlankPayload(_Strict):
    template: str = Field(min_length=BLANK_MARKER.__len__() + 1, max_length=2000)
    blanks: list[FillBlank] = Field(min_length=1, max_length=10)

    @model_validator(mode="after")
    def _blanks_match_markers(self) -> "FillBlankPayload":
        markers = self.template.count(BLANK_MARKER)
        indices = sorted(blank.index for blank in self.blanks)
        if indices != list(range(markers)):
            raise ValueError(
                f"template has {markers} blank markers but blanks are indexed {indices}"
            )
        return self


class CodingPayload(_Strict):
    language: str
    starter_code: str = Field(default="", max_length=MAX_CODE_CHARS)
    constraints: str = Field(default="", max_length=2000)
    #: What a correct solution looks like, for the evaluator. NEVER shown to
    #: the candidate; `candidate_view` drops it.
    expected_approach: str = Field(min_length=1, max_length=4000)
    #: Languages the candidate may choose between, when the question permits
    #: a choice. Empty means only `language`.
    language_options: list[str] = Field(default_factory=list, max_length=len(CODING_LANGUAGES))

    @model_validator(mode="after")
    def _languages_are_known(self) -> "CodingPayload":
        for language in [self.language, *self.language_options]:
            if language not in CODING_LANGUAGES:
                raise ValueError(f"unknown coding language {language!r}")
        return self


# ── Answers ──────────────────────────────────────────────────────────────────


def is_structured(question_type: str) -> bool:
    """Whether the answer is a structure rather than prose."""
    return question_type not in TEXT_TYPES


def option_order(question_id: Any, option_ids: list[str]) -> list[str]:
    """The candidate's own option order (section 2.2), deterministic per question.

    Derived from the question's id rather than drawn at random so the order the
    candidate saw is the order the recruiter's view reconstructs, without a
    stored permutation. Two candidates get different questions and therefore
    different orders; one candidate always sees the same order on a reload.
    """
    digest = hashlib.sha256(str(question_id).encode("utf-8")).digest()
    keyed = sorted(
        option_ids,
        key=lambda option_id: hashlib.sha256(digest + option_id.encode("utf-8")).digest(),
    )
    return keyed


def candidate_view(question_id: Any, question_type: str, payload: dict[str, Any] | None) -> dict[str, Any]:
    """What the candidate may see of a payload. An allowlist per type."""
    if question_type == MCQ_SINGLE:
        single = McqSinglePayload.model_validate(payload or {})
        by_id = {option.id: option.text for option in single.options}
        return {
            "options": [
                {"id": option_id, "text": by_id[option_id]}
                for option_id in option_order(question_id, list(by_id))
            ],
            "select_count": 1,
            "code": single.code.model_dump() if single.code else None,
        }
    if question_type == CASE_SINGLE:
        case = CaseSinglePayload.model_validate(payload or {})
        by_id = {option.id: option.text for option in case.options}
        return {
            "options": [
                {"id": option_id, "text": by_id[option_id]}
                for option_id in option_order(question_id, list(by_id))
            ],
            "select_count": 1,
        }
    if question_type == MCQ_MULTI:
        multi = McqMultiPayload.model_validate(payload or {})
        by_id = {option.id: option.text for option in multi.options}
        return {
            "options": [
                {"id": option_id, "text": by_id[option_id]}
                for option_id in option_order(question_id, list(by_id))
            ],
            "select_count": multi.select_count,
            "code": multi.code.model_dump() if multi.code else None,
        }
    if question_type == FILL_BLANK:
        blank = FillBlankPayload.model_validate(payload or {})
        return {
            "template": blank.template,
            "blanks": [
                {
                    "index": item.index,
                    "case_sensitive": item.case_sensitive,
                    # Sized to the expected answer (section 5.2) without
                    # revealing it: the longest accepted answer's length.
                    "expected_length": max(len(accepted) for accepted in item.accepted),
                }
                for item in sorted(blank.blanks, key=lambda item: item.index)
            ],
        }
    if question_type == CODING:
        code = CodingPayload.model_validate(payload or {})
        return {
            "language": code.language,
            "language_options": list(code.language_options) or [code.language],
            "starter_code": code.starter_code,
            "constraints": code.constraints,
        }
    # Evidence-based and short-answer questions carry nothing the candidate
    # needs beyond the prompt. The anchor is IN the prompt's wording; the
    # locator and sub-type are recruiter provenance.
    return {}
