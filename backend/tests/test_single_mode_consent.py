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
from app.services.assessment_consent import (
    CHECKBOX_LABEL,
    CONSENT_REQUIRED_DETAIL,
    SHARING_TEXT,
    SHARING_VERSION,
    terms_for,
)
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


def test_the_consent_is_one_agreement_to_the_terms_and_privacy_policy() -> None:
    """Owner 2026-12-21 (walkthrough line 1246): one tick. W-106: under the full
    terms of the AI interview, one statement on each line."""
    settings = get_settings()
    text = settings.assessment_consent_text
    assert settings.assessment_consent_version == "2027-01-01.1"
    assert CHECKBOX_LABEL == "I agree, and the answers will be my own."
    assert SHARING_TEXT in text.splitlines()
    assert chr(8212) not in text + CHECKBOX_LABEL
    assert not hasattr(settings, "assessment_consent_text_video")
    assert not hasattr(settings, "assessment_consent_text_conversational")


async def test_the_screen_is_served_one_text_and_a_start_without_it_is_refused(
    candidate, monkeypatch
) -> None:
    factory = cw.sessions()
    world = await iw.seed(factory, candidate_id=candidate.candidate_id, consented=False)
    try:
        with iw.client(candidate) as http:
            shown = http.get(f"{cw.BASE}/conversations/links/{world.link}/consent")
            refused = http.post(f"{iw.BASE}/conversations/links/{world.link}/start")
            unticked = http.post(
                f"{cw.BASE}/conversations/links/{world.link}/consent",
                json={"agreed": False},
            )
            accepted = http.post(
                f"{cw.BASE}/conversations/links/{world.link}/consent",
                json=cw.agreed(),
            )
            started = http.post(f"{iw.BASE}/conversations/links/{world.link}/start")

        assert shown.status_code == 200, shown.text
        body = shown.json()
        assert body["consented"] is False
        assert body["consent"]["text"] == get_settings().assessment_consent_text
        assert body["consent"]["consent_version"] == "2027-01-01.1"
        assert body["consent"]["statements"] == list(terms_for().statements)
        assert body["consent"]["checkbox_label"] == CHECKBOX_LABEL
        assert "mode" not in body and "modes" not in body
        assert set(body["consent"]) == {
            "text", "statements", "checkbox_label", "voice_checkbox_label", "voice_version", "consent_version",
            "privacy_policy_version", "terms_version",
        }
        assert unticked.status_code == 422

        assert refused.status_code == 409
        assert refused.json()["detail"] == CONSENT_REQUIRED_DETAIL
        assert accepted.status_code == 200, accepted.text
        assert accepted.json()["consented"] is True
        assert "report_download" not in accepted.json()
        assert started.status_code == 200, started.text

        consents = await cw.committed(
            factory,
            "SELECT assessment_mode, consent_version, report_download FROM assessment_consents "
            "WHERE conversation_id = :c",
            c=str(world.conversation),
        )
        assert [
            (row.assessment_mode, row.consent_version, row.report_download) for row in consents
        ] == [("conversational", "2027-01-01.1", "consented")]
        # No per-item Stage B list, and the voice tick was not given: nothing
        # is recorded in the catalogue (owner, 2026-12-30).
        stage_b = await cw.committed(
            factory,
            "SELECT item_key, item_version FROM candidate_consents WHERE candidate_id = :c",
            c=str(candidate.candidate_id),
        )
        assert [tuple(row) for row in stage_b] == []
    finally:
        await cw.cleanup(factory, world)


async def test_everything_the_row_records_as_given_was_stated_on_the_screen(candidate, monkeypatch) -> None:
    """The committed row may say yes only to what the screen served."""
    factory = cw.sessions()
    world = await cw.seed(factory, candidate_id=candidate.candidate_id, consented=False)
    try:
        with iw.client(candidate) as http:
            url = f"{cw.BASE}/conversations/links/{world.link}/consent"
            shown = http.get(url).json()["consent"]
            assert http.post(url, json=cw.agreed()).status_code == 200
        [row] = await cw.committed(
            factory, "SELECT * FROM assessment_consents WHERE conversation_id = :c", c=str(world.conversation)
        )
        given = {name for name, value in row._mapping.items() if value in ("granted", "consented")}
        # consent_status is the agreement sentence itself. A new column that
        # records a yes fails here until the screen states it.
        assert given == {"consent_status", "report_download"}
        assert row.report_download_digest == hashlib.sha256(shown["text"].encode("utf-8")).hexdigest()
        assert row.report_download_version == SHARING_VERSION
        for version in ("consent_version", "privacy_policy_version", "terms_version"):
            assert getattr(row, version) == shown[version]
    finally:
        await cw.cleanup(factory, world)


def test_the_statements_have_no_em_dash() -> None:
    assert chr(8212) not in "".join(terms_for().statements)


async def test_there_is_no_mode_route(candidate) -> None:
    factory = cw.sessions()
    world = await cw.seed(factory, candidate_id=candidate.candidate_id)
    try:
        with iw.client(candidate) as http:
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


async def test_a_session_begun_in_the_retired_mode_restarts_as_the_interview(
    candidate, monkeypatch
) -> None:
    """An unfinished row of any earlier format is reset when it is opened
    (W-106, `assessment_conversation.restart`)."""
    factory = cw.sessions()
    world = await cw.seed(factory, candidate_id=candidate.candidate_id, started=True)
    try:
        await cw.set_conversation(factory, world, mode="video_interview")
        with iw.client(candidate) as http:
            assert http.get(f"{cw.BASE}/conversations/links/{world.link}/consent").status_code == 200
        row = await cw.conversation_row(factory, world)
        assert row.mode == "conversational" and row.started_at is None
    finally:
        await cw.cleanup(factory, world)
