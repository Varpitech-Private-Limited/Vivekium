"""Client-side video access + candidate dashboard metadata layer.

Provenance: the 2026-09-05 Client Candidate Dashboard, Executive Profile &
Proctored Video Specification, sections 3-5 (dashboard columns), 15-19
(preview, secure access, download, audit) and 30-36 (integration).

WHAT THIS MODULE IS AND IS NOT
------------------------------
It is the DELIVERY and PRESENTATION layer over recordings stored before W-106
(no session is recorded since): the honest status words the client dashboard
renders, the availability decisions (preview, download) and the short-lived
presigned URLs the routes hand a browser. It runs nothing: no transcode, no S3
read on the dashboard path, no media byte ever passes through here. The stored
compressed object is H.264/AAC mp4, directly playable in a browser, so preview
is a presigned GET (S3 serves range requests natively).

It is NOT a scorer and imports none. Video access moves no grade, no weight
and no ranking; everything here is metadata words plus a bearer URL.

NAMING NOTE: this module is deliberately NOT named `video_access` --
`tests/test_dual_mode_assessment.py` allowlists importers of the
`app.services.video` package by name PREFIX, and a sibling module whose dotted
path started with `app.services.video` would flag every one of its own
importers. This module IS on that allowlist (it reads the lifecycle
constants); its importers are not, which is the point: the
dashboard reads words from here without touching the pipeline.

NEVER EXPOSED (spec section 13): the bucket name and the raw object keys.
`tests/test_video_access.py` sweeps the response schemas for both.
"""
from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.models.dual_mode import (
    MODE_CONVERSATIONAL,
    MODE_PAPER,
    MODE_VIDEO_INTERVIEW,
    VideoRecording,
)
from app.services import object_storage
from app.services.video import lifecycle

# ── Audit actions (spec section 19) ──────────────────────────────────────────
# Written through `services/audit.audit` inside the request transaction, so an
# access grant and its audit row are atomic. Metadata carries ids only: user,
# tenant, candidate, application, conversation, recording. Never the video
# contents, never a transcript excerpt.
VIDEO_PREVIEW_REQUESTED = "video_preview_requested"
VIDEO_DOWNLOAD_REQUESTED = "video_download_requested"

# ── No video for an AI interview (W-106) ─────────────────────────────────────
#: The composition marker of an AI interview. It records no video, and a
#: recording an assessment left on its conversation before a restart
#: (`assessment_conversation.restart`) is not this interview's video.
INTERVIEW_FORMAT = "ai_interview_v1"
#: The same rule for the raw-SQL readers, on a `video_recordings vr` alias.
RECORDING_BEFORE_INTERVIEW_SQL = (
    "NOT EXISTS (SELECT 1 FROM assessment_conversations vc "
    "WHERE vc.id = vr.conversation_id "
    f"AND vc.composition_json->>'format' = '{INTERVIEW_FORMAT}')"
)


# ── Assessment mode words (spec section 4.1) ─────────────────────────────────
#: No conversation row means no assessment has begun in either mode. Saying
#: "Conversational" for it would claim a session that never existed.
MODE_NOT_STARTED_LABEL = "Not started"

MODE_LABELS: dict[str, str] = {
    MODE_CONVERSATIONAL: "Conversational",
    MODE_VIDEO_INTERVIEW: "Video interview",
    MODE_PAPER: "Assessment paper",
}


def mode_label(mode: str | None) -> str:
    """Display word for an assessment session's mode. None (no session yet)
    reads as Not started rather than defaulting to either real mode."""
    if mode is None:
        return MODE_NOT_STARTED_LABEL
    return MODE_LABELS.get(mode, MODE_LABELS[MODE_CONVERSATIONAL])


# ── Report availability words (spec sections 4.2 / 4.3) ──────────────────────
REPORT_AVAILABLE = "Available"
REPORT_PROCESSING = "Processing"
REPORT_NOT_AVAILABLE = "Not available"

#: Why there is no V-HINT Analysis to open yet. Nothing to say once there is.
VHINT_STATUS_DETAIL: dict[str, str | None] = {
    REPORT_AVAILABLE: None,
    REPORT_PROCESSING: (
        "The assessment is finished. The V-HINT Analysis is being written."
    ),
    REPORT_NOT_AVAILABLE: "The candidate has not completed the assessment yet.",
}


def vhint_status(
    *, opens: bool, finished: bool, given_up: str | None = None
) -> tuple[str, str | None]:
    """V-HINT Analysis availability and, while there is none, why.

    `opens` and `given_up` come from `vhint.reading.standing`, the rule the
    report route itself reads. Processing means the assessment ended, however it
    ended, and the Analysis is still on its way; an unfinished assessment is not
    a report in flight, and neither is one nothing orders any more.
    """
    if not opens and given_up:
        return REPORT_NOT_AVAILABLE, given_up
    word = (
        REPORT_AVAILABLE if opens else REPORT_PROCESSING if finished else REPORT_NOT_AVAILABLE
    )
    return word, VHINT_STATUS_DETAIL[word]


def proctoring_status_word(
    *, has_proctoring_report: bool, has_proctoring_session: bool
) -> str:
    """Proctoring Report availability. Reuses the existing report presence
    (spec 4.3: do not recreate the proctoring intelligence); a session with no
    generated report yet is Processing, no session is Not available."""
    if has_proctoring_report:
        return REPORT_AVAILABLE
    if has_proctoring_session:
        return REPORT_PROCESSING
    return REPORT_NOT_AVAILABLE


# ── Video status words (spec sections 4.4 / 14) ──────────────────────────────
VIDEO_READY = "Ready"
VIDEO_PROCESSING = "Processing"
VIDEO_FAILED = "Failed"
VIDEO_NONE = "No recording"
#: There is a recording and no consent, standing now, to show it.
VIDEO_NOT_SHARED = "Not shared"

#: What each word means, in one client-facing sentence. Served with the word so
#: the dashboard never invents copy. No session is recorded since W-106, so
#: `VIDEO_NONE` is the answer for every new assessment, and a recording stored
#: before it that never finished processing will not finish now: it reads as
#: Failed. `VIDEO_PROCESSING` stays a word the delivery layer knows, for a
#: client that still shows it.
VIDEO_STATUS_DETAIL: dict[str, str] = {
    VIDEO_READY: "The assessment video is ready to preview.",
    VIDEO_PROCESSING: "The recording is still being processed. Check back shortly.",
    VIDEO_FAILED: "Processing this recording did not complete, so it cannot be played.",
    VIDEO_NONE: "No video was recorded for this assessment.",
}

#: Shown when the recording exists and its media has been deleted. Distinct
#: from "no video was recorded", because those are different facts and the
#: hiring team asking the question is asking which one it is.
VIDEO_DELETED_DETAIL = (
    "The recording for this assessment has been deleted under the platform's "
    "retention and deletion policy."
)


def video_status_detail(word: str, *, media_deleted: bool) -> str:
    """The sentence beside a video word. Deleted and never recorded are two
    different facts under the one word No recording."""
    if media_deleted:
        return VIDEO_DELETED_DETAIL
    return VIDEO_STATUS_DETAIL[word]


def video_status_word(status: str | None, *, media_deleted: bool = False) -> str:
    """Collapse the lifecycle machine into the four dashboard words.

    None (no recording row) is No recording; `ready` is Ready; anything else
    is Failed, because nothing processes a recording since W-106 and one not
    ready now never will be.

    DELETED MEDIA IS CHECKED FIRST and reads as No recording, whatever the
    lifecycle status says. The status is a record of what the PIPELINE did and
    it stays true; the question this word answers is "can I watch it", and
    once the objects are gone the honest answer to that is no. Every caller
    passes the flag from the row it already read, so a list surface and the
    access route cannot disagree about whether a video exists.
    """
    if media_deleted:
        return VIDEO_NONE
    if status is None:
        return VIDEO_NONE
    if status == lifecycle.READY:
        return VIDEO_READY
    return VIDEO_FAILED


def video_words(
    status: str | None, *, media_deleted: bool, withheld: str | None,
) -> tuple[str, str]:
    """The word and its sentence, for the tables and the route they open.
    `withheld` is why the recording may not be watched
    (`report_access.Sharing.watch`); with no recording there is nothing to withhold."""
    word = video_status_word(status, media_deleted=media_deleted)
    if withheld is not None and word != VIDEO_NONE:
        return VIDEO_NOT_SHARED, withheld
    return word, video_status_detail(word, media_deleted=media_deleted)


def is_servable(recording: VideoRecording | None) -> bool:
    """Whether a preview URL may be minted: the pipeline finished, the
    long-term object exists, it is the directly playable mp4, and the media
    has not since been DELETED.

    The deletion check is the half added with the retention lifecycle
    (2026-09-22). Without it a recording whose objects were erased would still
    read as Ready and mint a presigned URL onto a key that is gone, which the
    browser would render as a broken player rather than as the honest sentence
    the dashboard has for it.
    """
    return (
        recording is not None
        and recording.status == lifecycle.READY
        and bool(recording.s3_compressed_key)
        and recording.stored_format == "mp4"
        and recording.media_deleted_at is None
    )


def media_deleted(recording: VideoRecording | None) -> bool:
    """Whether this recording's stored media has been verifiably deleted."""
    return recording is not None and recording.media_deleted_at is not None


async def latest_recording(
    session: AsyncSession, link_id: uuid.UUID
) -> VideoRecording | None:
    """The most recent recording on an application: the one definition of
    "latest". None for an AI interview (`RECORDING_BEFORE_INTERVIEW_SQL`)."""
    from app.models.assessment import AssessmentConversation  # noqa: PLC0415

    return (
        await session.execute(
            select(VideoRecording)
            .join(
                AssessmentConversation,
                AssessmentConversation.id == VideoRecording.conversation_id,
            )
            .where(
                VideoRecording.job_candidate_link_id == link_id,
                AssessmentConversation.composition_json["format"].astext.is_distinct_from(
                    INTERVIEW_FORMAT
                ),
            )
            .order_by(VideoRecording.created_at.desc())
        )
    ).scalars().first()


async def latest_conversation_facts(
    session: AsyncSession, link_id: uuid.UUID
) -> tuple[str | None, str | None]:
    """(mode, status) of the newest assessment session on this application, or
    (None, None) when no session exists."""
    from app.models.assessment import AssessmentConversation

    row = (
        await session.execute(
            select(AssessmentConversation.mode, AssessmentConversation.status)
            .where(AssessmentConversation.job_candidate_link_id == link_id)
            .order_by(AssessmentConversation.created_at.desc())
            .limit(1)
        )
    ).first()
    if row is None:
        return None, None
    return row[0], row[1]


# ── Who may reach a recording (Vivekium release, 2026-09-24) ─────────────────


async def require_hiring_team(session: AsyncSession, user: Any, job_id: uuid.UUID) -> None:
    """A recording is viewable only by the job's HIRING TEAM.

    `rbac.authorize` over the job's resource facts: tenant and reach (404
    outside either), the ceiling, and `view_detailed_analysis` on this job.

    The ONE definition, called by every recruiter-facing recording route
    (`api/videos.py`).
    """
    from app.services import capabilities as caps  # noqa: PLC0415
    from app.services import rbac  # noqa: PLC0415

    resource = await rbac.load_job_resource(session, job_id)
    if resource is None:
        from fastapi import HTTPException  # noqa: PLC0415

        raise HTTPException(status_code=404, detail="Not found")
    principal = rbac.Principal(
        user_id=user.user_id, tenant_id=user.tenant_id, role=user.role
    )
    decision = await rbac.authorize(
        session, principal, caps.VIEW_DETAILED_ANALYSIS, resource
    )
    rbac.raise_for(decision, caps.VIEW_DETAILED_ANALYSIS)


# ── Delivery (spec sections 15, 16, 18) ──────────────────────────────────────


def preview_url(recording: VideoRecording) -> tuple[str, int]:
    """A short-lived streaming URL for the browser's own video player.

    Inline, no disposition. The player fetches the whole file once and plays
    its own copy, so the address needs minutes and not the length of the
    session: a withdrawal must take effect (W-96). Returns (url, ttl_seconds).
    """
    ttl = get_settings().video_preview_url_ttl_seconds
    return (
        object_storage.presigned_get_url(recording.s3_compressed_key, ttl_seconds=ttl),
        ttl,
    )


def download_url(recording: VideoRecording) -> tuple[str, int, str]:
    """A short-lived attachment URL. The filename is IDS ONLY, matching the
    object-key rule (spec section 9: no candidate PII in names). Returns
    (url, ttl_seconds, filename). The consent gate is the CALLER's job --
    this function only builds delivery for an already-authorized request."""
    ttl = get_settings().video_download_url_ttl_seconds
    filename = f"assessment-video-{recording.id}.mp4"
    return (
        object_storage.presigned_get_url(
            recording.s3_compressed_key, ttl_seconds=ttl, filename=filename
        ),
        ttl,
        filename,
    )


def audit_metadata(
    recording: VideoRecording, link_id: uuid.UUID
) -> dict[str, Any]:
    """The id-only metadata block every video audit row carries (spec 19)."""
    return {
        "job_candidate_link_id": str(link_id),
        "candidate_id": str(recording.candidate_id),
        "conversation_id": str(recording.conversation_id),
        "recording_id": str(recording.id),
    }


# ── The stage a reviewer reads (G, 2026-11) ───────────────────────────────────
# The finer answer under the dashboard word, from rows only (no S3 call).
# Nothing processes a recording since W-106, so a stored recording is ready,
# failed, or stalled for good; `missing` is no recording or deleted media.

STAGE_READY = "ready"
STAGE_MISSING = "missing"
STAGE_FAILED = "failed"
STAGE_STALLED = "stalled"

STAGE_DETAIL: dict[str, str] = {
    STAGE_READY: "The assessment video is ready to preview.",
    STAGE_FAILED: (
        "Processing this recording did not complete, so it cannot be played. "
        "If you need it, contact support with the application reference."
    ),
    STAGE_STALLED: (
        "Processing this recording stopped before it finished and will not "
        "resume, so it cannot be played."
    ),
}


def video_stage(recording: VideoRecording | None) -> tuple[str, datetime | None]:
    """(stage, last_reported_at) for one recording."""
    if recording is None or media_deleted(recording):
        return STAGE_MISSING, None
    if recording.status == lifecycle.READY:
        return STAGE_READY, recording.processed_at or recording.stored_at
    if recording.status in lifecycle.FAILURE_STATUSES:
        return STAGE_FAILED, None
    return STAGE_STALLED, recording.processing_started_at or recording.ended_at or recording.created_at
