"""S-30: the assessment waits for the candidate's projects, and only then."""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from app.services.projects import gate, intake, limits
from app.services.stem_classification import STEM


class _Session:
    def __init__(self, *statuses: str) -> None:
        self.statuses = statuses

    async def execute(self, _query):
        return SimpleNamespace(scalars=lambda: iter(self.statuses))


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("statuses", "expected"),
    [
        ((), None),
        (("processed", "partially_processed", "persisted"), None),
        (("processed", "submitted"), gate.READING),
        (("processing",), gate.READING),
        (("processing", "failed_extraction"), gate.FAILED),
        (("failed_security",), gate.FAILED),
    ],
)
async def test_what_a_technical_job_waits_on(statuses, expected) -> None:
    job = SimpleNamespace(role_classification=STEM)
    assert await gate.waiting_on(_Session(*statuses), job, uuid.uuid4()) == expected


@pytest.mark.asyncio
async def test_a_non_technical_job_never_waits() -> None:
    job = SimpleNamespace(role_classification="non_stem")
    assert await gate.waiting_on(_Session("processing"), job, uuid.uuid4()) is None
    assert not await gate.parsed_after(None, job, uuid.uuid4(), datetime.now(timezone.utc))


def test_only_a_zip_may_be_uploaded() -> None:
    ceilings = limits.from_settings()
    assert intake.declare_upload("work.ZIP", "application/zip", 10, ceilings) == "work.ZIP"
    with pytest.raises(HTTPException):
        intake.declare_upload("app.py", "text/x-python", 10, ceilings)
