"""Request and response shapes of the job's leaders and its role brief."""
from __future__ import annotations

import uuid
from datetime import datetime
from typing import Annotated, Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, EmailStr, Field

from app.services.leadership.brief import MAX_TOPIC_CHARS
from app.services.leadership.job_inputs import MAX_ANSWER_CHARS, MAX_RESULT_CHARS, MAX_RESULTS

LeaderType = Literal["md", "ceo", "cxo", "functional_head", "hiring_manager"]
Topic = Literal[
    "business_direction",
    "function_mandate",
    "leadership_expectations",
    "judged_on",
    "expected_results",
]


class LeaderInviteIn(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    leader_type: LeaderType
    name: str = Field(min_length=1, max_length=200)
    email: EmailStr
    due_at: AwareDatetime | None = None


class LeaderDueIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    due_at: AwareDatetime


class LeaderInviteOut(BaseModel):
    id: uuid.UUID
    leader_type: str
    leader_type_label: str
    name: str
    email: str
    status: str
    due_at: datetime
    submitted_at: datetime | None
    last_reminded_at: datetime | None


class SaidOut(BaseModel):
    name: str
    leader_type_label: str
    text: str


class NotUsedOut(BaseModel):
    text: str
    #: A reason WORD: protected_attribute, culture_fit, too_long, over_limit.
    reason: str


class BriefTopicOut(BaseModel):
    topic: str
    label: str
    text: str
    edited: bool
    required: bool
    said: list[SaidOut]
    not_used: list[NotUsedOut]


class ConflictOut(BaseModel):
    topic: str
    label: str
    kind: str
    statements: list[SaidOut]


class RoleBriefOut(BaseModel):
    #: 0 before anybody has written anything.
    version: int
    topics: list[BriefTopicOut]
    conflicts: list[ConflictOut]
    #: What still stands before Confirm the role, each in words.
    missing: list[str]
    confirmed: bool
    confirmed_at: datetime | None
    confirmed_by: str | None
    note: str | None


class JobLeadersOut(BaseModel):
    invites: list[LeaderInviteOut]
    brief: RoleBriefOut


class RoleBriefEditIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    version: int = Field(ge=0)
    topics: dict[Topic, Annotated[str, Field(max_length=MAX_TOPIC_CHARS)]] = Field(min_length=1)


class RoleConfirmIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    version: int = Field(ge=0)


# ── The invited leader's page ────────────────────────────────────────────────


class ExpectedResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    outcome: str = Field(default="", max_length=MAX_RESULT_CHARS)
    measure: str = Field(default="", max_length=MAX_RESULT_CHARS)


class LeaderAnswers(BaseModel):
    model_config = ConfigDict(extra="forbid")

    business_direction: str = Field(default="", max_length=MAX_ANSWER_CHARS)
    function_mandate: str = Field(default="", max_length=MAX_ANSWER_CHARS)
    leadership_expectations: str = Field(default="", max_length=MAX_ANSWER_CHARS)
    judged_on: str = Field(default="", max_length=MAX_ANSWER_CHARS)
    expected_results: list[ExpectedResult] = Field(default_factory=list, max_length=MAX_RESULTS)


class LeaderAnswersIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    answers: LeaderAnswers
    #: False autosaves a draft only this leader sees; True sends the answers.
    submit: bool = False


class LeaderQuestionOut(BaseModel):
    topic: str
    label: str
    question: str


class LeaderGuestOut(BaseModel):
    name: str
    leader_type: str
    company_name: str
    job_title: str
    due_at: datetime
    submitted_at: datetime | None
    has_unsent_changes: bool
    role_confirmed: bool
    questions: list[LeaderQuestionOut]
    answers: LeaderAnswers
