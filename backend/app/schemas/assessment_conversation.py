"""The candidate's side of the interview: invitation, consent, readiness, turns.

The contract of `docs/architecture/AI_INTERVIEW_DESIGN.md` section 5.
`AnswerBehaviourIn` stays in `schemas/assessments.py` because proctoring reads
it too.

NO NUMBER ABOUT THE CANDIDATE CROSSES HERE. What does cross is the position
(question N of M) and the clock: a deadline, the server's own time and what is
left, so the countdown the candidate reads is the server's. A clock is not a
score. No label, grade or rubric crosses.
"""
from __future__ import annotations

import uuid
from datetime import datetime
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, computed_field, model_validator

from app.schemas.assessments import AnswerBehaviourIn
from app.services.assessment_formats import types as question_types


# ── The assessment invitation link (2026-08-11) ──────────────────────────────


class InvitationResolveOut(BaseModel):
    """What the invitation landing page needs to decide where to send someone.

    ONE response shape covers the whole flow -- signed out, signed in as the
    wrong person, expired, already submitted, ready -- because the page's job
    is to branch, and a branch is far harder to get wrong when the states are
    an enum in one payload than when they are spread across status codes.

    `state` is the branch. Everything else is context for the copy.
    """

    #: One of:
    #:   needs_auth        the link is good, nobody is signed in
    #:   wrong_account     signed in, but not as the invited candidate
    #:   ready             go to the assessment
    #:   in_progress       partly answered, same destination, different copy
    #:   completed         already submitted; the report is the destination
    #:   not_invited       the recruiter has not invited this application
    #:   expired           the signed link is past its lifetime
    #:   window_closed     the 30 + 5 day posting window has ended
    #:   invalid           not one of our links
    #:   gone              the application no longer exists
    #:   replaced          the hiring team corrected the email address after
    #:                     this link was sent; no job or company is named
    state: str
    #: Where to send the browser once the state allows it. Always a path on
    #: this site, never an absolute URL: an open redirect in an emailed link is
    #: exactly the thing a phisher would want from this endpoint.
    redirect_to: str | None = None
    #: The invited address in full. Only populated for `needs_auth`: the login
    #: page fills it in, and Create your account locks it.
    invited_email: str | None = None
    #: Masked, e.g. `as***@example.com`. Only populated for `wrong_account`, so
    #: the candidate can tell which of their addresses was invited.
    invited_email_masked: str | None = None
    #: The email currently signed in, unmasked -- the caller already knows it.
    signed_in_email: str | None = None
    job_title: str | None = None
    company_name: str | None = None
    #: Human-readable, already resolved server-side. The page renders this
    #: rather than mapping the state to copy itself, so the email, the API and
    #: the page cannot describe the same situation three different ways.
    message: str


# ── Consent: one text, one mode (2026-09-24) ─────────────────────────────────


class ConsentTermsOut(BaseModel):
    """The consent screen, exactly as configured (spec 3.2, 3.3).

    The versions travel with the text, and the page sends back the ones it
    showed: an acceptance of other words is refused. The row written re-reads
    the settings and never copies these echoes.
    """

    text: str
    #: The terms one statement each, in the order of `text`.
    statements: list[str]
    #: The words of the one tick under the terms.
    checkbox_label: str
    #: The separate voice tick (owner, 2026-12-30), never ticked in advance.
    voice_checkbox_label: str
    voice_version: int | None
    consent_version: str
    privacy_policy_version: str
    terms_version: str


#: The same limits `services/vhint/join_stay` holds, refused here first.
JOIN_STAY_EXPLAIN_MAX_CHARS = 400
JOIN_STAY_MAX_CHOICES = 3


class JoinStayChoiceIn(BaseModel):
    """A choice (one to three of the options given) and one short explanation,
    or a stored skip."""

    model_config = ConfigDict(extra="forbid")

    choices: list[Annotated[str, Field(max_length=80)]] | None = Field(
        default=None, max_length=JOIN_STAY_MAX_CHOICES
    )
    explanation: str | None = Field(default=None, max_length=JOIN_STAY_EXPLAIN_MAX_CHARS)
    skipped: bool | None = None


class JoinStayAnswerIn(BaseModel):
    """One Join and Stay answer (build document section 6). `answer` null is a skip."""

    model_config = ConfigDict(extra="forbid")

    key: str = Field(max_length=40)
    answer: JoinStayChoiceIn | None = None


class AssessmentConsentIn(BaseModel):
    """The one tick: agreement to the Terms of Service, the Privacy Policy and
    the statements shown beside it.
    The server refuses `agreed: false`. `voice_agreed` is the separate voice
    tick; without it the candidate types. `consent_version` and `voice_version`
    are the words the page showed (`assessment_consent.record_consent`)."""

    model_config = ConfigDict(extra="forbid")

    agreed: bool = False
    voice_agreed: bool = False
    consent_version: str | None = Field(default=None, max_length=40)
    voice_version: int | None = None


class ConsentStateOut(BaseModel):
    """Whether this session's consent exists, and the terms it is given under."""

    consented: bool
    consent: ConsentTermsOut


# ── Readiness and the interview ──────────────────────────────────────────────


class ReadinessOut(BaseModel):
    """How far the interview has got, and what to say about it."""

    state: Literal[
        "preparing", "waiting_projects", "waiting_company", "ready", "in_progress",
        "finished", "failed",
    ]
    message: str | None = None


class InterviewMessageOut(BaseModel):
    speaker: Literal["ai", "candidate"]
    kind: Literal["question", "follow_up", "redirect", "warning", "answer", "notice"]
    text: str
    #: Invented code to read (never to write), on a code reading question. The
    #: screen shows it so that it cannot be copied.
    code: str | None = None


class CoverageProgressOut(BaseModel):
    """One line of the candidate's progress, as "Must-have needs: 3 of 5
    covered". A label, never a topic."""

    label: str
    covered: int
    total: int


class TurnTimingOut(BaseModel):
    """Seconds to think and to answer (`type`) for the turn on screen."""

    think: int
    type: int

    @computed_field  # type: ignore[prop-decorator]
    @property
    def speak(self) -> int:
        """Read only by a page opened before the 2027-01-01 deploy; kept until
        none is mid-interview (docs/operations/VOICE_RELEASE_2_REMOVAL.md).
        One window: speaking has the time typing has."""
        return self.type


class InterviewClockOut(BaseModel):
    """The one 90 minute clock as the server keeps it. `server_now` lets the
    countdown correct for a browser whose clock is wrong."""

    deadline_at: datetime | None
    server_now: datetime
    remaining_seconds: int
    paused: bool
    pause_reason: Literal["generation", "warning"] | None = None


class InterviewOut(BaseModel):
    conversation_id: uuid.UUID
    status: Literal["active", "completed", "terminated"]
    #: How many questions have been asked so far, this one included. There is
    #: no fixed number of questions.
    question_number: int
    #: The part being worked on, as "Must-have needs: 3 of 5 covered".
    progress_label: str
    coverage_progress: list[CoverageProgressOut] = []
    turn_timing: TurnTimingOut | None = None
    #: The question on screen waits for Ready; its words are hidden until then.
    awaiting_ready: bool = False
    #: The connection was lost: a new one-time code sent to the candidate's
    #: email must be entered before the interview carries on.
    resume_code_required: bool = False
    #: Seconds since Ready on this turn, without the pauses that stop the clock.
    turn_elapsed_seconds: int = 0
    turn_seq: int
    turn_kind: Literal["main", "follow_up", "redirect"]
    #: The next question is being prepared; poll `start` every 3 seconds.
    waiting: bool
    messages: list[InterviewMessageOut]
    #: The unsent answer saved for the prompt on screen.
    draft: str | None = None
    clock: InterviewClockOut
    #: Voice is on and the candidate agreed to it.
    voice_input_available: bool
    #: Skill names the browser's speech service is told to expect. Empty when
    #: voice is not available.
    voice_terms: list[str] = []
    #: Plain language, when `status` is terminated. Never a reason code.
    termination_message: str | None = None


class InterviewAnswerIn(BaseModel):
    """One answer, naming the turn it answers.

    `turn_seq` is the prompt the candidate was shown. Any other number is a
    stale or replayed request and is refused with nothing written. Nothing
    here says how the words were made: spoken and typed answers are one.
    `extra="forbid"` makes an unknown field a 422, not a value ignored, except
    `input`, which a page opened before the 2027-01-01 deploy still sends.
    """

    model_config = ConfigDict(extra="forbid")

    turn_seq: int = Field(ge=1)
    answer: str = Field(max_length=question_types.MAX_TEXT_ANSWER_CHARS)
    behaviour: AnswerBehaviourIn | None = None

    @model_validator(mode="before")
    @classmethod
    def _ignore_the_old_input(cls, data: Any) -> Any:
        if isinstance(data, dict) and "input" in data:
            return {key: value for key, value in data.items() if key != "input"}
        return data


class VoiceFailureIn(BaseModel):
    """The browser's speech service failed: its own error code and which
    browser, nothing else. Never text, never audio."""

    model_config = ConfigDict(extra="forbid")

    code: Literal[
        "not-allowed", "service-not-allowed", "audio-capture", "network",
        "language-not-supported", "no-speech", "aborted", "unsupported", "start-failed",
    ]
    browser: Literal["chrome", "safari"]


class ReadyIn(BaseModel):
    """Ready on the turn on screen: the question opens and its time starts."""

    model_config = ConfigDict(extra="forbid")

    turn_seq: int = Field(ge=1)


class DraftIn(BaseModel):
    """The candidate's unsent answer, saved every few seconds so a reload
    restores it. Never submitted for them."""

    model_config = ConfigDict(extra="forbid")

    turn_seq: int = Field(ge=1)
    answer: str = Field(default="", max_length=question_types.MAX_TEXT_ANSWER_CHARS)
