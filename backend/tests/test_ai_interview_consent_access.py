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

LABEL = (
    "I agree and consent to Vivekium's Terms of Service and Privacy Policy, and to "
    "the collection and AI analysis of my answers."
)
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


def test_the_terms_say_no_video_and_name_the_support_address() -> None:
    settings = get_settings()
    terms = assessment_consent.terms_for()
    assert terms.checkbox_label == LABEL
    assert len(terms.statements) == 9
    assert assessment_consent.SHARING_TEXT in terms.statements
    assert "contact@vivekium.com" in terms.text and "No video is taken." in terms.text
    assert not any(word in terms.text.lower() for word in ("camera", "recording", "record the session"))
    assert chr(8212) not in terms.text + LABEL
    assert (
        settings.assessment_consent_version,
        settings.assessment_terms_version,
        settings.assessment_privacy_policy_version,
    ) == ("2026-12-25.1", "2026-12-25", "2026-12-25")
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
        assert body["consent"]["consent_version"] == "2026-12-25.1"
        assert unticked.status_code == 422
        assert accepted.status_code == 200 and accepted.json()["consented"] is True
        rows = await cw.committed(
            factory,
            "SELECT consent_version, report_download, report_download_version "
            "FROM assessment_consents WHERE job_candidate_link_id = :l",
            l=str(world.link),
        )
        assert [tuple(row) for row in rows] == [("2026-12-25.1", "consented", 3)]
        await _require(factory, world)
    finally:
        await cw.cleanup(factory, world)


async def test_a_video_consent_keeps_its_recordings_when_the_candidate_consents_again(
    candidate,
) -> None:
    factory = cw.sessions()
    world = await cw.seed(factory, candidate_id=candidate.candidate_id, consented=True)
    try:
        await cw.committed(
            factory,
            "UPDATE assessment_consents SET report_download = 'consented', "
            "report_download_version = 2 WHERE conversation_id = :c RETURNING id",
            c=str(world.conversation),
        )
        with cw.client(candidate) as http:
            url = f"{cw.BASE}/conversations/links/{world.link}/consent"
            assert http.post(url, json={"agreed": True}).status_code == 200
        rows = await cw.committed(
            factory,
            "SELECT conversation_id, report_download_version FROM assessment_consents "
            "WHERE job_candidate_link_id = :l ORDER BY consented_at",
            l=str(world.link),
        )
        assert [(row[0], row[1]) for row in rows] == [(None, 2), (world.conversation, 3)]
        async with factory() as s:
            async with s.begin():
                async with cw.superadmin_scope(s):
                    shared = await report_access.load_sharing(s, world.link)
        assert (shared.read, shared.watch, shared.keep_video) == (None, None, None)
    finally:
        await cw.cleanup(factory, world)


def _facts(word: str, version: int, video: bool = False) -> report_access.AccessFacts:
    return report_access.AccessFacts(word, None, None, None, version=version, video_consented=video)


def test_the_ai_interview_consent_opens_the_report_and_never_a_video() -> None:
    now = datetime.now(timezone.utc)
    shared = report_access.sharing(_facts("consented", 3), now)
    no_video = (403, report_access.VIDEO_NOT_SHARED)
    assert (shared.read, shared.download) == (None, None)
    assert (shared.watch, shared.keep_video) == (no_video, no_video)
    video = report_access.sharing(_facts("consented", 2), now)
    assert (video.watch, video.keep_video) == (None, None)
    for word in ("declined", "withdrawn"):
        closed = report_access.sharing(_facts(word, 3, video=True), now)
        assert closed.read is not None and closed.watch == no_video


async def test_support_records_a_withdrawal_and_the_candidate_has_no_route(candidate) -> None:
    from httpx import ASGITransport, AsyncClient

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
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as http:
            other = await http.post(
                f"{ACCESS}/staff/tenants/{uuid.uuid4()}/links/{world.link}/withdraw", headers=owner
            )
            refused = await http.post(
                f"{ACCESS}/staff/tenants/{world.tenant}/links/{world.link}/withdraw", headers=company
            )
            done = await http.post(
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
    """Charging is on completion with a ledger key per conversation, so an
    assessment restarted in the AI interview format and completed uses one
    credit, however it got there. `restart.reset_if_older` is simulated by
    clearing the start, which is what it does to the fields that matter."""
    from app.services import credit_reconciliation

    factory = cw.sessions()
    world = await cw.seed(factory, candidate_id=candidate.candidate_id, started=True)

    async def complete() -> bool:
        async with factory() as s:
            async with s.begin():
                async with cw.superadmin_scope(s):
                    return await credit_reconciliation.charge_completed(
                        s, conversation_id=world.conversation, tenant_id=world.tenant,
                        job_candidate_link_id=world.link,
                    )

    try:
        await cw.set_conversation(factory, world, started_at=None, deadline_at=None)
        await cw.set_conversation(factory, world, started_at=datetime.now(timezone.utc))
        assert await complete() is True
        assert await complete() is False
        charged = await cw.committed(
            factory,
            "SELECT count(*) FROM credit_ledger WHERE job_candidate_link_id = :l "
            "AND event_type = 'completed_assessment'",
            l=str(world.link),
        )
        assert charged[0][0] == 1
    finally:
        await cw.cleanup(factory, world)


async def test_a_withdrawal_closes_every_earlier_consent_and_a_new_tick_never_reopens_video(
    candidate,
) -> None:
    """v2 consent, then the AI interview's v3 consent, then support withdraws,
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
            assert [tuple(row) for row in words] == [("withdrawn", True), ("withdrawn", True)]
            assert http.post(url, json={"agreed": True}).status_code == 200
        shared = await in_scope(lambda s: report_access.load_sharing(s, world.link))
        no_video = (403, report_access.VIDEO_NOT_SHARED)
        assert (shared.read, shared.download) == (None, None)
        assert (shared.watch, shared.keep_video) == (no_video, no_video)
    finally:
        await cw.cleanup(factory, world)
