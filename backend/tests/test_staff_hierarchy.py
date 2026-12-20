"""The staff hierarchy over real routes and a real database (docs/ROLES.md).

Everything is real except WHO is calling: routing, capability gates, the seeded
`role_permissions` rows, Row Level Security, the one-owner index, the session
store and the audit trail. Committed state is read from a second connection.
"""
from __future__ import annotations

import asyncio
import pathlib
import uuid
from typing import Iterator

import pytest
import sqlalchemy as sa
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.api.deps import CurrentUser, get_current_user, get_tenant_db
from app.core.config import get_settings
from app.core.db import superadmin_scope, tenant_scope
from app.core.security import AUDIENCE_ORG
from app.main import app
from app.models.enums import Role
from app.services import auth_sessions
from app.services import capabilities as caps
from app.services.role_hierarchy import LEAF_ROLES, ROLE_LABELS, can_manage, can_report_to

STAFF = "/api/v1/companies/me/staff"
COMPANY_ROLES = caps.CLIENT_ROLES

#: Who each endpoint class admits by default. Everybody else must read 403.
READERS = {
    Role.client, Role.recruitment_manager, Role.hr_manager, Role.recruiter,
    Role.ceo, Role.md,
}
#: The RBAC 24 ceiling: no other role holds `manage_staff`, by any route.
MANAGERS = {Role.client, Role.recruitment_manager, Role.hr_manager}
AUDITORS = MANAGERS


# ── Pure rules ───────────────────────────────────────────────────────────────


@pytest.mark.parametrize("report", COMPANY_ROLES)
@pytest.mark.parametrize("manager", COMPANY_ROLES)
def test_a_manager_ranks_at_or_above_the_report(report: Role, manager: Role) -> None:
    if report == Role.client:
        expected = False
    elif report in LEAF_ROLES:
        expected = manager == Role.client
    else:
        # At or above is "not beneath": the report must not outrank the manager.
        expected = manager not in LEAF_ROLES and not can_manage(report, manager)
    assert can_report_to(report, manager) is expected


def test_ownership_belongs_to_the_owner_alone() -> None:
    for role, grants in caps.DEFAULT_PERMISSION_MATRIX.items():
        assert grants.get(caps.TRANSFER_OWNERSHIP, False) is (role == Role.client)
        assert grants.get(caps.VIEW_STAFF_AUDIT, False) is (role in AUDITORS)


def role_matrix() -> str:
    """The docs/ROLES.md table. "yes" is what `rbac.has_capability` enforces."""
    lines = [
        "| Permission | " + " | ".join(ROLE_LABELS.values()) + " |",
        "|---|" + "---|" * len(ROLE_LABELS),
    ]
    for capability in caps.ALL_CAPABILITIES:
        cells = [
            "yes"
            if caps.DEFAULT_PERMISSION_MATRIX[role].get(capability, False)
            and caps.permits(caps.invariant_for(role, capability))
            else "no"
            for role in ROLE_LABELS
        ]
        # A platform-only capability belongs to no company role.
        if set(cells) != {"no"}:
            lines.append(f"| `{capability}` | " + " | ".join(cells) + " |")
    return "\n".join(lines)


def test_roles_document_carries_the_generated_matrix() -> None:
    root = pathlib.Path(__file__).resolve().parents[2]
    document = (root / "docs" / "ROLES.md").read_text(encoding="utf-8")
    table = role_matrix()
    assert table in document, f"docs/ROLES.md is stale; its table is now:\n{table}"


# ── The world: one person per company role, plus a second company ────────────


def _run(coro):
    return asyncio.run(coro)


def _sessions():
    return async_sessionmaker(
        create_async_engine(get_settings().database_url, poolclass=NullPool),
        expire_on_commit=False,
    )


async def _sql(statement: str, **params):
    async with _sessions()() as session, session.begin():
        async with superadmin_scope(session):
            result = await session.execute(sa.text(statement), params)
            return result.mappings().all() if result.returns_rows else []


async def _reachable() -> bool:
    engine = create_async_engine(get_settings().database_url, poolclass=NullPool)
    try:
        async with engine.connect():
            return True
    except Exception:  # noqa: BLE001 - reported by the skip
        return False
    finally:
        await engine.dispose()


class World:
    def __init__(self) -> None:
        self.tenant = uuid.uuid4()
        self.other_tenant = uuid.uuid4()
        self.department = uuid.uuid4()
        self.people = {role: uuid.uuid4() for role in COMPANY_ROLES}
        self.owner = self.people[Role.client]
        #: The lowest chain role, so every manager may act on this person.
        self.target = uuid.uuid4()
        self.invited = uuid.uuid4()
        self.foreigner = uuid.uuid4()
        self.principal: CurrentUser | None = None
        self.http: TestClient | None = None

    def act_as(self, role: Role, user_id: uuid.UUID | None = None) -> None:
        self.principal = CurrentUser(
            user_id=user_id or self.people[role], tenant_id=self.tenant,
            role=role, audience=AUDIENCE_ORG,
        )

    def call(self, method: str, path: str = "", **kwargs):
        return self.http.request(method, f"{STAFF}{path}", **kwargs)

    def put(self, user_id: uuid.UUID, role: Role, **extra):
        body = {"full_name": "Test Person", "role": role.value, **extra}
        return self.call("PUT", f"/{user_id}", json=body)


async def _seed(w: World) -> None:
    for tenant, name in ((w.tenant, "Example Co"), (w.other_tenant, "Other Example Co")):
        await _sql(
            "INSERT INTO tenants (id, name, domain, spf_dkim_status) "
            "VALUES (:id, :name, :domain, 'pending')",
            id=tenant, name=name, domain=f"{tenant.hex[:12]}.roles.test",
        )
    await _sql(
        "INSERT INTO company_departments (id, tenant_id, name, normalized_name) "
        "VALUES (:id, :tenant, 'Engineering', 'engineering')",
        id=w.department, tenant=w.tenant,
    )
    rows = [(w.tenant, uid, role, "active") for role, uid in w.people.items()]
    rows += [
        (w.tenant, w.target, Role.interview_manager, "active"),
        (w.tenant, w.invited, Role.recruiter, "invited"),
        (w.other_tenant, w.foreigner, Role.recruiter, "active"),
    ]
    for tenant, uid, role, status in rows:
        await _sql(
            "INSERT INTO users (id, tenant_id, role, email, full_name, status, "
            "department_id) VALUES (:id, :tenant, :role, :email, :name, :status, :dept)",
            id=uid, tenant=tenant, role=role.value, email=f"{uid.hex[:12]}@roles.test",
            name=f"Test {role.value} {uid.hex[:4]}", status=status,
            dept=w.department if role == Role.functional_head else None,
        )


@pytest.fixture
def world() -> Iterator[World]:
    if not _run(_reachable()):
        pytest.skip("no database reachable -- skipping the staff hierarchy tests")
    w = World()
    sessions = _sessions()

    async def _current_user() -> CurrentUser:
        assert w.principal is not None
        return w.principal

    async def _tenant_db():
        async with sessions() as session, session.begin():
            async with tenant_scope(session, w.tenant):
                yield session

    previous = dict(app.dependency_overrides)
    app.dependency_overrides[get_current_user] = _current_user
    app.dependency_overrides[get_tenant_db] = _tenant_db
    try:
        _run(_seed(w))
        with TestClient(app) as http:
            w.http = http
            yield w
    finally:
        app.dependency_overrides.clear()
        app.dependency_overrides.update(previous)
        _run(_sql("DELETE FROM tenants WHERE id IN (:a, :b)", a=w.tenant, b=w.other_tenant))


def _person(user_id: uuid.UUID) -> dict:
    return dict(_run(_sql("SELECT * FROM users WHERE id = :id", id=user_id))[0])


def _audit_rows(w: World, action: str) -> list[dict]:
    return [
        dict(row)
        for row in _run(
            _sql(
                "SELECT actor_user_id, target_id, metadata_json FROM audit_log "
                "WHERE tenant_id = :t AND action = :a",
                t=w.tenant, a=action,
            )
        )
    ]


def _sign_in(user_id: uuid.UUID) -> str:
    sid = auth_sessions.new_id()
    _run(auth_sessions.create(sid, user_id, "jti", "token"))
    return sid


def _signed_in(sid: str, user_id: uuid.UUID) -> bool:
    return _run(auth_sessions.validate(sid, user_id, touch=False))


# ── Every company role against every staff endpoint class ────────────────────


@pytest.mark.parametrize("role", COMPANY_ROLES)
def test_every_role_against_every_endpoint_class(world: World, role: Role) -> None:
    world.act_as(role)
    target = f"/{world.target}"
    create = {
        "email": f"{uuid.uuid4().hex[:10]}@example.com", "full_name": "John Doe",
        "role": "interview_manager",
    }

    def expect(allowed: set[Role], response, ok: int = 200) -> None:
        assert response.status_code == (ok if role in allowed else 403), (
            role, response.request.method, response.request.url.path, response.text,
        )

    expect(READERS, world.call("GET"))
    expect(READERS, world.call("GET", "/org-chart"))
    expect(AUDITORS, world.call("GET", "/audit"))
    expect(MANAGERS, world.call("POST", json=create), ok=201)
    expect(MANAGERS, world.put(world.target, Role.interview_manager))
    expect(MANAGERS, world.call("GET", f"{target}/permissions"))
    expect(MANAGERS, world.call("PATCH", f"{target}/permissions", json={"overrides": {}}))
    expect(MANAGERS, world.call("DELETE", target))
    expect(MANAGERS, world.call("POST", f"{target}/reactivate"))
    if role != Role.client:
        # Nobody below the owner touches the owner, or takes the seat.
        assert world.call("DELETE", f"/{world.owner}").status_code == 403
        assert world.put(world.owner, Role.recruiter).status_code == 403
        for user_id in (world.target, world.people[role]):
            path = f"/{user_id}/transfer-ownership"
            assert world.call("POST", path).status_code == 403
        assert _person(world.owner)["role"] == "client"


@pytest.mark.parametrize("role", [r for r in COMPANY_ROLES if r != Role.client])
def test_nobody_promotes_themselves(world: World, role: Role) -> None:
    world.act_as(role)
    me = world.people[role]
    for wanted in (Role.recruitment_manager, Role.client):
        assert world.put(me, wanted).status_code == 403
    pins = {"overrides": {caps.TRANSFER_OWNERSHIP: True}}
    assert world.call("PATCH", f"/{me}/permissions", json=pins).status_code == 403
    after = _person(me)
    assert after["role"] == role.value and after["permissions_json"] is None


def test_nobody_grants_above_their_own_level(world: World) -> None:
    world.act_as(Role.client)
    path = f"/{world.target}/permissions"

    def pin(capability: str) -> int:
        return world.call("PATCH", path, json={"overrides": {capability: True}}).status_code

    assert pin(caps.EDIT_ROLE_PERMISSIONS) == 403, "the owner does not hold it"
    assert pin(caps.MANAGE_STAFF) == 422, "an Interviewer can never hold it"
    assert pin(caps.TRANSFER_OWNERSHIP) == 422
    assert _person(world.target)["permissions_json"] is None
    assert pin(caps.VIEW_DATABANK) == 200
    # The seat cannot be assigned as a role, even by the owner.
    assert world.put(world.target, Role.client).status_code == 400
    assert _person(world.target)["role"] == "interview_manager"


@pytest.mark.parametrize("role", [Role.recruitment_manager, Role.hr_manager])
def test_a_company_admin_grants_only_what_they_hold(world: World, role: Role) -> None:
    world.act_as(role)
    path = f"/{world.target}/permissions"
    held = {"overrides": {caps.VIEW_DATABANK: True}}
    above = {"overrides": {caps.RETRIEVE_DISPUTED_ASSESSMENT: True}}
    assert world.call("PATCH", path, json=held).status_code == 200
    assert world.call("PATCH", path, json=above).status_code == 403
    for promoted in (Role.recruitment_manager, Role.hr_manager, Role.ceo):
        assert world.put(world.target, promoted).status_code == 403
    assert _person(world.target)["role"] == "interview_manager"


def test_the_permission_editor_offers_only_what_the_role_can_hold(world: World) -> None:
    """A pin stored before the ceiling was enforced is inert, so not shown."""
    recruiter = world.people[Role.recruiter]
    _run(_sql(
        "UPDATE users SET permissions_json = '{\"manage_staff\": true}'::jsonb "
        "WHERE id = :id", id=recruiter,
    ))
    world.act_as(Role.client)
    body = world.call("GET", f"/{recruiter}/permissions").json()
    offered = set(body["all_capabilities"])
    assert not offered & {
        caps.MANAGE_STAFF, caps.TRANSFER_OWNERSHIP, caps.EDIT_ROLE_PERMISSIONS,
    }
    assert {caps.PUBLISH_JOB, caps.VIEW_STAFF_AUDIT} <= offered
    assert body["overrides"] == {} and caps.MANAGE_STAFF not in body["effective"]


@pytest.mark.parametrize("role", [r for r in COMPANY_ROLES if r not in MANAGERS])
def test_a_pin_cannot_open_staff_management(world: World, role: Role) -> None:
    """A per-person grant of `manage_staff` stays under the ceiling, even over
    somebody strictly beneath."""
    _run(_sql(
        "UPDATE users SET permissions_json = '{\"manage_staff\": true}'::jsonb "
        "WHERE id = :id", id=world.people[role],
    ))
    world.act_as(role)
    assert world.put(world.target, Role.interview_manager).status_code == 403
    assert world.call("DELETE", f"/{world.target}").status_code == 403
    assert _person(world.target)["status"] == "active"


def test_another_company_is_not_found(world: World) -> None:
    world.act_as(Role.client)
    path = f"/{world.foreigner}"
    assert world.put(world.foreigner, Role.recruiter).status_code == 404
    assert world.call("DELETE", path).status_code == 404
    assert world.call("GET", f"{path}/permissions").status_code == 404
    assert world.call("POST", f"{path}/transfer-ownership").status_code == 404
    refused = world.put(
        world.target, Role.interview_manager, reports_to_id=str(world.foreigner)
    )
    assert refused.status_code == 404
    assert str(world.foreigner) not in world.call("GET", "/org-chart").text


# ── The Company Owner seat ───────────────────────────────────────────────────


def test_the_last_owner_cannot_be_removed_or_demoted(world: World) -> None:
    world.act_as(Role.client)
    for response in (
        world.call("DELETE", f"/{world.owner}"),
        world.put(world.owner, Role.recruiter),
    ):
        assert response.status_code == 409
        assert "Transfer ownership" in response.json()["detail"]
    owner = _person(world.owner)
    assert (owner["role"], owner["status"]) == ("client", "active")


def test_ownership_moves_in_one_step(world: World) -> None:
    """The hardest target: a Functional Head, whose department a CHECK ties to
    the role, carrying a pinned refusal that would lock out the new owner."""
    heir = world.people[Role.functional_head]
    _run(_sql(
        "UPDATE users SET permissions_json = '{\"manage_staff\": false}'::jsonb "
        "WHERE id = :id", id=heir,
    ))
    _run(_sql(
        "UPDATE users SET reports_to_id = :o WHERE id IN (:a, :b)",
        o=world.owner, a=heir, b=world.people[Role.ceo],
    ))
    old_sid, new_sid = _sign_in(world.owner), _sign_in(heir)

    world.act_as(Role.client)
    response = world.call("POST", f"/{heir}/transfer-ownership")
    assert response.status_code == 200, response.text
    assert response.json()["role"] == "client"

    new, old = _person(heir), _person(world.owner)
    assert (new["role"], new["department_id"], new["permissions_json"]) == (
        "client", None, None,
    )
    assert old["role"] == "recruitment_manager" and old["status"] == "active"
    assert new["reports_to_id"] is None
    assert old["reports_to_id"] == heir
    assert _person(world.people[Role.ceo])["reports_to_id"] == heir
    assert not _signed_in(old_sid, world.owner) and not _signed_in(new_sid, heir)
    (row,) = _audit_rows(world, "ownership_transferred")
    assert row["actor_user_id"] == world.owner and row["target_id"] == str(heir)

    # A token minted before the swap still says "client": the seat decides.
    again = world.call("POST", f"/{world.target}/transfer-ownership")
    assert again.status_code == 403
    world.act_as(Role.client, heir)
    assert world.put(world.target, Role.recruiter).status_code == 200


def test_ownership_needs_an_active_colleague(world: World) -> None:
    world.act_as(Role.client)
    for user_id in (world.invited, world.owner):
        response = world.call("POST", f"/{user_id}/transfer-ownership")
        assert response.status_code == 409
    assert world.call("DELETE", f"/{world.target}").status_code == 200
    gone = world.call("POST", f"/{world.target}/transfer-ownership")
    assert gone.status_code == 409
    assert _person(world.owner)["role"] == "client"


def test_a_pinned_capability_does_not_make_an_owner(world: World) -> None:
    admin = world.people[Role.recruitment_manager]
    _run(_sql(
        "UPDATE users SET permissions_json = '{\"transfer_ownership\": true}'::jsonb "
        "WHERE id = :id", id=admin,
    ))
    world.act_as(Role.recruitment_manager)
    response = world.call("POST", f"/{admin}/transfer-ownership")
    assert response.status_code == 403
    assert _person(world.owner)["role"] == "client"


# ── Role changes, reporting lines, the chart and the log ─────────────────────


def test_a_role_change_signs_the_person_out_and_is_recorded(world: World) -> None:
    sid = _sign_in(world.target)
    world.act_as(Role.client)
    assert world.put(world.target, Role.interview_manager).status_code == 200
    assert _signed_in(sid, world.target), "an edit without a role change signs nobody out"
    assert _audit_rows(world, "staff_role_changed") == []

    assert world.put(world.target, Role.recruiter).status_code == 200
    assert not _signed_in(sid, world.target)
    (row,) = _audit_rows(world, "staff_role_changed")
    assert row["target_id"] == str(world.target)
    assert row["metadata_json"] == {"old": "interview_manager", "new": "recruiter"}


def test_reporting_lines_refuse_loops_and_lower_ranks(world: World) -> None:
    world.act_as(Role.client)
    recruiter, peer = world.people[Role.recruiter], world.invited
    admin, ceo = world.people[Role.recruitment_manager], world.people[Role.ceo]

    def line(member: uuid.UUID, role: Role, manager: uuid.UUID | None):
        value = str(manager) if manager else None
        return world.put(member, role, reports_to_id=value).status_code

    assert line(recruiter, Role.recruiter, recruiter) == 409
    assert line(recruiter, Role.recruiter, peer) == 200
    assert line(peer, Role.recruiter, recruiter) == 409
    assert line(recruiter, Role.recruiter, world.target) == 422
    assert line(recruiter, Role.recruiter, ceo) == 422
    assert line(ceo, Role.ceo, admin) == 422
    assert line(ceo, Role.ceo, world.owner) == 200
    assert _person(recruiter)["reports_to_id"] == peer
    # Omitting the field keeps the line; null clears it.
    assert world.put(recruiter, Role.recruiter).status_code == 200
    assert _person(recruiter)["reports_to_id"] == peer
    assert line(recruiter, Role.recruiter, None) == 200
    assert _person(recruiter)["reports_to_id"] is None
    assert len(_audit_rows(world, "staff_reports_to_changed")) == 3


def test_a_demotion_clears_the_lines_it_breaks(world: World) -> None:
    recruiter, lead = world.people[Role.recruiter], world.invited
    _run(_sql("UPDATE users SET reports_to_id = :m WHERE id = :id", m=lead, id=recruiter))
    world.act_as(Role.client)
    assert world.put(lead, Role.interview_manager).status_code == 200
    assert _person(recruiter)["reports_to_id"] is None
    (row,) = _audit_rows(world, "staff_reports_to_changed")
    assert row["target_id"] == str(recruiter)


def test_the_org_chart_is_the_whole_company_as_a_tree(world: World) -> None:
    head = world.people[Role.functional_head]
    _run(_sql("UPDATE users SET reports_to_id = :m WHERE id = :id", m=world.owner, id=head))
    world.act_as(Role.recruiter)
    chart = world.call("GET", "/org-chart").json()
    owner = chart[0]
    assert owner["id"] == str(world.owner) and owner["role_label"] == "Company Owner"
    assert [(n["id"], n["title"]) for n in owner["reports"]] == [
        (str(head), "Functional Head, Engineering")
    ]
    # Everyone else has no manager set, and each appears exactly once.
    assert len(chart) == len(COMPANY_ROLES) + 2 - 1

    world.act_as(Role.client)
    assert world.call("DELETE", f"/{world.target}").status_code == 200
    assert str(world.target) not in world.call("GET", "/org-chart").text


def test_a_role_title_is_shown_everywhere_and_grants_nothing(world: World) -> None:
    """W-55: the company's own name for a seat. What the person may do still
    comes from the role alone."""
    world.act_as(Role.client)
    created = world.call("POST", json={
        "email": f"{uuid.uuid4().hex[:10]}@example.com", "full_name": "Asha Rao",
        "role": "ceo", "role_title": "  Founder ",
    })
    assert created.status_code == 201, created.text
    person = uuid.UUID(created.json()["id"])
    assert created.json()["role_title"] == _person(person)["role_title"] == "Founder"

    def permissions() -> dict:
        response = world.call("GET", f"/{person}/permissions")
        assert response.status_code == 200, response.text
        body = response.json()
        return {key: value for key, value in body.items() if key not in {"role_label", "full_name"}}

    titled = permissions()
    listed = {row["id"]: row for row in world.call("GET").json()}
    assert listed[str(person)]["role_title"] == "Founder"
    assert listed[str(person)]["role"] == "ceo"
    chart = world.call("GET", "/org-chart").json()
    nodes = {node["id"]: node for root in chart for node in (root, *root["reports"])}
    assert nodes[str(person)]["title"] == nodes[str(person)]["role_label"] == "Founder"

    # Renamed, kept by an edit that does not mention it, then cleared: the same
    # access throughout.
    def title_after(role: Role, **extra) -> str | None:
        response = world.put(person, role, **extra)
        assert response.status_code == 200, response.text
        return _person(person)["role_title"]

    assert title_after(Role.ceo, role_title="Managing Partner") == "Managing Partner"
    assert title_after(Role.ceo) == "Managing Partner"
    assert permissions() == titled
    assert title_after(Role.ceo, role_title=None) is None
    assert permissions() == titled
    # A title belongs to the seat: a new role does not carry the old one.
    assert title_after(Role.ceo, role_title="Founder") == "Founder"
    assert title_after(Role.recruiter) is None


@pytest.mark.parametrize("title", ["Company Owner", " company  owner ", "Recruiter", "x" * 61])
def test_a_title_may_not_borrow_another_roles_name(world: World, title: str) -> None:
    world.act_as(Role.client)
    assert world.put(world.target, Role.interview_manager, role_title=title).status_code == 422
    assert _person(world.target)["role_title"] is None
    refused = world.call("POST", json={
        "email": f"{uuid.uuid4().hex[:10]}@example.com", "full_name": "John Doe",
        "role": "interview_manager", "role_title": title,
    })
    assert refused.status_code == 422, refused.text


def test_the_audit_log_reads_in_words_newest_first(world: World) -> None:
    world.act_as(Role.client)
    assert world.put(world.target, Role.recruiter).status_code == 200
    assert world.call("DELETE", f"/{world.target}").status_code == 200
    world.act_as(Role.recruitment_manager)
    page = world.call("GET", "/audit").json()
    assert page["has_more"] is False
    summaries = [entry["summary"] for entry in page["entries"]]
    assert summaries[0] == "Account deactivated"
    assert "Role changed from Interviewer to Recruiter" in summaries
    assert all(entry["target_name"] and entry["actor_name"] for entry in page["entries"])
    first = world.call("GET", "/audit", params={"limit": 1}).json()
    assert len(first["entries"]) == 1 and first["has_more"] is True


# ── Departments come first, and the Company Owner sets them up (W-55) ────────

DEPARTMENTS = "/api/v1/companies/departments"


def _department(department_id: str) -> dict:
    (row,) = _run(_sql("SELECT * FROM company_departments WHERE id = :d", d=department_id))
    return dict(row)


async def _may_create_jobs(world: World) -> None:
    """Past the credit gate and the Company Profile gate, each tested elsewhere."""
    await _sql("UPDATE tenants SET is_demo = true WHERE id = :t", t=world.tenant)
    await _sql(
        "INSERT INTO companies (id, tenant_id, about_company) "
        "VALUES (:i, :t, 'We run payment rails for small lenders.')",
        i=uuid.uuid4(), t=world.tenant,
    )


def _new_job(world: World, **extra):
    return world.http.post("/api/v1/jobs", json={
        "title": "Analyst", "grade": "Managerial", "experience_min_years": 2,
        "experience_max_years": 5,
        "jd_markdown": "## Description\nReconciles the ledger each day.", **extra,
    })


def test_the_owner_adds_renames_and_removes_a_department(world: World) -> None:
    _run(_may_create_jobs(world))
    world.act_as(Role.client)
    added = world.http.post(DEPARTMENTS, json={"name": "Finance"})
    assert added.status_code == 201, added.text
    finance = added.json()["id"]
    job = _new_job(world, department_id=finance)
    assert job.status_code == 201, job.text

    vector = "[" + ",".join(["0.1"] * 1024) + "]"
    _run(_sql("UPDATE jobs SET embedding = CAST(:v AS vector) WHERE id = :j",
              v=vector, j=job.json()["id"]))
    taken = world.http.put(f"{DEPARTMENTS}/{finance}", json={"name": " ENGINEERING "})
    assert taken.status_code == 409 and "already have a department" in taken.json()["detail"]
    assert _department(finance)["name"] == "Finance"
    renamed = world.http.put(f"{DEPARTMENTS}/{finance}", json={"name": "Finance and Risk"})
    assert renamed.status_code == 200, renamed.text
    # The job's text copy follows the rename, and its embedding is made again.
    (stored,) = _run(_sql(
        "SELECT department, embedding IS NULL AS cleared FROM jobs WHERE id = :j",
        j=job.json()["id"],
    ))
    assert dict(stored) == {"department": "Finance and Risk", "cleared": True}

    assert world.http.delete(f"{DEPARTMENTS}/{finance}").status_code == 200
    assert _department(finance)["is_active"] is False
    assert finance not in {row["id"] for row in world.http.get(DEPARTMENTS).json()}
    # A removed department takes no new job, and keeps the one it has.
    assert _new_job(world, department_id=finance).status_code == 422
    kept = world.http.patch(f"/api/v1/jobs/{job.json()['id']}", json={"department_id": finance})
    assert kept.status_code == 200, kept.text
    again = world.http.post(DEPARTMENTS, json={"name": "finance and risk"})
    assert again.json()["id"] == finance and _department(finance)["is_active"] is True


def test_a_department_somebody_heads_cannot_be_removed(world: World) -> None:
    world.act_as(Role.client)
    url = f"{DEPARTMENTS}/{world.department}"
    refused = world.http.delete(url)
    assert refused.status_code == 409 and "heads Engineering" in refused.json()["detail"]
    assert _department(str(world.department))["is_active"] is True
    head = world.people[Role.functional_head]
    assert world.call("DELETE", f"/{head}").status_code == 200
    assert world.http.delete(url).status_code == 200
    # Nobody comes back to head a department that is gone, until it is back.
    back = world.call("POST", f"/{head}/reactivate")
    assert back.status_code == 409 and "Engineering was removed" in back.json()["detail"]
    assert _person(head)["status"] == "disabled"
    assert world.http.post(DEPARTMENTS, json={"name": "Engineering"}).status_code == 201
    assert world.call("POST", f"/{head}/reactivate").status_code == 200


def test_another_companys_department_is_a_404(world: World) -> None:
    foreign = uuid.uuid4()
    _run(_sql(
        "INSERT INTO company_departments (id, tenant_id, name, normalized_name) "
        "VALUES (:i, :t, 'Legal', 'legal')", i=foreign, t=world.other_tenant,
    ))
    world.act_as(Role.client)
    assert world.http.put(f"{DEPARTMENTS}/{foreign}", json={"name": "X"}).status_code == 404
    assert world.http.delete(f"{DEPARTMENTS}/{foreign}").status_code == 404


@pytest.mark.parametrize("role", [r for r in COMPANY_ROLES if r != Role.client])
def test_nobody_else_manages_departments(world: World, role: Role) -> None:
    world.act_as(role)
    url = f"{DEPARTMENTS}/{world.department}"
    assert world.http.post(DEPARTMENTS, json={"name": "Sales"}).status_code == 403
    assert world.http.put(url, json={"name": "Sales"}).status_code == 403
    assert world.http.delete(url).status_code == 403


def test_a_recruiter_picks_a_department_and_cannot_invent_one(world: World) -> None:
    _run(_may_create_jobs(world))
    world.act_as(Role.recruiter)
    refused = _new_job(world, department="Sales")
    assert refused.status_code == 422, refused.text
    assert "Choose one of your company's departments" in refused.json()["detail"]
    picked = _new_job(world, department=" engineering ")
    assert picked.status_code == 201, picked.text
    job = f"/api/v1/jobs/{picked.json()['id']}"
    assert world.http.patch(job, json={"department": "Sales"}).status_code == 422
    (stored,) = _run(_sql("SELECT department_id FROM jobs WHERE id = :j", j=picked.json()["id"]))
    assert stored["department_id"] == world.department

    # The Company Owner, who may add one, still names it on the job.
    world.act_as(Role.client)
    assert _new_job(world, department="Sales").status_code == 201
