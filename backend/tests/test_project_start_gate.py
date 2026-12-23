"""S-30 and W-93: every kind of job waits for the candidate's projects, and
only for them."""
from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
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
@pytest.mark.parametrize("kind", [STEM, "non_stem", None])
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
async def test_what_any_job_waits_on(statuses, expected, kind) -> None:
    job = SimpleNamespace(role_classification=kind)
    assert await gate.waiting_on(_Session(*statuses), job, uuid.uuid4()) == expected


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("statuses", "read_at", "expected"),
    [
        ((), None, (True, True, None)),
        (("processed",), 1, (True, False, None)),
        (("processed",), -1, (True, True, None)),
        (("processed", "processing"), 1, (False, True, gate.READING_LABEL)),
        (("failed_extraction",), None, (False, True, gate.FAILED_DETAIL)),
    ],
)
async def test_one_call_says_whether_the_paper_may_be_written_and_knows_the_projects(
    statuses, read_at, expected
) -> None:
    written = datetime(2026, 12, 1, 12, tzinfo=timezone.utc)

    class _Both(_Session):
        async def scalar(self, _query):
            return None if read_at is None else written + timedelta(hours=read_at)

    answer = await gate.paper_readiness(
        _Both(*statuses), SimpleNamespace(), uuid.uuid4(), written_at=written
    )
    assert (answer.may_write, answer.knows_latest, answer.detail) == expected


@pytest.mark.asyncio
async def test_one_parse_rewrites_the_questions_at_most_once() -> None:
    parsed = datetime(2026, 12, 1, 12, tzinfo=timezone.utc)
    hour = timedelta(hours=1)

    class _Parsed:
        async def scalar(self, _query):
            return parsed

    job = SimpleNamespace(role_classification="non_stem")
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
