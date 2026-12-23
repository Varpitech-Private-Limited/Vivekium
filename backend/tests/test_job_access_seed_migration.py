"""Migration 0163 on a database that already has people and jobs: who is on a
team afterwards, that running it twice changes nothing, and that a refusal
survives a permission being split in two."""
from __future__ import annotations

import asyncio
import importlib.util
import json
import pathlib

import sqlalchemy as sa

from app.core.db import superadmin_scope
from app.services import capabilities as caps
from app.services import job_access
from tests.dashboard_world import caller, no_permission_cache, sessions  # noqa: F401
from tests.job_access_world import World, sql, world  # noqa: F401

_PATH = pathlib.Path(__file__).parents[1] / "alembic/versions/0163_job_access_seed.py"


def _migration():
    spec = importlib.util.spec_from_file_location("m0163", _PATH)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _upgrade(monkeypatch) -> None:
    """Run the real statements, in order, in one transaction."""
    module, statements = _migration(), []
    monkeypatch.setattr(module, "op", type("Op", (), {"execute": staticmethod(statements.append)}))
    module.upgrade()

    async def run() -> None:
        async with sessions()() as session, session.begin():
            async with superadmin_scope(session):
                for statement in statements:
                    await session.execute(sa.text(statement))

    asyncio.run(run())


def _team(world: World, job) -> set[tuple[str, str]]:
    names = {user_id: seat for seat, user_id in world.people.items()}
    return {
        (names[row["user_id"]], row["assignment_role"])
        for row in sql(
            "SELECT user_id, assignment_role FROM job_assignments WHERE job_id = :j AND active",
            j=job,
        )
    }


def test_the_template_restates_the_code() -> None:
    module = _migration()
    assert module.ROLES == tuple(role.value for role in caps.CLIENT_ROLES)
    assert {
        capability: {role: digits[i] == "1" for i, role in enumerate(module.ROLES)}
        for capability, digits in module.TEMPLATE.items()
    } == {
        capability: {
            role.value: caps.DEFAULT_PERMISSION_MATRIX[role][capability]
            for role in caps.CLIENT_ROLES
        }
        for capability in caps.PERMISSION_CATALOGUE
        if capability != caps.COMPLETE_EVALUATION_INPUTS  # Seeded by 0166.
    }
    natural = {role.value: job_role for role, job_role in job_access.NATURAL_JOB_ROLE.items()}
    assert module.NATURAL.items() <= natural.items()
    # Everybody but the owner and the Functional Head, and the roles that are new.
    assert set(natural) - set(module.NATURAL) == set(module.NEW_ROLES)


def test_the_people_on_a_job_are_on_its_team_once(world: World, monkeypatch) -> None:
    """Named, created, interviewing: each in the seat they already filled."""
    world.assign("other_recruiter", "recruiter", world.job_b)
    named = [
        {"role": "recruiter", "name": "R", "email": world.email("recruiter").upper()},
        {"role": "hiring_manager", "name": "H", "email": world.email("hiring_manager")},
        {"role": "hr_head", "name": "N", "email": "nobody@example.com"},
    ]
    sql(
        "UPDATE jobs SET hiring_team_json = CAST(:n AS jsonb), created_by = :u "
        "WHERE id IN (:a, :b)",
        n=json.dumps(named), u=world.people["admin"], a=world.job, b=world.job_b,
    )
    sql(
        "INSERT INTO interviews (id, tenant_id, job_candidate_link_id, scheduled_at, "
        " stage_number, stage_name, interviewer_id, status, created_at) "
        "VALUES (gen_random_uuid(), :t, :l, now(), 1, 'One', :u, 'scheduled', now())",
        t=world.tenant, l=world.link, u=world.people["interviewer"],
    )
    sql("UPDATE users SET status = 'disabled' WHERE id = :u", u=world.people["hr_head"])
    expected = {
        ("recruiter", "recruiter"), ("hiring_manager", "hiring_manager"),
        ("admin", "hr_manager"), ("interviewer", "interview_manager"),
    }
    for _ in range(2):
        _upgrade(monkeypatch)
        assert _team(world, world.job) == expected
        # A seat somebody holds stays theirs.
        assert _team(world, world.job_b) == {
            ("other_recruiter", "recruiter"), ("hiring_manager", "hiring_manager"),
            ("admin", "hr_manager"),
        }
        # Another company's job with the same names would find nobody.
        assert sql("SELECT 1 FROM job_assignments WHERE job_id = :j", j=world.foreign_job) == []


def test_a_refusal_survives_the_split_and_a_choice_is_kept(world: World, monkeypatch) -> None:
    world.pin("recruiter", view_review_screen=False, send_outreach=True)
    world.pin("hiring_manager", view_review_screen=False, view_candidate_reports=True)
    _upgrade(monkeypatch)
    pins = {
        row["id"]: row["permissions_json"]
        for row in sql("SELECT id, permissions_json FROM users WHERE tenant_id = :t", t=world.tenant)
    }
    off = dict.fromkeys(
        ("view_candidate_reports", "view_detailed_analysis", "download_profiles",
         "download_reports"), False,
    )
    assert pins[world.people["recruiter"]] == {
        **off, "view_review_screen": False, "send_outreach": True,
    }
    assert pins[world.people["hiring_manager"]] == {
        **off, "view_review_screen": False, "view_candidate_reports": True,
    }
    assert pins[world.people["admin"]] is None


def _company_rows(world: World) -> dict[tuple[str, str], bool]:
    return {
        (row["role"], row["capability"]): row["allowed"]
        for row in sql(
            "SELECT role, capability, allowed FROM role_permissions WHERE tenant_id = :t",
            t=world.tenant,
        )
    }


def test_a_companys_rows_move_with_the_template_and_its_refusals_reach_the_twins(
    world: World, monkeypatch
) -> None:
    """Each company holds a copy of the old template (`admin._seed_permissions`),
    and a company row beats the global one."""
    for role, capability, allowed in (
        ("recruiter", "view_review_screen", False),  # the company's own refusal
        ("recruiter", "send_outreach", True),
        ("hr_manager", "use_conversations", True),   # switched off by the new template
        ("hiring_manager", "use_conversations", False),
    ):
        sql(
            "INSERT INTO role_permissions (id, tenant_id, role, capability, allowed) "
            "VALUES (gen_random_uuid(), :t, :r, :c, :a)",
            t=world.tenant, r=role, c=capability, a=allowed,
        )
    twins = ("view_candidate_reports", "view_detailed_analysis", "download_profiles",
             "download_reports")
    expected = {
        ("recruiter", "view_review_screen"): False,
        ("recruiter", "send_outreach"): True,
        **{("recruiter", twin): False for twin in twins},
        ("hr_manager", "use_conversations"): False,
        # Reading stays on: the company refused nothing, the template did.
        ("hr_manager", "view_candidate_communication"): True,
        ("hiring_manager", "use_conversations"): False,
        ("hiring_manager", "view_candidate_communication"): False,
    }
    for _ in range(2):
        _upgrade(monkeypatch)
        assert _company_rows(world) == expected
    # What the rows mean, over a real route.
    world.assign("recruiter", "recruiter")
    assert world.status("recruiter", "GET", f"/api/v2/vhint/links/{world.link}") == 403
