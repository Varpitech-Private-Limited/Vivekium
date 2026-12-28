"""The second-voice check is gone (register W-129, owner 2026-12-28): Sarvam
gives no speaker labels, so it ran only on the Transcribe fallback and treated
candidates differently. No identifier, sentence, group, report row or speaker
label request may come back."""
from __future__ import annotations

import re

from tests.removal_sweep import BACKEND, DEFAULT_ROOTS, sweep

GONE = re.compile(
    r"SECOND_VOICE|[Aa]nother voice|[Ss]econd voice\b|show-speaker-label|GROUP_AUDIO"
    r'|"Sound", "audio"'
)

#: The backend, the frontend and the rest the shared sweep walks.
ROOTS = DEFAULT_ROOTS

EXEMPT = (
    # This file names what it sweeps for.
    BACKEND / "tests" / "test_second_voice_removed.py",
    # Proves a client sending the dropped identifiers is refused at the schema.
    BACKEND / "tests" / "test_proctoring_catalog.py",
    # Proves a stored row of a dropped identifier is skipped, never an error.
    BACKEND / "tests" / "test_proctoring_report.py",
    # Proves the consent screen no longer says another voice is noted.
    BACKEND.parent / "frontend" / "components" / "assessment" / "assessment-consent-screen.test.tsx",
)


def test_the_pattern_matches_a_sample() -> None:
    for sample in ('EventSpec("SECOND_VOICE_HEARD", GROUP_AUDIO)', "Another voice was heard",
                   '("Second voice", "None noticed")', "&show-speaker-label=true"):
        assert GONE.search(sample), sample


def test_the_sweep_reaches_the_exempt_files() -> None:
    """Floor: without the exemptions the walk finds every exempt file."""
    hit_files = {hit.split(":")[0].replace("\\", "/") for hit in sweep(GONE, roots=ROOTS)}
    assert {path.relative_to(BACKEND.parent).as_posix() for path in EXEMPT} <= hit_files


def test_nothing_names_the_second_voice_check() -> None:
    assert not sweep(GONE, exempt=EXEMPT, roots=ROOTS)
