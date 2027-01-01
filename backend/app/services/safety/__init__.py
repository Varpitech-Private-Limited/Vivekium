"""Protecting the agent pipeline: content screening and action gates.

Each layer is the net under a rule rather than a replacement for it.
Candidate text is meant to be data, and `content` applies that to retrieved
chunks too. Agents are meant to hold no write tool, and `actions` says which
decisions stay human even so.

Traces carry identifiers, counts and timings (`observability.trace`), never
content.
"""
from __future__ import annotations

from app.services.safety import actions, content
from app.services.safety.actions import (
    AUTONOMY_CONFIDENCE_FLOOR,
    SENSITIVE_ACTIONS,
    Decision,
    evaluate,
)
from app.services.safety.content import ScreenResult, screen_chunks, screen_text

__all__ = [
    "AUTONOMY_CONFIDENCE_FLOOR",
    "Decision",
    "SENSITIVE_ACTIONS",
    "ScreenResult",
    "actions",
    "content",
    "evaluate",
    "screen_chunks",
    "screen_text",
]
