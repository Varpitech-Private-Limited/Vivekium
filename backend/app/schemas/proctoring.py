"""Proctoring API shapes (proctoring-spec-doc.md sections 5, 7, 8, 9).

THE CANDIDATE SIDE IS EVENTS ONLY. `EventIn` carries an identifier, a time, a
duration, a confidence and a small metadata object. There is no field for a
frame, an image, a descriptor of anything but a face at session creation, or
any text a candidate typed: keystroke capture arrives as timing offsets on the
answer itself (`schemas/assessments.AnswerBehaviourIn`), never as characters.

THE RECRUITER SIDE IS WORDS ONLY. `ProctoringReportOut` has no numeric field
at any path, because it travels inside the delivered V-HINT payload under
`schemas/reports.NumberFreeDelivery`, and because the specification's own
language rule (section 7.1) forbids counts, timings and confidences in the
recruiter's view. Counts are spelled out; durations are approximate.
"""
from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

import re

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    PrivateAttr,
    ValidationError,
    field_validator,
    model_validator,
)

from app.services.proctoring import catalog

__all__ = [
    "DeviceContextIn",
    "SystemCheckIn",
    "SessionCreateIn",
    "SessionOut",
    "ProctoringConfigOut",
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
    """Browser, OS and screen count: context for interpreting session
    quality, never identity. No camera since W-106."""

    model_config = ConfigDict(extra="forbid")

    user_agent: str = Field(default="", max_length=400)
    platform: str = Field(default="", max_length=100)
    screen_count: int | None = Field(default=None, ge=1, le=16)
    screen_width: int | None = Field(default=None, ge=1, le=20_000)
    screen_height: int | None = Field(default=None, ge=1, le=20_000)
    hardware_concurrency: int | None = Field(default=None, ge=1, le=256)


class SystemCheckIn(BaseModel):
    """The pre-start checks. The server refuses to create a session unless the
    browser and full screen passed. No camera (W-106); a missing microphone only
    hides the mic button, so it never blocks the start. The browser flag is the
    client's word; the server reads the request headers itself
    (`services/browser_policy`)."""

    model_config = ConfigDict(extra="forbid")

    microphone: bool | None = None
    browser_supported: bool
    fullscreen_supported: bool

    @property
    def all_passed(self) -> bool:
        return self.browser_supported and self.fullscreen_supported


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


#: How a refused event is named back: its identifier when it looks like one.
_EVENT_NAME = re.compile(r"^[A-Z][A-Z_]{0,63}$")


class EventBatchIn(BaseModel):
    """A batch, read one event at a time: an event that does not parse, or
    that a client may not send, is refused on its own (`refused`), and the
    valid events beside it are applied (`valid`)."""

    model_config = ConfigDict(extra="forbid")

    events: list[Any] = Field(min_length=1)
    _valid: list[EventIn] = PrivateAttr(default_factory=list)
    _refused: list[str] = PrivateAttr(default_factory=list)

    @model_validator(mode="after")
    def _read_each(self) -> "EventBatchIn":
        for raw in self.events:
            try:
                self._valid.append(EventIn.model_validate(raw))
            except ValidationError:
                kind = raw.get("event_type") if isinstance(raw, dict) else None
                named = isinstance(kind, str) and _EVENT_NAME.match(kind)
                self._refused.append(kind if named else "invalid")
        return self

    @property
    def valid(self) -> list[EventIn]:
        return self._valid

    @property
    def refused(self) -> list[str]:
        return self._refused


class WarningOut(BaseModel):
    """A warning the SERVER issued on this batch (section 8.3)."""

    number: int
    max_warnings: int
    event_type: str
    #: The whole message, specific and actionable, composed server-side.
    message: str
    #: True on the last warning. Later attempts are recorded without one, and
    #: the assessment carries on (owner, 2026-12-21).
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
    #: The identifiers of events refused from this batch ("invalid" when the
    #: event did not name one); the rest were applied.
    refused: list[str] = Field(default_factory=list)


class MonitoringStateIn(BaseModel):
    """The browser's own self-check (section 9): are the page's monitoring
    handlers still live. A False is recorded once per session as a Path C note;
    the browser's own integrity module escalates on its own clock. No camera or
    microphone is monitored since W-106."""

    model_config = ConfigDict(extra="forbid")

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
