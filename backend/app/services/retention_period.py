"""How long the company may keep a candidate's records (owner, 2026-12-29, B2 and B3).

One question per application, asked before the assessment starts and open to
change on the candidate's Privacy Consent page:

    If you do not become an employee of this company, how long may it keep
    your V-HINT report, interview answers and background verification?
    Do not keep | 3 months | 6 months
    The period starts on the day the job closes.

Nothing is chosen in advance, and the resume is never asked about.

NOT THE SAME CONSENT AS `retention_consent.py`. That flag is the candidate's
"keep my completed assessments for jobs I apply to later", stored once on the
candidate and read by the download rule. This one is per application and
tells the hiring company how long it may keep what it took from this job.

THE ANSWER NEVER AFFECTS THE APPLICATION. Nothing in matching, grading or
ranking reads it, and while the job is open the company sees only "Consent
given", never the period, so it cannot weigh on the hiring decision
(`tests/test_retention_period.py` pins who may import this module).

THE RECORDS ARE DATA (`RECORDS`): photo and video interview are listed and
switched off until those features are released; switching one on changes the
question, so `VERSION` moves with it.

Every answer is a new row of `retention_period_events` (migration 0178,
insert-only): the latest row stands, the earlier rows are the changes.
"""
from __future__ import annotations

import calendar
import json
import uuid
from dataclasses import dataclass
from datetime import date, datetime, timezone
from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession


@dataclass(frozen=True)
class Record:
    key: str
    label: str
    #: Off until the feature that creates the record is released.
    released: bool = True


RECORDS: tuple[Record, ...] = (
    Record("vhint_report", "V-HINT report"),
    Record("interview_answers", "interview answers"),
    Record("background_verification", "background verification"),
    Record("photo", "photo", released=False),
    Record("video_interview", "video interview", released=False),
)

#: Bumped whenever the question's words change (a record switched on, say).
VERSION = 1

NOTE = "The period starts on the day the job closes."

PERIOD_NONE = "none"
#: value -> (the words, calendar months).
PERIODS: dict[str, tuple[str, int]] = {
    PERIOD_NONE: ("Do not keep", 0),
    "3_months": ("3 months", 3),
    "6_months": ("6 months", 6),
}

LABEL_PENDING = "Consent pending"
LABEL_GIVEN = "Consent given"
LABEL_EMPLOYEE = "Employee record"
LABEL_NOT_ASKED = "Not asked"
LABEL_DELETE_BY = "Delete by {day}"

_JOINED = "joined"
_REJECTED = "rejected"
_OFFER_STAGES = frozenset({"offer_extended", "offered"})


def covered() -> tuple[Record, ...]:
    return tuple(record for record in RECORDS if record.released)


def _join(words: list[str]) -> str:
    return words[0] if len(words) == 1 else f"{', '.join(words[:-1])} and {words[-1]}"


def question() -> str:
    """The question, naming the released records in order."""
    return (
        "If you do not become an employee of this company, how long may it keep "
        f"your {_join([record.label for record in covered()])}?"
    )


def options() -> list[dict[str, str]]:
    return [{"value": value, "label": words} for value, (words, _months) in PERIODS.items()]


def _day(value: date) -> str:
    return f"{value.day} {value:%b %Y}"


def add_months(start: date, months: int) -> date:
    """Calendar months on, the day clamped to the month's end (31 Jan + 1 = 28 Feb)."""
    index = start.month - 1 + months
    year, month = start.year + index // 12, index % 12 + 1
    return date(year, month, min(start.day, calendar.monthrange(year, month)[1]))


def _aware(value: datetime | None) -> datetime | None:
    if value is not None and value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value


def job_closed_on(
    closed_at: datetime | None, posting_end: datetime | None, now: datetime
) -> datetime | None:
    """The day the job closed: closed by the company, or its 30 days over,
    whichever came first. None while the job is open."""
    past = [value for value in (_aware(closed_at), _aware(posting_end)) if value and value <= now]
    return min(past) if past else None


#: The job's columns the close rule reads (`job_lifecycle.close_refusal`).
JOB_KEYS = (
    "closed_at", "posting_start_date", "posting_end_date", "ratified_at", "held_at",
    "assessment_purged_at",
)


def final_closed_on(job: dict[str, Any], now: datetime) -> datetime | None:
    """The day the job closed, once the close can no longer be undone.

    While `remove_close` could still reopen the job, the period stays hidden,
    or a company could close a job, read every period and undo the close. The
    rule is `job_lifecycle.close_refusal`, the one `remove_close` refuses by.
    """
    from app.services import job_lifecycle  # noqa: PLC0415, the lifecycle imports half the services

    closed = job_closed_on(job.get("closed_at"), job.get("posting_end_date"), now)
    if closed is None or job_lifecycle.close_refusal(job, now) is None:
        return None
    return closed


@dataclass(frozen=True)
class Standing:
    #: The one label under the V-HINT status (B3): words and at most a date.
    label: str
    #: "3 months" and so on; None while the job is open or when not answered.
    period: str | None
    delete_by: date | None


def standing(
    *,
    period: str | None,
    started: bool,
    status: str | None,
    offered: bool,
    marked_at: datetime | None,
    closed_on: datetime | None,
) -> Standing:
    """The label rules of B3, pure.

    * joined: Employee record, the company may keep the records.
    * not answered: Consent pending while it can still be asked before the
      assessment; Not asked once the assessment started without it or the job
      closed (an old candidate who never saw the question), kept as Do not keep.
    * answered, job open (or closed but the close can still be removed):
      Consent given, and the period is not shown. `closed_on` is the
      `final_closed_on` day.
    * answered, job closed for good: Delete by (close day + period). A selected
      candidate (offered) whose outcome is not marked yet stays Consent given;
      once marked as not joining, the period starts on the day it was marked.
    """
    if status == _JOINED:
        return Standing(LABEL_EMPLOYEE, None, None)
    if period is None:
        label = LABEL_NOT_ASKED if started or closed_on is not None else LABEL_PENDING
        chosen = PERIOD_NONE if label == LABEL_NOT_ASKED else None
    else:
        label, chosen = LABEL_GIVEN, period
    if closed_on is None or chosen is None:
        return Standing(label, None, None)
    start = closed_on
    if offered:
        if status != _REJECTED:
            # Outcome not marked yet: the label as computed (Not asked or Consent given).
            return Standing(label, None, None)
        marked = _aware(marked_at)
        if marked is not None and marked > start:
            start = marked
    words, months = PERIODS[chosen]
    delete_by = add_months(start.date(), months)
    if label == LABEL_NOT_ASKED:
        return Standing(label, None, delete_by)
    return Standing(LABEL_DELETE_BY.format(day=_day(delete_by)), words, delete_by)


# ── The candidates list (B3) ─────────────────────────────────────────────────

#: Joined after the list's tables, for the row query only.
LATEST_JOIN = """
    LEFT JOIN LATERAL (
        SELECT e.period, e.recorded_at FROM retention_period_events e
         WHERE e.job_candidate_link_id = {link}.id
         ORDER BY e.recorded_at DESC, e.id DESC LIMIT 1
    ) keep ON TRUE
"""

#: What `list_label` reads, as row columns. Needs `l`, `j` and `sess`.
COLUMNS = """
    keep.period              AS keep_period,
    j.closed_at              AS job_closed_at,
    j.posting_start_date     AS job_posting_start_date,
    j.posting_end_date       AS job_posting_end_date,
    j.ratified_at            AS job_ratified_at,
    j.held_at                AS job_held_at,
    j.assessment_purged_at   AS job_assessment_purged_at,
    l.status_updated_at      AS status_updated_at,
    EXISTS (
        SELECT 1 FROM pipeline_status ps
         WHERE ps.job_candidate_link_id = l.id
           AND ps.status IN ('offer_extended', 'offered')
    )                        AS ever_offered
"""


def list_label(row: Any, now: datetime | None = None) -> str:
    """The label for one candidates-list row (a mapping with `COLUMNS`)."""
    now = now or datetime.now(timezone.utc)
    return standing(
        period=row.get("keep_period"),
        started=row.get("started_at") is not None,
        status=row.get("status"),
        offered=bool(row.get("ever_offered")),
        marked_at=row.get("status_updated_at"),
        closed_on=final_closed_on(_job(row), now),
    ).label


def _job(row: Any) -> dict[str, Any]:
    return {key: row.get(f"job_{key}") for key in JOB_KEYS}


# ── One application: the company's Consent box and the candidate's answer ──

_LINK_SQL = """
    SELECT l.id, l.tenant_id, l.candidate_id, l.status, l.status_updated_at,
           j.closed_at AS job_closed_at, j.posting_start_date AS job_posting_start_date,
           j.posting_end_date AS job_posting_end_date, j.ratified_at AS job_ratified_at,
           j.held_at AS job_held_at, j.assessment_purged_at AS job_assessment_purged_at,
           (SELECT ac.started_at FROM assessment_conversations ac
             WHERE ac.job_candidate_link_id = l.id
             ORDER BY ac.created_at DESC LIMIT 1) AS started_at,
           EXISTS (
               SELECT 1 FROM pipeline_status ps
                WHERE ps.job_candidate_link_id = l.id
                  AND ps.status IN ('offer_extended', 'offered')
           ) AS ever_offered
      FROM job_candidate_links l JOIN jobs j ON j.id = l.job_id
     WHERE l.id = :link
"""


async def latest(session: AsyncSession, link_id: uuid.UUID) -> dict[str, Any] | None:
    row = (
        await session.execute(
            text(
                "SELECT period, question, records, recorded_at FROM retention_period_events "
                "WHERE job_candidate_link_id = :link ORDER BY recorded_at DESC, id DESC LIMIT 1"
            ),
            {"link": str(link_id)},
        )
    ).mappings().first()
    return dict(row) if row else None


async def consent_box(
    session: AsyncSession, link_id: uuid.UUID, now: datetime | None = None
) -> dict[str, Any]:
    """The read-only Consent box of the candidate's page (B3), in words and dates.

    While the job is open, or closed but the close can still be removed, the
    period and the delete-by date are left out, as in the list: the company
    reads "Consent given" and the time it was given.
    """
    now = now or datetime.now(timezone.utc)
    link = (await session.execute(text(_LINK_SQL), {"link": str(link_id)})).mappings().one()
    answer = await latest(session, link_id)
    state = standing(
        period=answer["period"] if answer else None,
        started=link["started_at"] is not None,
        status=link["status"],
        offered=bool(link["ever_offered"]),
        marked_at=link["status_updated_at"],
        closed_on=final_closed_on(_job(link), now),
    )
    records = answer["records"] if answer else [record.label for record in covered()]
    return {
        "label": state.label,
        "statement": answer["question"] if answer else question(),
        "records": records,
        "period": state.period,
        "consented_at": answer["recorded_at"] if answer else None,
        "delete_by": state.delete_by,
    }


async def record_answer(
    session: AsyncSession,
    *,
    tenant_id: uuid.UUID,
    link_id: uuid.UUID,
    candidate_id: uuid.UUID,
    period: str,
) -> None:
    """Append one answer, with the words and records it was given under."""
    if period not in PERIODS:
        raise ValueError(f"unknown period: {period!r}")
    await session.execute(
        text(
            "INSERT INTO retention_period_events "
            "(id, tenant_id, job_candidate_link_id, candidate_id, period, question, "
            "records, version, recorded_at) "
            "VALUES (:id, :tenant, :link, :candidate, :period, :question, "
            "CAST(:records AS jsonb), :version, :now)"
        ),
        {
            "id": str(uuid.uuid4()),
            "tenant": str(tenant_id),
            "link": str(link_id),
            "candidate": str(candidate_id),
            "period": period,
            "question": question(),
            "records": json.dumps([record.label for record in covered()]),
            "version": VERSION,
            "now": datetime.now(timezone.utc),
        },
    )


async def for_candidate(session: AsyncSession, candidate_id: uuid.UUID) -> dict[str, Any]:
    """The question and the candidate's answer on each application (Privacy
    Consent page). Applications only: a recruiter's databank entry is not one."""
    rows = (
        await session.execute(
            text(
                """
                SELECT l.id AS link_id, j.title AS job_title, t.name AS company_name,
                       keep.period, keep.recorded_at
                  FROM job_candidate_links l
                  JOIN jobs j ON j.id = l.job_id
                  JOIN tenants t ON t.id = l.tenant_id
                """
                + LATEST_JOIN.format(link="l")
                + """
                 WHERE l.candidate_id = :candidate AND l.status <> 'sourced'
                 ORDER BY l.created_at DESC
                """
            ),
            {"candidate": str(candidate_id)},
        )
    ).mappings().all()
    return {
        "question": question(),
        "note": NOTE,
        "options": options(),
        "applications": [
            {
                "link_id": row["link_id"],
                "job_title": row["job_title"] or "",
                "company_name": row["company_name"],
                "period": row["period"],
                "decided_at": row["recorded_at"],
            }
            for row in rows
        ],
    }
