"""The voice consent is its own tick on the start screen (owner, 2026-12-30).

"I agree that, if I speak, my voice will be changed into text and then deleted
automatically. The text will be used as my answer for this job." Never ticked
in advance; ticked, the date and time are saved in the consent catalogue with
the verbatim words, stamped with that assessment's consent moment. Not ticked,
the candidate types and continues: no voice stream, no mic. The company can
never hear or download the voice: no route serves audio to anyone.
"""
from __future__ import annotations

import pathlib

import pytest

from app.core.config import get_settings
from app.core.db import superadmin_scope
from app.services import assessment_consent, consent_catalog
from tests import conversation_world as cw
from tests.candidate_session import close_candidate_session, create_candidate_session

OWNER_WORDS = (
    "I agree that, if I speak, my voice will be changed into text and then deleted "
    "automatically. The text will be used as my answer for this job."
)


@pytest.fixture
async def candidate():
    if not await cw.reachable():
        pytest.skip("no database reachable")
    factory = cw.sessions()
    person = await create_candidate_session(factory)
    try:
        yield person
    finally:
        await close_candidate_session(factory, person)


def test_the_voice_tick_is_the_owners_words_and_the_terms_no_longer_carry_it() -> None:
    terms = assessment_consent.terms_for()
    assert terms.voice_checkbox_label == OWNER_WORDS
    item = consent_catalog.ITEMS_BY_KEY[consent_catalog.ASSESSMENT_AUDIO_KEY]
    assert (item.text, item.version, item.stage) == (OWNER_WORDS, 2, consent_catalog.STAGE_ASSESSMENT)
    # One implementation: the agreement to the terms says nothing about the voice.
    assert "voice" not in terms.text.lower()
    assert chr(8212) not in OWNER_WORDS


async def _voice_agreed(factory, world) -> bool:
    from app.models.assessment import AssessmentConversation

    async with factory() as s:
        async with superadmin_scope(s):
            conversation = await s.get(AssessmentConversation, world.conversation)
            return await assessment_consent.voice_agreed(s, conversation)


async def test_the_voice_tick_saves_its_time_with_the_consent(candidate) -> None:
    factory = cw.sessions()
    world = await cw.seed(factory, candidate_id=candidate.candidate_id, consented=False)
    try:
        with cw.client(candidate) as http:
            shown = http.get(f"{cw.BASE}/conversations/links/{world.link}/consent").json()
            accepted = http.post(
                f"{cw.BASE}/conversations/links/{world.link}/consent",
                json={"agreed": True, "voice_agreed": True},
            )
        assert shown["consent"]["voice_checkbox_label"] == OWNER_WORDS
        assert accepted.status_code == 200, accepted.text
        [consent] = await cw.committed(
            factory, "SELECT consented_at FROM assessment_consents WHERE conversation_id = :c",
            c=str(world.conversation),
        )
        events = await cw.committed(
            factory,
            "SELECT item_version, consent_text, recorded_at, decision, source "
            "FROM candidate_consent_events WHERE candidate_id = :c AND item_key = 'assessment_audio'",
            c=str(candidate.candidate_id),
        )
        assert [tuple(row) for row in events] == [
            (2, OWNER_WORDS, consent.consented_at, "accepted", "assessment")
        ]
        assert await _voice_agreed(factory, world) is True
    finally:
        await cw.cleanup(factory, world)


async def test_without_the_tick_the_candidate_types_and_no_stream_is_issued(
    candidate, monkeypatch
) -> None:
    monkeypatch.setattr(get_settings(), "transcribe_streaming_enabled", True)
    factory = cw.sessions()
    # The same candidate ticked the voice consent for another job first: that
    # tick does not carry over to this one.
    other = await cw.seed(factory, candidate_id=candidate.candidate_id, started=True)
    world = await cw.seed(
        factory, candidate_id=candidate.candidate_id, started=True, voice_agreed=False
    )
    try:
        assert await _voice_agreed(factory, other) is True
        assert await _voice_agreed(factory, world) is False
        with cw.client(candidate) as http:
            refused = http.post(f"{cw.BASE}/conversations/{world.conversation}/voice/stream")
        assert refused.status_code == 409
        from app.api.assessment_voice import NOT_AGREED_DETAIL

        assert refused.json()["detail"] == NOT_AGREED_DETAIL
    finally:
        await cw.cleanup(factory, world)
        await cw.cleanup(factory, other)


def test_no_route_serves_audio_to_anyone() -> None:
    """The company must not hear or download the voice at any time. The one
    route with audio in its path is the candidate's own upload of mic chunks."""
    import importlib

    from fastapi import APIRouter

    api = pathlib.Path(__file__).resolve().parents[1] / "app" / "api"
    audio = []
    for module in sorted(api.glob("*.py")):
        loaded = importlib.import_module(f"app.api.{module.stem}")
        for router in vars(loaded).values():
            if isinstance(router, APIRouter):
                audio += [
                    (route.path, tuple(sorted(getattr(route, "methods", ()))))
                    for route in router.routes
                    if "audio" in getattr(route, "path", "").lower()
                ]
    assert [path for path, _ in audio] == [
        "/conversations/{conversation_id}/voice/sessions/{session_id}/audio"
    ]
    assert all(methods == ("POST",) for _, methods in audio)
    for module in api.rglob("*.py"):
        body = module.read_text(encoding="utf-8")
        for marker in ("voice_answers", "VoiceAnswer", "audio/", "undeleted_audio_keys"):
            assert marker not in body, f"{module.name} names {marker}"
