"""The checklist by the Run AI Matching button (design section 3)."""
from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel

GroupKey = Literal["company", "people", "leadership", "hiring_team", "job", "skills", "report"]


class ReadinessItem(BaseModel):
    key: str
    label: str
    complete: bool
    #: What is missing, or what a reader should know. Words, never a pay figure.
    detail: str | None = None
    #: The person who owes it, when somebody holds the role, and the role.
    owner: str | None = None
    owner_role: str | None = None
    #: The screen that completes it.
    href: str | None = None
    #: Who gave it, and the role they gave it for when nobody held that role.
    completed_by: str | None = None
    on_behalf_of: str | None = None


class ReadinessGroup(BaseModel):
    key: GroupKey
    label: str
    complete: bool
    items: list[ReadinessItem]


class CycleOut(BaseModel):
    version: int
    created_at: datetime


class Readiness(BaseModel):
    ready: bool
    checked_at: datetime
    groups: list[ReadinessGroup]
    cycle: CycleOut | None = None
    inputs_changed: bool = False
    changed: list[str] = []
    #: Invited candidates whose questions wait for a run, said as a sentence.
    waiting: str | None = None
