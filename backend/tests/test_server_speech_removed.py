"""What ended when the browser began to turn speech into text (owner,
2027-01-01): the typed, voice or mixed flag on an answer, its own speaking
time, the whole-answer rule with its typing timings, the review of spoken text
with "Heard wrongly", the spans a speech service was unsure of, and, in release
2, the speech services themselves: their routes, settings, secret,
function and grants (docs/operations/VOICE_RELEASE_2_REMOVAL.md).
"""
from __future__ import annotations

import re

import pytest

from app.core.config import Settings
from app.services.miti import items
from app.services.proctoring import catalog, phrasing, report
from tests.removal_sweep import BACKEND, DEFAULT_ROOTS, REPO, sweep
from tests.route_tree import mounted_routes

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


#: The speech services, everywhere live code, configuration and infrastructure live.
SPEECH_SERVICE = re.compile(
    r"(?i:sarvam|amazon transcribe|transcribe[-_ ]?(?:streaming|region|language|monthly)|\"transcribe:"
    r"|voice_stream|voice[-_]relay|voice_primary_provider|voice_provider_fallback|ai_opt_out_confirmed)"
    r"|[\"']transcribe[\"']"
)
#: Every file that may still name one, and why.
SPEECH_EXEMPT = {
    SELF: "names what it sweeps for",
    BACKEND / "tests" / "test_second_voice_removed.py": "says why the second-voice check went",
    BACKEND / "tests" / "test_video_interview_mode_removed.py": "says what that mode did",
    BACKEND / "tests" / "test_voice_consent.py": "asserts the consent words name no such service",
    REPO / "scripts" / "release" / "move_live.py": "a rollback to an older release leaves the deleted function out",
    BACKEND / "tests" / "test_release_scripts.py": "proves that rollback",
}
OLD_FILES = (
    "app/services/voice_stream.py", "app/services/voice_relay.py", "app/api/assessment_voice.py",
    "app/api/voice_relay.py", "app/schemas/assessment_voice.py", "app/scripts/voice_wer.py",
)


def test_nothing_reaches_or_configures_a_speech_service() -> None:
    hit = {line.split(":")[0].replace("\\", "/") for line in sweep(SPEECH_SERVICE, roots=DEFAULT_ROOTS)}
    # A frontend test names the services to assert that they are absent.
    found = {path for path in hit if ".test." not in path}
    assert found == {path.relative_to(REPO).as_posix() for path in SPEECH_EXEMPT}


@pytest.mark.parametrize("sample", [
    "SARVAM_API_KEY=", "Amazon Transcribe", "TRANSCRIBE_REGION", '"transcribe:StartStreamTranscriptionWebSocket"',
    "voice_stream_per_minute", "/api/voice-relay/*", "voice_relay_only", "aws_ai_opt_out_confirmed",
])
def test_the_speech_pattern_matches_a_sample(sample: str) -> None:
    assert SPEECH_SERVICE.search(sample)


def test_the_old_speech_files_routes_and_script_secret_are_gone() -> None:
    from app.main import app

    assert not [name for name in OLD_FILES if (BACKEND / name).exists()]
    paths = [path for path, _, _ in mounted_routes(app.routes)]
    assert len(paths) > 100
    assert not [p for p in paths if "voice-relay" in p or "/voice/" in p]
    # The shared sweep does not read PowerShell.
    assert "SARVAM" not in (REPO / "scripts" / "load-secrets.ps1").read_text(encoding="utf-8")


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
