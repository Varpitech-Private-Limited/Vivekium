"""S-30: the assessment waits for the candidate's projects, and only then."""
from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from app.api import assessment_conversation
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
    assert not await gate.parsed_after(None, job, uuid.uuid4(), datetime.now(timezone.utc), None)


@pytest.mark.asyncio
async def test_one_parse_rewrites_the_questions_at_most_once() -> None:
    parsed = datetime(2026, 12, 1, 12, tzinfo=timezone.utc)
    hour = timedelta(hours=1)

    class _Parsed:
        async def scalar(self, _query):
            return parsed

    job = SimpleNamespace(role_classification=STEM)
    ask = lambda written, requested: gate.parsed_after(  # noqa: E731
        _Parsed(), job, uuid.uuid4(), written, requested
    )
    assert await ask(parsed - hour, None)
    assert await ask(parsed - hour, parsed - hour)
    assert not await ask(parsed - hour, parsed + hour)
    assert not await ask(parsed + hour, None)


@pytest.mark.asyncio
async def test_a_rewrite_for_a_parse_keeps_the_redispatch_window(monkeypatch) -> None:
    sent: list[str] = []
    monkeypatch.setattr(
        assessment_conversation, "dispatch_after_commit",
        lambda _session, name, **_kwargs: sent.append(name),
    )

    class _Writes:
        async def execute(self, _query):
            return None

        async def flush(self):
            return None

    now = datetime.now(timezone.utc)
    conversation = SimpleNamespace(
        id=uuid.uuid4(), questions_contract_digest="d", questions_requested_at=now,
        questions_failed_at=None,
    )
    link = SimpleNamespace(id=uuid.uuid4())
    await assessment_conversation._regenerate(
        _Writes(), conversation, link, now=now, paced=True
    )
    assert sent == []


def test_only_a_zip_may_be_uploaded() -> None:
    ceilings = limits.from_settings()
    assert intake.declare_upload("work.ZIP", "application/zip", 10, ceilings) == "work.ZIP"
    with pytest.raises(HTTPException):
        intake.declare_upload("app.py", "text/x-python", 10, ceilings)
