"""Proctoring API shapes (proctoring-spec-doc.md sections 5, 7, 8, 9).

THE CANDIDATE SIDE IS EVENTS ONLY. `EventIn` carries an identifier, a time, a
duration, a confidence and a small metadata object. There is no field for a
frame, an image, a descriptor of anything but a face at session creation, or
any text a candidate typed: keystroke capture arrives as timing offsets on the
answer itself (`schemas/assessments.AnswerBehaviourIn`), never as characters.

THE RECRUITER SIDE IS WORDS ONLY. `ProctoringReportOut` has no numeric field
at any path, because it travels inside the delivered PRISM payload under
`schemas/reports.NumberFreeDelivery`, and because the specification's own
language rule (section 7.1) forbids counts, timings and confidences in the
recruiter's view. Counts are spelled out; durations are approximate.
"""
from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.services.proctoring import catalog

__all__ = [
    "DeviceContextIn",
    "SystemCheckIn",
    "SessionCreateIn",
    "SessionOut",
    "ProctoringConfigOut",
    "PauseOut",
    "WarningAckOut",
    "EventIn",
    "EventBatchIn",
    "WarningOut",
    "TerminationOut",
    "IngestOut",
    "MonitoringStateIn",
    "HeartbeatIn",
    "HeartbeatOut",
    "ProctoringFindingsOut",
    "ActivityLogRowOut",
    "ProctoringReportOut",
]

#: The most metadata one event may carry. Aggregates and labels, never media.
MAX_METADATA_BYTES = 2_000


class DeviceContextIn(BaseModel):
    """Browser, OS, screen count, camera resolution: context for interpreting
    session quality, never identity."""

    model_config = ConfigDict(extra="forbid")

    user_agent: str = Field(default="", max_length=400)
    platform: str = Field(default="", max_length=100)
    screen_count: int | None = Field(default=None, ge=1, le=16)
    screen_width: int | None = Field(default=None, ge=1, le=20_000)
    screen_height: int | None = Field(default=None, ge=1, le=20_000)
    camera_width: int | None = Field(default=None, ge=1, le=10_000)
    camera_height: int | None = Field(default=None, ge=1, le=10_000)
    hardware_concurrency: int | None = Field(default=None, ge=1, le=256)


class SystemCheckIn(BaseModel):
    """The pre-start checks, each pass or fail. The server refuses to create a
    session unless every one passed."""

    model_config = ConfigDict(extra="forbid")

    camera: bool
    microphone: bool
    browser_supported: bool
    fullscreen_supported: bool

    @property
    def all_passed(self) -> bool:
        return all(
            (self.camera, self.microphone, self.browser_supported, self.fullscreen_supported)
        )


class SessionCreateIn(BaseModel):
    """POST /proctoring/links/{link_id}/session."""

    model_config = ConfigDict(extra="forbid")

    #: Must be literally true. The consent screen's "I understand and agree".
    consent: bool
    device_context: DeviceContextIn
    system_check: SystemCheckIn
    @field_validator("consent")
    @classmethod
    def _consent_is_explicit(cls, value: bool) -> bool:
        if value is not True:
            raise ValueError("consent must be given explicitly")
        return value


class PauseOut(BaseModel):
    """The device pause, as the candidate's screen shows it.

    While `paused` the assessment waits: answering is refused, the clock is
    stopped, and `message` says which device to fix and by when. The two
    counts are operational (how many of the allowed pauses are used), the same
    kind of figure as the warning counter beside them; no assessment number
    travels here.
    """

    paused: bool
    message: str | None = None
    grace_deadline_at: datetime | None = None
    pauses_used: int
    max_pauses: int


class HoldOut(BaseModel):
    """The exam is held for the recruiter's decision (P-33). Words only: what
    happened, that the clock is stopped, and that the candidate may close the
    page and come back. Present while held; absent otherwise."""

    message: str


class HeldAssessmentOut(BaseModel):
    """One assessment of a job waiting for the recruiter's decision."""

    link_id: uuid.UUID
    candidate_name: str | None
    held_since: datetime


class DecisionIn(BaseModel):
    """POST /proctoring/links/{link_id}/decision: the recruiter's choice on a
    held exam."""

    model_config = ConfigDict(extra="forbid")

    decision: Literal["continue", "stop"]


class DecisionOut(BaseModel):
    """What the decision did, in words."""

    decision: str
    message: str


class WarningAckOut(BaseModel):
    """POST /proctoring/sessions/{id}/warnings/ack. `resumed` is true when a
    warning pause was open and this acknowledgement closed it."""

    resumed: bool


class SessionOut(BaseModel):
    session_id: uuid.UUID
    conversation_id: uuid.UUID
    status: str
    warnings_used: int
    max_warnings: int
    consented_at: datetime
    #: The browser-side thresholds (`services/proctoring/config.CLIENT_FIELDS`).
    config: dict[str, Any]
    pause: PauseOut
    #: The recruiter-decision hold, so a candidate who closed the page while
    #: held comes back to the waiting screen.
    hold: HoldOut | None = None


class ProctoringConfigOut(BaseModel):
    """GET /proctoring/config."""

    config: dict[str, Any]
    max_warnings: int
    #: The monitoring rules in plain language, composed by the server from
    #: the same numbers it enforces (`phrasing.candidate_rules`). The consent
    #: screen renders these; it never words a rule itself.
    candidate_rules: list[str]


class EventIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    event_type: str
    occurred_at: datetime
    duration_ms: int | None = Field(default=None, ge=0, le=24 * 3600 * 1000)
    confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    question_id: uuid.UUID | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)

    @field_validator("event_type")
    @classmethod
    def _client_emittable(cls, value: str) -> str:
        if value not in catalog.CLIENT_EMITTABLE:
            raise ValueError(f"{value!r} is not an event a client may emit")
        return value

    @field_validator("metadata")
    @classmethod
    def _small_and_flat(cls, value: dict[str, Any]) -> dict[str, Any]:
        # Labels and aggregates only. A frame is megabytes; a label is bytes.
        import json

        if len(json.dumps(value, separators=(",", ":"))) > MAX_METADATA_BYTES:
            raise ValueError("event metadata is too large to be a label")
        for item in value.values():
            if isinstance(item, (dict, list)) and len(json.dumps(item)) > MAX_METADATA_BYTES // 4:
                raise ValueError("event metadata is too large to be a label")
        return value


class EventBatchIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    events: list[EventIn] = Field(min_length=1)


class WarningOut(BaseModel):
    """A warning the SERVER issued on this batch (section 8.3)."""

    number: int
    max_warnings: int
    event_type: str
    #: The whole message, specific and actionable, composed server-side.
    message: str
    #: True on the last attempt. Since P-33 the last attempt holds the exam
    #: (`hold`) instead of being returned as a warning, so this is False on
    #: every warning a candidate sees; kept for the client contract.
    final: bool


class TerminationOut(BaseModel):
    reason_code: str
    #: Plain language, for the candidate's screen.
    message: str


class IngestOut(BaseModel):
    accepted: int
    warnings_used: int
    max_warnings: int
    status: str
    warning: WarningOut | None = None
    termination: TerminationOut | None = None
    #: None only when the session has ended.
    pause: PauseOut | None = None
    hold: HoldOut | None = None


class MonitoringStateIn(BaseModel):
    """The browser's own self-check (section 9): is each monitoring component
    still live. A False is recorded once per session as a Path C note; the
    browser's own integrity module escalates on its own clock."""

    model_config = ConfigDict(extra="forbid")

    camera: bool = True
    microphone: bool = True
    handlers: bool = True


class HeartbeatIn(BaseModel):
    """POST /proctoring/sessions/{id}/heartbeat."""

    model_config = ConfigDict(extra="forbid")

    monitoring: MonitoringStateIn = Field(default_factory=MonitoringStateIn)


class HeartbeatOut(BaseModel):
    status: str
    warnings_used: int
    server_time: datetime
    #: Seconds the client should wait before the next heartbeat.
    interval_seconds: int
    termination: TerminationOut | None = None
    #: None only when the session has ended.
    pause: PauseOut | None = None
    hold: HoldOut | None = None


# ── The report (section 7) ───────────────────────────────────────────────────


class ProctoringFindingsOut(BaseModel):
    screen_browser: list[str]
    camera: list[str]
    audio: list[str]
    answer_patterns: list[str]


class ActivityLogRowOut(BaseModel):
    time: str
    what_happened: str
    how_long: str
    what_the_system_did: str


class ProctoringReportOut(BaseModel):
    """Words only. No field here is numeric, by construction: this model is
    embedded in `FunctionalReportOut`, which refuses a number at any path."""

    model_config = ConfigDict(from_attributes=True)

    candidate: str
    assessment: str
    date_line: str
    outcome: str
    summary: str
    findings: ProctoringFindingsOut
    activity_log: list[ActivityLogRowOut]
    closing: str
    #: True when a monitoring gap, a degraded device or an unavailable analysis
    #: service means the report describes less than the whole session.
    monitoring_was_incomplete: bool
    generated_at: datetime


class ProctoringStateOut(BaseModel):
    """Where one application's Proctoring Report stands, in words. `state` is
    one of `services/proctoring/report.STATE_*`; `message` is the sentence to
    show when the state is anything but a finished, complete report."""

    model_config = ConfigDict(from_attributes=True)

    state: str
    message: str | None = None
