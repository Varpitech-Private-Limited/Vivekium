"""Speaking an answer since 2027-01-01: the browser makes the text, the server
offers the mic, gives the words to listen for and counts the failures.

Real routes, the candidate's real session and Postgres; no speech service is
called anywhere (there is none to call).
"""
from __future__ import annotations

import logging
import uuid
from types import SimpleNamespace

import pytest

from app.core.config import get_settings
from app.services import assessment_contract, interview_telemetry
from app.services.assessment_conversation import turns
from tests import conversation_world as cw
from tests import interview_world as iw
from tests.candidate_session import close_candidate_session, create_candidate_session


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


@pytest.fixture
async def world(candidate, monkeypatch):
    cw.quiet_models(monkeypatch)
    iw.script_agent(monkeypatch)
    seeded = await iw.seed(cw.sessions(), candidate_id=candidate.candidate_id)
    try:
        yield seeded
    finally:
        await cw.cleanup(cw.sessions(), seeded)


# ── The one switch, the words and the terms ──────────────────────────────────


async def test_the_mic_is_offered_with_no_speech_service_configured(candidate, world, monkeypatch) -> None:
    monkeypatch.setattr(get_settings(), "sarvam_api_key", "")
    monkeypatch.setattr(get_settings(), "transcribe_streaming_enabled", False)
    with iw.client(candidate) as http:
        view = iw.ok(iw.Tab(http, world).start())
    assert view["voice_input_available"] is True
    # Must-have and nice-to-have names; the behavioural one is no technical term.
    assert view["voice_terms"] == ["Payments reconciliation", "Postgres tuning"]


async def test_the_switch_off_hides_the_mic_and_typing_goes_on(candidate, world, monkeypatch) -> None:
    monkeypatch.setattr(get_settings(), "voice_input_enabled", False)
    monkeypatch.setattr(get_settings(), "sarvam_api_key", "sk_test_never_used")
    monkeypatch.setattr(get_settings(), "transcribe_streaming_enabled", True)
    with iw.client(candidate) as http:
        tab = iw.Tab(http, world)
        view = iw.ok(tab.start())
        assert view["voice_input_available"] is False and view["voice_terms"] == []
        assert iw.ok(tab.respond(iw.FULL))["question_number"] == 2


async def test_the_terms_are_read_from_the_locked_contract_never_the_live_skills(candidate, world) -> None:
    with iw.client(candidate) as http:
        tab = iw.Tab(http, world)
        before = iw.ok(tab.start())["voice_terms"]
        await iw.run(
            cw.sessions(), "UPDATE job_competencies SET name = name || ' renamed' WHERE job_id = :j",
            j=str(world.job),
        )
        assert iw.ok(tab.start())["voice_terms"] == before


def _skill(name: str, bucket: str = "must_have") -> SimpleNamespace:
    return SimpleNamespace(name=name, bucket=bucket)


async def test_the_terms_are_short_names_capped_and_never_about_pay(monkeypatch) -> None:
    must = [_skill(f"Must{n:02d}") for n in range(30)]
    nice = [_skill(f"Aux{n:02d}", "nice_to_have") for n in range(30)]
    other = [
        _skill("kubernetes"), _skill("Kubernetes", "nice_to_have"), _skill("Ledger", "capability"),
        _skill("Explains how a settlement run is reconciled"), _skill("Salary 25 LPA"), _skill("x" * 41),
    ]

    async def _contract(session, conversation_id):
        return SimpleNamespace(skills=[*nice, *other, *must])

    monkeypatch.setattr(assessment_contract, "load_contract_for_conversation", _contract)
    terms = await turns.voice_terms(None, SimpleNamespace(id=uuid.uuid4()))  # type: ignore[arg-type]
    assert len(terms) == turns.MAX_VOICE_TERMS == 50
    assert terms == sorted(terms, key=str.casefold), "the order says nothing about the skills"
    assert {s.name for s in must} <= set(terms), "must-have names are kept first"
    assert "kubernetes" in terms and "Kubernetes" not in terms
    assert not {"Ledger", "Salary 25 LPA", "x" * 41} & set(terms)
    assert not any("Explains" in term for term in terms)


async def test_a_contract_that_cannot_be_read_costs_the_terms_not_the_interview(monkeypatch, caplog) -> None:
    async def _gone(session, conversation_id):
        raise assessment_contract.ContractNotBound("none")

    monkeypatch.setattr(assessment_contract, "load_contract_for_conversation", _gone)
    assert await turns.voice_terms(None, SimpleNamespace(id=uuid.uuid4())) == []  # type: ignore[arg-type]
    assert "interview.voice_terms_unread" in caplog.text


# ── The failures ─────────────────────────────────────────────────────────────


def _failures(world: cw.World) -> str:
    return f"{iw.BASE}/conversations/links/{world.link}/voice-failures"


async def _stored(world: cw.World) -> list:
    return await cw.committed(
        cw.sessions(),
        "SELECT payload, job_candidate_link_id FROM telemetry_events "
        "WHERE tenant_id = :t AND event_code = 'EV_VOICE_FAILURE'",
        t=str(world.tenant),
    )


async def test_a_failure_is_stored_by_browser_and_code(candidate, world, caplog) -> None:
    caplog.set_level(logging.WARNING)
    with iw.client(candidate) as http:
        iw.ok(iw.Tab(http, world).start())
        answer = http.post(_failures(world), json={"code": "service-not-allowed", "browser": "safari"})
    assert answer.status_code == 204 and answer.content == b""
    [(payload, link)] = await _stored(world)
    assert payload == {
        "conversation_id": str(world.conversation), "code": "service-not-allowed", "browser": "safari",
    }
    assert str(link) == str(world.link)
    assert (
        f"interview.voice_failed conversation_id={world.conversation} browser=safari code=service-not-allowed"
        in caplog.text
    )


@pytest.mark.parametrize("body", [
    {"code": "made-up", "browser": "chrome"}, {"code": "network", "browser": "edge"}, {"code": "network"},
    {"code": "network", "browser": "chrome", "text": "what I said"}, {},
])
async def test_only_a_known_code_and_browser_are_taken_and_never_text(candidate, world, body) -> None:
    with iw.client(candidate) as http:
        assert http.post(_failures(world), json=body).status_code == 422
    assert await _stored(world) == []


async def test_another_candidates_interview_and_no_session_are_refused(candidate, world) -> None:
    other = await create_candidate_session(cw.sessions())
    body = {"code": "network", "browser": "chrome"}
    try:
        with iw.client(other) as http:
            assert http.post(_failures(world), json=body).status_code == 404
            http.cookies.clear()
            assert http.post(_failures(world), json=body).status_code == 401
    finally:
        await close_candidate_session(cw.sessions(), other)
    assert await _stored(world) == []


async def test_one_application_keeps_a_bounded_number(candidate, world, monkeypatch) -> None:
    monkeypatch.setattr(interview_telemetry, "MAX_VOICE_FAILURES", 2)
    with iw.client(candidate) as http:
        codes = [
            http.post(_failures(world), json={"code": "no-speech", "browser": "chrome"}).status_code
            for _ in range(4)
        ]
    assert codes == [204] * 4, "the page is never told to worry"
    assert len(await _stored(world)) == 2
