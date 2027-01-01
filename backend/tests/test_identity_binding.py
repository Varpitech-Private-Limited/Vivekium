"""An email match is not proof of identity: the workspace switcher, the BD
profile and the staff invitation, through the real routes.

WHAT IS PINNED HERE
-------------------
* `/auth/workspaces` offers only the accounts the identity that SIGNED IN
  proves: rows bound to its Firebase uid, and rows carrying its address only
  when Firebase verified that address. It never reads the current row's email,
  which a BD rep or an administrator could set to somebody else's.
* A BD rep cannot change their own email address.
* An unverified Firebase identity that created a candidate does not later
  inherit a company seat created for the same address.
* The staff invitation link is never returned to the inviter; it goes to the
  invited mailbox only, and the emailed link still sets the invitee up.
* The legitimate switch still works, and keeps working after a pick.

Sessions are opened by `/auth/firebase/session` itself, with Firebase's token
check replaced by a fixed identity, so every cookie here is one the production
path minted. Every row is read back from a second connection.
"""
from __future__ import annotations

import asyncio
import uuid
from types import SimpleNamespace

import pytest
import sqlalchemy as sa
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.core import db as core_db
from app.core.config import get_settings
from app.core.db import superadmin_scope
from app.main import app
from app.schemas.companies import StaffOut
from app.services import auth_sessions, firebase_auth, rate_limit
from app.services.firebase_auth import FirebaseIdentity
from app.workers import dispatch
from harness.tenant_cleanup import purge_tenants_sql

AUTH = "/api/v1/auth"


def _run(coro):
    loop = asyncio.new_event_loop()
    try:
        return loop.run_until_complete(coro)
    finally:
        loop.close()


def _sessions():
    return async_sessionmaker(
        create_async_engine(get_settings().database_url, poolclass=NullPool),
        expire_on_commit=False,
    )


async def _exec(sql: str, params: dict | None = None):
    sessions = _sessions()
    async with sessions() as s, s.begin(), superadmin_scope(s):
        result = await s.execute(sa.text(sql), params or {})
        return result.fetchall() if result.returns_rows else None


@pytest.fixture
def world(monkeypatch, state_table):
    """Firebase answers with whichever identity a test names by token; the
    rate limiter is out of the way; everything made is removed afterwards."""
    monkeypatch.setattr(core_db, "_session_factory", _sessions())

    async def _allow(_bucket, _identifier, *, limit, window, **_kw):  # not under test
        return rate_limit.Decision(True, limit, limit, 0)

    monkeypatch.setattr(rate_limit, "check", _allow)
    identities: dict[str, FirebaseIdentity] = {}
    monkeypatch.setattr(firebase_auth, "verify_id_token", lambda token: identities[token])
    tag = uuid.uuid4().hex[:10]
    tenants: list[uuid.UUID] = []

    def identity(email: str, *, verified: bool = True, provider: str = "password") -> str:
        token = f"tok-{uuid.uuid4().hex}"
        identities[token] = FirebaseIdentity(
            uid=f"fb-{uuid.uuid4().hex}", email=email, name="Person",
            provider=provider, email_verified=verified,
        )
        return token

    def tenant() -> uuid.UUID:
        tid = uuid.uuid4()
        _run(_exec(
            "INSERT INTO tenants (id, name, domain, spf_dkim_status) "
            "VALUES (:i, :n, :d, 'pending')",
            {"i": str(tid), "n": f"Bind-{tid.hex[:6]}", "d": f"{tid}.bind.test"},
        ))
        tenants.append(tid)
        return tid

    def user(email: str, role: str, *, tenant_id=None, status="active", uid=None) -> uuid.UUID:
        user_id = uuid.uuid4()
        _run(_exec(
            "INSERT INTO users (id, tenant_id, email, role, status, firebase_uid) "
            "VALUES (:i, :t, :e, :r, :s, :u)",
            {"i": str(user_id), "t": str(tenant_id) if tenant_id else None,
             "e": email, "r": role, "s": status, "u": uid},
        ))
        return user_id

    def email(name: str) -> str:
        return f"{name}-{tag}@bind.vivekium.dev"

    def client() -> TestClient:
        return TestClient(app)

    def sign_in(http: TestClient, token: str, purpose: str) -> dict:
        answer = http.post(
            f"{AUTH}/firebase/session",
            # The number is read only when a new candidate account is made.
            json={"id_token": token, "captcha_purpose": purpose,
                  "mobile": f"9{uuid.uuid4().int % 10**9:09d}"},
        )
        assert answer.status_code == 200, answer.text
        return answer.json()

    def offered(http: TestClient) -> set[str]:
        answer = http.post(f"{AUTH}/workspaces")
        assert answer.status_code == 200, answer.text
        return {c["user_id"] for c in answer.json()["contexts"]}

    yield SimpleNamespace(
        identity=identity, identities=identities, tenant=tenant, user=user,
        email=email, client=client, sign_in=sign_in, offered=offered,
    )

    async def drop():
        sessions = _sessions()
        async with sessions() as s, s.begin(), superadmin_scope(s):
            like = {"p": f"%-{tag}@bind.vivekium.dev"}
            ids = "SELECT id FROM users WHERE email LIKE :p"
            await s.execute(sa.text(f"DELETE FROM staff_invites WHERE user_id IN ({ids})"), like)
            await s.execute(sa.text(f"DELETE FROM candidates WHERE user_id IN ({ids})"), like)
            await s.execute(sa.text("DELETE FROM candidates WHERE email LIKE :p"), like)
            await s.execute(sa.text("DELETE FROM users WHERE email LIKE :p"), like)
            for tid in tenants:
                await s.execute(sa.text("DELETE FROM staff_invites WHERE tenant_id = :t"), {"t": str(tid)})
                await s.execute(sa.text("DELETE FROM users WHERE tenant_id = :t"), {"t": str(tid)})
                await s.execute(sa.text(purge_tenants_sql("id = :t")), {"t": str(tid)})

    _run(drop())


# ── BD: the email is not the rep's to move ───────────────────────────────────


def test_a_bd_rep_cannot_move_their_email_onto_another_account(world):
    mine, theirs = world.email("bd-one"), world.email("bd-two")
    world.user(mine, "bd")
    other = world.user(theirs, "bd")
    http = world.client()
    world.sign_in(http, world.identity(mine), "staff_login")

    moved = http.patch("/api/v1/bd/me", json={"email": theirs})
    assert moved.status_code == 403, moved.text
    stored = _run(_exec("SELECT count(*) FROM users WHERE email = :e", {"e": theirs}))
    assert stored[0][0] == 1, "the address stays on the one account that had it"
    # The form sends the unchanged address with every save; that still works.
    kept = http.patch("/api/v1/bd/me", json={"email": mine, "name": "Renamed"})
    assert kept.status_code == 200, kept.text
    assert kept.json()["name"] == "Renamed"
    assert str(other) not in world.offered(http)


def test_the_switcher_ignores_a_row_email_the_identity_never_proved(world):
    """Even a row whose address already names another account (set before this
    change, or by an administrator) opens nothing the sign-in did not prove."""
    mine, theirs = world.email("bd-three"), world.email("bd-four")
    me = world.user(mine, "bd")
    other = world.user(theirs, "bd")
    http = world.client()
    world.sign_in(http, world.identity(mine), "staff_login")
    _run(_exec("UPDATE users SET email = :e WHERE id = :i", {"e": theirs, "i": str(me)}))

    assert str(other) not in world.offered(http)


# ── An unverified sign-up inherits nothing ───────────────────────────────────


def test_an_unverified_candidate_does_not_inherit_a_seat_made_later(world):
    address = world.email("ceo")
    http = world.client()
    world.sign_in(http, world.identity(address, verified=False), "candidate_register")
    seat = world.user(address, "client", tenant_id=world.tenant(), status="invited")

    assert str(seat) not in world.offered(http)


# ── The legitimate switch ────────────────────────────────────────────────────


def test_one_verified_person_switches_between_their_own_accounts(world):
    address = world.email("both")
    candidate = world.user(address, "candidate")
    recruiter = world.user(address, "recruiter", tenant_id=world.tenant())
    stranger = world.user(world.email("stranger"), "recruiter", tenant_id=world.tenant())
    http = world.client()
    world.sign_in(http, world.identity(address), "candidate_login")

    answer = http.post(f"{AUTH}/workspaces").json()
    assert {c["user_id"] for c in answer["contexts"]} == {str(candidate), str(recruiter)}
    assert str(stranger) not in {c["user_id"] for c in answer["contexts"]}
    picked = http.post(
        f"{AUTH}/select-context",
        json={"context_token": answer["context_token"], "user_id": str(recruiter)},
    )
    assert picked.status_code == 200, picked.text
    assert picked.json()["user"]["role"] == "recruiter"
    # The session the pick opened carries the same proof, so it switches back.
    assert world.offered(http) == {str(candidate), str(recruiter)}


def test_a_google_sign_in_is_not_offered_a_password_only_seat(world):
    """The provider rule of a fresh sign-in holds for a switch: a company seat
    takes a password, so a Google session is not offered one."""
    address = world.email("google")
    candidate = world.user(address, "candidate")
    seat = world.user(address, "recruiter", tenant_id=world.tenant())
    http = world.client()
    world.sign_in(http, world.identity(address, provider="google.com"), "candidate_login")

    assert world.offered(http) == {str(candidate)}
    assert str(seat) not in world.offered(http)


def test_a_switch_offer_dies_with_the_session_that_made_it(world):
    address = world.email("ended")
    world.user(address, "candidate")
    seat = world.user(address, "recruiter", tenant_id=world.tenant())
    http = world.client()
    world.sign_in(http, world.identity(address), "candidate_login")
    token = http.post(f"{AUTH}/workspaces").json()["context_token"]
    assert http.post(f"{AUTH}/logout").status_code == 200

    picked = world.client().post(
        f"{AUTH}/select-context", json={"context_token": token, "user_id": str(seat)}
    )
    assert picked.status_code == 401, picked.text
    status = _run(_exec("SELECT status FROM users WHERE id = :i", {"i": str(seat)}))
    assert status[0][0] == "active"


def test_a_chooser_token_dies_when_the_accounts_sessions_are_revoked(world):
    address = world.email("chooser")
    first = world.user(address, "recruiter", tenant_id=world.tenant())
    second = world.user(address, "recruiter", tenant_id=world.tenant())
    token = world.identity(address)

    # The positive control: the chooser opens either account.
    chooser = world.sign_in(world.client(), token, "company_login")
    assert {c["user_id"] for c in chooser["contexts"]} == {str(first), str(second)}
    picked = world.client().post(
        f"{AUTH}/select-context",
        json={"context_token": chooser["context_token"], "user_id": str(second)},
    )
    assert picked.status_code == 200, picked.text

    # A password reset revokes every session of the account, and with them
    # any chooser token minted before it.
    chooser = world.sign_in(world.client(), token, "company_login")
    _run(auth_sessions.revoke_all(first))
    refused = world.client().post(
        f"{AUTH}/select-context",
        json={"context_token": chooser["context_token"], "user_id": str(first)},
    )
    assert refused.status_code == 401, refused.text


# ── The staff invitation link goes to the mailbox only ───────────────────────


def test_the_invitation_link_reaches_the_mailbox_and_not_the_inviter(world, monkeypatch):
    assert "invite_link" not in StaffOut.model_fields
    tenant = world.tenant()
    admin_email = world.email("admin")
    world.user(admin_email, "client", tenant_id=tenant)
    admin = world.client()
    world.sign_in(admin, world.identity(admin_email), "company_login")

    invitee = world.email("newhire")
    made = admin.post(
        "/api/v1/companies/me/staff",
        json={"email": invitee, "role": "recruiter", "full_name": "New Hire"},
    )
    assert made.status_code == 201, made.text
    assert "invite_link" not in made.json()
    assert "/join" not in made.text, "no part of the link is in the inviter's answer"

    mailed = [d for d in dispatch.recorded() if d.name == "pickready.send_email"]
    assert len(mailed) == 1 and mailed[0].args[1] == invitee
    link = mailed[0].args[3]["invite_link"]
    token = link.rsplit("invite=", 1)[1]

    # The invitee, holding the emailed link, sets up their sign-in.
    created: list[str] = []

    async def _create(address, _password, _name):
        created.append(address)
        return f"fb-{uuid.uuid4().hex}"

    monkeypatch.setattr(firebase_auth, "create_password_user", _create)
    joined = world.client().post(
        f"/api/v1/companies/invites/{token}/setup-password",
        json={"password": "Correct-Horse-Battery-9"},
    )
    assert joined.status_code == 200, joined.text
    assert created == [invitee]
    # Single use: the same link cannot set a second sign-in up.
    again = world.client().post(
        f"/api/v1/companies/invites/{token}/setup-password",
        json={"password": "Correct-Horse-Battery-9"},
    )
    assert again.status_code in (409, 410), again.text
