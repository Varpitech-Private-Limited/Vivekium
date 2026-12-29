"""The per-job BGV run: requests on days 0, 3 and 6, window at day 7, summary at day 8.

Phase 4 step 6 (V-12, V-20, V-27; docs/spec/V_HINT_ANALYSIS.md section 12).

ONE RUN PER APPLICATION. V-20 asks again for every job, so a run's requests
live in their own `bgv_verifications` rows (`bgv_run_id`), never in the
candidate-level rows of the earlier flow. The employer's form, the inbound
reply, the bounce binding and the recruiter's decision all work on those rows
unchanged, because they work on any verification row.

DAY 0 is the moment requests can first go: the shortlist of a candidate whose
employment history is submitted (the history is where the candidate confirms
the previous HR contacts), or that submission, if it comes after the
shortlist. `bgv_autostart.on_shortlist` opens the run and sends day 0;
`pickready.start_bgv_runs` calls it again when the history is submitted or an
employer is appended.

EVERYTHING AFTER DAY 0 is `sweep`, run by `pickready.sweep_bgv_runs`: once a
night, and by one-time schedules set when a run starts (days 3, 6 and 8) and
when a reply arrives (the notice, after `NOTICE_COMBINE`). The sweep asks the
table, so running it late or twice is safe. The decisions it takes are the
pure functions below, which is what the scheduler tests drive.

Mail goes through `email_outbox` only. Words only: the section a person reads
carries no grade and no number.
"""
from __future__ import annotations

import logging
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.bgv_verification import (
    DELIVERY_BOUNCED,
    VERIFICATION_NOT_VERIFIED,
    VERIFICATION_VERIFIED,
)
from app.models.email_log import EMAIL_TYPE_BGV_NOTICE, EMAIL_TYPE_BGV_VERIFICATION
from app.models.employment import BACKGROUND_FRESHER
from app.services import locks

logger = logging.getLogger(__name__)

SWEEP_TASK = "pickready.sweep_bgv_runs"

#: V-12. Days counted from day 0.
REQUEST_DAYS: tuple[int, ...] = (0, 3, 6)
WINDOW_DAYS = 7
SUMMARY_DAY = 8
#: Replies arriving within this long of each other share one notice. The
#: Tech Lead's choice under spec item 8 (the spec's own example).
NOTICE_COMBINE = timedelta(minutes=30)

#: Pipeline stages at which a run is open or may be opened: shortlisted and
#: every later stage short of the end. Spelled out rather than imported, so
#: this module never imports the pipeline that imports it.
ACTIVE_STAGES: frozenset[str] = frozenset(
    {"shortlisted", "interview_scheduled", "interview_completed", "offer_extended", "offered"}
)

# ── Words ────────────────────────────────────────────────────────────────────

STATE_IN_PROGRESS = "In progress"
STATE_COMPLETE = "Complete"
STATE_STOPPED = "Stopped at job closure"
STATE_NO_EMPLOYER = "No previous employer"
STATE_NOT_STARTED = "Not started"

EMPLOYER_AWAITING = "Awaiting response"
EMPLOYER_CONFIRMED = "Employer confirmed"
EMPLOYER_DIFFERS = "Differs"
EMPLOYER_RECEIVED = "Response received"
EMPLOYER_STOPPED = "Stopped at job closure"
EMPLOYER_UNREACHABLE = "Contact could not be reached"

#: What each request asks the previous employer to confirm.
ASKED: tuple[str, ...] = ("Experience", "Pay")

FOLLOW_UP_TEXT = (
    "Your previous employers have been asked to confirm your experience and "
    "pay for this job. A short note to the HR contact below can help them "
    "reply in time."
)


# ── The pure rules the sweep applies ─────────────────────────────────────────


def at_day(day0: datetime, day: int) -> datetime:
    return day0 + timedelta(days=day)


def window_ends(day0: datetime) -> datetime:
    return at_day(day0, WINDOW_DAYS)


def request_due(
    *,
    day0: datetime,
    sent: list[datetime],
    now: datetime,
    responded: bool,
    bounced: bool,
    stopped: bool,
) -> bool:
    """True when the next request (day 3 or day 6) should go now.

    Due when the latest scheduled request day has passed and nothing was sent
    since it, so a late sweep sends one request, never a burst. Nothing goes to
    an employer who replied or whose address bounced, after the run stopped,
    or once the window has ended. Day 0 is sent when the run opens, so a row
    with no request yet is not this function's business.
    """
    if responded or bounced or stopped or not sent or now >= window_ends(day0):
        return False
    passed = [at_day(day0, day) for day in REQUEST_DAYS if at_day(day0, day) <= now]
    return bool(passed) and max(sent) < passed[-1]


def notice_due(unnotified: list[datetime], now: datetime) -> bool:
    """One notice for every reply not yet notified, once the earliest of them
    is `NOTICE_COMBINE` old, so replies arriving close together share one."""
    return bool(unnotified) and min(unnotified) <= now - NOTICE_COMBINE


def summary_due(
    *, day0: datetime, summary_sent: bool, stopped: bool, now: datetime
) -> bool:
    return not summary_sent and not stopped and now >= at_day(day0, SUMMARY_DAY)


def is_late(responded_at: datetime | None, day0: datetime) -> bool:
    """A reply after the window (day 7) is late: added with its date."""
    return responded_at is not None and responded_at > window_ends(day0)


def employer_word(
    *, responded: bool, status: str | None, delivery: str | None, stopped: bool
) -> str:
    """The status a person reads for one previous employer (V-12, V-27).

    A reply nobody has judged yet is "Response received": neither confirmed nor
    differing, because nothing here infers a verdict from a reply's arrival.
    """
    if responded:
        if status == VERIFICATION_VERIFIED:
            return EMPLOYER_CONFIRMED
        if status == VERIFICATION_NOT_VERIFIED:
            return EMPLOYER_DIFFERS
        return EMPLOYER_RECEIVED
    if stopped:
        return EMPLOYER_STOPPED
    if delivery == DELIVERY_BOUNCED:
        return EMPLOYER_UNREACHABLE
    return EMPLOYER_AWAITING


def run_state(*, day0: datetime, summary_sent: bool, stopped: bool, now: datetime) -> str:
    if stopped:
        return STATE_STOPPED
    if summary_sent or now >= at_day(day0, SUMMARY_DAY):
        return STATE_COMPLETE
    return STATE_IN_PROGRESS


def confirmed_words(answers: dict | None) -> dict[str, str] | None:
    """What the employer's form confirmed, in words. None before a form."""
    if not answers:
        return None

    def word(*keys: str) -> str:
        return "Confirmed" if all(answers.get(key) is True for key in keys) else "Not confirmed"

    return {
        "experience": word("employment_period_accurate", "job_title_accurate"),
        "pay": word("compensation_accurate"),
    }


# ── Opening a run ────────────────────────────────────────────────────────────


@dataclass(frozen=True)
class RunHandle:
    id: uuid.UUID
    day0: datetime
    open: bool


async def ensure_run(
    session: AsyncSession,
    *,
    tenant_id: uuid.UUID,
    link_id: uuid.UUID,
    job_id: uuid.UUID,
    candidate_id: uuid.UUID,
    now: datetime,
) -> RunHandle:
    """The application's run, created at `now` (day 0) when it has none.

    A new run schedules the sweep for days 3, 6 and 8 after the commit. A run
    is OPEN while it has not stopped and its window has not ended: only an
    open run takes a newly declared employer.
    """
    from app.workers.schedule import schedule_once_after_commit

    created = (
        await session.execute(
            text(
                "INSERT INTO bgv_runs (id, tenant_id, job_candidate_link_id, job_id, "
                " candidate_id, day0_at, window_ends_at, created_at) "
                "VALUES (:id, :tid, :lid, :jid, :cid, :day0, :ends, now()) "
                "ON CONFLICT (job_candidate_link_id) DO NOTHING RETURNING id"
            ),
            {
                "id": str(uuid.uuid4()),
                "tid": str(tenant_id),
                "lid": str(link_id),
                "jid": str(job_id),
                "cid": str(candidate_id),
                "day0": now,
                "ends": window_ends(now),
            },
        )
    ).scalar()
    if created is not None:
        for day in (REQUEST_DAYS[1], REQUEST_DAYS[2], SUMMARY_DAY):
            schedule_once_after_commit(session, SWEEP_TASK, at_day(now, day))
        return RunHandle(id=uuid.UUID(str(created)), day0=now, open=True)
    row = (
        await session.execute(
            text(
                "SELECT id, day0_at, window_ends_at, stopped_at FROM bgv_runs "
                "WHERE job_candidate_link_id = :lid"
            ),
            {"lid": str(link_id)},
        )
    ).mappings().one()
    return RunHandle(
        id=uuid.UUID(str(row["id"])),
        day0=row["day0_at"],
        open=row["stopped_at"] is None and now < row["window_ends_at"],
    )


async def queue_request(
    session: AsyncSession,
    *,
    tenant_id: uuid.UUID,
    verification_id: uuid.UUID,
    conversation_id: uuid.UUID | None,
    candidate_id: uuid.UUID,
    job_id: uuid.UUID | None,
    link_id: uuid.UUID | None,
    recipient: str,
    subject: str,
    body: str,
    now: datetime,
) -> None:
    """Queue one request to a previous employer through `email_outbox`.

    Bound to the verification (`email_log.bgv_verification_id`), so a bounce
    resolves to this employer, and to its BGV thread, so an emailed reply lands
    there. The send is stamped on the verification and appended to
    `requests_sent_at`, which is what `request_due` reads next time.
    """
    from app.services import bgv_delivery, email_outbox

    sent_before = (
        await session.execute(
            text(
                "SELECT cardinality(requests_sent_at) FROM bgv_verifications WHERE id = :vid"
            ),
            {"vid": str(verification_id)},
        )
    ).scalar_one()
    row = await email_outbox.queue_candidate_email(
        session,
        tenant_id=tenant_id,
        email_type=EMAIL_TYPE_BGV_VERIFICATION,
        recipient_email=recipient,
        candidate_id=candidate_id,
        job_id=job_id,
        link_id=link_id,
        subject=subject,
        body=body,
        generated_by_ai=False,
        edited_by_human=False,
        sent_by=None,
        dedupe_key=f"bgv_request:{verification_id}:{sent_before}",
        thread=False,
        conversation_id=conversation_id,
    )
    if row is not None:
        row.bgv_verification_id = verification_id
    await bgv_delivery.mark_sent(session, verification_id=verification_id, at=now)
    await session.execute(
        text(
            "UPDATE bgv_verifications SET requests_sent_at = "
            " array_append(requests_sent_at, CAST(:at AS timestamptz)) WHERE id = :vid"
        ),
        {"at": now, "vid": str(verification_id)},
    )
    await session.flush()


async def response_arrived(session: AsyncSession, verification_id: uuid.UUID) -> None:
    """A previous employer replied: schedule the notice sweep after the
    combining window. Nothing for a row with no run (the earlier flow)."""
    from app.workers.schedule import schedule_once_after_commit

    in_run = (
        await session.execute(
            text("SELECT bgv_run_id FROM bgv_verifications WHERE id = :vid"),
            {"vid": str(verification_id)},
        )
    ).scalar()
    if in_run is not None:
        schedule_once_after_commit(
            session, SWEEP_TASK, datetime.now(timezone.utc) + NOTICE_COMBINE
        )


async def stop_for_job(session: AsyncSession, job_id: uuid.UUID, at: datetime) -> None:
    """The job closed: every unfinished run stops (V-12). Pending requests
    then show "Stopped at job closure" and none is sent again."""
    await session.execute(
        text(
            "UPDATE bgv_runs SET stopped_at = :at WHERE job_id = :jid "
            "AND stopped_at IS NULL AND summary_sent_at IS NULL"
        ),
        {"at": at, "jid": str(job_id)},
    )


# ── The sweep ────────────────────────────────────────────────────────────────


async def _hiring_manager(session: AsyncSession, run_id: Any) -> dict | None:
    """Where a notice goes: the hiring manager who owns the job (its
    creator), with the names the notice needs."""
    return (
        await session.execute(
            text(
                "SELECT r.tenant_id, r.job_id, r.candidate_id, r.job_candidate_link_id, "
                " u.email AS to_email, u.full_name AS to_name, j.title, "
                " c.full_name AS candidate_name "
                "FROM bgv_runs r JOIN jobs j ON j.id = r.job_id "
                "JOIN candidates c ON c.id = r.candidate_id "
                "LEFT JOIN users u ON u.id = j.created_by "
                "WHERE r.id = :rid"
            ),
            {"rid": str(run_id)},
        )
    ).mappings().first()


async def _send_notice(
    session: AsyncSession, run_id: Any, *, subject: str, lines: list[str], dedupe_key: str
) -> bool:
    from app.services import email_outbox

    target = await _hiring_manager(session, run_id)
    if target is None or not target["to_email"]:
        # Recorded, not silent: the job has no owner to tell. The stamp still
        # moves so the sweep converges; the section itself shows the reply.
        logger.warning("bgv_runs.notice_no_recipient run_id=%s", run_id)
        return False
    candidate = target["candidate_name"] or "the candidate"
    body = "\n".join(
        [
            f"Dear {target['to_name'] or 'Hiring Team'},",
            "",
            f"Background verification for {candidate}, {target['title']}:",
            "",
            *lines,
            "",
            "Please open the candidate's V-HINT Analysis to see the background "
            "verification section.",
            "",
            "Kind regards,",
            "Vivekium",
        ]
    )
    await email_outbox.queue_candidate_email(
        session,
        tenant_id=uuid.UUID(str(target["tenant_id"])),
        email_type=EMAIL_TYPE_BGV_NOTICE,
        recipient_email=target["to_email"],
        candidate_id=uuid.UUID(str(target["candidate_id"])),
        job_id=uuid.UUID(str(target["job_id"])),
        link_id=uuid.UUID(str(target["job_candidate_link_id"])),
        subject=subject,
        body=body,
        generated_by_ai=False,
        edited_by_human=False,
        sent_by=None,
        dedupe_key=dedupe_key,
        thread=False,
    )
    return True


def _employer_line(row: dict, *, stopped: bool, day0: datetime) -> str:
    word = employer_word(
        responded=row["responded_at"] is not None,
        status=row["status"],
        delivery=row["delivery_status"],
        stopped=stopped,
    )
    late = " (late reply, added after the window closed)" if is_late(row["responded_at"], day0) else ""
    return f"{row['employer_name']}: {word}{late}"


async def _request_message(session: AsyncSession, verification_id: Any) -> dict:
    """Subject, body and addresses for a repeat request, built the way day 0
    builds its own (`bgv_autostart._open_and_send`): the deterministic
    template and a fresh single-use form link."""
    from app.services import bgv_agent, bgv_delivery

    row = (
        await session.execute(
            text(
                "SELECT v.tenant_id, v.candidate_id, v.candidate_employment_id, "
                " v.conversation_id, r.job_id, r.job_candidate_link_id, "
                " e.employer_name, e.designation, e.started_on, e.ended_on, e.hr_name, "
                " c.full_name, t.name AS tenant_name "
                "FROM bgv_verifications v JOIN bgv_runs r ON r.id = v.bgv_run_id "
                "JOIN candidate_employments e ON e.id = v.candidate_employment_id "
                "JOIN candidates c ON c.id = v.candidate_id "
                "JOIN tenants t ON t.id = v.tenant_id WHERE v.id = :vid"
            ),
            {"vid": str(verification_id)},
        )
    ).mappings().one()
    facts = bgv_agent.FactBlock(
        candidate_name=row["full_name"] or "The candidate",
        employer_name=row["employer_name"],
        designation=row["designation"],
        started_on=row["started_on"],
        ended_on=row["ended_on"],
        hr_name=row["hr_name"],
        recruiter_team=f"Recruitment team, {row['tenant_name']}",
    )
    now = datetime.now(timezone.utc)
    token = await bgv_delivery.issue_form_token(
        session, verification_id=uuid.UUID(str(verification_id)), at=now
    )
    body = bgv_agent.deterministic_body(
        facts, bgv_delivery.form_link_paragraph(token) if token is not None else None
    )
    recipient = await bgv_delivery.effective_hr_email(
        session, uuid.UUID(str(row["candidate_employment_id"]))
    )
    return {**dict(row), "subject": bgv_agent.subject_for(facts), "body": body, "recipient": recipient}


async def sweep(session: AsyncSession, *, now: datetime | None = None) -> dict[str, int]:
    """Do whatever is due across every run. Idempotent; asks the table.

    The session must be in a bypass scope (one run reads every tenant's
    runs). Does not commit; the task does, once, so a failure sends nothing.

    One sweep at a time, held to the caller's commit. A second one WAITS and
    then reads the first one's stamps: the nightly run and the one-time runs
    overlap, and returning instead would lose the notice this run came for.
    """
    await locks.advisory_xact_lock(session, SWEEP_TASK, "all")
    moment = now or datetime.now(timezone.utc)
    counts = {"stopped": 0, "requests": 0, "notices": 0, "summaries": 0}

    # 1. A job that closed without its closure reaching `stop_for_job`.
    counts["stopped"] = int(
        (
            await session.execute(
                text(
                    "UPDATE bgv_runs r SET stopped_at = j.closed_at FROM jobs j "
                    "WHERE j.id = r.job_id AND j.closed_at IS NOT NULL "
                    "AND r.stopped_at IS NULL AND r.summary_sent_at IS NULL"
                )
            )
        ).rowcount
        or 0
    )

    # 2. The day 3 and day 6 requests.
    candidates = (
        await session.execute(
            text(
                "SELECT v.id, v.requests_sent_at, v.delivery_status, r.day0_at "
                "FROM bgv_verifications v JOIN bgv_runs r ON r.id = v.bgv_run_id "
                "WHERE r.stopped_at IS NULL AND r.window_ends_at > :now "
                "AND v.responded_at IS NULL AND cardinality(v.requests_sent_at) > 0"
            ),
            {"now": moment},
        )
    ).mappings().all()
    for row in candidates:
        if not request_due(
            day0=row["day0_at"],
            sent=list(row["requests_sent_at"]),
            now=moment,
            responded=False,
            bounced=row["delivery_status"] == DELIVERY_BOUNCED,
            stopped=False,
        ):
            continue
        message = await _request_message(session, row["id"])
        if not message["recipient"]:
            logger.warning("bgv_runs.request_no_recipient verification_id=%s", row["id"])
            continue
        await queue_request(
            session,
            tenant_id=uuid.UUID(str(message["tenant_id"])),
            verification_id=uuid.UUID(str(row["id"])),
            conversation_id=message["conversation_id"],
            candidate_id=uuid.UUID(str(message["candidate_id"])),
            job_id=message["job_id"],
            link_id=message["job_candidate_link_id"],
            recipient=message["recipient"],
            subject=message["subject"],
            body=message["body"],
            now=moment,
        )
        counts["requests"] += 1

    # 3. Reply notices, combined per run.
    replies = (
        await session.execute(
            text(
                "SELECT v.id, v.bgv_run_id, v.responded_at, v.status, v.delivery_status, "
                " e.employer_name, r.day0_at, r.stopped_at, "
                " (j.closed_at IS NOT NULL) AS job_closed "
                "FROM bgv_verifications v JOIN bgv_runs r ON r.id = v.bgv_run_id "
                "JOIN jobs j ON j.id = r.job_id "
                "JOIN candidate_employments e ON e.id = v.candidate_employment_id "
                "WHERE v.responded_at IS NOT NULL AND v.notice_sent_at IS NULL "
                "ORDER BY v.responded_at"
            )
        )
    ).mappings().all()
    by_run: dict[Any, list[dict]] = {}
    for row in replies:
        by_run.setdefault(row["bgv_run_id"], []).append(dict(row))
    stamp = text("UPDATE bgv_verifications SET notice_sent_at = :now WHERE id = ANY(:ids)")
    for run_id, rows in by_run.items():
        ids = {"now": moment, "ids": [str(row["id"]) for row in rows]}
        if rows[0]["job_closed"]:
            # A closed job's company is not told (B1): the reply stays recorded
            # for the candidate, and the stamp lets the sweep converge.
            await session.execute(stamp, ids)
            continue
        if not notice_due([row["responded_at"] for row in rows], moment):
            continue
        day0 = rows[0]["day0_at"]
        await _send_notice(
            session,
            run_id,
            subject="Background verification: a previous employer replied",
            lines=[_employer_line(row, stopped=False, day0=day0) for row in rows],
            # The oldest reply names the notice: a reply is in one notice only.
            dedupe_key=f"bgv_notice:{run_id}:{rows[0]['id']}",
        )
        await session.execute(stamp, ids)
        counts["notices"] += 1

    # 4. The day 8 summary.
    due = (
        await session.execute(
            text(
                "SELECT id, day0_at FROM bgv_runs WHERE summary_sent_at IS NULL "
                "AND stopped_at IS NULL AND day0_at <= :cutoff"
            ),
            {"cutoff": moment - timedelta(days=SUMMARY_DAY)},
        )
    ).mappings().all()
    for run in due:
        rows = (
            await session.execute(
                text(
                    "SELECT v.responded_at, v.status, v.delivery_status, e.employer_name "
                    "FROM bgv_verifications v JOIN candidate_employments e "
                    " ON e.id = v.candidate_employment_id "
                    "WHERE v.bgv_run_id = :rid ORDER BY e.started_on DESC, e.id"
                ),
                {"rid": str(run["id"])},
            )
        ).mappings().all()
        await _send_notice(
            session,
            run["id"],
            subject="Background verification: final summary",
            lines=[_employer_line(dict(row), stopped=False, day0=run["day0_at"]) for row in rows]
            or ["No previous employer was asked."],
            dedupe_key=f"bgv_summary:{run['id']}",
        )
        await session.execute(
            text("UPDATE bgv_runs SET summary_sent_at = :now WHERE id = :rid"),
            {"now": moment, "rid": str(run["id"])},
        )
        counts["summaries"] += 1

    await session.flush()
    return counts


# ── What a person reads ──────────────────────────────────────────────────────


async def run_for_link(session: AsyncSession, link_id: uuid.UUID) -> dict | None:
    return (
        await session.execute(
            text(
                "SELECT id, day0_at, window_ends_at, summary_sent_at, stopped_at "
                "FROM bgv_runs WHERE job_candidate_link_id = :lid"
            ),
            {"lid": str(link_id)},
        )
    ).mappings().first()


async def section(
    session: AsyncSession, link_id: uuid.UUID, *, now: datetime | None = None
) -> dict:
    """The report's BGV section (spec section 13, `bgv`), in words and dates.

    Verification ids travel so the hiring manager can record the offer-gate
    decision on each employer (V-27); nothing here is a grade or a count.
    """
    moment = now or datetime.now(timezone.utc)
    background = (
        await session.execute(
            text(
                "SELECT c.employment_background FROM job_candidate_links l "
                "JOIN candidates c ON c.id = l.candidate_id WHERE l.id = :lid"
            ),
            {"lid": str(link_id)},
        )
    ).scalar()
    run = await run_for_link(session, link_id)
    if run is None:
        return {
            # Only a candidate who declared no work history has no previous
            # employer; one who never answered may list several (item 7).
            "state": STATE_NO_EMPLOYER if background == BACKGROUND_FRESHER else STATE_NOT_STARTED,
            "day0": None,
            "window_ends": None,
            "summary_at": None,
            "employers": [],
        }
    stopped = run["stopped_at"] is not None
    rows = (
        await session.execute(
            text(
                "SELECT v.id, v.requests_sent_at, v.responded_at, v.status, "
                " v.delivery_status, v.form_answers_json, e.employer_name "
                "FROM bgv_verifications v JOIN candidate_employments e "
                " ON e.id = v.candidate_employment_id "
                "WHERE v.bgv_run_id = :rid ORDER BY e.started_on DESC, e.id"
            ),
            {"rid": str(run["id"])},
        )
    ).mappings().all()
    return {
        "state": run_state(
            day0=run["day0_at"],
            summary_sent=run["summary_sent_at"] is not None,
            stopped=stopped,
            now=moment,
        ),
        "day0": run["day0_at"].isoformat(),
        "window_ends": run["window_ends_at"].isoformat(),
        "summary_at": run["summary_sent_at"].isoformat() if run["summary_sent_at"] else None,
        "employers": [
            {
                "verification_id": str(row["id"]),
                "name": row["employer_name"],
                "asked": list(ASKED),
                "requests_sent": [moment_.isoformat() for moment_ in row["requests_sent_at"]],
                "status": employer_word(
                    responded=row["responded_at"] is not None,
                    status=row["status"],
                    delivery=row["delivery_status"],
                    stopped=stopped,
                ),
                "responded_at": row["responded_at"].isoformat() if row["responded_at"] else None,
                "late": is_late(row["responded_at"], run["day0_at"]),
                "confirmed": confirmed_words(row["form_answers_json"]),
            }
            for row in rows
        ],
    }


async def follow_ups(session: AsyncSession, link_id: uuid.UUID) -> list[dict]:
    """The candidate's page: previous HRs still awaiting a reply in an open
    run, with the address masked, so the candidate can follow up (V-12)."""
    from app.services import bgv_delivery, bgv_form

    run = await run_for_link(session, link_id)
    if run is None or run["stopped_at"] is not None:
        return []
    rows = (
        await session.execute(
            text(
                "SELECT e.id AS employment_id, e.employer_name, v.delivery_status "
                "FROM bgv_verifications v JOIN candidate_employments e "
                " ON e.id = v.candidate_employment_id "
                "WHERE v.bgv_run_id = :rid AND v.responded_at IS NULL "
                "ORDER BY e.started_on DESC, e.id"
            ),
            {"rid": str(run["id"])},
        )
    ).mappings().all()
    out = []
    for row in rows:
        address = await bgv_delivery.effective_hr_email(
            session, uuid.UUID(str(row["employment_id"]))
        )
        out.append(
            {
                "employer_name": row["employer_name"],
                "hr_email_masked": bgv_form.masked_email(address),
                "status": employer_word(
                    responded=False, status=None, delivery=row["delivery_status"], stopped=False
                ),
            }
        )
    return out
