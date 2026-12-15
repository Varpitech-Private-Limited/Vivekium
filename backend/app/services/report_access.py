"""Consent, view and download of the V-HINT Analysis (V-13, V-21; spec section 11).

Phase 4 step 5. The candidate's choice is ONE SEPARATE TICK on the assessment
consent screen, recorded on the application's `assessment_consents` row in
the same transaction as the rest of that consent (`assessment_consent.
record_consent`). Ticked is "Consented"; left unticked is "Did not consent".

* Viewing is allowed whatever the choice. Nothing here gates a view.
* Download needs consent (the tick, or an accepted employer request) and
  opens on day 8 of the BGV run, or at job closure if that comes first, and
  closes when the 30 days after closure end (V-21), when everything goes.
  A candidate with no previous employer has no BGV to wait for, so their
  download opens with the consent.
* Withdrawal takes effect at once: the next download is refused, and a copy
  already downloaded is flagged "Consent withdrawn" on the access panel.
* A candidate who did not consent, or withdrew, may receive ONE request from
  the employer, with the undertaking ticked. Silence is a decline: download
  stays closed while the request is pending.

A row written before the tick existed (`report_download IS NULL`) is an
application assessed under the earlier rule, and keeps it
(`retention_consent`): V-01 leaves reports already written as they are.

The decisions are pure functions over `AccessFacts`, so the rules are tested
without a database; the async functions only load and store.
"""
from __future__ import annotations

import hashlib
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException, status
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.dual_mode import MODE_CONVERSATIONAL, AssessmentConsent

#: The tick's sentence: the spec's draft wording (section 11), shown verbatim.
#: The lawyer checks it against the DPDP Act before publication
#: (LEGAL_PAGES.md section 3); a changed sentence bumps the version.
TICK_TEXT = (
    "The employer may download my reports for this job only. They may not use "
    "them for another job or purpose within the organisation without my consent."
)
TICK_VERSION = 1
#: The employer's undertaking, ticked before a request is sent (spec 11).
UNDERTAKING_TEXT = (
    "I will delete my copy when the job closes, and will not use it for another "
    "job or purpose."
)

CONSENTED = "consented"
DECLINED = "declined"
WITHDRAWN = "withdrawn"
REQUEST_PENDING = "pending"
REQUEST_ACCEPTED = "accepted"
REQUEST_DECLINED = "declined"

CONSENT_WORDS = {CONSENTED: "Consented", DECLINED: "Did not consent", WITHDRAWN: "Withdrawn"}
REQUEST_WORDS = {
    REQUEST_PENDING: "Pending",
    REQUEST_ACCEPTED: "Accepted",
    REQUEST_DECLINED: "Declined",
}
COPY_FLAG = "Consent withdrawn"

#: The download opens on this day of the BGV run (V-12, V-13).
DOWNLOAD_DAY = 8

NOT_CONSENTED_MESSAGE = (
    "The candidate has not consented to download for this job. You can view "
    "the report, or send the candidate a request with your undertaking."
)
NOT_YET_OPEN_MESSAGE = (
    "Download opens on day 8 of the background verification, or when the job "
    "closes if that comes first."
)
WINDOW_ENDED_MESSAGE = (
    "The download window for this closed job has ended and its records have "
    "been removed."
)


def tick_digest() -> str:
    return hashlib.sha256(TICK_TEXT.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class AccessFacts:
    """Everything the decision reads, loaded from four tables."""

    report_download: str | None
    request_status: str | None
    decided_at: datetime | None
    bgv_required: bool
    bgv_day0: datetime | None
    job_closed_at: datetime | None
    job_purge_due_at: datetime | None
    downloaded: bool = False


def granted(facts: AccessFacts) -> bool:
    return facts.report_download == CONSENTED or facts.request_status == REQUEST_ACCEPTED


def download_opens_at(facts: AccessFacts) -> datetime | None:
    """Day 8 of the BGV run, or closure if earlier. No previous employer: the
    consent itself. An experienced candidate whose run has not started waits
    for the run or for closure."""
    opens: datetime | None
    if facts.bgv_day0 is not None:
        opens = facts.bgv_day0 + timedelta(days=DOWNLOAD_DAY)
    elif not facts.bgv_required:
        opens = facts.decided_at
    else:
        opens = None
    if facts.job_closed_at is not None:
        opens = min(opens, facts.job_closed_at) if opens else facts.job_closed_at
    return opens


def refusal(facts: AccessFacts, now: datetime) -> tuple[int, str] | None:
    """Why a download is refused now, as (HTTP status, sentence), or None."""
    if facts.job_purge_due_at is not None and now >= facts.job_purge_due_at:
        return status.HTTP_410_GONE, WINDOW_ENDED_MESSAGE
    if not granted(facts):
        return status.HTTP_403_FORBIDDEN, NOT_CONSENTED_MESSAGE
    opens = download_opens_at(facts)
    if opens is None or now < opens:
        return status.HTTP_409_CONFLICT, NOT_YET_OPEN_MESSAGE
    return None


def panel(facts: AccessFacts, now: datetime) -> dict:
    """The access panel (spec section 3, item 10) in words and dates."""
    blocked = refusal(facts, now)
    opens = download_opens_at(facts) if granted(facts) else None
    return {
        "consent": {
            "status": CONSENT_WORDS.get(facts.report_download or ""),
            "at": facts.decided_at.isoformat() if facts.decided_at else None,
            "employer_request": {
                "sent": facts.request_status is not None,
                "status": REQUEST_WORDS.get(facts.request_status or ""),
            },
        },
        "access": {
            "viewable": True,
            "download_open": blocked is None,
            "message": blocked[1] if blocked else None,
            "download_opens": opens.isoformat() if opens else None,
            "download_closes": (
                facts.job_purge_due_at.isoformat() if facts.job_purge_due_at else None
            ),
            "removal_at": facts.job_purge_due_at.isoformat() if facts.job_purge_due_at else None,
            "copy_flag": (
                COPY_FLAG if facts.downloaded and facts.report_download == WITHDRAWN else None
            ),
            "can_request": facts.report_download is not None
            and not granted(facts)
            and facts.request_status is None,
            "undertaking": UNDERTAKING_TEXT,
        },
    }


# ── Loading and storing ──────────────────────────────────────────────────────


async def consent_row(session: AsyncSession, link_id: uuid.UUID) -> AssessmentConsent | None:
    return (
        await session.execute(
            select(AssessmentConsent)
            .where(
                AssessmentConsent.job_candidate_link_id == link_id,
                AssessmentConsent.assessment_mode == MODE_CONVERSATIONAL,
            )
            .order_by(AssessmentConsent.consented_at.desc())
            .limit(1)
        )
    ).scalars().first()


async def load_facts(
    session: AsyncSession, link_id: uuid.UUID, row: AssessmentConsent | None
) -> AccessFacts:
    from app.services import audit

    info = (
        await session.execute(
            text(
                "SELECT c.employment_background, j.closed_at, j.assessment_purge_due_at, "
                " r.day0_at FROM job_candidate_links l "
                "JOIN candidates c ON c.id = l.candidate_id "
                "JOIN jobs j ON j.id = l.job_id "
                "LEFT JOIN bgv_runs r ON r.job_candidate_link_id = l.id "
                "WHERE l.id = :lid"
            ),
            {"lid": str(link_id)},
        )
    ).mappings().one()
    downloaded = (
        await session.execute(
            text(
                "SELECT EXISTS (SELECT 1 FROM audit_log WHERE application_id = :lid "
                "AND action IN (:report, :vhint))"
            ),
            {
                "lid": str(link_id),
                "report": audit.REPORT_PDF_DOWNLOADED,
                "vhint": audit.VHINT_PDF_DOWNLOADED,
            },
        )
    ).scalar_one()
    return AccessFacts(
        report_download=row.report_download if row else None,
        request_status=row.access_request_status if row else None,
        decided_at=row.consented_at if row else None,
        bgv_required=info["employment_background"] == "experienced",
        bgv_day0=info["day0_at"],
        job_closed_at=info["closed_at"],
        job_purge_due_at=info["assessment_purge_due_at"],
        downloaded=bool(downloaded),
    )


def record_tick(row: AssessmentConsent, *, consented: bool) -> None:
    """Stamp the separate download tick onto a NEW consent row."""
    row.report_download = CONSENTED if consented else DECLINED
    row.report_download_version = TICK_VERSION
    row.report_download_digest = tick_digest()


async def _candidate_row(
    session: AsyncSession, link_id: uuid.UUID, candidate_id: uuid.UUID
) -> AssessmentConsent:
    row = await consent_row(session, link_id)
    if row is None or row.candidate_id != candidate_id or row.report_download is None:
        raise HTTPException(status_code=404, detail="No download choice is recorded for this job.")
    return row


async def withdraw(
    session: AsyncSession, *, link_id: uuid.UUID, candidate_id: uuid.UUID
) -> AssessmentConsent:
    """Withdrawal takes effect at once: download closes in this transaction.
    An accepted employer request is withdrawn with it, so the employer may
    ask again."""
    row = await _candidate_row(session, link_id, candidate_id)
    if row.report_download != CONSENTED and row.access_request_status != REQUEST_ACCEPTED:
        raise HTTPException(status_code=409, detail="There is no download consent to withdraw.")
    row.report_download = WITHDRAWN
    row.report_download_withdrawn_at = datetime.now(timezone.utc)
    if row.access_request_status == REQUEST_ACCEPTED:
        row.access_request_status = None
        row.access_requested_at = None
        row.access_requested_by = None
        row.access_undertaking_at = None
        row.access_answered_at = None
    await session.flush()
    return row


async def answer_request(
    session: AsyncSession, *, link_id: uuid.UUID, candidate_id: uuid.UUID, accept: bool
) -> AssessmentConsent:
    row = await _candidate_row(session, link_id, candidate_id)
    if row.access_request_status != REQUEST_PENDING:
        raise HTTPException(status_code=409, detail="There is no request waiting for your answer.")
    row.access_request_status = REQUEST_ACCEPTED if accept else REQUEST_DECLINED
    row.access_answered_at = datetime.now(timezone.utc)
    await session.flush()
    return row


async def send_request(
    session: AsyncSession,
    *,
    link_id: uuid.UUID,
    tenant_id: uuid.UUID,
    user_id: uuid.UUID,
    undertaking: bool,
) -> AssessmentConsent:
    """The employer's request with the undertaking ticked, and its email to
    the candidate (through `email_outbox`)."""
    from app.models.email_log import EMAIL_TYPE_REPORT_ACCESS_REQUEST
    from app.services import email_outbox

    if not undertaking:
        raise HTTPException(
            status_code=422, detail="Tick the undertaking before sending the request."
        )
    row = await consent_row(session, link_id)
    if row is None or row.report_download is None:
        raise HTTPException(status_code=409, detail="This candidate has no download choice to ask about.")
    if row.report_download == CONSENTED or row.access_request_status == REQUEST_ACCEPTED:
        raise HTTPException(status_code=409, detail="The candidate has already consented to download.")
    if row.access_request_status is not None:
        raise HTTPException(status_code=409, detail="A request has already been sent for this job.")
    now = datetime.now(timezone.utc)
    row.access_request_status = REQUEST_PENDING
    row.access_requested_at = now
    row.access_requested_by = user_id
    row.access_undertaking_at = now
    await session.flush()

    target = (
        await session.execute(
            text(
                "SELECT c.email, c.full_name, j.title, t.name AS tenant_name, l.job_id "
                "FROM job_candidate_links l JOIN candidates c ON c.id = l.candidate_id "
                "JOIN jobs j ON j.id = l.job_id JOIN tenants t ON t.id = l.tenant_id "
                "WHERE l.id = :lid"
            ),
            {"lid": str(link_id)},
        )
    ).mappings().one()
    if target["email"]:
        await email_outbox.queue_candidate_email(
            session,
            tenant_id=tenant_id,
            email_type=EMAIL_TYPE_REPORT_ACCESS_REQUEST,
            recipient_email=target["email"],
            candidate_id=row.candidate_id,
            job_id=target["job_id"],
            link_id=link_id,
            subject=f"{target['tenant_name']} asks to download your report",
            body=(
                f"Hello {target['full_name'] or 'there'},\n\n"
                f"{target['tenant_name']} asks to download your V-HINT Analysis "
                f"for {target['title']}. They have given this undertaking: "
                f"\"{UNDERTAKING_TEXT}\"\n\n"
                "You can accept or decline from your page on Vivekium. If you do "
                "not answer, the request stays declined and they can only view "
                "the report."
            ),
            generated_by_ai=False,
            edited_by_human=False,
            sent_by=None,
            dedupe_key=f"report_access_request:{row.id}:{now.isoformat()}",
            thread=False,
        )
    return row


async def governs(session: AsyncSession, link_id: uuid.UUID) -> bool:
    """True when this application carries the V-13 tick. For those, the
    download window of V-21 replaces the closure withholding of change request
    22 for the download, so the PDF route skips that gate."""
    row = await consent_row(session, link_id)
    return row is not None and row.report_download is not None


async def require_download(
    session: AsyncSession, link_id: uuid.UUID, candidate: object, *, now: datetime | None = None
) -> None:
    """THE DOWNLOAD GATE. Raises with the sentence the employer sees.

    An application under the earlier rule (no tick recorded) keeps it
    (`retention_consent`); one with the tick follows V-13 and V-21.
    """
    from app.services import retention_consent

    row = await consent_row(session, link_id)
    if row is None or row.report_download is None:
        if not retention_consent.assessment_download_allowed(candidate):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="The candidate consented to view-only access for this assessment.",
            )
        return
    blocked = refusal(await load_facts(session, link_id, row), now or datetime.now(timezone.utc))
    if blocked is not None:
        raise HTTPException(status_code=blocked[0], detail=blocked[1])


async def download_allowed(session: AsyncSession, link_id: uuid.UUID, candidate: object) -> bool:
    """The same answer as `require_download`, as a flag for the report screen."""
    try:
        await require_download(session, link_id, candidate)
    except HTTPException:
        return False
    return True
