"""One assessment mode, one consent text, and no route that chooses between modes.

Appendix B section 1: there is ONE assessment. The video interview mode and its
mode-selection step are gone, so the consent the candidate reads is one text,
served by the server with its version, and the row it writes says
`conversational`, the one mode (the column and its CHECK stay so every row
written before today still reads).
"""
from __future__ import annotations

import hashlib

import pytest

from app.core.config import get_settings
from app.services import report_access
from app.services.assessment_consent import CONSENT_REQUIRED_DETAIL, SESSION_TEXT, STATEMENTS
from tests import conversation_world as cw
from tests.candidate_session import close_candidate_session, create_candidate_session
from tests.removal_sweep import REPO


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


def test_the_consent_is_one_agreement_to_the_terms_and_privacy_policy() -> None:
    """Owner 2026-12-21 (walkthrough line 1246): one tick, one line."""
    settings = get_settings()
    text = settings.assessment_consent_text
    assert settings.assessment_consent_version == "2026-12-21.2"
    assert text == "I agree to Vivekium's Terms of Service and Privacy Policy."
    assert chr(8212) not in text
    assert not hasattr(settings, "assessment_consent_text_video")
    assert not hasattr(settings, "assessment_consent_text_conversational")


async def test_the_screen_is_served_one_text_and_a_start_without_it_is_refused(
    candidate, monkeypatch
) -> None:
    cw.quiet_models(monkeypatch)
    factory = cw.sessions()
    world = await cw.seed(factory, candidate_id=candidate.candidate_id, consented=False)
    try:
        with cw.client(candidate) as http:
            shown = http.get(f"{cw.BASE}/conversations/links/{world.link}/consent")
            refused = http.post(f"{cw.BASE}/conversations/links/{world.link}/start")
            unticked = http.post(
                f"{cw.BASE}/conversations/links/{world.link}/consent",
                json={"agreed": False},
            )
            accepted = http.post(
                f"{cw.BASE}/conversations/links/{world.link}/consent",
                json={"agreed": True},
            )
            started = http.post(f"{cw.BASE}/conversations/links/{world.link}/start")

        assert shown.status_code == 200, shown.text
        body = shown.json()
        assert body["consented"] is False
        assert body["consent"]["text"] == get_settings().assessment_consent_text
        assert body["consent"]["consent_version"] == "2026-12-21.2"
        assert body["consent"]["statements"] == list(STATEMENTS)
        assert "mode" not in body and "modes" not in body
        assert set(body["consent"]) == {
            "text", "statements", "consent_version", "privacy_policy_version", "terms_version",
        }
        assert unticked.status_code == 422

        assert refused.status_code == 409
        assert refused.json()["detail"] == CONSENT_REQUIRED_DETAIL
        assert accepted.status_code == 200, accepted.text
        assert accepted.json()["consented"] is True
        # The screen states the employer's download for this job only beside
        # the tick, so the one agreement records it as given.
        assert accepted.json()["report_download"] == "Consented"
        assert started.status_code == 200, started.text

        consents = await cw.committed(
            factory,
            "SELECT assessment_mode, consent_version, report_download FROM assessment_consents "
            "WHERE conversation_id = :c",
            c=str(world.conversation),
        )
        assert [
            (row.assessment_mode, row.consent_version, row.report_download) for row in consents
        ] == [("conversational", "2026-12-21.2", "consented")]
        stage_b = await cw.committed(
            factory,
            "SELECT count(*) AS n FROM candidate_consents WHERE candidate_id = :c",
            c=str(candidate.candidate_id),
        )
        assert stage_b[0].n == 0
        row = await cw.conversation_row(factory, world)
        assert row.mode == "conversational"
    finally:
        await cw.cleanup(factory, world)


async def test_everything_the_row_records_as_given_was_stated_on_the_screen(candidate, monkeypatch) -> None:
    """The committed row may say yes only to what the screen served."""
    cw.quiet_models(monkeypatch)
    factory = cw.sessions()
    world = await cw.seed(factory, candidate_id=candidate.candidate_id, consented=False)
    try:
        with cw.client(candidate) as http:
            url = f"{cw.BASE}/conversations/links/{world.link}/consent"
            shown = http.get(url).json()["consent"]
            assert http.post(url, json={"agreed": True}).status_code == 200
        [row] = await cw.committed(
            factory, "SELECT * FROM assessment_consents WHERE conversation_id = :c", c=str(world.conversation)
        )
        given = {name for name, value in row._mapping.items() if value in ("granted", "consented")}
        # consent_status is the agreement sentence itself. A new column that
        # records a yes fails here until the screen states it.
        assert given == {"consent_status", "report_download"}
        assert row.report_download_digest in {
            hashlib.sha256(line.encode("utf-8")).hexdigest() for line in shown["statements"]
        }
        assert row.report_download_version == report_access.TICK_VERSION
        for version in ("consent_version", "privacy_policy_version", "terms_version"):
            assert getattr(row, version) == shown[version]
    finally:
        await cw.cleanup(factory, world)


def test_the_demo_shows_the_same_agreement() -> None:
    page = REPO / "frontend/app/(demo)/demo-sim/candidate/assessment/[id]/page.tsx"
    if not page.exists():
        pytest.skip("frontend/ is not in this checkout (the backend image)")
    source = page.read_text(encoding="utf-8")
    for line in (get_settings().assessment_consent_text, *STATEMENTS):
        assert line in source
    assert chr(8212) not in SESSION_TEXT


async def test_there_is_no_mode_route(candidate) -> None:
    factory = cw.sessions()
    world = await cw.seed(factory, candidate_id=candidate.candidate_id)
    try:
        with cw.client(candidate) as http:
            read = http.get(f"{cw.BASE}/conversations/links/{world.link}/mode")
            chosen = http.post(
                f"{cw.BASE}/conversations/links/{world.link}/mode",
                json={"mode": "video_interview"},
            )
        assert read.status_code in (404, 405)
        assert chosen.status_code in (404, 405)
        assert (await cw.conversation_row(factory, world)).mode == "conversational"
    finally:
        await cw.cleanup(factory, world)


async def test_a_session_begun_in_the_retired_mode_cannot_continue_as_a_conversation(
    candidate, monkeypatch
) -> None:
    """Migration 0123 relabelled every UNSTARTED video row. A started one is a
    row from before it, and its records belong to the other mode."""
    cw.quiet_models(monkeypatch)
    factory = cw.sessions()
    world = await cw.seed(factory, candidate_id=candidate.candidate_id, started=True)
    try:
        await cw.set_conversation(factory, world, mode="video_interview")
        with cw.client(candidate) as http:
            refused = http.post(f"{cw.BASE}/conversations/links/{world.link}/start")
        assert refused.status_code == 409
        assert "video interview" in refused.json()["detail"]
    finally:
        await cw.cleanup(factory, world)
