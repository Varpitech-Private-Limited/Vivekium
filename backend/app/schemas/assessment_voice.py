"""Spoken answers over Amazon Transcribe streaming (design section 5)."""
from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class VoiceStreamOut(BaseModel):
    """A presigned WebSocket URL the browser opens to Amazon Transcribe."""

    url: str
    expires_at: datetime
    max_seconds: int
    language_code: str
    sample_rate: int


class VoiceLimitIn(BaseModel):
    """The browser was refused a stream by Transcribe."""

    reason: Literal["aws_limit", "stream_error"]
    #: The AWS exception name, e.g. `LimitExceededException`. Constrained so a
    #: caller cannot write anything else into the log line.
    code: str | None = Field(default=None, max_length=64, pattern=r"^[A-Za-z0-9_.:-]+$")
