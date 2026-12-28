"""Regressions found by driving the product (docs/history/verification/JOURNEY_TEST_2026-12-11.md)."""
import asyncio
import inspect
import json
import uuid
from types import SimpleNamespace

from app.api import companies
from app.models.enums import Role
from app.services import email_render
from app.workers import tasks
from app.services.proctoring import phrasing


def test_bold_in_an_email_carries_a_real_style_attribute():
    html = email_render.text_to_html("Your code:\n\n**660927**")
    assert '<strong style="font-weight:700;color:#060E36">660927</strong>' in html
    assert "\\" not in html


def test_an_integrity_finding_never_stacks_two_verbs():
    # Every noted fact today (the typing and pointer facts went with the camera,
    # 2026-12-28; their stored rows fold into "A whole answer appeared at once").
    for event in phrasing._FINDINGS:
        for times in (1, 10):
            sentence = phrasing.finding_sentence(event, times=times, duration_ms=None)
            assert " was contained " not in sentence and " were contained " not in sentence
            assert " was showed " not in sentence and " were showed " not in sentence
    assert phrasing.finding_sentence(
        "WHOLE_ANSWER_AT_ONCE", times=10, duration_ms=None
    ) == "A whole answer appeared at once, ten times."


def test_a_blocked_offer_is_a_409_that_says_why_never_a_500():
    from app.main import app
    from app.services.bgv_workflow import BGVIncomplete

    handler = app.exception_handlers[BGVIncomplete]
    response = asyncio.run(handler(None, BGVIncomplete("Verify PayLeaf first.", "pending")))
    assert response.status_code == 409
    assert json.loads(response.body) == {"detail": "Verify PayLeaf first."}


def test_the_email_log_settle_statement_casts_every_use_of_status():
    # asyncpg refuses a name typed two ways, after the mail has already left.
    source = inspect.getsource(tasks._send_email_async)
    statement = source[source.index("UPDATE email_log SET status") : source.index("WHERE id = :id")]
    assert statement.count(":status AS varchar") == 3
    assert statement.count(":status") == 3


def test_deactivating_a_person_ends_their_sessions(monkeypatch):
    """Found live: a disabled recruiter's cookie still read jobs and billing."""
    person = SimpleNamespace(id=uuid.uuid4(), role=Role.recruiter, status=None)
    revoked: list = []

    async def _nothing(*args, **kwargs):
        return {}

    async def _load(*args, **kwargs):
        return person

    async def _revoke(user_id):
        revoked.append(user_id)

    class _Session:
        flush = staticmethod(_nothing)

        async def execute(self, *args, **kwargs):
            return SimpleNamespace(scalars=lambda: SimpleNamespace(all=lambda: []))

    monkeypatch.setattr(companies, "_load_staff", _load)
    monkeypatch.setattr(companies, "ensure_can_manage", lambda *a: None)
    monkeypatch.setattr(companies, "audit", _nothing)
    monkeypatch.setattr(companies, "_latest_invites", _nothing)
    monkeypatch.setattr(companies, "_department_name", _nothing)
    monkeypatch.setattr(companies, "_staff_out", lambda *a, **k: None)
    monkeypatch.setattr(companies.auth_sessions, "revoke_all", _revoke)

    actor = SimpleNamespace(role=Role.client, tenant_id=uuid.uuid4(), user_id=uuid.uuid4())
    asyncio.run(companies.deactivate_staff(person.id, user=actor, session=_Session()))

    assert revoked == [person.id]
