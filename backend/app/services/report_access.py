"""Consent, view and download of the V-HINT Analysis and the session video
(W-95, W-96, V-21; spec section 11).

The candidate's choice is part of the ONE consent on the assessment consent
screen (W-60, W-96). It is recorded on the application's
`assessment_consents` row in the same transaction
(`assessment_consent.record_consent`) as "Consented". Rows from the earlier
separate tick may read "Did not consent".

* Viewing is allowed whatever the choice. Nothing here gates a view.
* Download needs consent (the assessment consent, or an accepted employer
  request) and opens as soon as there is a report. No waiting day and no
  proctoring finding holds it (W-95). It closes when the 30 days after
  closure end (V-21), when everything goes.
* The session video follows the same choice from `VIDEO_VERSION` of the
  consent text on. The earlier text named the reports only, so a row that
  accepted it keeps the video rule it was recorded under.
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
from datetime import datetime, timezone

from fastapi import HTTPException, status
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.dual_mode import AssessmentConsent

#: The tick's sentence: the spec's draft wording (section 11), shown verbatim.
#: The lawyer checks it against the DPDP Act before publication
#: (LEGAL_PAGES.md section 3); a changed sentence bumps the version.
TICK_TEXT = (
    "The employer may download my reports for this job only. They may not use "
    "them for another job or purpose within the organisation without my consent."
)
TICK_VERSION = 1
#: The first consent text that names the session video beside the report.
VIDEO_VERSION = 2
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

NOT_CONSENTED_MESSAGE = (
    "The candidate has not consented to download for this job. You can view "
    "the report, or send the candidate a request with your undertaking."
)
WINDOW_ENDED_MESSAGE = (
    "The download window for this closed job has ended and its records have "
    "been removed."
)


def tick_digest() -> str:
    return hashlib.sha256(TICK_TEXT.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class AccessFacts:
    """Everything the decision reads."""

    report_download: str | None
    request_status: str | None
    decided_at: datetime | None
    job_purge_due_at: datetime | None
    downloaded: bool = False


def granted(facts: AccessFacts) -> bool:
    return facts.report_download == CONSENTED or facts.request_status == REQUEST_ACCEPTED


def refusal(facts: AccessFacts, now: datetime) -> tuple[int, str] | None:
    """Why a download is refused now, as (HTTP status, sentence), or None."""
    if facts.job_purge_due_at is not None and now >= facts.job_purge_due_at:
        return status.HTTP_410_GONE, WINDOW_ENDED_MESSAGE
    if not granted(facts):
        return status.HTTP_403_FORBIDDEN, NOT_CONSENTED_MESSAGE
    return None


def panel(facts: AccessFacts, now: datetime) -> dict:
    """The access panel (spec section 3, item 10) in words and dates."""
    blocked = refusal(facts, now)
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
    """The newest consent of this application, whatever kind of assessment."""
    return (
        await session.execute(
            select(AssessmentConsent)
            .where(AssessmentConsent.job_candidate_link_id == link_id)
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
                "SELECT j.assessment_purge_due_at FROM job_candidate_links l "
                "JOIN jobs j ON j.id = l.job_id WHERE l.id = :lid"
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
        job_purge_due_at=info["assessment_purge_due_at"],
        downloaded=bool(downloaded),
    )


def record_tick(row: AssessmentConsent, *, consented: bool) -> None:
    """Stamp the download consent, and the sentence shown, onto a NEW consent row."""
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
    from app.services import email_outbox, lifecycle_email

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
        message = lifecycle_email.draft(
            EMAIL_TYPE_REPORT_ACCESS_REQUEST,
            {
                "candidate_name": target["full_name"],
                "job_title": target["title"],
                "company_name": target["tenant_name"],
                "link_id": link_id,
                "undertaking": UNDERTAKING_TEXT,
            },
        )
        await email_outbox.queue_candidate_email(
            session,
            tenant_id=tenant_id,
            email_type=EMAIL_TYPE_REPORT_ACCESS_REQUEST,
            recipient_email=target["email"],
            candidate_id=row.candidate_id,
            job_id=target["job_id"],
            link_id=link_id,
            subject=message["subject"],
            body=message["body"],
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


async def video_download_allowed(
    session: AsyncSession, link_id: uuid.UUID, candidate: object
) -> bool:
    """May the hiring team keep a copy of the session video (W-96)? The report's
    rule, once the consent text the candidate accepted named the video."""
    from app.services import retention_consent

    row = await consent_row(session, link_id)
    if row is not None and row.report_download is not None:
        facts = await load_facts(session, link_id, row)
        if refusal(facts, datetime.now(timezone.utc)) is not None:
            return False
        if (row.report_download_version or 0) >= VIDEO_VERSION:
            return True
    return candidate is not None and retention_consent.video_download_allowed(candidate)
