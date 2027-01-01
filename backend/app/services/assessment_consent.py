"""The mandatory assessment consent gate (dual-mode spec section 3).

Consent is a hard prerequisite for starting an assessment: the candidate must
not be able to begin until a consent row for THIS session exists (spec 3.1).
The gate asks the TABLE, never a stamp, and it runs in `start_conversation`
beside the proctoring gate.

ONE CONSENT SINCE 2026-09-24 (Appendix B section 1: one assessment mode). The
start screen (Final Build Document section 5) shows `assessment_consent_text`
and under it one tick, `CHECKBOX_LABEL`. The text says the answers are used
only for this job and only by this employer (`SHARING_TEXT`).

THE VOICE CONSENT IS ITS OWN TICK (owner, 2026-12-30), never ticked in
advance: the words of `consent_catalog.ASSESSMENT_AUDIO_KEY`. Ticked, it is
recorded in the consent catalogue with its version and verbatim words, stamped
with the moment of this assessment's consent, so `voice_agreed` can tell it
from the same tick given for another job. Not ticked, the candidate types: the
mic is not offered. No video is recorded (owner, 2026-12-28).

A NEW WORDING IS A NEW AGREEMENT. A candidate who agreed to earlier words and
has not started is asked again (`is_current`). One in the middle of an
interview is never stopped: it goes on under the consent it was started with,
and, as nobody showed them the new words about the voice, they type the rest
(`voice_agreed`). Rows keep `assessment_mode = 'conversational'`,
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
from app.services import consent_catalog, report_access

CONSENT_REQUIRED_DETAIL = (
    "Before this assessment can begin you need to review and accept the "
    "consent terms. Please go back to the consent step and accept them."
)

AGREEMENT_REQUIRED_DETAIL = (
    "Please tick the box to agree to the Terms of Service and Privacy Policy "
    "before you begin."
)

#: The words on the candidate's screen are not the ones in force: nothing is
#: recorded, and the page loads them again. The sentence also serves a page
#: opened before the page could do that by itself.
CONSENT_CHANGED_DETAIL = {
    "code": "consent_changed",
    "message": "These terms have changed. Please reload this page, read them again and tick the box.",
}


#: The one tick under the start screen (Final Build Document section 5). Exactly this.
CHECKBOX_LABEL = "I agree, and the answers will be my own."
#: The voice tick, the catalogue's words (owner, 2026-12-30).
VOICE_CHECKBOX_LABEL = consent_catalog.ITEMS_BY_KEY[consent_catalog.ASSESSMENT_AUDIO_KEY].text
#: Who sees the result (W-96, W-106): the start screen line that the row's
#: sharing version and digest record.
SHARING_TEXT = "Your answers will be used only for this job and only by this employer."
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
    #: The separate voice tick, never ticked in advance.
    voice_checkbox_label: str
    #: The version of the voice tick's words; None when it is not shown.
    voice_version: int | None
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
        voice_checkbox_label=VOICE_CHECKBOX_LABEL,
        voice_version=consent_catalog.ITEMS_BY_KEY[consent_catalog.ASSESSMENT_AUDIO_KEY].version,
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
    # An interview that was running when the wording changed (2027-01-01).
    logger.warning(
        "consent.wording_not_held version=%s conversation_id=%s",
        consent.consent_version, conversation.id,
    )
    return ConsentTerms(
        assessment_mode=consent.assessment_mode,
        text=_EARLIER_UNKNOWN,
        statements=(),
        checkbox_label="",
        voice_checkbox_label="",
        voice_version=None,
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


async def record_consent(
    session: AsyncSession,
    conversation: AssessmentConversation,
    *,
    candidate_id: uuid.UUID,
    agreed: bool,
    voice_agreed: bool = False,
    consent_version: str | None = None,
    voice_version: int | None = None,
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
    candidate is agreeing to now. One row per conversation. The voice tick,
    when given, is recorded in the consent catalogue in the same transaction,
    stamped with the same moment (`voice_agreed`); only the first acceptance
    carries it, as the screen is shown once.

    THE TICK IS FOR THE WORDS ON THE SCREEN. The page sends back the version it
    showed, and with the voice tick that tick's version. A missing or different
    one is a 409 (`CONSENT_CHANGED_DETAIL`) and nothing is recorded. A consent
    already in force, or an interview already started, returns before that.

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
    terms = terms_for()
    if consent_version != terms.consent_version or (voice_agreed and voice_version != terms.voice_version):
        logger.info(
            "consent.words_changed conversation_id=%s shown=%s voice_shown=%s",
            conversation.id, consent_version, voice_version,
        )
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=CONSENT_CHANGED_DETAIL)
    consent = existing or AssessmentConsent(
        tenant_id=conversation.tenant_id,
        candidate_id=candidate_id,
        conversation_id=conversation.id,
        job_candidate_link_id=conversation.job_candidate_link_id,
        assessment_mode=terms.assessment_mode,
        consent_status="granted",
    )
    now = datetime.now(timezone.utc)
    consent.consented_at = now
    consent.consent_version = terms.consent_version
    consent.privacy_policy_version = terms.privacy_policy_version
    consent.terms_version = terms.terms_version
    consent.report_download = report_access.CONSENTED
    consent.report_download_version = SHARING_VERSION
    consent.report_download_digest = hashlib.sha256(terms.text.encode("utf-8")).hexdigest()
    consent.report_download_withdrawn_at = None
    session.add(consent)
    if voice_agreed:
        await consent_catalog.record_items(
            session, candidate_id=candidate_id, keys=(consent_catalog.ASSESSMENT_AUDIO_KEY,),
            source=consent_catalog.SOURCE_ASSESSMENT, now=now,
        )
    await session.flush()
    return consent


#: The voice words that named the two speech services' use of the audio. Only
#: a page opened under them may use the old stream routes (until release 2).
SERVER_SPEECH_VERSION = 2


async def voice_agreed(
    session: AsyncSession, conversation: AssessmentConversation, *, version: int | None = None,
) -> bool:
    """Whether the candidate ticked the voice consent for THIS assessment in
    the words in force now (or those of `version`) and it still stands.
    Without it the mic is not offered; the candidate types."""
    consent = await find_consent(session, conversation.id)
    return consent is not None and await consent_catalog.accepted_at(
        session, consent.candidate_id, consent_catalog.ASSESSMENT_AUDIO_KEY, consent.consented_at,
        version=version or consent_catalog.ITEMS_BY_KEY[consent_catalog.ASSESSMENT_AUDIO_KEY].version,
    )
