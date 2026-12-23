"""The assessment paper as the candidate's browser sees it (design section 2).

Counts of questions and the clock cross here; nothing about how an answer was
judged does.
"""
from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict

from app.schemas.assessments import AnswerBehaviourIn
from app.schemas.proctoring import WarningOut

QuestionState = Literal["current", "unseen", "marked", "submitted", "locked"]


class PaperSectionOut(BaseModel):
    key: str
    label: str
    count: int


class PaperItemOut(BaseModel):
    id: uuid.UUID
    number: int
    section: str
    case_id: uuid.UUID | None
    case_part: int | None
    status: QuestionState


class PaperCaseOut(BaseModel):
    id: uuid.UUID
    title: str
    situation: str
    part: int
    parts: int


class PaperQuestionOut(BaseModel):
    id: uuid.UUID
    number: int
    section: str
    type: Literal["mcq_single", "mcq_multi", "case_single", "coding"]
    prompt: str
    payload: dict[str, Any]
    case: PaperCaseOut | None
    saved_answer: dict[str, Any] | None
    status: Literal["current", "marked"]


class PaperView(BaseModel):
    state: Literal["waiting_projects", "preparing", "failed", "ready", "in_progress", "finished"]
    message: str | None
    job_title: str
    level: str
    minutes: int
    server_now: datetime
    deadline_at: datetime | None
    remaining_seconds: int | None
    paused: bool
    #: The warning this answer raised, once. Everywhere else it is null.
    warning: WarningOut | None
    sections: list[PaperSectionOut]
    items: list[PaperItemOut]
    question: PaperQuestionOut | None
    marked_count: int
    submitted_count: int
    submit_reason: Literal["candidate", "time_up", "session_ended"] | None


class PaperAnswerIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    answer: dict[str, Any] | None = None
    action: Literal["submit", "mark", "save"]
    #: Counts and timings of the typing, never what was typed. Read on the
    #: submit or mark of a coding answer, by proctoring only.
    behaviour: AnswerBehaviourIn | None = None


class PaperSubmitIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    confirm: Literal[True]
