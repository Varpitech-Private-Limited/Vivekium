"""The mandatory assessment consent gate (dual-mode spec section 3).

Consent is a hard prerequisite for starting an assessment: the candidate must
not be able to begin until a consent row for THIS session exists (spec 3.1).
The gate asks the TABLE, never a stamp, and it runs in `start_conversation`
beside the proctoring gate.

ONE CONSENT SINCE 2026-09-24 (Appendix B section 1: one assessment mode). The
screen shows the full assessment terms of the AI interview,
`assessment_consent_text`, one statement on each line, in a scrolling box,
and under it one tick, `CHECKBOX_LABEL` (W-106). The terms say that no video
is taken and that the hiring team may view and download the report and the
transcript (`SHARING_TEXT`). Rows keep `assessment_mode = 'conversational'`,
the one mode, so the column and its CHECK read every row ever written.
Withdrawal is through Vivekium support, as the terms say; there is no withdraw
control in the candidate interface.

THIS IS NOT THE PROCTORING CONSENT. The proctoring consent screen covers
monitoring; this consent covers what the assessment itself collects and
stores. They are two agreements about two data sets.

The wording is CONFIGURABLE (spec 3.2) and the version identifiers are stamped
onto every row (spec 3.4), so what a candidate agreed to is a stored fact
rather than whatever the settings say today.
"""
from __future__ import annotations

import hashlib
import logging
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.models.assessment import AssessmentConversation
from app.models.dual_mode import MODE_CONVERSATIONAL, AssessmentConsent
from app.services import report_access

CONSENT_REQUIRED_DETAIL = (
    "Before this assessment can begin you need to review and accept the "
    "consent terms. Please go back to the consent step and accept them."
)

AGREEMENT_REQUIRED_DETAIL = (
    "Please tick the box to agree to the Terms of Service and Privacy Policy "
    "before you begin."
)


#: The one tick under the terms box (W-106, owner spec section 9). Exactly this.
CHECKBOX_LABEL = (
    "I agree and consent to Vivekium's Terms of Service and Privacy Policy, and to "
    "the collection and AI analysis of my answers."
)
#: Who sees the result (W-96, W-106): the terms line that the row's sharing
#: version and digest record. No video is taken in an AI interview.
SHARING_TEXT = "The hiring team for this job may view and download your report and transcript."
#: 1 covered downloading the report only; 2 the report and the session video;
#: 3 the report and the interview transcript (the AI interview, no video).
SHARING_VERSION = 3
#: Shown when an assessment was started under a consent version whose words
#: are no longer configured, rather than words nobody agreed to.
_EARLIER_UNKNOWN = "You accepted the consent terms when you started this assessment."


logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class ConsentTerms:
    """What the consent screen shows, and the versions it binds."""

    assessment_mode: str
    text: str
    #: The terms one statement each, in the order of `text`.
    statements: tuple[str, ...]
    checkbox_label: str
    consent_version: str
    privacy_policy_version: str
    terms_version: str


def terms_for() -> ConsentTerms:
    """The configured consent terms. ONE text since 2026-09-24: there is one
    assessment mode, so there is nothing to choose between. `assessment_mode`
    is still stamped, as `conversational`, because the consent row's CHECK and
    every row written before today carry it."""
    settings = get_settings()
    text = settings.assessment_consent_text
    return ConsentTerms(
        assessment_mode=MODE_CONVERSATIONAL,
        text=text,
        statements=tuple(line.strip() for line in text.splitlines() if line.strip()),
        checkbox_label=CHECKBOX_LABEL,
        consent_version=settings.assessment_consent_version,
        privacy_policy_version=settings.assessment_privacy_policy_version,
        terms_version=settings.assessment_terms_version,
    )


def shown_terms(
    conversation: AssessmentConversation, consent: AssessmentConsent | None
) -> ConsentTerms:
    """The terms this candidate's screen shows: the current ones before the
    start, and after it the ones the assessment was started under."""
    current = terms_for()
    if (
        conversation.started_at is None
        or consent is None
        or consent.consent_version == current.consent_version
    ):
        return current
    # A restarted assessment (`restart.reset_if_older`) has no start, so only
    # a future version bump in the middle of an interview reaches here.
    logger.error(
        "consent.wording_not_held version=%s conversation_id=%s",
        consent.consent_version, conversation.id,
    )
    return ConsentTerms(
        assessment_mode=consent.assessment_mode,
        text=_EARLIER_UNKNOWN,
        statements=(),
        checkbox_label="",
        consent_version=consent.consent_version,
        privacy_policy_version=consent.privacy_policy_version,
        terms_version=consent.terms_version,
    )


async def find_consent(
    session: AsyncSession, conversation_id: uuid.UUID
) -> AssessmentConsent | None:
    """The consent row this session runs under, in the one mode."""
    return (
        await session.execute(
            select(AssessmentConsent).where(
                AssessmentConsent.conversation_id == conversation_id,
                AssessmentConsent.assessment_mode == MODE_CONVERSATIONAL,
            )
        )
    ).scalars().first()


async def require_consent(
    session: AsyncSession, conversation: AssessmentConversation
) -> AssessmentConsent:
    """The consent row this conversation runs under, or a 409.

    409 rather than 403, for the same reason the proctoring gate answers 409:
    the candidate is who they say they are and is allowed to be here; what is
    missing is a step of the flow, and the detail names it.

    Nothing NEW begins under a consent that is not the CURRENT one
    (`is_current`): an assessment restarted in the AI interview format has no
    start, so the tick given for the old format is asked again. One already
    started goes on under the consent it was started with.
    """
    consent = await find_consent(session, conversation.id)
    if consent is None or (conversation.started_at is None and not is_current(consent)):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail=CONSENT_REQUIRED_DETAIL
        )
    return consent


def covers_sharing(consent: AssessmentConsent | None) -> bool:
    """Whether the row is an agreement, still standing, to share the report and
    the transcript with the hiring team."""
    return (
        consent is not None
        and consent.report_download == report_access.CONSENTED
        and (consent.report_download_version or 0) >= SHARING_VERSION
    )


def is_current(consent: AssessmentConsent | None) -> bool:
    """Whether the row is the tick on the terms configured NOW, still standing.
    What an assessment that has not started needs."""
    return (
        covers_sharing(consent)
        and consent is not None
        and consent.consent_version == get_settings().assessment_consent_version
    )


def holds_video(consent: AssessmentConsent) -> bool:
    """A standing consent on the text that names the video
    (`report_access.VIDEO_VERSION`): kept for the recordings made under it."""
    return (
        consent.report_download == report_access.CONSENTED
        and consent.report_download_version == report_access.VIDEO_VERSION
    )


async def keep_video_consent(session: AsyncSession, conversation_id: uuid.UUID) -> None:
    """Detach a standing video consent from its conversation, as `record_consent`
    does: the session it covered is gone, and the recordings keep it."""
    for consent in (
        await session.execute(select(AssessmentConsent).where(AssessmentConsent.conversation_id == conversation_id))
    ).scalars():
        if holds_video(consent):
            consent.conversation_id = None
    await session.flush()


async def record_consent(
    session: AsyncSession,
    conversation: AssessmentConversation,
    *,
    candidate_id: uuid.UUID,
    agreed: bool,
) -> AssessmentConsent:
    """Record the candidate's acceptance of the CURRENT terms.

    ONE TICK SINCE 2026-12-21 (owner, walkthrough line 1246). The single
    agreement to the Terms of Service and Privacy Policy is the whole consent:
    the per-item Stage B list and the separate download tick are gone. The
    terms state that the hiring team may view and download the report and the
    transcript (`SHARING_TEXT`), so the agreement records that consent on the
    same row; after that it changes only through `services/report_access` (the
    employer's request) or through Vivekium support.

    Idempotent per conversation: accepting twice returns the original row,
    because the audit question is "did they consent, to which version, when",
    and the first acceptance is the answer. One exception, before the start
    only: a row that is not the current consent (`is_current`: an earlier
    version, such as the tick of an assessment restarted in the AI interview
    format, or one withdrawn since) is updated in place to the terms the
    candidate is agreeing to now. One row per conversation, with one
    exception: a standing consent on the text that names the video
    (`report_access.VIDEO_VERSION`) is kept for the recordings made under it,
    detached from the conversation (the session it covered is gone), and the
    new consent is a new row.

    Only acceptance is recorded. A decline collects nothing and stores
    nothing; the caller simply does not start the assessment.

    The SERVER refuses an unticked agreement (a disabled button is a
    courtesy), BEFORE the idempotent shortcut.
    """
    if not agreed:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=AGREEMENT_REQUIRED_DETAIL,
        )
    existing = await find_consent(session, conversation.id)
    if existing is not None and (
        conversation.started_at is not None or is_current(existing)
    ):
        return existing
    if existing is not None and holds_video(existing):
        await keep_video_consent(session, conversation.id)
        existing = None
    terms = terms_for()
    consent = existing or AssessmentConsent(
        tenant_id=conversation.tenant_id,
        candidate_id=candidate_id,
        conversation_id=conversation.id,
        job_candidate_link_id=conversation.job_candidate_link_id,
        assessment_mode=terms.assessment_mode,
        consent_status="granted",
    )
    consent.consented_at = datetime.now(timezone.utc)
    consent.consent_version = terms.consent_version
    consent.privacy_policy_version = terms.privacy_policy_version
    consent.terms_version = terms.terms_version
    consent.report_download = report_access.CONSENTED
    consent.report_download_version = SHARING_VERSION
    consent.report_download_digest = hashlib.sha256(terms.text.encode("utf-8")).hexdigest()
    consent.report_download_withdrawn_at = None
    session.add(consent)
    await session.flush()
    return consent
