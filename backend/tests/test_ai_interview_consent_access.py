"""The AI interview's consent, its sharing rule, support's withdrawal and the
one charge (W-106, owner spec sections 9 and 10). Against the real database
and the real routes; the candidate uses a real session.
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

import pytest
from fastapi import HTTPException

from app.core.config import get_settings
from app.core.security import AUDIENCE_ORG, AUDIENCE_OWNER, create_access_token
from app.services import assessment_consent, report_access
from tests import conversation_world as cw
from tests.candidate_session import close_candidate_session, create_candidate_session

LABEL = "I agree, and the answers will be my own."
ACCESS = "/api/v2/report-access"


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


def test_the_start_screen_is_the_build_documents_text_with_the_audio_consent() -> None:
    """Final Build Document section 5, "Start screen" (owner, 2026-12-28): the
    text word for word, the audio consent in it, nothing about video."""
    settings = get_settings()
    terms = assessment_consent.terms_for()
    assert terms.checkbox_label == LABEL
    assert len(terms.statements) == 8
    assert assessment_consent.SHARING_TEXT in terms.statements
    assert "Please keep 90 minutes free. Many conversations can end earlier." in terms.statements
    # The owner's words about the browser (2027-01-01); the voice consent is
    # still its own tick.
    assert (
        "You may speak or type. If you speak, your browser changes your voice into text. Depending on "
        "your device, this happens on your computer or through the speech service of Google (Chrome) or "
        "Apple (Safari), under their terms. Vivekium receives and stores only the text."
    ) in terms.statements
    # The second-voice check is dropped (register W-129).
    assert terms.statements[-1] == (
        "Please answer in your own words, on one device, and stay on this screen. We note if "
        "you leave the screen or paste text."
    )
    assert not any(word in terms.text.lower() for word in ("video", "camera", "recording", "lower your result"))
    assert chr(8212) not in terms.text + LABEL
    assert (
        settings.assessment_consent_version,
        settings.assessment_terms_version,
        settings.assessment_privacy_policy_version,
    ) == ("2027-01-01.1", "2027-01-01", "2027-01-01")
    assert assessment_consent.SHARING_VERSION == 3


async def _require(factory, world) -> None:
    from app.models.assessment import AssessmentConversation

    async with factory() as s:
        async with s.begin():
            async with cw.superadmin_scope(s):
                conversation = await s.get(AssessmentConversation, world.conversation)
                await assessment_consent.require_consent(s, conversation)


async def test_an_old_tick_is_asked_again_and_the_row_is_updated_in_place(candidate) -> None:
    factory = cw.sessions()
    # Seeded with consent_version "test": the tick of the old format.
    world = await cw.seed(factory, candidate_id=candidate.candidate_id, consented=True)
    url = f"{cw.BASE}/conversations/links/{world.link}/consent"
    try:
        with pytest.raises(HTTPException) as refused:
            await _require(factory, world)
        assert refused.value.status_code == 409
        with cw.client(candidate) as http:
            shown = http.get(url)
            unticked = http.post(url, json={"agreed": False})
            accepted = http.post(url, json={"agreed": True})
        assert shown.status_code == 200, shown.text
        body = shown.json()
        assert body["consented"] is False
        assert body["consent"]["checkbox_label"] == LABEL
        assert body["consent"]["statements"] == list(assessment_consent.terms_for().statements)
        assert body["consent"]["consent_version"] == "2027-01-01.1"
        assert unticked.status_code == 422
        assert accepted.status_code == 200 and accepted.json()["consented"] is True
        rows = await cw.committed(
            factory,
            "SELECT consent_version, report_download, report_download_version "
            "FROM assessment_consents WHERE job_candidate_link_id = :l",
            l=str(world.link),
        )
        assert [tuple(row) for row in rows] == [("2027-01-01.1", "consented", 3)]
        await _require(factory, world)
    finally:
        await cw.cleanup(factory, world)


def _facts(word: str, version: int) -> report_access.AccessFacts:
    return report_access.AccessFacts(word, None, None, None, version=version)


def test_the_ai_interview_consent_opens_the_report_and_its_refusal_closes_it() -> None:
    now = datetime.now(timezone.utc)
    shared = report_access.sharing(_facts("consented", 3), now)
    assert (shared.read, shared.download) == (None, None)
    # There is no video any more (owner, 2026-12-28): the decision has no video verb.
    assert set(vars(shared)) == {"read", "download"}
    for word in ("declined", "withdrawn"):
        closed = report_access.sharing(_facts(word, 3), now)
        assert closed.read is not None and closed.download is not None


async def test_support_records_a_withdrawal_and_the_candidate_has_no_route(candidate) -> None:
    from fastapi.testclient import TestClient

    from app.main import app

    factory = cw.sessions()
    world = await cw.seed(factory, candidate_id=candidate.candidate_id, consented=True)
    staff = uuid.uuid4()
    try:
        await cw.committed(
            factory,
            "UPDATE assessment_consents SET report_download = 'consented', "
            "report_download_version = 3 WHERE conversation_id = :c RETURNING id",
            c=str(world.conversation),
        )
        await cw.committed(
            factory,
            "INSERT INTO users (id, email, full_name, role, status) "
            "VALUES (:id, :email, 'Support', 'super_admin', 'active') RETURNING id",
            id=str(staff), email=f"{staff}@support.test",
        )
        owner = {"Authorization": f"Bearer {create_access_token(staff, 'super_admin', None, audience=AUDIENCE_OWNER)}"}
        company = {"Authorization": f"Bearer {create_access_token(staff, 'client', world.tenant, audience=AUDIENCE_ORG)}"}
        with cw.client(candidate) as http:
            gone = http.post(f"{ACCESS}/me/links/{world.link}/withdraw")
            mine = http.get(f"{ACCESS}/me/links/{world.link}").json()
        assert gone.status_code in (404, 405)
        assert not any("withdraw" in key for key in mine) and mine["tick_text"] == assessment_consent.SHARING_TEXT
        with TestClient(app) as http:
            other = http.post(
                f"{ACCESS}/staff/tenants/{uuid.uuid4()}/links/{world.link}/withdraw", headers=owner
            )
            refused = http.post(
                f"{ACCESS}/staff/tenants/{world.tenant}/links/{world.link}/withdraw", headers=company
            )
            done = http.post(
                f"{ACCESS}/staff/tenants/{world.tenant}/links/{world.link}/withdraw", headers=owner
            )
        assert other.status_code == 404
        assert refused.status_code in (401, 403)
        assert done.status_code == 200, done.text
        assert done.json() == {"report_download": "Withdrawn"}
        (row,) = await cw.committed(
            factory,
            "SELECT report_download, report_download_withdrawn_at FROM assessment_consents "
            "WHERE conversation_id = :c", c=str(world.conversation),
        )
        assert row[0] == "withdrawn" and row[1] is not None
        audit = await cw.committed(
            factory,
            "SELECT actor_user_id FROM audit_log WHERE action = 'report_access.withdrawn' "
            "AND application_id = :l", l=str(world.link),
        )
        assert [r[0] for r in audit] == [staff]
    finally:
        # The audit log is insert only, so its row stays.
        await cw.cleanup(factory, world)
        await cw.committed(factory, "DELETE FROM users WHERE id = :u RETURNING id", u=str(staff))


async def test_a_restarted_assessment_is_charged_once(candidate) -> None:
    """Credits are used once per application when its V-HINT report is ready
    (final build document, section 11), keyed on the application, so an
    assessment restarted in the AI interview format uses its credits once,
    however it got there. `restart.reset_if_older` is simulated by clearing
    the start, which is what it does to the fields that matter."""
    from app.models.job import Job
    from app.services import credits

    factory = cw.sessions()
    world = await cw.seed(factory, candidate_id=candidate.candidate_id, started=True)

    async def complete() -> bool:
        async with factory() as s:
            async with s.begin():
                async with cw.superadmin_scope(s):
                    job = await s.get(Job, world.job)
                    return await credits.charge_report(
                        s, tenant_id=world.tenant, link_id=world.link, job=job
                    )

    try:
        await cw.set_conversation(factory, world, started_at=None, deadline_at=None)
        await cw.set_conversation(factory, world, started_at=datetime.now(timezone.utc))
        assert await complete() is True
        assert await complete() is False
        charged = await cw.committed(
            factory,
            "SELECT count(*) FROM credit_ledger WHERE job_candidate_link_id = :l "
            "AND event_type = 'report_ready'",
            l=str(world.link),
        )
        assert charged[0][0] == 1
    finally:
        await cw.cleanup(factory, world)


async def test_a_withdrawal_closes_the_consent_and_a_new_tick_never_reopens_video(
    candidate,
) -> None:
    """v2 consent, then the start screen's consent replaces it in place (no
    video consent is carried over since 2026-12-28), then support withdraws,
    then the candidate consents again: the video stays closed."""
    factory = cw.sessions()
    world = await cw.seed(factory, candidate_id=candidate.candidate_id, consented=True)
    url = f"{cw.BASE}/conversations/links/{world.link}/consent"

    async def in_scope(work):
        async with factory() as s:
            async with s.begin():
                async with cw.superadmin_scope(s):
                    return await work(s)

    try:
        await cw.committed(
            factory,
            "UPDATE assessment_consents SET report_download = 'consented', "
            "report_download_version = 2 WHERE conversation_id = :c RETURNING id",
            c=str(world.conversation),
        )
        # One client for both ticks: the app's pool lives on the client's loop.
        with cw.client(candidate) as http:
            assert http.post(url, json={"agreed": True}).status_code == 200
            await in_scope(lambda s: report_access.withdraw(
                s, link_id=world.link, candidate_id=candidate.candidate_id,
            ))
            words = await cw.committed(
                factory,
                "SELECT report_download, report_download_withdrawn_at IS NOT NULL "
                "FROM assessment_consents WHERE job_candidate_link_id = :l ORDER BY consented_at",
                l=str(world.link),
            )
            assert [tuple(row) for row in words] == [("withdrawn", True)]
            assert http.post(url, json={"agreed": True}).status_code == 200
        shared = await in_scope(lambda s: report_access.load_sharing(s, world.link))
        assert (shared.read, shared.download) == (None, None)
    finally:
        await cw.cleanup(factory, world)
