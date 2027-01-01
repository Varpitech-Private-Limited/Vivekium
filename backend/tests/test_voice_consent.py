"""The voice consent is its own tick on the start screen (owner, 2026-12-30;
the words of 2027-01-01, when the browser began to turn speech into text).

Never ticked in advance; ticked, the date and time are saved in the consent
catalogue with the verbatim words, stamped with that assessment's consent
moment. Not ticked, the candidate types and continues: no mic. Agreeing to
earlier words is not agreeing to these: a candidate who has not started is
asked again, and one in the middle goes on and types. The company can never
hear or download the voice: no route serves audio to anyone.
"""
from __future__ import annotations

import pathlib

import pytest

from app.core.config import get_settings
from app.core.db import superadmin_scope
from app.services import assessment_consent, consent_catalog
from tests import conversation_world as cw
from tests import interview_world as iw
from tests.candidate_session import close_candidate_session, create_candidate_session

OWNER_WORDS = (
    "I agree to use my voice on these terms. If you speak, your browser changes your voice into "
    "text. Depending on your device, this happens on your computer or through the speech service of "
    "Google (Chrome) or Apple (Safari), under their terms. Vivekium receives and stores only the text."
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


def test_the_voice_tick_is_the_owners_words_and_promises_nothing_we_do_not_do() -> None:
    terms = assessment_consent.terms_for()
    assert terms.voice_checkbox_label == OWNER_WORDS
    item = consent_catalog.ITEMS_BY_KEY[consent_catalog.ASSESSMENT_AUDIO_KEY]
    assert (item.text, item.version, item.stage) == (OWNER_WORDS, 3, consent_catalog.STAGE_ASSESSMENT)
    for shown in (terms.text, OWNER_WORDS):
        assert not any(word in shown.lower() for word in ("delet", "sarvam", "amazon", "transcribe"))
        assert chr(8212) not in shown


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
                json=cw.agreed(voice=True),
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
            (3, OWNER_WORDS, consent.consented_at, "accepted", "assessment")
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


async def _start(http, world):
    return http.post(f"{cw.BASE}/conversations/links/{world.link}/start")


async def _agreed_before(candidate, **kwargs) -> cw.World:
    """A candidate who ticked both boxes in the words of 2026-12-30."""
    factory = cw.sessions()
    world = await iw.seed(factory, candidate_id=candidate.candidate_id, voice_version=2, **kwargs)
    await iw.run(
        factory, "UPDATE assessment_consents SET consent_version = '2026-12-30.1' WHERE conversation_id = :c",
        c=str(world.conversation),
    )
    return world


async def test_earlier_words_and_not_started_are_asked_again_and_then_speak(candidate, monkeypatch) -> None:
    iw.script_agent(monkeypatch)
    factory = cw.sessions()
    world = await _agreed_before(candidate)
    consent = f"{cw.BASE}/conversations/links/{world.link}/consent"
    try:
        with iw.client(candidate) as http:
            assert (await _start(http, world)).status_code == 409
            shown = iw.ok(http.get(consent))
            assert shown["consented"] is False
            assert shown["consent"]["voice_checkbox_label"] == OWNER_WORDS
            iw.ok(http.post(consent, json=cw.agreed(voice=True)))
            view = iw.ok(await _start(http, world))
        assert view["voice_input_available"] is True
        assert view["voice_terms"] == ["Payments reconciliation", "Postgres tuning"]
        assert await _voice_agreed(factory, world) is True
    finally:
        await cw.cleanup(factory, world)


async def test_earlier_words_in_the_middle_go_on_by_typing_and_are_never_stopped(
    candidate, monkeypatch
) -> None:
    cw.quiet_models(monkeypatch)
    iw.script_agent(monkeypatch)
    factory = cw.sessions()
    world = await iw.seed(factory, candidate_id=candidate.candidate_id, voice_version=2)
    try:
        with iw.client(candidate) as http:
            tab = iw.Tab(http, world)
            iw.ok(tab.start())
            # The wording changes while the interview runs.
            await iw.run(
                factory,
                "UPDATE assessment_consents SET consent_version = '2026-12-30.1' WHERE conversation_id = :c",
                c=str(world.conversation),
            )
            again = iw.ok(tab.start())
            assert again["voice_input_available"] is False and again["voice_terms"] == []
            answered = iw.ok(tab.respond(iw.FULL))
            assert answered["question_number"] == 2 and answered["voice_input_available"] is False
    finally:
        await cw.cleanup(factory, world)


STALE = {
    "other words": {"consent_version": "2026-12-30.1"},
    "no version, a page opened before the deploy": {"consent_version": None},
    "other voice words": {"voice_version": 2},
    "no voice version": {"voice_version": None},
}


@pytest.mark.parametrize("sent", STALE.values(), ids=STALE)
async def test_a_tick_for_other_words_is_refused_and_records_nothing(candidate, sent) -> None:
    factory = cw.sessions()
    world = await cw.seed(factory, candidate_id=candidate.candidate_id, consented=False)
    consent = f"{cw.BASE}/conversations/links/{world.link}/consent"
    try:
        with cw.client(candidate) as http:
            refused = http.post(consent, json={**cw.agreed(voice=True), **sent})
            shown = http.get(consent).json()
            rows = [
                *await cw.committed(
                    factory, "SELECT id FROM assessment_consents WHERE conversation_id = :c", c=str(world.conversation),
                ),
                *await cw.committed(
                    factory, "SELECT id FROM candidate_consent_events WHERE candidate_id = :c",
                    c=str(candidate.candidate_id),
                ),
            ]
            # The page reads the words again and sends the versions it got.
            again = http.post(consent, json={
                "agreed": True, "voice_agreed": True,
                "consent_version": shown["consent"]["consent_version"],
                "voice_version": shown["consent"]["voice_version"],
            })
        assert refused.status_code == 409
        assert refused.json()["detail"] == assessment_consent.CONSENT_CHANGED_DETAIL
        assert shown["consented"] is False and rows == []
        assert again.status_code == 200 and again.json()["consented"] is True
        assert await _voice_agreed(factory, world) is True
    finally:
        await cw.cleanup(factory, world)


async def test_without_the_voice_tick_its_version_is_not_asked_for(candidate) -> None:
    factory = cw.sessions()
    world = await cw.seed(factory, candidate_id=candidate.candidate_id, consented=False)
    try:
        with cw.client(candidate) as http:
            accepted = http.post(
                f"{cw.BASE}/conversations/links/{world.link}/consent", json={**cw.agreed(), "voice_version": None},
            )
        assert accepted.status_code == 200 and accepted.json()["consented"] is True
    finally:
        await cw.cleanup(factory, world)


@pytest.mark.parametrize("running", [True, False], ids=["running", "already agreed"])
async def test_a_candidate_past_consent_is_never_asked_by_a_stale_page(candidate, monkeypatch, running) -> None:
    iw.script_agent(monkeypatch)
    factory = cw.sessions()
    world = await iw.seed(factory, candidate_id=candidate.candidate_id)
    consent = f"{cw.BASE}/conversations/links/{world.link}/consent"
    version = "SELECT consent_version FROM assessment_consents WHERE conversation_id = :c"
    try:
        with iw.client(candidate) as http:
            iw.ok(http.post(consent, json=cw.agreed()))
            if running:
                iw.ok(iw.Tab(http, world).start())
                await iw.run(
                    factory, "UPDATE assessment_consents SET consent_version = '2026-12-30.1' WHERE conversation_id = :c",
                    c=str(world.conversation),
                )
            before = await cw.committed(factory, version, c=str(world.conversation))
            assert iw.ok(http.post(consent, json={"agreed": True, "consent_version": "old"}))["consented"] is True
        assert await cw.committed(factory, version, c=str(world.conversation)) == before
    finally:
        await cw.cleanup(factory, world)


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
