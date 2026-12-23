"""Leadership Intelligence request and response shapes (spec 31, Leadership).

The SAVE body carries TEXT and nothing that says whose it is: no role, no
author and, for a Functional Head, no department (`extra="forbid"` refuses a
smuggled `department_id` with a 422). The server reads those from the users
row (rule 37.12). Words only cross back: a version is a record label the page
shows ("Version 3"), not an assessment signal.
"""
from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.services.leadership.profiles import FIELD_MAX_CHARS


class LeadershipSaveIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    goals: str = Field(default="", max_length=FIELD_MAX_CHARS)
    requirements: str = Field(default="", max_length=FIELD_MAX_CHARS)
    ideal_person: str = Field(default="", max_length=FIELD_MAX_CHARS)
    #: The source keys of an AI draft the leader started from, or None when
    #: they wrote it themselves. Provenance only; the saved text is theirs.
    ai_draft_sources: list[str] | None = Field(default=None, max_length=10)


class LeadershipOnBehalfIn(BaseModel):
    """Input for a leader's role nobody holds. None: the whole company's."""

    model_config = ConfigDict(extra="forbid")

    department_id: uuid.UUID | None = None
    goals: str = Field(default="", max_length=FIELD_MAX_CHARS)
    requirements: str = Field(default="", max_length=FIELD_MAX_CHARS)
    ideal_person: str = Field(default="", max_length=FIELD_MAX_CHARS)


class DepartmentRefOut(BaseModel):
    id: uuid.UUID
    name: str


class ExcludedLineOut(BaseModel):
    text: str
    #: A reason WORD: protected_attribute, culture_fit, not_observable,
    #: too_long, over_limit.
    reason: str


class LeadershipProfileOut(BaseModel):
    id: uuid.UUID
    version: int
    saved_by: str | None = None
    saved_at: datetime
    goals: str = ""
    requirements: str = ""
    ideal_person: str = ""
    lines_not_used: list[ExcludedLineOut] = Field(default_factory=list)
    used_ai_draft: bool = False
    #: An administrator wrote it while nobody held the role.
    on_behalf: bool = False


class LeadershipMeOut(BaseModel):
    can_author: bool
    refusal: str | None = None
    #: Their title: "Founder", "CFO", or the company's own.
    author_label: str | None = None
    #: A department head's department. None for a company leader, whose three
    #: fields are about the whole company.
    department: DepartmentRefOut | None = None
    profile: LeadershipProfileOut | None = None


class LeadershipDraftStartOut(BaseModel):
    task_id: str


class DraftSourceOut(BaseModel):
    key: str
    label: str


class LeadershipDraftOut(BaseModel):
    #: pending | drafted | empty | failed
    status: str
    fields: dict = Field(default_factory=dict)
    sources: list[DraftSourceOut] = Field(default_factory=list)
    message: str | None = None
    generated_by_ai: bool = False


class LeaderEntryOut(BaseModel):
    """One leader, and what they last saved. `profile` is None until they do."""

    label: str
    name: str
    department: DepartmentRefOut | None = None
    profile: LeadershipProfileOut | None = None


class LeadershipCompanyOut(BaseModel):
    company: list[LeaderEntryOut] = Field(default_factory=list)
    departments: list[LeaderEntryOut] = Field(default_factory=list)


class EmptySeatOut(BaseModel):
    label: str
    department: DepartmentRefOut | None = None
    #: When a version was last saved for the role; `profile` is None beside it
    #: when a leader wrote that version and this reader may not read it.
    saved_at: datetime | None = None
    profile: LeadershipProfileOut | None = None


class EmptySeatsOut(BaseModel):
    seats: list[EmptySeatOut]
