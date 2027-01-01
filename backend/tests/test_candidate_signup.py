"""One candidate, one email, one mobile number, one account (2026-12-31, 11).

Against the real database and the real exchange: only the Google call that
verifies a token is replaced, and the request limiter's counter is real. Every
assertion about a row reads it back on a second connection.
"""
from __future__ import annotations

import ast
import asyncio
import pathlib
import random
import uuid

import httpx
import pytest
from fastapi import HTTPException, Request, Response
from sqlalchemy import func, select, text, update
from sqlalchemy.exc import IntegrityError

from app.api.assessment_conversation import resolve_invitation
from app.api.auth import firebase_session
from app.api.deps import CurrentUser
from app.core.db import get_engine, superadmin_scope
from app.main import app
from app.models.assessment import AssessmentConversation
from app.models.candidate import Candidate, JobCandidateLink
from app.models.enums import PipelineStatus, LinkSource, Role, UserStatus
from app.models.user import User
from app.schemas.auth import FirebaseSessionIn
from app.services import assessment_invite, candidate_data_export, candidate_signup, firebase_auth
from app.services.erasure import cascade_erasure
from app.services.firebase_auth import FirebaseIdentity
from tests.candidate_session import create_candidate_session
from tests.portal_fixtures import drop_employer, engine_and_factory, scalar, seed_employer

APP = pathlib.Path(__file__).resolve().parents[1] / "app"
DOMAIN = "signup.vivekium.test"


@pytest.fixture
async def factory():
    engine, made = engine_and_factory()
    try:
        yield made
    finally:
        async with made() as session, session.begin():
            async with superadmin_scope(session):
                for table in ("candidates", "users"):
                    await session.execute(
                        text(f"DELETE FROM {table} WHERE email LIKE :mine"), {"mine": f"%@{DOMAIN}"}
                    )
        await engine.dispose()
        # Requests through the app use its own pool, on this test's loop.
        await get_engine().dispose()


def _email() -> str:
    return f"{uuid.uuid4().hex}@{DOMAIN}"


def _mobile() -> str:
    return f"9{random.randrange(10**9):09d}"


def _identity(email: str, *, verified: bool = True) -> FirebaseIdentity:
    return FirebaseIdentity(
        uid=f"fbuid-{uuid.uuid4().hex}", email=email, name="Sign Up Test",
        provider="google.com" if verified else "password", email_verified=verified,
    )


async def _exchange(factory, monkeypatch, identity, *, purpose="candidate_register", **extra):
    monkeypatch.setattr(firebase_auth, "verify_id_token", lambda _token: identity)
    async with factory() as session, superadmin_scope(session):
        return await firebase_session(
            Request({"type": "http", "headers": [], "client": (f"client-{uuid.uuid4().hex}", 1)}),
            FirebaseSessionIn(id_token="t" * 40, captcha_purpose=purpose, **extra),
            Response(),
            session,
        )


async def _accounts(factory, email: str) -> int:
    return await scalar(
        factory, "SELECT count(*) FROM users WHERE lower(email) = :e", e=email.lower()
    )


async def _invited(factory, email: str, *, phone: str | None = None, **changes):
    """An application a company uploaded and invited: (employer, link id, token)."""
    employer = await seed_employer(factory, jobs=1)
    async with factory() as session, session.begin():
        async with superadmin_scope(session):
            record = Candidate(
                tenant_id=employer.tenant_id, email=email, full_name="Sourced", phone=phone
            )
            session.add(record)
            await session.flush()
            link = JobCandidateLink(
                tenant_id=employer.tenant_id, job_id=employer.job_ids[0],
                candidate_id=record.id, source=LinkSource.fresh,
                status=PipelineStatus.sourced, **changes,
            )
            session.add(link)
            await session.flush()
            session.add(AssessmentConversation(
                tenant_id=employer.tenant_id, job_id=link.job_id, job_candidate_link_id=link.id,
                grade="non_managerial", status="active", next_question_index=0,
                invitation_sent_at=func.now(),
            ))
            link_id = link.id
    return employer, link_id, assessment_invite.mint(link_id=link_id, email=email)


# ── The mobile number ───────────────────────────────────────────────────────


@pytest.mark.parametrize("purpose", ["candidate_register", "candidate_login"])
async def test_nobody_new_has_an_account_before_the_mobile_number(
    factory, monkeypatch, purpose
) -> None:
    """Google on either page: the exchange asks, and only the number makes a row."""
    identity = _identity(_email())
    asked = await _exchange(factory, monkeypatch, identity, purpose=purpose)
    assert asked.step == "mobile" and asked.user is None
    assert await _accounts(factory, identity.email) == 0

    mobile = _mobile()
    made = await _exchange(
        factory, monkeypatch, identity, purpose=purpose, mobile=f"0{mobile[:5]} {mobile[5:]}"
    )
    assert made.step is None and made.user is not None
    assert await scalar(
        factory, "SELECT candidate_mobile FROM users WHERE id = :u", u=str(made.user.id)
    ) == f"+91{mobile}"
    # The next sign-in asks nothing.
    again = await _exchange(factory, monkeypatch, identity, purpose="candidate_login")
    assert again.step is None and again.user.id == made.user.id


async def test_what_is_not_a_mobile_number_makes_no_account(factory, monkeypatch) -> None:
    identity = _identity(_email())
    with pytest.raises(HTTPException) as refused:
        await _exchange(factory, monkeypatch, identity, mobile="12345")
    assert refused.value.status_code == 422
    assert await _accounts(factory, identity.email) == 0


async def test_a_number_in_another_account_makes_no_second_one(factory, monkeypatch) -> None:
    mobile = _mobile()
    first, second = _identity(_email()), _identity(_email())
    await _exchange(factory, monkeypatch, first, mobile=f"+91 {mobile}")
    for typed in (mobile, f"0091-{mobile}", f"(0){mobile[:5]} {mobile[5:]}"):
        with pytest.raises(HTTPException) as refused:
            await _exchange(factory, monkeypatch, second, mobile=typed)
        assert refused.value.status_code == 409
        assert refused.value.detail == (
            "You already have a Vivekium account. Please log in with your first email."
        )
    assert await _accounts(factory, second.email) == 0


async def test_two_sign_ups_at_once_with_one_number_make_one_account(factory, monkeypatch) -> None:
    mobile = _mobile()
    people = {f"token-{n}-" + "t" * 40: _identity(_email()) for n in range(4)}
    monkeypatch.setattr(firebase_auth, "verify_id_token", lambda token: people[token])

    async def sign_up(token: str):
        async with factory() as session, superadmin_scope(session):
            return await firebase_session(
                Request({"type": "http", "headers": []}),
                FirebaseSessionIn(
                    id_token=token, captcha_purpose="candidate_register", mobile=mobile
                ),
                Response(),
                session,
            )

    outcomes = await asyncio.gather(*(sign_up(t) for t in people), return_exceptions=True)
    refused = [o for o in outcomes if isinstance(o, HTTPException)]
    assert len(refused) == 3 and {r.status_code for r in refused} == {409}
    assert await scalar(
        factory, "SELECT count(*) FROM users WHERE candidate_mobile = :m", m=f"+91{mobile}"
    ) == 1


async def test_one_person_submitting_twice_at_once_gets_one_account(factory, monkeypatch) -> None:
    identity = _identity(_email())
    mobile = _mobile()
    outcomes = await asyncio.gather(
        *(_exchange(factory, monkeypatch, identity, mobile=mobile) for _ in range(3))
    )
    assert len({out.user.id for out in outcomes}) == 1
    assert await _accounts(factory, identity.email) == 1


async def test_the_database_itself_refuses_a_second_holder(factory) -> None:
    """A writer that forgets the service still cannot make two; a demo row and
    a real one may carry the same number."""
    mobile = f"+91{_mobile()}"

    def account(**changes) -> User:
        return User(
            role=Role.candidate, email=_email(), status=UserStatus.active, tenant_id=None,
            candidate_mobile=mobile, **changes,
        )

    async with factory() as session, session.begin():
        async with superadmin_scope(session):
            session.add_all([account(), account(public_demo=True)])
    with pytest.raises(IntegrityError):
        async with factory() as session, session.begin():
            async with superadmin_scope(session):
                session.add(account())


async def test_tries_at_numbers_are_limited(factory, monkeypatch) -> None:
    identity = _identity(_email())
    for _ in range(candidate_signup.TRIES_PER_IDENTITY):
        with pytest.raises(HTTPException) as refused:
            await _exchange(factory, monkeypatch, identity, mobile="12345")
        assert refused.value.status_code == 422
    with pytest.raises(HTTPException) as refused:
        await _exchange(factory, monkeypatch, identity, mobile=_mobile())
    assert refused.value.status_code == 429
    assert await _accounts(factory, identity.email) == 0


async def test_one_connection_tries_fewer_numbers_without_proof_or_invitation(
    factory, monkeypatch
) -> None:
    """A campus shares one connection, and its candidates come invited."""
    limits = []

    async def counted(identifier, limit):
        if identifier.startswith("ip"):
            limits.append(limit)

    monkeypatch.setattr(candidate_signup, "_count_try", counted)
    email = _email()
    employer, _, token = await _invited(factory, email)
    try:
        for identity, more in (
            (_identity(_email()), {}), (_identity(_email(), verified=False), {}),
            (_identity(email, verified=False), {"invite": token}),
        ):
            await _exchange(factory, monkeypatch, identity, mobile=_mobile(), **more)
    finally:
        await drop_employer(factory, employer)
    assert limits == [300, 60, 300]


# ── The email ───────────────────────────────────────────────────────────────


async def test_an_unproven_address_of_another_account_gets_the_same_sentence(
    factory, monkeypatch
) -> None:
    """SEC-A01 stays: the unverified identity opens nothing. It is told what a
    person with two sign-ins needs to do, and never which address."""
    email = _email()
    await _exchange(factory, monkeypatch, _identity(email), mobile=_mobile())
    stranger = _identity(email, verified=False)
    with pytest.raises(HTTPException) as refused:
        await _exchange(factory, monkeypatch, stranger, mobile=_mobile())
    assert (refused.value.status_code, refused.value.detail) == (
        409, candidate_signup.ALREADY_HAVE_ACCOUNT_DETAIL
    )
    with pytest.raises(HTTPException) as refused:
        await _exchange(factory, monkeypatch, stranger, purpose="candidate_login")
    assert refused.value.status_code == 403
    assert await _accounts(factory, email) == 1


async def test_an_invitation_makes_an_account_for_the_invited_address_only(
    factory, monkeypatch
) -> None:
    invited = _email()
    employer, _, token = await _invited(factory, invited)
    try:
        for verified in (True, False):
            other = _identity(_email(), verified=verified)
            with pytest.raises(HTTPException) as refused:
                await _exchange(factory, monkeypatch, other, invite=token, mobile=_mobile())
            assert refused.value.status_code == 422
            assert refused.value.detail == candidate_signup.INVITED_EMAIL_DETAIL
            assert invited not in refused.value.detail
            assert await _accounts(factory, other.email) == 0
        made = await _exchange(
            factory, monkeypatch, _identity(invited.upper()), invite=token, mobile=_mobile()
        )
        assert made.user is not None
    finally:
        await drop_employer(factory, employer)


async def test_a_link_sent_to_a_corrected_address_makes_no_account(factory, monkeypatch) -> None:
    invited = _email()
    employer, _, token = await _invited(factory, invited, assessment_email=_email())
    try:
        for bad in (token, "not-a-token"):
            with pytest.raises(HTTPException) as refused:
                await _exchange(
                    factory, monkeypatch, _identity(invited), invite=bad, mobile=_mobile()
                )
            assert refused.value.detail == candidate_signup.INVITE_UNUSABLE_DETAIL
        assert await _accounts(factory, invited) == 0
    finally:
        await drop_employer(factory, employer)


# ── "Is this number correct?" ───────────────────────────────────────────────


async def test_a_number_other_than_the_resumes_is_questioned_once(factory, monkeypatch) -> None:
    invited, on_resume, typed = _email(), _mobile(), _mobile()
    employer, _, token = await _invited(factory, invited, phone=f"+91-{on_resume}")
    identity = _identity(invited, verified=False)
    try:
        asked = await _exchange(factory, monkeypatch, identity, invite=token, mobile=typed)
        assert asked.step == "confirm_mobile"
        assert on_resume not in asked.model_dump_json()
        assert await _accounts(factory, invited) == 0
        made = await _exchange(
            factory, monkeypatch, identity, invite=token, mobile=typed, mobile_confirmed=True
        )
        assert made.step is None and made.user is not None
    finally:
        await drop_employer(factory, employer)


@pytest.mark.parametrize("phone", [None, "", "see LinkedIn", "same"])
async def test_no_question_without_a_different_number_on_the_resume(
    factory, monkeypatch, phone
) -> None:
    invited, mobile = _email(), _mobile()
    employer, _, token = await _invited(
        factory, invited, phone=f"0{mobile}" if phone == "same" else phone
    )
    try:
        made = await _exchange(
            factory, monkeypatch, _identity(invited), invite=token, mobile=mobile
        )
        assert made.step is None and made.user is not None
    finally:
        await drop_employer(factory, employer)


async def test_an_unproven_address_learns_nothing_about_a_record_it_may_not_claim(
    factory, monkeypatch
) -> None:
    """Without an invitation, "is this correct?" would tell a stranger that a
    record with this address exists. Only a verified address is asked."""
    email = _email()
    employer, _, _ = await _invited(factory, email, phone=_mobile())
    try:
        made = await _exchange(
            factory, monkeypatch, _identity(email, verified=False), mobile=_mobile()
        )
        assert made.step is None and made.user is not None
        other = _email()
        employer_two, _, _ = await _invited(factory, other, phone=_mobile())
        try:
            asked = await _exchange(factory, monkeypatch, _identity(other), mobile=_mobile())
            assert asked.step == "confirm_mobile"
        finally:
            await drop_employer(factory, employer_two)
    finally:
        await drop_employer(factory, employer)


# ── Straight to the job ─────────────────────────────────────────────────────


async def _open_invitation(factory, token: str, user_id: uuid.UUID | None):
    user = CurrentUser(user_id=user_id, role=Role.candidate, tenant_id=None) if user_id else None
    async with factory() as session, session.begin():
        async with superadmin_scope(session):
            return await resolve_invitation(token, user=user, session=session)


async def test_a_password_account_from_an_invitation_opens_that_job_and_no_other(
    factory, monkeypatch
) -> None:
    invited = _email()
    employer, link_id, token = await _invited(factory, invited)
    elsewhere, other_link, _ = await _invited(factory, _email())
    try:
        signed_out = await _open_invitation(factory, token, None)
        assert (signed_out.state, signed_out.invited_email) == ("needs_auth", invited)

        # The same sourced record also holds another company's application.
        async with factory() as session, session.begin():
            async with superadmin_scope(session):
                record = (await session.get(JobCandidateLink, link_id)).candidate_id
                await session.execute(
                    update(JobCandidateLink)
                    .where(JobCandidateLink.id == other_link)
                    .values(candidate_id=record)
                )
        made = await _exchange(
            factory, monkeypatch, _identity(invited, verified=False), invite=token,
            mobile=_mobile(),
        )
        opened = await _open_invitation(factory, token, made.user.id)
        assert (opened.state, opened.redirect_to) == ("ready", f"/portal/assessments/{link_id}")
        own = await scalar(
            factory, "SELECT id FROM candidates WHERE user_id = :u", u=str(made.user.id)
        )
        owner_of = "SELECT candidate_id FROM job_candidate_links WHERE id = :l"
        assert await scalar(factory, owner_of, l=str(link_id)) == own
        assert await scalar(factory, owner_of, l=str(other_link)) == record
    finally:
        await drop_employer(factory, employer)
        await drop_employer(factory, elsewhere)


async def test_an_application_somebody_else_signed_in_to_is_never_taken(
    factory, monkeypatch
) -> None:
    invited = _email()
    employer, link_id, token = await _invited(factory, invited)
    try:
        made = await _exchange(
            factory, monkeypatch, _identity(invited, verified=False), invite=token,
            mobile=_mobile(),
        )
        holder = await create_candidate_session(factory, email=_email())
        async with factory() as session, session.begin():
            async with superadmin_scope(session):
                await session.execute(
                    update(JobCandidateLink)
                    .where(JobCandidateLink.id == link_id)
                    .values(candidate_id=holder.candidate_id, assessment_email=invited)
                )
        out = await _open_invitation(factory, token, made.user.id)
        assert (out.state, out.redirect_to) == ("gone", None)
    finally:
        await drop_employer(factory, employer)


# ── After the account exists ────────────────────────────────────────────────


async def _patch_me(session, body: dict) -> httpx.Response:
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test",
        cookies=session.cookies(), headers={"Origin": "http://localhost:3000"},
    ) as http:
        return await http.patch("/api/v1/portal/me", json=body)


async def test_settings_keep_the_number_unique_and_the_email_fixed(factory) -> None:
    mine = await create_candidate_session(factory, email=_email())
    other = await create_candidate_session(factory, email=_email())
    number = _mobile()
    saved = await _patch_me(mine, {"phone": f"0{number}"})
    assert saved.status_code == 200, saved.text
    assert await scalar(
        factory, "SELECT candidate_mobile FROM users WHERE id = :u", u=str(mine.user_id)
    ) == f"+91{number}"
    taken = await _patch_me(other, {"phone": f"+91 {number}"})
    assert (taken.status_code, taken.json()["detail"]) == (
        409, candidate_signup.ALREADY_HAVE_ACCOUNT_DETAIL
    )
    assert (await _patch_me(mine, {"phone": None})).status_code == 422
    assert (await _patch_me(mine, {"email": _email()})).status_code == 422
    assert await scalar(
        factory, "SELECT email FROM users WHERE id = :u", u=str(mine.user_id)
    ) == mine.email


async def test_the_number_is_in_the_export_and_goes_with_the_account(
    factory, monkeypatch
) -> None:
    mobile = _mobile()
    made = await _exchange(factory, monkeypatch, _identity(_email()), mobile=mobile)
    printed: list[tuple[str, str]] = []
    build = candidate_data_export._build  # noqa: SLF001
    monkeypatch.setattr(
        candidate_data_export, "_build", lambda story: (printed.extend(story), build(story))[1]
    )
    async with factory() as session, session.begin():
        async with superadmin_scope(session):
            candidate = (
                await session.execute(select(Candidate).where(Candidate.user_id == made.user.id))
            ).scalar_one()
            # A hiring team reads `candidates.phone`; the account's number is not there.
            assert candidate.phone is None
            await candidate_data_export.render(session, candidate)
            await cascade_erasure(session, candidate.id, reason="test")
    assert any(f"+91{mobile}" in line for line, _ in printed)
    # Gone with the account, so the same person may register again.
    again = await _exchange(factory, monkeypatch, _identity(_email()), mobile=mobile)
    assert again.user is not None and again.user.id != made.user.id


def test_no_other_code_reads_the_number_or_changes_an_account_email() -> None:
    """The number stays with the account: no prompt, log line or company screen
    may start to read it. An account email changes only for company people."""
    reads, writes = set(), set()
    for path in APP.rglob("*.py"):
        source = path.read_text(encoding="utf-8")
        name = path.relative_to(APP).as_posix()
        if "candidate_mobile" in source:
            reads.add(name)
        if name.startswith("scripts/"):
            continue
        for node in ast.walk(ast.parse(source)):
            targets = node.targets if isinstance(node, ast.Assign) else []
            if any(isinstance(t, ast.Attribute) and t.attr == "email" for t in targets):
                writes.add(name)
        assert "UPDATE users SET email" not in source, name
    assert reads == {
        "api/auth.py", "api/portal.py", "models/user.py", "services/candidate_signup.py"
    }
    # A Business Development account, and a company's own contact.
    assert writes == {"api/admin.py", "api/provider.py"}


async def test_the_migration_never_fails_on_numbers_already_there(factory) -> None:
    """Its rule, on real rows: the oldest account keeps a shared number."""
    import importlib.util

    path = APP.parent / "alembic/versions/0183_candidate_mobile.py"
    spec = importlib.util.spec_from_file_location("candidate_mobile_0183", path)
    assert spec is not None and spec.loader is not None
    migration = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(migration)
    number = _mobile()
    emails = [_email() for _ in range(4)]
    phones = [f"0{number}", f"+91 {number}", "call my brother", None]
    async with factory() as session, session.begin():
        async with superadmin_scope(session):
            for n, (email, phone) in enumerate(zip(emails, phones, strict=True)):
                session.add(User(
                    role=Role.candidate, email=email, phone=phone, tenant_id=None,
                    status=UserStatus.active,
                    created_at=func.now() - text(f"interval '{10 - n} days'"),
                ))
    async with factory() as session, session.begin():
        async with superadmin_scope(session):
            await (await session.connection()).run_sync(
                lambda bind: migration.fill(bind, migration.read(bind))
            )
    for email, expected in zip(emails, [f"+91{number}", None, None, None], strict=True):
        assert await scalar(
            factory, "SELECT candidate_mobile FROM users WHERE email = :e", e=email
        ) == expected
