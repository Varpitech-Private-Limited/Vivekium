"""The mandatory assessment consent gate (dual-mode spec section 3).

Consent is a hard prerequisite for starting an assessment: the candidate must
not be able to begin until a consent row for THIS session exists (spec 3.1).
The gate asks the TABLE, never a stamp, and it runs in `start_conversation`
beside the proctoring gate.

ONE CONSENT SINCE 2026-09-24 (Appendix B section 1: one assessment mode). The
screen shows one agreement, `assessment_consent_text`, and beside it
`STATEMENTS`: what that one tick also records and the Terms it names do not
say (the session recording, and sharing the report and the video with the
hiring team, download included: W-96). Rows keep `assessment_mode =
'conversational'`, the one mode, so the column and its CHECK read every row
ever written.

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


#: What the assessment records: the proctored session, with sound.
SESSION_TEXT = "My camera and microphone record the session."
#: Who sees the result (W-96). Its version and digest are stamped on the row,
#: so the row names what was shown.
SHARING_TEXT = (
    "My report and the video of the session are shared with the hiring team "
    "for this job. They may view and download both, for this job only, and may "
    "not use them for another job or purpose within the organisation without "
    "my consent."
)
#: 1 covered downloading the report only; 2 covers the report and the video.
SHARING_VERSION = 2
#: Shown beside the one tick. A change here moves `assessment_consent_version`.
STATEMENTS: tuple[str, ...] = (SESSION_TEXT, SHARING_TEXT)

_ONE_TICK = "I agree to Vivekium's Terms of Service and Privacy Policy."
#: What an assessment still in progress may have been agreed under, by
#: `consent_version`: (text, statements). A candidate midway finishes the old
#: assessment under the words they accepted (W-91). Goes with the old engine.
_EARLIER_WORDINGS: dict[str, tuple[str, tuple[str, ...]]] = {
    "2026-12-11": (
        "Before you begin the assessment, please understand and agree to the "
        "following. Your camera and microphone record the whole session, audio "
        "and video, while you answer. The recording is compressed and stored "
        "securely, and only the hiring team for this role can view it. It is "
        "deleted when the job closes. If you choose to speak an answer, your speech is "
        "converted to text by an automated speech-to-text service (Amazon "
        "Transcribe); only the text is kept, and that text is your final answer. "
        "Vivekium collects what you submit during the assessment: your written "
        "and spoken answers, your responses to multiple-choice, fill-in-the-blank "
        "and coding questions, and session data such as timings and interaction "
        "records. Copying and pasting are blocked, and every attempt is recorded. "
        "Your answers are analyzed by AI as part of your evaluation and may be "
        "included in the report the hiring team receives about your candidacy. "
        "If you do not agree, you will not be able to take the assessment.",
        (),
    ),
    "2026-12-21": (_ONE_TICK, ()),
    "2026-12-21.2": (
        _ONE_TICK,
        (
            "My camera and microphone record the session, the employer can view the "
            "recording and my reports, and any answer I speak is turned into text.",
            "The employer may download my reports for this job only. They may not use "
            "them for another job or purpose within the organisation without my consent.",
        ),
    ),
}
#: Shown for a wording not held here, rather than words nobody agreed to.
_EARLIER_UNKNOWN = "You accepted the consent terms when you started this assessment."


logger = logging.getLogger(__name__)


#: The words beside the one tick (owner spec, 2026-12-24, section 9).
CHECKBOX_LABEL = (
    "I agree and consent to Vivekium's Terms of Service and Privacy Policy, and to "
    "the collection and AI analysis of my answers."
)


@dataclass(frozen=True)
class ConsentTerms:
    """What the consent screen shows, and the versions it binds."""

    assessment_mode: str
    text: str
    statements: tuple[str, ...]
    consent_version: str
    privacy_policy_version: str
    terms_version: str
    checkbox_label: str = CHECKBOX_LABEL


def terms_for() -> ConsentTerms:
    """The configured consent terms. ONE text since 2026-09-24: there is one
    assessment mode, so there is nothing to choose between. `assessment_mode`
    is still stamped, as `conversational`, because the consent row's CHECK and
    every row written before today carry it."""
    settings = get_settings()
    return ConsentTerms(
        assessment_mode=MODE_CONVERSATIONAL,
        text=settings.assessment_consent_text,
        statements=STATEMENTS,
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
    if consent.consent_version not in _EARLIER_WORDINGS:
        logger.error(
            "consent.wording_not_held version=%s conversation_id=%s",
            consent.consent_version, conversation.id,
        )
    text, statements = _EARLIER_WORDINGS.get(consent.consent_version, (_EARLIER_UNKNOWN, ()))
    return ConsentTerms(
        assessment_mode=consent.assessment_mode,
        text=text,
        statements=statements,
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

    Nothing NEW begins, the paper or its recording, under a consent that does
    not cover sharing (W-96). One already started goes on under the consent it
    was started with (W-91).
    """
    consent = await find_consent(session, conversation.id)
    if consent is None or (conversation.started_at is None and not covers_sharing(consent)):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail=CONSENT_REQUIRED_DETAIL
        )
    return consent


def covers_sharing(consent: AssessmentConsent | None) -> bool:
    """Whether the row is an agreement, still standing, to share the report and
    the video with the hiring team."""
    return (
        consent is not None
        and consent.report_download == report_access.CONSENTED
        and (consent.report_download_version or 0) >= SHARING_VERSION
    )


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
    screen states beside the tick that the hiring team may view and download
    the report and the session video (`STATEMENTS`), so the agreement records
    that consent on the same row; after that it changes only through
    `services/report_access` (the candidate's withdrawal, or the employer's
    request).

    Idempotent per conversation: accepting twice returns the original row,
    because the audit question is "did they consent, to which version, when",
    and the first acceptance is the answer. One exception, before the start
    only: a row that does not cover sharing (an earlier wording, or withdrawn
    since) takes the terms the candidate is agreeing to now.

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
        conversation.started_at is not None or covers_sharing(existing)
    ):
        return existing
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
    consent.report_download_digest = hashlib.sha256(SHARING_TEXT.encode("utf-8")).hexdigest()
    consent.report_download_withdrawn_at = None
    session.add(consent)
    await session.flush()
    return consent
