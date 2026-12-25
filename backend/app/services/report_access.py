"""Consent, view and download of the V-HINT Analysis, its transcript and any
session video stored before the AI interview (W-95, W-96, W-106, V-21; spec
section 11). An AI interview takes no video; its consent (`SHARING_VERSION`
3) names the report and the transcript.

The candidate's choice is part of the ONE consent on the assessment consent
screen (W-60, W-96). It is recorded on the application's
`assessment_consents` row in the same transaction
(`assessment_consent.record_consent`) as "Consented". Rows from the earlier
separate tick may read "Did not consent".

`sharing` is the ONE decision, for the page, the PDF, playing the video,
downloading it, and the words in the candidates table:

* A consent whose text names the report AND the video (`VIDEO_VERSION`)
  opens both, and its refusal or withdrawal closes both, viewing included.
* The AI interview's consent (version 3) names the report and the transcript:
  it opens the report and closes the video, unless an earlier consent of the
  same application on the video text still stands (`video_consented`), which
  keeps the recordings made under it open.
* The earlier text named the report's download only. Consented opens the
  report, and the video keeps the rule recorded for that person
  (`retention_consent`). Refused or withdrawn leaves the report view only and
  closes the video.
* An accepted employer request opens the report. It names the report only, so
  the video stays closed.
* Nothing waits for a day or a proctoring finding (W-95). Everything closes
  when the 30 days after closure end (V-21), when everything goes.
* Withdrawal, recorded through Vivekium support (the candidate has no withdraw
  control since W-106), takes effect at once: the next download is refused,
  and a copy already downloaded is flagged "Consent withdrawn" on the panel.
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

import uuid
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.dual_mode import AssessmentConsent

#: The consent text that names the session video beside the report. Only this
#: version covers the video: version 1 named the report's download only, and
#: version 3 (`assessment_consent.SHARING_VERSION`, the AI interview, which
#: takes no video) the report and the transcript.
VIDEO_VERSION = 2
#: The first version that covers VIEWING as well as downloading the report, so
#: that its refusal or withdrawal closes viewing too. Versions 2 and 3 do.
VIEWING_VERSION = 2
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

REPORT_NOT_SHARED = (
    "This V-HINT Analysis is not available, because there is no current consent to "
    "share it with the hiring team for this job."
)
VIDEO_NOT_SHARED = (
    "This session video is not available, because there is no current consent to "
    "share it with the hiring team for this job."
)
#: The earlier rule (`retention_consent`): seen on screen, no copy kept.
REPORT_VIEW_ONLY = "The candidate consented to view-only access for this assessment."
VIDEO_VIEW_ONLY = (
    "There is no consent to a copy of the session video, so it can be watched here "
    "but not downloaded."
)
NOT_CONSENTED_MESSAGE = (
    "This V-HINT Analysis cannot be downloaded, because there is no current consent "
    "to download it for this job."
)
WINDOW_ENDED_MESSAGE = (
    "The download window for this closed job has ended and its records have "
    "been removed."
)


@dataclass(frozen=True)
class AccessFacts:
    """Everything the decision reads."""

    report_download: str | None
    request_status: str | None
    decided_at: datetime | None
    job_purge_due_at: datetime | None
    downloaded: bool = False
    #: Which consent text the choice was made on. None reads as the earliest.
    version: int | None = None
    #: A consent of this application on the text that names the video
    #: (`VIDEO_VERSION`), still standing: recordings made under it keep it
    #: when the candidate later consents again on a later text.
    video_consented: bool = False
    #: What the earlier rule recorded for this person (`retention_consent`).
    keeps_report: bool = False
    keeps_video: bool = False


#: Why something is closed, as (HTTP status, sentence).
Refusal = tuple[int, str]


@dataclass(frozen=True)
class Sharing:
    """What the hiring team may do with one application's report and session
    video. None is open."""

    read: Refusal | None
    download: Refusal | None
    watch: Refusal | None
    keep_video: Refusal | None


def granted(facts: AccessFacts) -> bool:
    return facts.report_download == CONSENTED or facts.request_status == REQUEST_ACCEPTED


def sharing(facts: AccessFacts, now: datetime) -> Sharing:
    """THE decision for the report, its PDF and the session video."""
    video_view_only = (status.HTTP_403_FORBIDDEN, VIDEO_VIEW_ONLY)
    if facts.report_download is None:
        return Sharing(
            read=None,
            download=None if facts.keeps_report
            else (status.HTTP_403_FORBIDDEN, REPORT_VIEW_ONLY),
            watch=None,
            keep_video=None if facts.keeps_video else video_view_only,
        )
    if facts.job_purge_due_at is not None and now >= facts.job_purge_due_at:
        ended = (status.HTTP_410_GONE, WINDOW_ENDED_MESSAGE)
        return Sharing(ended, ended, ended, ended)
    names_video = facts.version == VIDEO_VERSION or facts.video_consented
    covers_viewing = (facts.version or 0) >= VIEWING_VERSION
    no_video = (status.HTTP_403_FORBIDDEN, VIDEO_NOT_SHARED)
    if facts.report_download == CONSENTED:
        if not names_video and covers_viewing:
            # The AI interview's consent names the report and the transcript.
            return Sharing(read=None, download=None, watch=no_video, keep_video=no_video)
        return Sharing(
            read=None, download=None, watch=None,
            keep_video=None if names_video or facts.keeps_video else video_view_only,
        )
    if granted(facts):
        return Sharing(read=None, download=None, watch=no_video, keep_video=no_video)
    no_report = (status.HTTP_403_FORBIDDEN, REPORT_NOT_SHARED)
    return Sharing(
        read=no_report if covers_viewing else None,
        download=no_report if covers_viewing
        else (status.HTTP_403_FORBIDDEN, NOT_CONSENTED_MESSAGE),
        watch=no_video, keep_video=no_video,
    )


def enforce(refusal: Refusal | None) -> None:
    if refusal is not None:
        raise HTTPException(status_code=refusal[0], detail=refusal[1])


def panel(facts: AccessFacts, now: datetime) -> dict:
    """The access panel (spec section 3, item 10) in words and dates."""
    shared = sharing(facts, now)
    blocked = shared.download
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
            "viewable": shared.read is None,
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


#: The newest consent of each application of an outer query, for `row_facts`.
CONSENT_JOIN = """
    LEFT JOIN LATERAL (
        SELECT ac.report_download, ac.report_download_version,
               ac.access_request_status, ac.consented_at
        FROM assessment_consents ac
        WHERE ac.job_candidate_link_id = {link}.id
        ORDER BY ac.consented_at DESC
        LIMIT 1
    ) consent ON TRUE
"""
CONSENT_COLUMNS = (
    "consent.report_download, consent.report_download_version, "
    "consent.access_request_status"
)

#: `row_sharing(row).read is None` in SQL, over a query that joined
#: `CONSENT_JOIN` first. A table joins every assessment result ON this, so a
#: grade that may not be read is absent from the row, the order, the filters
#: and the counts alike. `test_withdrawal_hides_results` holds the two together.
MAY_READ_SQL = f"""NOT COALESCE(
    consent.report_download <> '{CONSENTED}'
    AND consent.report_download_version >= {VIEWING_VERSION}
    AND consent.access_request_status IS DISTINCT FROM '{REQUEST_ACCEPTED}', FALSE)"""


def row_sharing(row: Mapping[str, Any]) -> Sharing:
    """The decision for one row of a table that joined `CONSENT_JOIN`. A table
    offers nothing to keep, so what the earlier rule says of a copy is not read."""
    return sharing(
        AccessFacts(
            report_download=row.get("report_download"),
            request_status=row.get("access_request_status"),
            decided_at=None, job_purge_due_at=None,
            version=row.get("report_download_version"),
        ),
        datetime.now(timezone.utc),
    )


async def closed_links(session: AsyncSession, job_id: uuid.UUID) -> set[uuid.UUID]:
    """The applications of one job whose report may not be read."""
    rows = (
        await session.execute(
            text(
                f"SELECT l.id, {CONSENT_COLUMNS} FROM job_candidate_links l "
                f"{CONSENT_JOIN.format(link='l')} WHERE l.job_id = :jid"
            ),
            {"jid": str(job_id)},
        )
    ).mappings().all()
    return {row["id"] for row in rows if row_sharing(row).read is not None}


async def load_facts(session: AsyncSession, link_id: uuid.UUID) -> AccessFacts:
    from app.services import audit, retention_consent

    info = (
        await session.execute(
            text(
                f"SELECT j.assessment_purge_due_at, {CONSENT_COLUMNS}, consent.consented_at, "
                "c.retain_assessment_consent, c.retain_video_consent "
                "FROM job_candidate_links l JOIN jobs j ON j.id = l.job_id "
                "LEFT JOIN candidates c ON c.id = l.candidate_id "
                f"{CONSENT_JOIN.format(link='l')} WHERE l.id = :lid"
            ),
            {"lid": str(link_id)},
        )
    ).one()
    video_consented = (
        await session.execute(
            text(
                "SELECT EXISTS (SELECT 1 FROM assessment_consents WHERE "
                "job_candidate_link_id = :lid AND report_download = :yes "
                "AND report_download_version = :video)"
            ),
            {"lid": str(link_id), "yes": CONSENTED, "video": VIDEO_VERSION},
        )
    ).scalar_one()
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
        report_download=info.report_download,
        request_status=info.access_request_status,
        decided_at=info.consented_at,
        job_purge_due_at=info.assessment_purge_due_at,
        downloaded=bool(downloaded),
        version=info.report_download_version,
        video_consented=bool(video_consented),
        keeps_report=retention_consent.assessment_download_allowed(info),
        keeps_video=retention_consent.video_download_allowed(info),
    )


async def load_sharing(session: AsyncSession, link_id: uuid.UUID) -> Sharing:
    return sharing(await load_facts(session, link_id), datetime.now(timezone.utc))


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
    EVERY consent of the application still standing is withdrawn, the one
    kept for earlier recordings (`video_consented`) included. An accepted
    employer request is withdrawn with it, so the employer may ask again.
    Recorded by Vivekium support on the candidate's request
    (`api/report_access.staff_withdraw`); the candidate has no route to it."""
    row = await _candidate_row(session, link_id, candidate_id)
    if row.report_download != CONSENTED and row.access_request_status != REQUEST_ACCEPTED:
        raise HTTPException(status_code=409, detail="There is no download consent to withdraw.")
    now = datetime.now(timezone.utc)
    await session.execute(
        text(
            "UPDATE assessment_consents SET report_download = :withdrawn, "
            "report_download_withdrawn_at = :now WHERE job_candidate_link_id = :lid "
            "AND candidate_id = :cid AND report_download = :consented"
        ),
        {
            "withdrawn": WITHDRAWN, "now": now, "lid": str(link_id),
            "cid": str(candidate_id), "consented": CONSENTED,
        },
    )
    row.report_download = WITHDRAWN
    row.report_download_withdrawn_at = now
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
