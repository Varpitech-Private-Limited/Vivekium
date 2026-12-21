"""Job levels, compensation and location at creation, and the hiring team
(owner walkthrough 2026-12-21).

* The five levels, their emphasis and the old names mapped by meaning.
* A settings row locked before migration 0155 keeps its stored name and is
  read in today's names; the CHECK refuses an old name on any other row.
* `POST /jobs` stores the level (deriving the assessment grade), the pay
  range, the work mode, the location and the hiring team.
* The public posting carries the level and the facts, and never the hiring
  team; no public or candidate schema declares it.

Through the real routers on the RLS application role; stored state read on a
SECOND connection.
"""
from __future__ import annotations

import importlib.util
import json
import pathlib
import typing
import uuid

import pytest
from sqlalchemy import select
from sqlalchemy.exc import DBAPIError

from app.api.deps import get_public_db
from app.core import cache
from app.core.db import superadmin_scope
from app.main import app
from app.models.vhint import JobVHintSettings
from app.schemas import jobs as job_schemas
from app.services.vhint import spec
from tests import job_setup_api_fixtures as http
from tests import skills_fixtures as fx

TEAM = [
    {"role": "functional_head", "name": "Kavya Rao", "email": "kavya.rao@example.com"},
    {"role": "recruiter", "name": "Arjun Mehta", "email": "arjun.mehta@example.com"},
    {"role": "hiring_manager", "name": "Leela Nair", "email": "leela.nair@example.com"},
    {"role": "hr_head", "name": "Farah Khan", "email": "farah.khan@example.com"},
]
CREATE_BODY = {
    "title": "Platform Engineer",
    "grade": "Entry Level",
    "experience_min_years": 0,
    "experience_max_years": 2,
    "jd_markdown": fx.JD_MARKDOWN,
    "pay_min_inr": 600000,
    "pay_max_inr": 900000,
    "work_mode": "Hybrid",
    "work_location": "Pune",
    "hiring_team": TEAM,
}


# ── Pure rules ───────────────────────────────────────────────────────────────


def test_the_five_levels_in_order_everywhere() -> None:
    assert spec.JOB_GRADES == ("Entry Level", "Junior", "Managerial", "Leadership", "CXO")
    assert typing.get_args(job_schemas.JobLevel) == spec.JOB_GRADES
    path = pathlib.Path(__file__).parents[1] / "alembic/versions/0159_jobs_levels_and_team.py"
    module = importlib.util.module_from_spec(
        found := importlib.util.spec_from_file_location("m0155", path)
    )
    found.loader.exec_module(module)
    assert module.JOB_GRADES == spec.JOB_GRADES
    assert tuple(spec.LEGACY_JOB_GRADES) == module.OLD_GRADES
    assert set(spec.ASSESSMENT_GRADE_FOR_LEVEL) == set(spec.JOB_GRADES)


def test_the_emphasis_table_binds_the_new_names() -> None:
    assert spec.EMPHASIS == {
        "Entry Level": {"A": "Highest", "B": "Moderate", "C": "Lower", "D": "Moderate"},
        "Junior": {"A": "Highest", "B": "Highest", "C": "Lower", "D": "Moderate"},
        "Managerial": {"A": "Moderate", "B": "Highest", "C": "Moderate", "D": "Highest"},
        "Leadership": {"A": "Lower", "B": "Moderate", "C": "Highest", "D": "Highest"},
        "CXO": {"A": "Lower", "B": "Moderate", "C": "Highest", "D": "Highest"},
    }


def test_old_names_map_by_meaning_and_keep_their_emphasis() -> None:
    assert spec.LEGACY_JOB_GRADES == {
        "Junior": "Entry Level", "Mid": "Junior", "Senior": "Managerial",
        "Leadership": "Leadership", "CXO": "CXO",
    }


def test_a_legacy_row_reads_in_todays_names_and_a_rewrite_is_not_a_change() -> None:
    row = JobVHintSettings(stored_job_grade="Junior", grade_names_legacy=True)
    assert row.job_grade == "Entry Level"
    row.job_grade = "Entry Level"
    assert (row.stored_job_grade, row.grade_names_legacy) == ("Junior", True)
    row.job_grade = "Junior"
    assert (row.stored_job_grade, row.grade_names_legacy) == ("Junior", False)
    assert row.job_grade == "Junior"


def test_one_person_per_seat_in_seat_order() -> None:
    body = job_schemas.JobCreateIn.model_validate(CREATE_BODY)
    assert [m.role for m in body.hiring_team] == [
        "recruiter", "hiring_manager", "hr_head", "functional_head",
    ]
    with pytest.raises(ValueError):
        job_schemas.JobCreateIn.model_validate(
            {**CREATE_BODY, "hiring_team": [TEAM[1], TEAM[1]]}
        )
    with pytest.raises(ValueError):
        job_schemas.JobCreateIn.model_validate(
            {**CREATE_BODY, "hiring_team": [{**TEAM[1], "email": "not an email"}]}
        )
    with pytest.raises(ValueError):
        job_schemas.JobCreateIn.model_validate({**CREATE_BODY, "grade": "Mid"})


def test_no_public_or_candidate_schema_declares_the_hiring_team() -> None:
    from app.schemas.assessments import PostingPreviewOut
    from app.schemas.employer_pages import EmployerOpenRoleOut
    from app.schemas.portal import PortalJobOut

    for model in (job_schemas.PublicJobOut, PortalJobOut, EmployerOpenRoleOut, PostingPreviewOut):
        assert not {"hiring_team", "hiring_team_json"} & set(model.model_fields), model.__name__


# ── Through the database ─────────────────────────────────────────────────────


@pytest.fixture
async def world():
    worlds: list[fx.World] = []

    async def _make() -> fx.World:
        w = await fx.seed()
        worlds.append(w)
        await http.demo(w)
        await http.company_profile(w, "We run payment rails for small lenders.")
        return w

    yield _make
    for w in worlds:
        await http.drop(w)


async def _public_db():
    async with fx.sessions()() as session:
        async with session.begin():
            async with superadmin_scope(session):
                yield session


async def test_create_stores_level_facts_and_team_and_the_public_posting_hides_the_team(
    world,
) -> None:
    w = await world()
    async with http.api(w) as api:
        created = await api.http.post(http.JOBS, json=CREATE_BODY)
        assert created.status_code == 201, created.text
        job_id = uuid.UUID(created.json()["id"])
        assert created.json()["grade"] == "Entry Level"
        detail = (await api.http.get(f"{http.JOBS}/{job_id}")).json()

    stored = (await http.read(
        "SELECT j.assessment_grade, j.hiring_team_json, s.job_grade, s.grade_names_legacy, "
        "s.pay_min_inr, s.pay_max_inr, s.work_mode, s.work_location "
        "FROM jobs j JOIN job_vhint_settings s ON s.job_id = j.id WHERE j.id = :j",
        j=job_id,
    ))[0]
    assert stored["assessment_grade"] == "non_managerial"
    assert (stored["job_grade"], stored["grade_names_legacy"]) == ("Entry Level", False)
    assert (stored["pay_min_inr"], stored["pay_max_inr"]) == (600000, 900000)
    assert (stored["work_mode"], stored["work_location"]) == ("Hybrid", "Pune")
    assert [m["role"] for m in stored["hiring_team_json"]] == [
        "recruiter", "hiring_manager", "hr_head", "functional_head",
    ]
    assert [m["role"] for m in detail["hiring_team"]] == [
        "recruiter", "hiring_manager", "hr_head", "functional_head",
    ]
    assert (detail["pay_min_inr"], detail["work_location"]) == (600000, "Pune")

    await http.sql(
        w,
        "UPDATE jobs SET ratified_at = now(), posting_start_date = now(), "
        "status = 'ratified', lifecycle_state = 'PUBLISHED' WHERE id = :j",
        j=job_id,
    )
    await cache.invalidate(cache.key("public-job", job_id))
    async with http.api(w) as api:
        app.dependency_overrides[get_public_db] = _public_db
        response = await api.http.get(f"{http.JOBS}/public/{job_id}")
    assert response.status_code == 200, response.text
    public = response.json()
    assert public["grade"] == "Entry Level"
    assert (public["pay_min_inr"], public["pay_max_inr"]) == (600000, 900000)
    assert (public["work_mode"], public["work_location"]) == ("Hybrid", "Pune")
    raw = json.dumps(public).lower()
    leaked = [
        value for member in TEAM for value in (member["name"].lower(), member["email"])
        if value in raw
    ] + [key for key in ("hiring_team", "assessment_grade") if key in public]
    assert leaked == []


async def test_a_level_patch_moves_the_assessment_grade_and_a_team_patch_replaces_it(
    world,
) -> None:
    w = await world()
    async with http.api(w) as api:
        job_id = (await api.http.post(http.JOBS, json=CREATE_BODY)).json()["id"]
        patched = await api.http.patch(
            f"{http.JOBS}/{job_id}",
            json={"grade": "Managerial", "work_location": "Bengaluru", "hiring_team": TEAM[:1]},
        )
    assert patched.status_code == 200, patched.text
    assert patched.json()["grade"] == "Managerial"
    stored = (await http.read(
        "SELECT j.assessment_grade, j.hiring_team_json, s.job_grade, s.work_location "
        "FROM jobs j JOIN job_vhint_settings s ON s.job_id = j.id WHERE j.id = :j",
        j=job_id,
    ))[0]
    assert (stored["assessment_grade"], stored["job_grade"]) == ("managerial", "Managerial")
    assert stored["work_location"] == "Bengaluru"
    assert stored["hiring_team_json"] == [TEAM[0]]


async def test_a_legacy_locked_row_is_read_by_meaning_and_the_check_holds(world) -> None:
    w = await world()
    outcomes = json.dumps([{"id": f"o{i}", "text": "x", "source": "ai"} for i in range(1, 6)])
    await http.sql(
        w,
        "INSERT INTO job_vhint_settings (id, tenant_id, job_id, job_grade, grade_names_legacy, "
        "outcomes_json, locked_at) VALUES (:i, :t, :j, 'Junior', true, CAST(:o AS jsonb), now())",
        i=uuid.uuid4(), t=w.tenant, j=w.job, o=outcomes,
    )
    async with fx.sessions()() as session:
        async with superadmin_scope(session):
            row = (await session.execute(
                select(JobVHintSettings).where(JobVHintSettings.job_id == w.job)
            )).scalar_one()
            assert row.job_grade == "Entry Level"
    # An old name without the flag, or a new name with it, is refused.
    for grade, legacy in (("Mid", False), ("Entry Level", True)):
        with pytest.raises(DBAPIError):
            await http.sql(
                w,
                "UPDATE job_vhint_settings SET job_grade = :g, grade_names_legacy = :l, "
                "locked_at = NULL WHERE job_id = :j",
                g=grade, l=legacy, j=w.job,
            )


async def test_without_the_settings_permission_level_and_pay_are_neither_written_nor_shown(
    world, monkeypatch
) -> None:
    # Security review 2026-12-21: editing the description must not grant the
    # job's level and pay, and a reader without the settings permission sees
    # no pay, the same rule as the V-HINT panel.
    from app.api import jobs as jobs_api

    w = await world()
    async with http.api(w) as api:
        job_id = (await api.http.post(http.JOBS, json=CREATE_BODY)).json()["id"]

        async def _denied(session, user, job) -> bool:
            return False

        monkeypatch.setattr(jobs_api, "_may_edit_settings", _denied)
        refused = await api.http.patch(f"{http.JOBS}/{job_id}", json={"grade": "CXO"})
        detail = (await api.http.get(f"{http.JOBS}/{job_id}")).json()
        retitled = await api.http.patch(f"{http.JOBS}/{job_id}", json={"hiring_team": TEAM[:1]})
    assert refused.status_code == 403, refused.text
    assert (detail["pay_min_inr"], detail["pay_max_inr"]) == (None, None)
    assert detail["work_location"] == "Pune"
    assert retitled.status_code == 200, retitled.text
    stored = (await http.read(
        "SELECT job_grade, pay_min_inr FROM job_vhint_settings WHERE job_id = :j", j=job_id
    ))[0]
    assert (stored["job_grade"], stored["pay_min_inr"]) == ("Entry Level", 600000)
