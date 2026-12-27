"""A job whose evaluation inputs are complete, and the cycle a run froze.

`complete` leaves the state the screens leave when every input is given.
`freeze` writes a cycle through its one writer without
asking whether the job is ready, for the suites about matching itself.
"""
from __future__ import annotations

import json
import uuid
from typing import Any

from sqlalchemy import text

from app.core.db import superadmin_scope
from app.models.job import Job
from app.services.vhint import join_stay
from tests import job_setup_api_fixtures as jx
from tests import leadership_fixtures as lx
from tests import skills_fixtures as fx

SKILLS = [
    ("must_have", "Kafka stream processing", True, "sutra", None, "Ran Kafka."),
    ("behavioural", "Ownership", True, "sutra", None, "Owned outcomes."),
]
OUTCOMES = [
    {"text": f"Outcome {n}: ledger moved to the new platform", "definition": "Every book moved.",
     "how_checked": "From the migration log.", "result_type": "Date", "target": "By March",
     "importance": "High"}
    for n in range(1, 6)
]
JOIN_STAY: dict[str, Any] = {
    "stay_horizon_years": 3,
    "needed_by_date": "2027-03-01",
    "max_notice_days": 60,
    "notice_buyout_allowed": False,
    "decision_days_after_final_round": 5,
    "role_offer": {
        key: {"level": "Offered"} for key in join_stay.DRIVER_KEYS
    },
}


async def freeze(job_id: uuid.UUID) -> uuid.UUID:
    """A cycle of the job as it stands, committed. Returns its id."""
    from app.services import evaluation_cycles

    async with fx.sessions()() as session:
        async with session.begin():
            async with superadmin_scope(session):
                cycle = await evaluation_cycles.freeze(
                    session, await session.get(Job, job_id),
                    created_by=None, task_id=None, given_by=[],
                )
                return cycle.id


async def complete(
    *, published: bool = True, locked: bool = True, leader: bool = True
) -> fx.World:
    """A company, its CEO's saved input, a Hiring Manager and a job with
    everything AI Matching asks for. Locks and leadership versions are
    insert-only, so a test that lacks one asks for it here."""
    w = await fx.seed(
        skills=SKILLS, saved=True,
        extra_users=[
            ("hm", "hiring_manager"), ("admin", "recruitment_manager"), ("rec", "recruiter"),
        ],
    )
    await jx.sql(
        w,
        "UPDATE tenants SET industry = 'Lending', headquarters = 'Pune', "
        "employee_band = '51 to 200', is_demo = true WHERE id = :t",
        t=w.tenant,
    )
    await jx.company_profile(w, "We run payment rails for small lenders.")
    await jx.assign(w, "hm", "hiring_manager")
    if leader:
        await lx.save(
            w, await lx.add_leader(w, "ceo"), goals=lx.CEO_LINE, requirements=lx.MD_LINE
        )
    await settings(w, locked=locked)
    if published:
        await publish(w)
    return w


async def give_everything(tenant: uuid.UUID, job: uuid.UUID, author: uuid.UUID) -> None:
    """Every input AI Matching asks for on a published job with saved skills,
    for a world of another suite: `author` gives them all, on behalf of the
    leader and the Hiring Manager nobody is."""
    async with fx.sessions()() as session:
        async with session.begin():
            async with superadmin_scope(session):
                for statement, params in (
                    ("UPDATE tenants SET industry = 'Lending', headquarters = 'Pune', "
                     "employee_band = '51 to 200' WHERE id = :t", {}),
                    ("INSERT INTO companies (id, tenant_id, about_company) "
                     "VALUES (gen_random_uuid(), :t, 'We run payment rails.')", {}),
                    ("INSERT INTO leadership_profiles (id, tenant_id, author_user_id, "
                     "author_role, version, goals, compiled_json, on_behalf) VALUES "
                     "(gen_random_uuid(), :t, :u, 'ceo', 1, 'Move the ledger.', "
                     "'{}'::jsonb, true)", {"u": author}),
                    (_SETTINGS, {
                        "i": uuid.uuid4(), "j": job, "o": json.dumps(OUTCOMES),
                        "s": json.dumps(JOIN_STAY), "l": True, "u": str(author),
                    }),
                ):
                    await session.execute(text(statement), {"t": tenant, **params})


_SETTINGS = (
    "INSERT INTO job_vhint_settings (id, tenant_id, job_id, job_grade, outcomes_json, "
    "pay_min_inr, pay_max_inr, join_stay_json, version, locked_at, locked_by, "
    "results_confirmed_at, grades_agreed_at) VALUES "
    "(:i, :t, :j, 'Managerial', CAST(:o AS jsonb), 1800000, 2600000, CAST(:s AS jsonb), 1, "
    "CASE WHEN :l THEN now() END, CASE WHEN :l THEN CAST(:u AS uuid) END, now(), now())"
)


async def settings(w: fx.World, *, locked: bool) -> None:
    await jx.sql(
        w,
        _SETTINGS,
        i=uuid.uuid4(), t=w.tenant, j=w.job, o=json.dumps(OUTCOMES), s=json.dumps(JOIN_STAY),
        l=locked, u=str(w.users["hm"]),
    )


async def publish(w: fx.World) -> None:
    await jx.sql(
        w,
        "UPDATE jobs SET ratified_at = now(), lifecycle_state = 'PUBLISHED', "
        "status = 'ratified' WHERE id = :j",
        j=w.job,
    )


async def add_application(w: fx.World, *, resume: str = "Ran Kafka in production") -> uuid.UUID:
    """One person with a parsed resume on the job, never matched."""
    candidate, profile, link = (uuid.uuid4() for _ in range(3))
    async with fx.sessions()() as session:
        async with session.begin():
            async with superadmin_scope(session):
                await session.execute(
                    text(
                        "INSERT INTO candidates (id, tenant_id, full_name, email) "
                        "VALUES (:c, :t, 'Asha Rao', :e)"
                    ),
                    {"c": candidate, "t": w.tenant, "e": f"{candidate.hex[:12]}@mail.test"},
                )
                await session.execute(
                    text(
                        "INSERT INTO profiles (id, candidate_id, source_tenant_id, resume_text) "
                        "VALUES (:p, :c, :t, :r)"
                    ),
                    {"p": profile, "c": candidate, "t": w.tenant, "r": resume},
                )
                await session.execute(
                    text(
                        "INSERT INTO job_candidate_links (id, tenant_id, job_id, candidate_id, "
                        "profile_id, source) VALUES (:l, :t, :j, :c, :p, 'fresh')"
                    ),
                    {"l": link, "t": w.tenant, "j": w.job, "c": candidate, "p": profile},
                )
    return link


async def matched(session, job_id: uuid.UUID, link_ids: list[uuid.UUID]) -> None:
    """The applications as a matching run leaves them, in the caller's
    transaction, for a world that never reads what the cycle holds."""
    cycle = uuid.uuid4()
    await session.execute(
        text(
            "INSERT INTO job_evaluation_cycles (id, tenant_id, job_id, version, content_json, "
            "digest) SELECT :c, tenant_id, id, 1, '{}'::jsonb, 'not read' FROM jobs WHERE id = :j"
        ),
        {"c": cycle, "j": job_id},
    )
    await session.execute(
        text("UPDATE job_candidate_links SET evaluation_cycle_id = :c WHERE id = ANY(:l)"),
        {"c": cycle, "l": link_ids},
    )


async def bind(link_id: uuid.UUID, cycle_id: uuid.UUID) -> None:
    async with fx.sessions()() as session:
        async with session.begin():
            async with superadmin_scope(session):
                await session.execute(
                    text("UPDATE job_candidate_links SET evaluation_cycle_id = :c WHERE id = :l"),
                    {"c": cycle_id, "l": link_id},
                )
