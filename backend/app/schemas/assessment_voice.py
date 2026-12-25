"""Spoken answers: one live transcription stream (design section 7)."""
from __future__ import annotations

from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, Field


class VoiceStreamIn(BaseModel):
    """Empty for the server's choice (Sarvam first), or Transcribe after the
    Sarvam relay failed in this mic session."""

    provider: Literal["transcribe"] | None = None


class TranscribeStreamOut(BaseModel):
    """A presigned WebSocket URL the browser opens to Amazon Transcribe."""

    provider: Literal["transcribe"] = "transcribe"
    url: str
    expires_at: datetime
    max_seconds: int
    language_code: str
    sample_rate: int


class SarvamStreamOut(BaseModel):
    """A Sarvam relay session: NDJSON events at `events_url` (the token goes in
    the `X-Voice-Token` header, never a URL), audio posted to `audio_url`."""

    provider: Literal["sarvam"] = "sarvam"
    session_id: str
    events_url: str
    events_token: str
    audio_url: str
    max_seconds: int
    sample_rate: int


VoiceStreamOut = Annotated[TranscribeStreamOut | SarvamStreamOut, Field(discriminator="provider")]


class VoiceLimitIn(BaseModel):
    """The browser was refused a stream by Transcribe, or saw the Sarvam relay
    fail on its side (`sarvam_error`)."""

    reason: Literal["aws_limit", "stream_error", "sarvam_error"]
    #: The AWS exception name, e.g. `LimitExceededException`, or the relay
    #: failure code. Constrained so a caller cannot write anything else into
    #: the log line.
    code: str | None = Field(default=None, max_length=64, pattern=r"^[A-Za-z0-9_.:-]+$")
