"""What ended when the browser began to turn speech into text (owner,
2027-01-01): the typed, voice or mixed flag on an answer, its own speaking
time, the whole-answer rule with its typing timings, the review of spoken text
with "Heard wrongly", and the spans a speech service was unsure of.

The relay and stream routes themselves go in release 2
(docs/operations/VOICE_RELEASE_2_REMOVAL.md). Until then `LEGACY_SPEECH` and
`LEGACY_ROUTES` are the exact lists of what may still reach Sarvam or
Transcribe, in the backend and the frontend: a new caller fails, and so does a
listed one that is gone.
"""
from __future__ import annotations

import re

import pytest

from app.core.config import Settings
from app.services.miti import items
from app.services.proctoring import catalog, phrasing, report
from tests.removal_sweep import BACKEND, REPO, sweep

#: The server half; `frontend/components/assessment/voice-sweep.test.ts` has
#: the browser's own patterns.
ROOTS = (BACKEND / "app", BACKEND / "tests", BACKEND / "harness", REPO / ".env.example")
SELF = BACKEND / "tests" / "test_server_speech_removed.py"

#: concept -> (pattern, files that may still name it, and why each may)
GONE = {
    "the typed, voice or mixed flag": (
        re.compile(r"effective_input|\binput_kind\b|was_issued_for_turn|was_spoken_for_turn|Answered by (voice|typing)"),
        (
            # The owner's Version 14 sample: a report written before, which still opens.
            BACKEND / "tests" / "fixtures" / "vhint_v14_sample.json",
        ),
    ),
    "a speaking time of its own": (re.compile(r"whole_window|[\"']speak[\"']: \d"), (
        # A deployment's setting that still carries the old key is read without it.
        BACKEND / "tests" / "test_answer_window.py",
        # What the API still sends a page opened before the deploy, equal to `type`.
        BACKEND / "tests" / "test_interview_engine.py",
    )),
    "the whole-answer rule": (
        re.compile(
            r"WHOLE_ANSWER_AT_ONCE|QUICK_ANSWER_AFTER_GAP|LOW_TYPED_RATIO|(?i:proctoring_(quick_answer|low_ratio))"
            r"|[Aa] whole answer appeared|record_answer_behaviour"
        ),
        (
            # Proves a client sending a dropped identifier is refused.
            BACKEND / "tests" / "test_proctoring_catalog.py",
            # Proves a dropped identifier has no sentence.
            BACKEND / "tests" / "test_proctoring_phrasing.py",
            # Proves a stored row is skipped and a stored sentence still reads.
            BACKEND / "tests" / "test_proctoring_report.py",
        ),
    ),
    "the review of spoken text": (
        re.compile(r"voice-review|recheck_voice_line|request_recheck|apply_recheck|voice_audio\.open_review|review_view|[Hh]eard wrongly"),
        (
            # Describes the old rows, which stay readable.
            BACKEND / "app" / "models" / "voice.py",
        ),
    ),
    "the unsure spans of a speech service": (
        re.compile(r"(?i:voice_uncertain_spans)|UNCERTAIN_KEY|uncertain_key|take_uncertain|uncertain_speech_spans"),
        (
            # The prompts' version notes say when the payload key went.
            BACKEND / "app" / "prompts" / "assessment_answer_band.txt",
            BACKEND / "app" / "prompts" / "assessment_answer_criteria.txt",
        ),
    ),
}


SPEECH_SERVICE = re.compile(
    r"(?i:sarvam|transcribe[-_ ]?streaming|amazon transcribe|voice_stream|voice[-_]relay)|[\"']transcribe[\"']"
)
LIVE_ROOTS = (BACKEND / "app", BACKEND / "harness", BACKEND / "scripts", REPO / "frontend", REPO / ".env.example")
#: Every live file that may still name a speech service, and why.
LEGACY_SPEECH = {
    "backend/app/api/assessment_voice.py": "the old stream and limit routes",
    "backend/app/api/voice_relay.py": "the old relay routes",
    "backend/app/schemas/assessment_voice.py": "what the old routes answer",
    "backend/app/services/voice_relay.py": "Sarvam, for the old relay routes",
    "backend/app/services/voice_stream.py": "Transcribe, for the old stream route",
    "backend/app/main.py": "mounts the old routes",
    "backend/app/core/config.py": "their settings",
    ".env.example": "their settings",
    "backend/app/services/assessment_conversation/voice_audio.py": "deletes the audio the relay held; sends none",
}
LEGACY_ROUTES = {
    ("POST", "/api/v2/assessments/conversations/{conversation_id}/voice/stream"),
    ("POST", "/api/v2/assessments/conversations/{conversation_id}/voice/limit"),
    ("POST", "/api/v2/assessments/conversations/{conversation_id}/voice/sessions/{session_id}/audio"),
    ("GET", "/api/voice-relay/sessions/{session_id}/events"),
}


def test_only_the_listed_legacy_files_still_reach_a_speech_service() -> None:
    hit = {line.split(":")[0].replace("\\", "/") for line in sweep(SPEECH_SERVICE, roots=LIVE_ROOTS)}
    # A frontend test names the services to assert that they are absent.
    assert {path for path in hit if ".test." not in path} == set(LEGACY_SPEECH)


def test_the_old_speech_routes_are_exactly_the_listed_ones() -> None:
    import importlib

    from app.core.config import get_settings

    stream, relay = (importlib.import_module(f"app.api.{name}") for name in ("assessment_voice", "voice_relay"))
    mounted = [(stream.router, "/api/v2/assessments"), (relay.router, "/api/v2/assessments"),
               (relay.relay_router, get_settings().voice_relay_path)]
    found = {
        (method, prefix + route.path)
        for router, prefix in mounted for route in router.routes for method in route.methods
    }
    assert found == LEGACY_ROUTES


@pytest.mark.parametrize("concept", sorted(GONE))
def test_nothing_names_it_any_more(concept: str) -> None:
    pattern, exempt = GONE[concept]
    assert not sweep(pattern, exempt=(SELF, *exempt), roots=ROOTS)


@pytest.mark.parametrize("concept", sorted(GONE))
def test_the_sweep_can_see_it(concept: str) -> None:
    """Floor: without the exemptions it finds this file and every exempt one."""
    pattern, exempt = GONE[concept]
    hit = {line.split(":")[0].replace("\\", "/") for line in sweep(pattern, roots=ROOTS)}
    assert {path.relative_to(REPO).as_posix() for path in (SELF, *exempt)} <= hit


def test_the_settings_the_note_and_the_prompt_words_are_gone() -> None:
    fields = set(Settings.model_fields)
    assert not [name for name in fields if "quick_answer" in name or "low_ratio" in name or "uncertain" in name]
    assert "WHOLE_ANSWER_AT_ONCE" not in catalog.CATALOG | phrasing._FINDINGS  # noqa: SLF001
    assert not any("WHOLE" in family for family in report._FAMILY.values())  # noqa: SLF001
    from app.prompts import registry

    for prompt in (items.BAND_PROMPT, items.CRITERIA_PROMPT):
        assert "speech recogniser" not in registry.load(prompt).text
    # Paste and clipboard events stay.
    assert "BLOCKED_ACTION_ATTEMPTED" in catalog.CLIENT_EMITTABLE
