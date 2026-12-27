"""The Conversation notes (build document sections 5 and 8) and their join
onto the V-HINT Analysis.

FACTS, IN WORDS, IN ORDER
-------------------------
Every field is a sentence, a list of sentences or a table of sentences, from
`phrasing.py`; the only digits are the clock times in the date line and the
activity log, which this module renders itself. Only the facts the owner
asked for are shown (owner, 2026-12-28): time away from the screen, paste
attempts, a second device, another voice, a whole answer appearing at once,
and any stretch that could not be checked. The notes never change a grade.

WHAT COUNTS AS AN OCCURRENCE
----------------------------
Events of one fact fold into one sentence: "Left the conversation screen three
times, for forty-seven seconds in total." Leaving full screen and leaving the
window are one fact, and one act inside the merge window counts once while its
seconds still count (`ingestion.NOTE_SAME_ACT`).

ROWS OF SESSIONS BEFORE 2026-12-28 ARE READ SAFELY. A stored identifier this
catalog no longer has (the camera, face, identity, device-pause, fast-typing
and pointer identifiers, among others) is SKIPPED: never shown, never an
error. Two are mapped onto the fact they always were: `SECOND_VOICE_DETECTED`
onto `SECOND_VOICE_HEARD`, and `QUICK_ANSWER_AFTER_GAP` and `LOW_TYPED_RATIO`
onto `WHOLE_ANSWER_AT_ONCE`.

GAPS ARE STATED. A heartbeat gap or the page's checks stopping is a sentence
and sets `monitoring_was_incomplete`, because notes that were blind for a
while and say "nothing was noted" would read as complete.

GENERATED ONCE. `generate` returns the existing row if one exists.
"""
from __future__ import annotations

import logging
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import config
from app.models.candidate import Candidate, JobCandidateLink
from app.models.job import Job
from app.models.proctoring import (
    OUTCOME_ACTIVE,
    REPORT_VERSION,
    ProctoringEvent,
    ProctoringReport,
    ProctoringSession,
)
from app.schemas.proctoring import ProctoringReportOut, ProctoringStateOut
from app.services.activity import events as ev
from app.services.activity.stream import ActivityStream
from app.services.proctoring import catalog, ingestion, phrasing
from app.services.proctoring.config import get_config

logger = logging.getLogger(__name__)

__all__ = [
    "REPORT_TIMEZONE",
    "EventView",
    "compose",
    "generate",
    "load_report_out",
    "load_state",
    "state_of",
    "ReportNotReady",
]

#: Clock times in the report are rendered in the platform's timezone, the same
#: one the scheduled sweeps run against. A recruiter reading "10:32" should read
#: the time on their own wall clock, and the product is sold in India. Pinned by
#: `tests/test_proctoring_report.py` against `config.PLATFORM_TIMEZONE` so a
#: report and a schedule cannot drift into two different days.
REPORT_TIMEZONE = config.PLATFORM_TIMEZONE

#: Identifiers that read as one fact fold into one sentence; the last three
#: are identifiers of sessions before 2026-12-28.
_FAMILY: dict[str, str] = {
    "FULLSCREEN_EXITED": "WINDOW_FOCUS_LOST",
    "SECOND_VOICE_DETECTED": "SECOND_VOICE_HEARD",
    "QUICK_ANSWER_AFTER_GAP": "WHOLE_ANSWER_AT_ONCE",
    "LOW_TYPED_RATIO": "WHOLE_ANSWER_AT_ONCE",
}

#: Server notes under which a stored event repeats an act already counted.
#: Its seconds still count. The last two are on rows of sessions before.
_REPEAT_NOTES = frozenset({ingestion.NOTE_SAME_ACT, "within_cooldown", "already_reported_this_session"})


class ReportNotReady(RuntimeError):
    """A report was asked for on a session that has not ended."""


@dataclass(frozen=True)
class EventView:
    """The slice of a `ProctoringEvent` the composer reads. A dataclass so the
    composer is testable from plain values without a database."""

    event_type: str
    occurred_at: datetime
    duration_ms: int | None
    #: As stored. Every row since 2026-12-28 is `catalog.PATH_NOTED` with no
    #: warning; older rows keep what they were. The composer reads none of
    #: the three; `vhint/sections.py` builds views with them.
    path: str
    warning_issued: bool
    warning_number: int | None
    metadata: dict[str, Any]

    @classmethod
    def of(cls, row: ProctoringEvent) -> "EventView":
        return cls(
            event_type=row.event_type,
            occurred_at=row.occurred_at,
            duration_ms=row.duration_ms,
            path=row.path,
            warning_issued=bool(row.warning_issued),
            warning_number=row.warning_number,
            metadata=dict(row.metadata_json or {}),
        )

    @property
    def camera_analysis_failing(self) -> bool:
        """A row of a session before W-106, read by `vhint/sections.py`.
        Nothing writes it now."""
        return (
            self.event_type == "SESSION_QUALITY_DEGRADED"
            and self.metadata.get("note") == "camera_analysis_failing"
        )

    @property
    def family(self) -> str:
        return _FAMILY.get(self.event_type, self.event_type)

    @property
    def is_repeat(self) -> bool:
        return self.metadata.get(ingestion.NOTE_KEY) in _REPEAT_NOTES

    @property
    def shown(self) -> bool:
        """Whether this row is a fact the notes show. A legacy identifier is
        not, and neither is a conduct record, a focus loss too short to note
        or a refused action that was not a paste."""
        if not catalog.is_known(self.family):
            return False
        if catalog.spec_for(self.family).group == catalog.GROUP_NOT_SHOWN:
            return False
        if self.metadata.get(ingestion.NOTE_KEY) == ingestion.NOTE_UNDER_IGNORE_WINDOW:
            return False
        if self.event_type == "BLOCKED_ACTION_ATTEMPTED":
            return phrasing.is_paste(self.metadata)
        return True


@dataclass
class _Finding:
    family: str
    first_at: datetime
    occurrences: int = 0
    duration_ms: int = 0

    @property
    def group(self) -> str:
        return catalog.spec_for(self.family).group

    @property
    def sentence(self) -> str:
        return phrasing.finding_sentence(
            self.family, times=self.occurrences, duration_ms=self.duration_ms or None
        )


def _clock(moment: datetime, zone: ZoneInfo) -> str:
    return moment.astimezone(zone).strftime("%H:%M")


def _date_line(started: datetime, ended: datetime | None, zone: ZoneInfo) -> str:
    day = started.astimezone(zone).strftime("%d %B %Y").lstrip("0")
    if ended is None:
        return f"{day}, started at {_clock(started, zone)}"
    return f"{day}, {_clock(started, zone)} to {_clock(ended, zone)}"


def _fold(events: list[EventView]) -> list[_Finding]:
    """One finding per fact, counts and seconds folded in, first seen first.
    Heartbeat gaps are stated one by one (`_gap_sentences`), not folded."""
    findings: dict[str, _Finding] = {}
    for event in sorted(events, key=lambda e: e.occurred_at):
        if event.family == "MONITORING_INTERRUPTED":
            continue
        finding = findings.setdefault(
            event.family, _Finding(family=event.family, first_at=event.occurred_at)
        )
        if not event.is_repeat:
            finding.occurrences += 1
        finding.duration_ms += int(event.duration_ms or 0)
    return list(findings.values())


def _gap_sentences(events: list[EventView]) -> list[str]:
    gaps = sorted((e for e in events if e.family == "MONITORING_INTERRUPTED"), key=lambda e: e.occurred_at)
    return [
        phrasing.finding_sentence(gap.family, times=1, duration_ms=gap.duration_ms)
        for gap in gaps
    ]


def compose(
    *,
    candidate_name: str,
    assessment_name: str,
    ps: ProctoringSession,
    events: list[EventView],
) -> dict[str, Any]:
    """The notes, from the session row and its events. Pure."""
    zone = ZoneInfo(REPORT_TIMEZONE)
    started = ps.started_at or ps.consented_at
    shown = [event for event in events if event.shown]
    findings = _fold(shown)
    groups: dict[str, list[str]] = {
        catalog.GROUP_SCREEN: [],
        catalog.GROUP_AUDIO: [],
        catalog.GROUP_ANSWERS: [],
    }
    gaps = _gap_sentences(shown)
    for finding in findings:
        if finding.group == catalog.GROUP_SYSTEM:
            gaps.append(finding.sentence)
        else:
            groups[finding.group].append(finding.sentence)
    facts = [line for lines in groups.values() for line in lines]
    for key, sentences in groups.items():
        if not sentences:
            groups[key] = [phrasing.NO_ISSUES]

    activity = [
        {
            "time": _clock(event.occurred_at, zone),
            "what_happened": phrasing.activity_description(event.family),
            "how_long": (
                phrasing.seconds_phrase(event.duration_ms) if event.duration_ms else "Momentary"
            ),
            "what_the_system_did": phrasing.NOTED,
        }
        for event in sorted(shown, key=lambda e: e.occurred_at)
    ]
    summary = facts[:2] + gaps[:2] or [phrasing.NO_EVENTS_AT_ALL]
    return {
        "candidate": candidate_name,
        "assessment": assessment_name,
        "date_line": _date_line(started, ps.ended_at, zone),
        "outcome": phrasing.outcome_sentence(ps.outcome),
        "summary": " ".join(summary),
        "findings": {
            "screen_browser": groups[catalog.GROUP_SCREEN],
            "audio": groups[catalog.GROUP_AUDIO],
            "answer_patterns": groups[catalog.GROUP_ANSWERS],
        },
        "activity_log": activity,
        "closing": phrasing.CLOSING,
        "monitoring_was_incomplete": bool(gaps),
    }


async def _existing(session: AsyncSession, ps_id: uuid.UUID) -> ProctoringReport | None:
    return (
        await session.execute(
            select(ProctoringReport).where(ProctoringReport.proctoring_session_id == ps_id)
        )
    ).scalars().first()


async def generate(
    session: AsyncSession, ps: ProctoringSession, activity: ActivityStream | None = None
) -> ProctoringReport:
    """Write the report once. Returns the existing row on a second call.

    `activity` hears each step only when this call writes the report: a second
    call writes nothing, so it reports nothing."""
    existing = await _existing(session, ps.id)
    if existing is not None:
        return existing
    if ps.outcome == OUTCOME_ACTIVE:
        raise ReportNotReady(f"proctoring session {ps.id} has not ended")
    reached = activity.emit if activity is not None else (lambda kind: None)
    reached(ev.TASK_STARTED)
    reached(ev.DOCUMENT_PARSED)
    rows = (
        await session.execute(
            select(ProctoringEvent)
            .where(ProctoringEvent.proctoring_session_id == ps.id)
            .order_by(ProctoringEvent.occurred_at)
        )
    ).scalars().all()
    candidate = await session.get(Candidate, ps.candidate_id)
    job = await session.get(Job, ps.job_id)
    link = await session.get(JobCandidateLink, ps.job_candidate_link_id)
    if candidate is None or job is None or link is None:
        raise ValueError(f"proctoring session {ps.id} is missing its candidate, job or link")
    reached(ev.EVIDENCE_GROUNDED)
    content = compose(
        candidate_name=candidate.full_name or "Candidate",
        assessment_name=f"Tatva Assessment for {job.title}",
        ps=ps,
        events=[EventView.of(row) for row in rows],
    )
    reached(ev.RESULTS_RECORDED)
    now = datetime.now(timezone.utc)
    # ON CONFLICT DO NOTHING: the report task, the nightly reconciler and a
    # retry can overlap, and the UNIQUE on the session makes the first writer
    # the report. A loser reads the winner's row instead of failing.
    await session.execute(
        pg_insert(ProctoringReport)
        .values(
            id=uuid.uuid4(),
            tenant_id=ps.tenant_id,
            proctoring_session_id=ps.id,
            generated_at=now,
            report_content=content,
            report_version=REPORT_VERSION,
        )
        .on_conflict_do_nothing(index_elements=[ProctoringReport.proctoring_session_id])
    )
    row = await _existing(session, ps.id)
    if row is None:  # pragma: no cover - the insert above either wrote or conflicted
        raise RuntimeError(f"proctoring report for session {ps.id} was not stored")
    logger.info(
        "proctoring.report_generated session_id=%s outcome=%s events=%d",
        ps.id, ps.outcome, len(rows),
    )
    return row


async def load_report_out(
    session: AsyncSession, link_id: uuid.UUID
) -> ProctoringReportOut | None:
    """The delivered shape for one application, or None when no report exists."""
    ps = (
        await session.execute(
            select(ProctoringSession).where(ProctoringSession.job_candidate_link_id == link_id)
        )
    ).scalars().first()
    if ps is None:
        return None
    row = await _existing(session, ps.id)
    if row is None:
        return None
    return ProctoringReportOut(**row.report_content, generated_at=row.generated_at)


# ── The state of the notes, for the V-HINT Analysis ─────────────────────────────

STATE_NO_SESSION = "no_session"
STATE_IN_PROGRESS = "in_progress"
STATE_GENERATING = "generating"
STATE_FAILED = "failed"
STATE_READY = "ready"
STATE_PARTIAL = "partially_unavailable"
STATE_NO_EVENTS = "no_events"


def state_of(
    ps: ProctoringSession | None,
    report: ProctoringReport | None,
    *,
    now: datetime,
    overdue: timedelta,
) -> tuple[str, str | None]:
    """The state of one application's Conversation notes and, when they are
    not simply finished, the sentence that says so. Pure.

    "No notes" is five different facts, and an employer reading a V-HINT Analysis
    needs to tell them apart: there was never a monitoring session; the session
    has not ended; the report is being written; the report should have been
    written by now and was not; and (with a report) either monitoring had gaps
    or it was complete and nothing happened.
    """
    if ps is None:
        return STATE_NO_SESSION, phrasing.REPORT_STATE_MESSAGES[STATE_NO_SESSION]
    if report is not None:
        content = report.report_content or {}
        if content.get("monitoring_was_incomplete"):
            return STATE_PARTIAL, phrasing.REPORT_STATE_MESSAGES[STATE_PARTIAL]
        if not content.get("activity_log"):
            return STATE_NO_EVENTS, phrasing.REPORT_STATE_MESSAGES[STATE_NO_EVENTS]
        return STATE_READY, None
    if ps.outcome == OUTCOME_ACTIVE:
        return STATE_IN_PROGRESS, phrasing.REPORT_STATE_MESSAGES[STATE_IN_PROGRESS]
    ended = ps.ended_at or ps.updated_at or ps.consented_at
    if now - ended > overdue:
        return STATE_FAILED, phrasing.REPORT_STATE_MESSAGES[STATE_FAILED]
    return STATE_GENERATING, phrasing.REPORT_STATE_MESSAGES[STATE_GENERATING]


async def load_state(session: AsyncSession, link_id: uuid.UUID) -> ProctoringStateOut:
    ps = (
        await session.execute(
            select(ProctoringSession).where(ProctoringSession.job_candidate_link_id == link_id)
        )
    ).scalars().first()
    row = await _existing(session, ps.id) if ps is not None else None
    state, message = state_of(
        ps,
        row,
        now=datetime.now(timezone.utc),
        overdue=timedelta(minutes=get_config().report_overdue_minutes),
    )
    return ProctoringStateOut(state=state, message=message)
