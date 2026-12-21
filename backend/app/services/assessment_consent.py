"""The mandatory assessment consent gate (dual-mode spec section 3).

Consent is a hard prerequisite for starting an assessment: the candidate must
not be able to begin until a consent row for THIS session exists (spec 3.1).
The gate asks the TABLE, never a stamp, and it runs in `start_conversation`
beside the proctoring gate.

ONE CONSENT SINCE 2026-09-24 (Appendix B section 1: one assessment mode). The
screen shows one agreement, `assessment_consent_text`, and beside it
`STATEMENTS`: what that one tick also records and the Terms it names do not
say (the session recording, the transcription of spoken answers, and the
employer's download for this job only). Rows keep `assessment_mode =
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


#: What the assessment records and who sees it, as the code does it: the
#: proctored session is recorded with sound (`services/proctoring`), the hiring
#: team may play it (`api/videos.py`), and a spoken answer is transcribed.
SESSION_TEXT = (
    "My camera and microphone record the session, the employer can view the "
    "recording and my reports, and any answer I speak is turned into text."
)
#: Shown beside the one tick. The second is the sentence whose version and
#: digest `report_access.record_tick` stamps, so the row names what was shown.
#: A change here moves `assessment_consent_version`.
STATEMENTS: tuple[str, ...] = (SESSION_TEXT, report_access.TICK_TEXT)


@dataclass(frozen=True)
class ConsentTerms:
    """What the consent screen shows, and the versions it binds."""

    assessment_mode: str
    text: str
    statements: tuple[str, ...]
    consent_version: str
    privacy_policy_version: str
    terms_version: str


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
    """
    consent = await find_consent(session, conversation.id)
    if consent is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail=CONSENT_REQUIRED_DETAIL
        )
    return consent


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
    screen states beside the tick that the employer may download this job's
    reports for this job only (`STATEMENTS`), so the agreement records the
    download consent as "Consented" on the same row; after that it changes only through
    `services/report_access` (the candidate's withdrawal, or the employer's
    request).

    Idempotent per conversation: accepting twice returns the original row,
    because the audit question is "did they consent, to which version, when",
    and the first acceptance is the answer.

    Only acceptance is recorded. A decline collects nothing and stores
    nothing; the caller simply does not start the assessment.

    The SERVER refuses an unticked agreement (a disabled button is a
    courtesy), BEFORE the idempotent shortcut.
    """
    if not agreed:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=AGREEMENT_REQUIRED_DETAIL,
        )
    existing = await find_consent(session, conversation.id)
    if existing is not None:
        return existing
    terms = terms_for()
    consent = AssessmentConsent(
        tenant_id=conversation.tenant_id,
        candidate_id=candidate_id,
        conversation_id=conversation.id,
        job_candidate_link_id=conversation.job_candidate_link_id,
        assessment_mode=terms.assessment_mode,
        consent_status="granted",
        consented_at=datetime.now(timezone.utc),
        consent_version=terms.consent_version,
        privacy_policy_version=terms.privacy_policy_version,
        terms_version=terms.terms_version,
    )
    report_access.record_tick(consent, consented=True)
    session.add(consent)
    await session.flush()
    return consent
