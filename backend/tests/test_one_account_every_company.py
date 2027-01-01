"""One account for every job and every company (change document 2026-12-31,
section 11): a company that cannot see a person's record uploads their resume
onto a second one, and the signed-in person still goes directly to that job.

Over the real routes and database, each company inside its own row policies.
"""
from __future__ import annotations

import asyncio
import inspect
import re
import uuid

import pytest
from fastapi import Request, Response
from sqlalchemy import text

from app.api import auth, portal
from app.core.db import get_engine, superadmin_scope
from app.core.security import ACCESS_COOKIE, AUDIENCE_CANDIDATE, decode_token
from app.models.user import User
from app.schemas.auth import FirebaseSessionIn
from app.services import (
    assessment_invite, auth_sessions, candidate_identity, erasure, firebase_auth,
)
from app.services.firebase_auth import FirebaseIdentity
from tests import comms_world, evaluation_fixtures, invite_world
from tests.candidate_session import _cookie, close_candidate_session, create_candidate_session
from tests.test_invite_batch_credits import _bounce, _client, _correct, _invite, seeded  # noqa: F401
from tests.test_sourced_links import install_uploads, sourced


@pytest.fixture
async def people():
    made = []

    async def _register(email: str, **how):
        person = await create_candidate_session(comms_world.factory(), email=email, **how)
        made.append(person)
        return person

    yield _register
    for person in made:
        await close_candidate_session(comms_world.factory(), person)
    # Requests through the app use its own pool, on this test's loop.
    await get_engine().dispose()


def _address() -> str:
    return f"one.person.{uuid.uuid4().hex[:8]}@mailbox.in"


async def _run(sql: str, **params):
    return await invite_world.scalar(sql, {k: v if v is None else str(v) for k, v in params.items()})


async def _uploaded(seeded, email: str, *, name: str, phone: str):  # noqa: F811
    """A company holding its own record of this person, with a resume and a
    thread, on one job: (world, link, record, resume)."""
    world = await seeded(applicants=1, grant_subunits=0, matched=False)
    (link,) = world.links
    await evaluation_fixtures.bind(link, await evaluation_fixtures.freeze(world.job))
    record = world.candidate_for[link]
    await _run(
        "UPDATE candidates SET tenant_id = :t, email = :e, full_name = :n, phone = :p, "
        "consent_databank = false, created_at = now() WHERE id = :c RETURNING 1",
        t=world.tenant, e=email, n=name, p=phone, c=record,
    )
    resume = await _run(
        "INSERT INTO profiles (id, candidate_id, source_tenant_id, resume_text) "
        "VALUES (gen_random_uuid(), :c, :t, 'The resume') RETURNING id",
        c=record, t=world.tenant,
    )
    await _run("UPDATE job_candidate_links SET profile_id = :p WHERE id = :l RETURNING 1", p=resume, l=link)
    await _run(
        "INSERT INTO conversations (id, tenant_id, candidate_id, kind, subject, status, thread_token) "
        "VALUES (gen_random_uuid(), :t, :c, 'candidate', 'Your application', 'open', :k) RETURNING id",
        t=world.tenant, c=record, k=uuid.uuid4().hex,
    )
    return world, link, record, resume


async def _sent_link(world, link, email: str) -> str:
    """Invited over the real route; the worker mails this link."""
    with _client(world) as http:
        assert _invite(http, world, [link]).status_code == 202
    return assessment_invite.mint(link_id=link, email=email)


def _as(http, person):
    http.cookies.clear()
    http.cookies.update(person.cookies())
    return http


def _open(http, person, token: str) -> dict:
    return _as(http, person).get(f"/api/v2/assessments/invitations/{token}").json()


def _interview(http, person, link) -> int:
    return _as(http, person).get(
        f"/api/v2/assessments/conversations/links/{link}/readiness"
    ).status_code


async def _holder(link):
    return await _run("SELECT candidate_id FROM job_candidate_links WHERE id = :l", l=link)


async def _seen(world) -> list[dict]:
    """What this company's job page and candidate page show."""
    with _client(world) as http:
        listed = http.get(f"/api/v1/jobs/{world.job}/candidates")
        assert listed.status_code == 200, listed.text
        rows = []
        for row in listed.json()["results"]:
            page = http.get(f"/api/v1/candidates/{row['candidate_id']}/profile")
            threads = await _run(
                "SELECT count(*) FROM conversations WHERE tenant_id = :t AND candidate_id = :c",
                t=world.tenant, c=row["candidate_id"],
            )
            rows.append({
                "name": row["full_name"], "email": row["email"], "stage": row["status"],
                "page": page.status_code, "resume": page.json().get("id"), "threads": threads,
                "phone": (page.json().get("candidate") or {}).get("phone"),
            })
    return rows


async def _sign_in(person, *, verified: bool = True) -> None:
    async with comms_world.factory()() as session, session.begin():
        async with superadmin_scope(session):
            user = await session.get(User, person.user_id)
            await candidate_identity.link_on_sign_in(
                session, user,
                FirebaseIdentity(uid=user.firebase_uid, email=user.email, name=None,
                                 provider="password", email_verified=verified),
            )


async def test_a_second_company_cannot_see_the_account_and_makes_another_record(
    seeded, people, monkeypatch  # noqa: F811
) -> None:
    """The cause, over the real upload route."""
    email = _address()
    first, _, record, _ = await _uploaded(seeded, email, name="Asha Rao", phone="9811111111")
    person = await people(email)
    assert person.candidate_id == record
    second = await seeded(applicants=1, grant_subunits=0)
    await _run(
        "UPDATE jobs SET ratified_at = now() WHERE id = :j RETURNING 1", j=second.job
    )
    uploads = install_uploads(monkeypatch)
    with _client(second) as http:
        sent = http.post(
            f"/api/v1/candidates/jobs/{second.job}/upload-resume",
            data={"email": email, "resume_upload_id": sourced(uploads)},
        )
    assert sent.status_code == 201, sent.text
    other, link = sent.json()["candidate_id"], sent.json()["link_id"]
    assert other != str(record)
    await _sign_in(person)
    assert await _holder(link) == record
    await _run("DELETE FROM job_candidate_links WHERE id = :l RETURNING 1", l=link)
    await _run("DELETE FROM candidates WHERE id = :c RETURNING 1", c=other)


@pytest.mark.parametrize("verified", [True, False])
async def test_somebody_already_signed_in_opens_the_second_companys_interview(
    seeded, people, verified  # noqa: F811
) -> None:
    email = _address()
    first, first_link, _, first_resume = await _uploaded(
        seeded, email, name="Asha Rao", phone="9811111111"
    )
    person = await people(email, full_name="Asha Rao", email_verified=verified)
    second, link, other, resume = await _uploaded(
        seeded, email, name="Asha Rao", phone="9822222222"
    )
    token = await _sent_link(second, link, email)
    before = {world.tenant: await _seen(world) for world in (first, second)}
    with _client(second) as http:
        # No sign-in happens in between: the session was open all along.
        opened = _open(http, person, token)
        assert (opened["state"], opened["redirect_to"]) == ("ready", f"/portal/assessments/{link}")
        assert _interview(http, person, link) == 200
    assert await _holder(link) == person.candidate_id

    after = {world.tenant: await _seen(world) for world in (first, second)}
    for world in (first, second):
        (was,), (now,) = before[world.tenant], after[world.tenant]
        assert {k: v for k, v in now.items() if k != "phone"} == {
            k: v for k, v in was.items() if k != "phone"
        }
    # Nothing the first company wrote is shown to the second.
    assert after[second.tenant][0]["phone"] != "9811111111"
    assert (after[first.tenant][0]["resume"], after[second.tenant][0]["resume"]) == (
        str(first_resume), str(resume),
    )
    # Nothing is left on the second record, so it is gone.
    assert await _run("SELECT count(*) FROM candidates WHERE id = :c", c=other) == 0
    # An unproven address reaches only the company whose mailed link it held.
    if not verified:
        assert await _holder(first_link) != person.candidate_id


async def test_a_sign_in_brings_every_companys_application_for_a_proven_address_only(
    seeded, people  # noqa: F811
) -> None:
    email = _address()
    _, one, _, _ = await _uploaded(seeded, email, name="Asha Rao", phone="9811111111")
    _, two, _, _ = await _uploaded(seeded, email.upper(), name="A Rao", phone="9822222222")
    _, stranger, _, _ = await _uploaded(seeded, _address(), name="B Rao", phone="9833333333")
    person = await people(email, email_verified=False)
    await _sign_in(person, verified=False)
    assert person.candidate_id not in {await _holder(one), await _holder(two)}
    await _sign_in(person)
    await _sign_in(person)
    assert {await _holder(one), await _holder(two)} == {person.candidate_id}
    assert await _holder(stranger) != person.candidate_id
    assert await _run(
        "SELECT count(*) FROM audit_log WHERE action = :a AND target_id IN (:one, :two)",
        a=candidate_identity.ACTION_LINK_REHOMED, one=one, two=two,
    ) == 2


async def test_an_application_corrected_to_an_address_with_an_account_opens_for_it(
    seeded, people  # noqa: F811
) -> None:
    email = _address()
    await _uploaded(seeded, email, name="Asha Rao", phone="9811111111")
    person = await people(email)
    wrong = _address()
    second, link, _, _ = await _uploaded(seeded, wrong, name="Asha Rao", phone="9822222222")
    await _sent_link(second, link, wrong)
    await _bounce(second, link, "delivered")
    with _client(second) as http:
        sent = await _correct(http, link, email)
        assert sent.status_code == 202, sent.text
        body = await _run(
            "SELECT body FROM email_log WHERE job_candidate_link_id = :l AND status = 'queued'", l=link
        )
        token = re.search(r"/assessments/invite/([\w.\-]+)", body).group(1)
        assert _open(http, person, token)["state"] == "ready"
        assert _interview(http, person, link) == 200
    assert [row["page"] for row in await _seen(second)] == [200]


async def test_a_company_sees_the_application_of_a_person_another_company_uploaded(
    seeded, people  # noqa: F811
) -> None:
    """What applying on the portal does: the second company must see who applied,
    and the first company's own text goes no further than the first company."""
    email = _address()
    first, _, record, _ = await _uploaded(seeded, email, name="Asha (call after 6)", phone="9811111111")
    person = await people(email, full_name="Asha Rao")
    second, link, _, resume = await _uploaded(seeded, _address(), name="Else", phone="9822222222")
    async with comms_world.factory()() as session, session.begin():
        async with superadmin_scope(session):
            own = await candidate_identity.require_candidate(session, person.user_id)
            await candidate_identity.open_to_company(session, own, second.tenant)
    await _run("UPDATE job_candidate_links SET candidate_id = :c WHERE id = :l RETURNING 1", c=record, l=link)
    await _run("UPDATE profiles SET candidate_id = :c WHERE id = :p RETURNING 1", c=record, p=resume)
    (row,) = await _seen(second)
    assert (row["name"], row["page"], row["phone"]) == ("Asha Rao", 200, None)
    assert [(r["name"], r["page"]) for r in await _seen(first)] == [("Asha Rao", 200)]


async def _exists(record) -> bool:
    return await _run("SELECT count(*) FROM candidates WHERE id = :c", c=record) == 1


async def test_mail_and_search_text_go_with_the_application(seeded, people) -> None:  # noqa: F811
    email = _address()
    person = await people(email)
    world, link, record, resume = await _uploaded(seeded, email, name="Asha Rao", phone="9811111111")
    chunk = await _run(
        "INSERT INTO context_chunks (id, tenant_id, source_type, source_id, source_version, section_type, "
        " ordinal, content, content_sha256) VALUES (gen_random_uuid(), :t, 'resume', :p, '1', 'resume', 0, "
        " 'text', repeat('0', 64)) RETURNING id", t=world.tenant, p=resume,
    )
    mail = [
        await _run(
            "INSERT INTO email_log (id, tenant_id, email_type, recipient_email, candidate_id, "
            " job_candidate_link_id, subject, body, status) VALUES (gen_random_uuid(), :t, "
            " 'assessment_invitation', :e, :c, :l, 'S', 'B', 'sent') RETURNING id",
            t=world.tenant, e=email, c=record, l=about,
        )
        for about in (link, None)
    ]
    assert await _run("SELECT acl_candidate_id FROM context_chunks WHERE id = :i", i=chunk) == record
    await _sign_in(person)
    assert await _run("SELECT acl_candidate_id FROM context_chunks WHERE id = :i", i=chunk) == person.candidate_id
    for row in mail:
        assert await _run("SELECT candidate_id FROM email_log WHERE id = :i", i=row) == person.candidate_id
    assert not await _exists(record)


async def test_a_deleted_account_takes_what_a_move_left_behind_and_no_companys_own(
    seeded, people  # noqa: F811
) -> None:
    email = _address()
    person = await people(email, email_verified=False)
    used, moved_link, record, _ = await _uploaded(seeded, email, name="Asha Rao", phone="9811111111")
    other, other_link, second, _ = await _uploaded(seeded, _address(), name="Asha Rao", phone="9822222222")
    # The record also holds another company's application: kept at the move.
    await _run("UPDATE job_candidate_links SET candidate_id = :c WHERE id = :l RETURNING 1", c=record, l=other_link)
    await _run("UPDATE candidates SET email = :e WHERE id = :c RETURNING 1", e=email, c=second)
    token = await _sent_link(used, moved_link, email)
    with _client(used) as http:
        assert _open(http, person, token)["state"] == "ready"
    assert await _holder(other_link) == record and await _exists(record)
    # And a record a move before 2027-01-02 left with a resume on it.
    await _run("UPDATE profiles SET resume_public_id = 'left/behind.pdf' WHERE candidate_id = :c RETURNING 1", c=second)
    await _run(
        "INSERT INTO audit_log (id, action, metadata_json) VALUES (gen_random_uuid(), :a, "
        "jsonb_build_object('from', CAST(:s AS text), 'to', CAST(:o AS text))) RETURNING id",
        a=candidate_identity.ACTION_LINK_REHOMED, s=second, o=person.candidate_id,
    )
    # An earlier one still, in a circle with it.
    first = await _run(
        "INSERT INTO candidates (id, full_name) VALUES (gen_random_uuid(), 'Asha') RETURNING id"
    )
    for here, there in ((first, second), (second, first)):
        await _run(
            "INSERT INTO audit_log (id, action, metadata_json) VALUES (gen_random_uuid(), :a, "
            "jsonb_build_object('from', CAST(:s AS text), 'to', CAST(:o AS text))) RETURNING id",
            a=candidate_identity.ACTION_LINK_REHOMED, s=here, o=there,
        )
    async with comms_world.factory()() as session, session.begin():
        async with superadmin_scope(session):
            keys = await erasure.candidate_object_keys(session, person.candidate_id)
            await erasure.cascade_erasure(session, person.candidate_id)
    assert "left/behind.pdf" in {entry["key"] for entry in keys}
    assert not await _exists(person.candidate_id) and not await _exists(second)
    assert not await _exists(first)
    # The other company's applicant, and its page, are untouched.
    assert await _exists(record) and await _holder(other_link) == record


async def _own_application(world, person, *, status: str = "applied"):
    return await _run(
        "INSERT INTO job_candidate_links (id, tenant_id, job_id, candidate_id, source, status, "
        " validation_json) VALUES (gen_random_uuid(), :t, :j, :c, 'fresh', :s, "
        " '{\"notice\": \"30 days\"}') RETURNING id",
        t=world.tenant, j=world.job, c=person.candidate_id, s=status,
    )


@pytest.mark.parametrize("verified", [True, False])
async def test_a_person_who_also_applied_opens_the_invited_application(
    seeded, people, verified  # noqa: F811
) -> None:
    email = _address()
    person = await people(email, email_verified=verified)
    world, link, record, _ = await _uploaded(seeded, email, name="Asha Rao", phone="9811111111")
    mine = await _own_application(world, person)
    token = await _sent_link(world, link, email)
    with _client(world) as http:
        for _ in range(2):
            opened = _open(http, person, token)
            assert (opened["state"], opened["redirect_to"]) == ("ready", f"/portal/assessments/{link}")
        assert _interview(http, person, link) == 200
    # One person, one application, with the answers they gave.
    assert await _run("SELECT count(*) FROM job_candidate_links WHERE id = :l", l=mine) == 0
    assert await _run("SELECT validation_json->>'notice' FROM job_candidate_links WHERE id = :l", l=link) == "30 days"
    assert not await _exists(record)
    assert [row["page"] for row in await _seen(world)] == [200]


async def test_an_application_further_on_is_kept_and_opened_never_gone(
    seeded, people  # noqa: F811
) -> None:
    email = _address()
    person = await people(email)
    world, link, record, _ = await _uploaded(seeded, email, name="Asha Rao", phone="9811111111")
    mine = await _own_application(world, person, status="rejected")
    token = await _sent_link(world, link, email)
    with _client(world) as http:
        assert _open(http, person, token)["state"] == "not_invited"
        # Invited on their own application too: that one opens.
        await _run(
            "INSERT INTO assessment_conversations (id, tenant_id, job_id, job_candidate_link_id, grade, "
            " status, next_question_index, invitation_sent_at) SELECT gen_random_uuid(), tenant_id, job_id, "
            " CAST(:m AS uuid), grade, status, 0, now() FROM assessment_conversations "
            " WHERE job_candidate_link_id = :l RETURNING id", m=mine, l=link,
        )
        opened = _open(http, person, token)
    assert (opened["state"], opened["redirect_to"]) == ("ready", f"/portal/assessments/{mine}")
    assert await _holder(link) == record


@pytest.mark.parametrize("ended", ["status = 'rejected'", "archived_at = now()"])
async def test_an_invitation_that_ended_never_replaces_a_live_application(
    seeded, people, ended  # noqa: F811
) -> None:
    email = _address()
    person = await people(email, email_verified=False)
    world, link, _, _ = await _uploaded(seeded, email, name="Asha Rao", phone="9811111111")
    token = await _sent_link(world, link, email)
    await _run(f"UPDATE job_candidate_links SET {ended} WHERE id = :l RETURNING 1", l=link)
    mine = await _own_application(world, person)
    with _client(world) as http:
        assert _open(http, person, token)["state"] == "not_invited"
    assert await _holder(mine) == person.candidate_id


async def test_what_a_person_wrote_on_an_application_is_never_removed(seeded, people) -> None:  # noqa: F811
    email = _address()
    person = await people(email)
    world, link, _, _ = await _uploaded(seeded, email, name="Asha Rao", phone="9811111111")
    token = await _sent_link(world, link, email)
    mine = await _own_application(world, person)
    await _run(
        "INSERT INTO retention_period_events (id, tenant_id, job_candidate_link_id, candidate_id, period, question, records, version) "
        "VALUES (gen_random_uuid(), :t, :l, :c, '3_months', 'q', '[]', 1) RETURNING 1",
        t=world.tenant, l=mine, c=person.candidate_id,
    )
    with _client(world) as http:
        assert _open(http, person, token)["state"] == "not_invited"
    assert await _run("SELECT count(*) FROM retention_period_events WHERE job_candidate_link_id = :l", l=mine) == 1


async def test_somebody_elses_application_is_never_joined(seeded, people) -> None:  # noqa: F811
    email = _address()
    person = await people(email)
    world, link, record, _ = await _uploaded(seeded, email, name="Asha Rao", phone="9811111111")
    holder = await people(_address())
    await _run(
        "UPDATE job_candidate_links SET candidate_id = :c, assessment_email = :e WHERE id = :l RETURNING 1",
        c=holder.candidate_id, e=email, l=link,
    )
    mine = await _own_application(world, person)
    token = await _sent_link(world, link, email)
    with _client(world) as http:
        assert _open(http, person, token)["state"] == "not_invited"
    assert await _holder(link) == holder.candidate_id
    assert await _holder(mine) == person.candidate_id


# ── What a sign-in proves ───────────────────────────────────────────────────


async def _exchange(monkeypatch, *, uid: str, email: str, verified: bool = True, **form):
    """The sign-in route with this identity: (the account id, its session id)."""
    identity = FirebaseIdentity(
        uid=uid, email=email, name=None, provider="password", email_verified=verified
    )
    monkeypatch.setattr(firebase_auth, "verify_id_token", lambda _token: identity)
    response = Response()
    async with comms_world.factory()() as session, superadmin_scope(session):
        out = await auth.firebase_session(
            Request({"type": "http", "headers": [], "client": (f"client-{uuid.uuid4().hex}", 1)}),
            FirebaseSessionIn(id_token="t" * 40, captcha_purpose="candidate_login", **form),
            response, session,
        )
    sid = decode_token(_cookie(response, ACCESS_COOKIE), audience=AUDIENCE_CANDIDATE)["sid"]
    return out.user.id, sid


async def _uid(person) -> str:
    return await _run("SELECT firebase_uid FROM users WHERE id = :u", u=person.user_id)


async def test_a_sign_in_proves_only_its_own_address(seeded, people, monkeypatch) -> None:  # noqa: F811
    email = _address()
    person = await people(email, email_verified=False)
    _, link, record, _ = await _uploaded(seeded, email, name="Asha Rao", phone="9811111111")
    uid = await _uid(person)
    # The account still opens, and nothing of its address is proven or moved.
    opened, _ = await _exchange(monkeypatch, uid=uid, email=_address())
    assert opened == person.user_id
    assert await _holder(link) == record
    assert await _run("SELECT email_verified_at FROM users WHERE id = :u", u=person.user_id) is None
    assert await _run("SELECT email FROM users WHERE id = :u", u=person.user_id) == email
    await _exchange(monkeypatch, uid=uid, email=email.upper())
    assert await _holder(link) == person.candidate_id
    assert await _run("SELECT email_verified_at FROM users WHERE id = :u", u=person.user_id)


async def test_the_first_proof_of_an_address_ends_the_sessions_before_it(people, monkeypatch) -> None:
    email = _address()
    person = await people(email, email_verified=False)
    uid = await _uid(person)

    async def alive(sid) -> bool:
        return await auth_sessions.validate(sid, person.user_id, touch=False)

    _, again = await _exchange(monkeypatch, uid=uid, email=email, verified=False)
    assert await alive(person.sid) and await alive(again)
    _, proven = await _exchange(monkeypatch, uid=uid, email=email)
    assert not await alive(person.sid) and not await alive(again) and await alive(proven)
    # Known by now: another device keeps its session.
    _, second = await _exchange(monkeypatch, uid=uid, email=email)
    assert await alive(proven) and await alive(second)
    # Another identity for the same address takes the account over whole.
    _, other = await _exchange(monkeypatch, uid=f"fbuid-{uuid.uuid4().hex}", email=email)
    assert not await alive(proven) and not await alive(second) and await alive(other)


async def test_the_application_is_locked_before_its_record(seeded, people) -> None:  # noqa: F811
    """One order everywhere (`resend_invitation` takes them this way round)."""
    email = _address()
    person = await people(email)
    _, link, record, _ = await _uploaded(seeded, email, name="Asha Rao", phone="9811111111")
    async with comms_world.factory()() as session, session.begin():
        async with superadmin_scope(session):
            await session.execute(
                text("SELECT 1 FROM job_candidate_links WHERE id = :l FOR UPDATE"), {"l": str(link)}
            )
            moving = asyncio.create_task(_sign_in(person))
            await asyncio.sleep(1)
            await session.execute(
                text("SELECT 1 FROM candidates WHERE id = :c FOR UPDATE NOWAIT"), {"c": str(record)}
            )
    await moving
    assert await _holder(link) == person.candidate_id


def test_applying_opens_the_record_to_the_company_applied_to() -> None:
    source = inspect.getsource(portal.apply_to_job)
    assert "candidate_identity.open_to_company(session, candidate, job.tenant_id)" in source
