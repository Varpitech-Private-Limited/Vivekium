"""W-93: every assessment waits for the candidate's projects, and only then."""
from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from app.services.projects import gate, intake, limits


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
async def test_what_a_job_waits_on(statuses, expected) -> None:
    job = SimpleNamespace()
    assert await gate.waiting_on(_Session(*statuses), job, uuid.uuid4()) == expected


@pytest.mark.asyncio
async def test_one_parse_rewrites_the_questions_at_most_once() -> None:
    parsed = datetime(2026, 12, 1, 12, tzinfo=timezone.utc)
    hour = timedelta(hours=1)

    class _Parsed:
        async def scalar(self, _query):
            return parsed

    job = SimpleNamespace()
    ask = lambda written, requested: gate.parsed_after(  # noqa: E731
        _Parsed(), job, uuid.uuid4(), written, requested
    )
    assert await ask(parsed - hour, None)
    assert await ask(parsed - hour, parsed - hour)
    assert not await ask(parsed - hour, parsed + hour)
    assert not await ask(parsed + hour, None)


def test_only_a_zip_may_be_uploaded() -> None:
    ceilings = limits.from_settings()
    assert intake.declare_upload("work.ZIP", "application/zip", 10, ceilings) == "work.ZIP"
    with pytest.raises(HTTPException):
        intake.declare_upload("app.py", "text/x-python", 10, ceilings)
