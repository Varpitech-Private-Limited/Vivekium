"""One company with somebody in every seat, two jobs, and a second company.

Real FastAPI routing, real Postgres under row level security, every write
committed by the request that made it. Only WHO is calling is injected
(`dashboard_world.caller`). Shared by `test_job_access.py`,
`test_job_team.py` and `test_hiring_approvals.py`; not a test module itself.
"""
from __future__ import annotations

import asyncio
import json
import uuid
from collections.abc import Iterator

import pytest
import sqlalchemy as sa

from app.core.db import superadmin_scope
from app.models.enums import Role
from tests.dashboard_world import (  # noqa: F401 -- fixtures, re-exported
    SKIP_REASON,
    Caller,
    caller,
    no_permission_cache,
    schema_is_current,
    sessions,
)

API = "/api/v1"
V2 = "/api/v2"

SEATS = {
    "owner": Role.client,
    "admin": Role.recruitment_manager,
    "hr_head": Role.hr_manager,
    "recruiter": Role.recruiter,
    "other_recruiter": Role.recruiter,
    "hiring_manager": Role.hiring_manager,
    "interviewer": Role.interview_manager,
    "ceo": Role.ceo,
    "chro": Role.chro,
    "cxo": Role.cxo,
    "coordinator": Role.coordinator,
    "bgv": Role.bgv_officer,
}


async def execute(statement: str, **params) -> list[dict]:
    """One committed statement, or a read of what is committed."""
    async with sessions()() as session, session.begin():
        async with superadmin_scope(session):
            result = await session.execute(sa.text(statement), params)
            return [dict(row) for row in result.mappings()] if result.returns_rows else []


def sql(statement: str, **params) -> list[dict]:
    return asyncio.run(execute(statement, **params))


def address(seat: str, user_id: uuid.UUID) -> str:
    return f"{seat}-{user_id.hex[:8]}@example.com"


class World:
    def __init__(self, caller: Caller) -> None:
        self.caller = caller
        self.tenant, self.other_tenant = uuid.uuid4(), uuid.uuid4()
        self.people = {seat: uuid.uuid4() for seat in SEATS}
        self.stranger = uuid.uuid4()
        self.job, self.job_b, self.foreign_job = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
        self.candidate, self.candidate_b, self.foreign_candidate = (uuid.uuid4() for _ in range(3))
        self.profile, self.profile_b, self.foreign_profile = (uuid.uuid4() for _ in range(3))
        self.link, self.link_b, self.foreign_link = (uuid.uuid4() for _ in range(3))

    def call(self, who: str, method: str, path: str, **kwargs):
        """One request as one person, by seat name."""
        if who == "stranger":
            self.caller.as_user(self.stranger, self.other_tenant, Role.client)
        else:
            self.caller.as_user(self.people[who], self.tenant, SEATS[who])
        assert self.caller.http is not None
        return self.caller.http.request(method, path, follow_redirects=False, **kwargs)

    def status(self, who: str, method: str, path: str, **kwargs) -> int:
        return self.call(who, method, path, **kwargs).status_code

    def assign(
        self, seat: str, job_role: str, job: uuid.UUID | None = None, **permissions: bool
    ) -> uuid.UUID:
        assignment_id = uuid.uuid4()
        sql(
            "INSERT INTO job_assignments (id, tenant_id, job_id, user_id, assignment_role, "
            " active, permissions_json) VALUES (:id, :t, :j, :u, :r, true, CAST(:p AS jsonb))",
            id=assignment_id, t=self.tenant, j=job or self.job, u=self.people[seat], r=job_role,
            p=json.dumps(permissions),
        )
        return assignment_id

    def pin(self, seat: str, **permissions: bool) -> None:
        """This person's own settings (`users.permissions_json`)."""
        sql(
            "UPDATE users SET permissions_json = CAST(:p AS jsonb) WHERE id = :u",
            p=json.dumps(permissions), u=self.people[seat],
        )

    def email(self, seat: str) -> str:
        return address(seat, self.people[seat])

    def functional_head(self) -> str:
        """Somebody limited to the Finance department, which is no job's here."""
        department, user_id = uuid.uuid4(), uuid.uuid4()
        sql(
            "INSERT INTO company_departments (id, tenant_id, name, normalized_name) "
            "VALUES (:id, :t, 'Finance', 'finance')", id=department, t=self.tenant,
        )
        sql(
            "INSERT INTO users (id, tenant_id, role, email, full_name, status, department_id) "
            "VALUES (:id, :t, 'functional_head', :e, 'finance_head', 'active', :d)",
            id=user_id, t=self.tenant, e=address("finance_head", user_id), d=department,
        )
        self.people["finance_head"] = user_id
        return "finance_head"

    def another_applicant(self) -> uuid.UUID:
        """Somebody who applied to the job after the first candidate."""
        candidate, link = uuid.uuid4(), uuid.uuid4()
        sql(
            "INSERT INTO candidates (id, tenant_id, full_name, email) VALUES (:id, :t, 'Late', :e)",
            id=candidate, t=self.tenant, e=f"{candidate.hex[:8]}@example.com",
        )
        sql(
            "INSERT INTO job_candidate_links (id, tenant_id, job_id, candidate_id, source, "
            " source_type, status) VALUES (:id, :t, :j, :c, 'fresh', 'applied', 'applied')",
            id=link, t=self.tenant, j=self.job, c=candidate,
        )
        return link

    def analysis(self) -> None:
        """A version 3.0 V-HINT Analysis of the candidate, every private part marked."""
        block = {
            "grade": "High", "emphasis": "Moderate", "summary": "Summary.",
            "probes": ["PRIVATE probe"], "expected_at_grade": "PRIVATE expected",
            "sub": [{"key": "k", "label": "PRIVATE sub", "grade": "Low", "text": "PRIVATE text",
                     "evidence": [{"name": "PRIVATE evidence", "status": "shown"}]}],
        }
        line = {"line": "Likely", "grade": "High", "paragraph": "Paragraph."}
        fact = {"value": "Not answered", "vs_requirement": "Not set"}
        content = {
            "job": {"title": "Role", "grade": "Junior"}, "candidate": {"name": "Asha"},
            "overall": {
                "phrase": "Matching", "recommendation": "Proceed", "summary": "Overall.",
                "focus": [], "first_questions": ["PRIVATE first"], "must_have_cap_applied": False,
            },
            "parameters": {key: block | {"label": f"Parameter {key}"} for key in "ABC"}
            | {"D": block | {"label": "Parameter D", "sub": [], "outcomes": [
                {"id": "1", "text": "PRIVATE outcome", "status": "Met", "description": "PRIVATE"}
            ]}},
            "qa": {"A": [{"question": "PRIVATE q", "answer": "PRIVATE a", "v_hint_remark": "PRIVATE"}]},
            "proof": {"attached": True, "note": "PRIVATE note"},
            "facts": {
                "expected_pay": fact, "notice": fact, "work_mode_location": fact,
                "current_pay": "x", "documents": {}, "resignation_acceptance": "x",
                "requirements": {},
            },
            "join_stay": {
                "title": "Join and Stay", "footnote": "Note.", "join": line,
                "stay": line | {
                    "own_words": "PRIVATE words", "next_round_questions": ["PRIVATE next"],
                    "drivers": [{"key": "d", "label": "PRIVATE driver", "fit": "Fits"}],
                    "tenure": [{"employer": "PRIVATE Co", "from": "2020-01", "to": "2022-03",
                                "reason": "PRIVATE", "source": "x"}],
                },
            },
        }
        sql(
            "INSERT INTO vhint_analyses (id, tenant_id, job_id, job_candidate_link_id, "
            " report_version, settings_version, overall_phrase, recommendation, content_json, model_id, "
            " prompt_version) VALUES (gen_random_uuid(), :t, :j, :l, '3.0', 1, 'Matching', 'Proceed', "
            " CAST(:c AS jsonb), 'm', 'p')",
            t=self.tenant, j=self.job, l=self.link, c=json.dumps(content),
        )

    def finished(self, link: uuid.UUID) -> None:
        """A finished V-HINT Analysis on `link`, so a decision may be taken on it
        (build document 2026-12-27, section 10)."""
        sql(
            "INSERT INTO vhint_analyses (id, tenant_id, job_id, job_candidate_link_id, "
            " report_version, settings_version, overall_phrase, recommendation, content_json) "
            "SELECT gen_random_uuid(), l.tenant_id, l.job_id, l.id, '4.0', 1, 'Matching', 'Proceed', "
            " CAST(:c AS jsonb) FROM job_candidate_links l WHERE l.id = :l",
            l=link, c=json.dumps({"overall": {"grade": "High", "narrative": "Overall."}}),
        )

    def employer_thread(self) -> uuid.UUID:
        """The email thread with one of the candidate's previous employers."""
        employment, verification, thread = (uuid.uuid4() for _ in range(3))
        sql(
            "INSERT INTO candidate_employments (id, candidate_id, employer_name, designation, "
            " started_on, ended_on, hr_name, hr_email) VALUES (:id, :c, 'Old Co', 'Engineer', "
            " '2020-01-01', '2022-01-01', 'HR', 'hr@example.com')", id=employment, c=self.candidate,
        )
        sql(
            "INSERT INTO bgv_verifications (id, tenant_id, candidate_id, "
            " candidate_employment_id, status, created_at) "
            "VALUES (:id, :t, :c, :e, 'pending', now())",
            id=verification, t=self.tenant, c=self.candidate, e=employment,
        )
        sql(
            "INSERT INTO conversations (id, tenant_id, kind, subject, status, candidate_id, "
            " bgv_verification_id, thread_token, last_message_at, created_at) "
            "VALUES (:id, :t, 'bgv', 'Old Co', 'open', :c, :v, :tok, now(), now())",
            id=thread, t=self.tenant, c=self.candidate, v=verification, tok=uuid.uuid4().hex,
        )
        return thread

    def refuse(self, role: Role, capability: str) -> None:
        sql(
            "INSERT INTO tenant_role_ceilings (tenant_id, role, capability) VALUES (:t, :r, :c)",
            t=self.tenant, r=role.value, c=capability,
        )

    def audit(self, action: str) -> list[dict]:
        return sql(
            "SELECT * FROM audit_log WHERE tenant_id = :t AND action = :a ORDER BY at",
            t=self.tenant, a=action,
        )


def team(world: World, job: uuid.UUID | None = None) -> str:
    return f"{API}/jobs/{job or world.job}/team"


def add(world: World, who: str, seat: str, job_role: str, **permissions: bool):
    return world.call(
        who, "POST", team(world),
        json={"user_id": str(world.people[seat]), "job_role": job_role, "permissions": permissions},
    )


async def _seed(w: World) -> None:
    for tenant in (w.tenant, w.other_tenant):
        await execute(
            "INSERT INTO tenants (id, name, domain, spf_dkim_status) "
            "VALUES (:id, 'Example Co', :domain, 'pending')",
            id=tenant, domain=f"{tenant.hex[:12]}.access.test",
        )
    people = [(w.tenant, w.people[seat], role, seat) for seat, role in SEATS.items()]
    people.append((w.other_tenant, w.stranger, Role.client, "stranger"))
    for tenant, user_id, role, seat in people:
        await execute(
            "INSERT INTO users (id, tenant_id, role, email, full_name, status) "
            "VALUES (:id, :t, :r, :e, :n, 'active')",
            id=user_id, t=tenant, r=role.value, e=address(seat, user_id), n=seat,
        )
    for tenant, job, candidate, profile, link in (
        (w.tenant, w.job, w.candidate, w.profile, w.link),
        (w.tenant, w.job_b, w.candidate_b, w.profile_b, w.link_b),
        (w.other_tenant, w.foreign_job, w.foreign_candidate, w.foreign_profile, w.foreign_link),
    ):
        await execute(
            "INSERT INTO jobs (id, tenant_id, title, jd_json, status, ratified_at, "
            " lifecycle_state, posting_start_date) "
            "VALUES (:id, :t, :title, '{}', 'ratified', now(), 'PUBLISHED', now())",
            id=job, t=tenant, title=f"Role {job.hex[:6]}",
        )
        await execute(
            "INSERT INTO candidates (id, tenant_id, full_name, email) VALUES (:id, :t, :n, :e)",
            id=candidate, t=tenant, n=f"Candidate {candidate.hex[:6]}",
            e=f"{candidate.hex[:8]}@example.com",
        )
        await execute(
            "INSERT INTO profiles (id, candidate_id, source_tenant_id, resume_url, "
            " resume_mime_type, resume_original_filename) "
            "VALUES (:id, :c, :t, 's3://resume', 'application/pdf', 'cv.pdf')",
            id=profile, c=candidate, t=tenant,
        )
        await execute(
            "INSERT INTO job_candidate_links (id, tenant_id, job_id, candidate_id, profile_id, "
            " source, source_type, status) "
            "VALUES (:id, :t, :j, :c, :p, 'fresh', 'applied', 'applied')",
            id=link, t=tenant, j=job, c=candidate, p=profile,
        )


@pytest.fixture
def world(caller: Caller) -> Iterator[World]:  # noqa: F811 -- the fixture above
    if not asyncio.run(schema_is_current()):
        pytest.skip(SKIP_REASON)
    w = World(caller)
    asyncio.run(_seed(w))
    yield w
