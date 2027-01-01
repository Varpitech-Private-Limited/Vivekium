"""Domain critics that decide whether a generated output is fit to ship.

`agent_loop` owns the mechanism: bounded attempts, a deterministic critique fed
back verbatim, an honest degradation record. This package owns the JUDGEMENT.
Nothing here retries anything, and nothing here calls a model.

    base              findings, severities and the verdict they add up to
    generic_language  filler that says nothing about the person it describes
    contradiction     resume against form against transcript. Surfaced for a
                      recruiter, never resolved by an agent
"""
from __future__ import annotations

from app.services.verification import (
    contradiction,
    generic_language,
)
from app.services.verification.base import (
    CONFIDENCE_FLOOR,
    SEVERITY_HIGH,
    SEVERITY_LOW,
    SEVERITY_MEDIUM,
    Finding,
    Verdict,
    combine,
    high,
    low,
    medium,
    verdict,
    words_in,
)

__all__ = [
    "CONFIDENCE_FLOOR",
    "SEVERITY_HIGH",
    "SEVERITY_LOW",
    "SEVERITY_MEDIUM",
    "Finding",
    "Verdict",
    "combine",
    "contradiction",
    "generic_language",
    "high",
    "low",
    "medium",
    "verdict",
    "words_in",
]
