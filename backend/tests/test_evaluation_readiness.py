"""Run AI Matching: refused until every evaluation input is there, then once.

Checklist section B. The real routes, the RLS application role, a real
database; committed state is read from a second connection.
"""
from __future__ import annotations

import asyncio
import json
import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.core.db import get_engine, tenant_scope
from app.main import app
from app.models.enums import Role
from app.models.job import Job
from app.services import evaluation_cycles
from app.services import evaluation_readiness as readiness
from app.services.hiring import sutra
from app.workers import tasks
from app.workers.runtime import tenant_worker_session
from tests import evaluation_fixtures as ex
from tests import job_setup_api_fixtures as jx
from tests import leadership_fixtures as lx
from tests import skills_fixtures as fx
from tests.application_fixtures import VALIDATION_PAYLOAD, complete_profile
from tests.candidate_session import close_candidate_session, create_candidate_session
from tests.portal_fixtures import fake_asset

CHECK = "/api/v1/jobs/{job}/evaluation-readiness"
RUN = "/api/v1/matching/jobs/{job}/run"
SETTINGS = "/api/v2/vhint/jobs/{job}/settings"
ON_BEHALF = "/api/v1/leadership/on-behalf"


async def _check(api: jx.Api) -> dict:
    out = await api.http.get(CHECK.format(job=api.world.job))
    assert out.status_code == 200, out.text
    return out.json()


async def _run(api: jx.Api, **body):
    return await api.http.post(RUN.format(job=api.world.job), json=body or None)


def _items(body: dict) -> dict[str, dict]:
    return {item["key"]: item for group in body["groups"] for item in group["items"]}


def _missing(body: dict) -> list[str]:
    return [key for key, item in _items(body).items() if not item["complete"]]


async def _cycles(w: fx.World) -> list[dict]:
    return await jx.read(
        "SELECT * FROM job_evaluation_cycles WHERE job_id = :j ORDER BY version", j=w.job
    )


async def _finish_run(w: fx.World) -> None:
    await jx.sql(
        w, "UPDATE background_jobs SET state = 'succeeded' WHERE dedupe_key = :k",
        k=f"run_matching:{w.job}",
    )


async def test_a_new_job_lists_everything_it_lacks_and_the_run_is_refused() -> None:
    w = await fx.seed()
    try:
        async with jx.api(w) as api:
            body = await _check(api)
            refused = await _run(api)
    finally:
        await jx.drop(w)
    assert body["ready"] is False and body["cycle"] is None and body["checked_at"]
    assert [group["key"] for group in body["groups"]] == [
        "company", "people", "leadership", "hiring_team", "job", "skills", "report",
    ]
    assert _missing(body) == [
        "company_facts", "company_about", "hiring_manager", "company_leadership",
        "outcomes", "grades_agreed", "joining_and_stay", "published", "skills_saved",
        "settings_locked",
    ]
    for key in _missing(body):
        assert _items(body)[key]["href"].startswith("/org/"), key
    assert _items(body)["company_facts"]["owner"] == "Person client"
    assert refused.status_code == 409
    assert set(refused.json()) == {"detail", "readiness"}
    assert _missing(refused.json()["readiness"]) == _missing(body)
    assert "Skills saved" in refused.json()["detail"]
    assert "\u2014" not in refused.text and "%" not in refused.text
    assert await _cycles(w) == []


async def test_a_complete_job_runs_once_and_freezes_one_cycle() -> None:
    w = await ex.complete()
    try:
        async with jx.api(w) as api:
            body = await _check(api)
            started = await _run(api)
            sent = jx.recorded("pickready.run_matching")
            after = await _check(api)
            status = await api.http.get(
                f"/api/v1/matching/jobs/{w.job}/tasks/{started.json()['task_id']}"
            )
        cycles = await _cycles(w)
    finally:
        # The status route reads through the application's own pool, whose
        # connections belong to this test's event loop and must not outlive it.
        await get_engine().dispose()
        await jx.drop(w)
    assert _missing(body) == [] and body["ready"] is True
    assert started.status_code == 202 and len(sent) == 1 and status.status_code == 200
    assert after["cycle"]["version"] == 1 and after["inputs_changed"] is False
    (cycle,) = cycles
    content = cycle["content_json"]
    assert content["company"]["industry"] == "Lending"
    assert content["job"]["jd_markdown"] and len(content["settings"]["outcomes"]) == 5
    assert content["contract"]["digest"] and str(cycle["created_by"]) == str(w.client)
    assert {"input": "company_leadership", "completed_by": "Leader ceo", "on_behalf_of": None} in (
        content["given_by"]
    )


@pytest.mark.parametrize(
    ("statement", "key"),
    [
        ("UPDATE tenants SET industry = NULL WHERE id = :t", "company_facts"),
        ("UPDATE companies SET about_company = ' ' WHERE tenant_id = :t", "company_about"),
        ("UPDATE jobs SET ratified_at = NULL WHERE tenant_id = :t", "published"),
        ("UPDATE jobs SET framework_approved_at = NULL WHERE tenant_id = :t", "skills_saved"),
        ("UPDATE jobs SET jd_markdown = '## Description', jd_json = '{}' WHERE tenant_id = :t",
         "job_description"),
        ("INSERT INTO tenant_access_policies (tenant_id, framework_approval_required) "
         "VALUES (:t, true)", "skills_approved"),
    ],
)
async def test_each_missing_input_stops_the_run_by_name(statement: str, key: str) -> None:
    w = await ex.complete()
    try:
        await jx.sql(w, statement, t=w.tenant)
        await _refused_for(w, key)
    finally:
        await jx.drop(w)


async def test_unlocked_settings_stop_the_run() -> None:
    w = await ex.complete(locked=False)
    try:
        await _refused_for(w, "settings_locked")
    finally:
        await jx.drop(w)


async def test_a_hiring_manager_who_may_not_set_the_evaluation_does_not_count() -> None:
    w = await ex.complete(locked=False)
    try:
        await jx.overlay(w, "hm", {"edit_job_philosophy": False})
        async with jx.api(w) as api:
            body = await _check(api)
    finally:
        await jx.drop(w)
    assert _missing(body) == ["hiring_manager", "settings_locked"]
    item = _items(body)["hiring_manager"]
    assert item["owner"] == "Person hm" and item["detail"] == (
        "Person hm is the Hiring Manager but may not edit the V-HINT settings. "
        "Allow it on the job's team."
    )


async def _refused_for(w: fx.World, key: str) -> None:
    async with jx.api(w) as api:
        refused = await _run(api)
        sent = jx.recorded("pickready.run_matching")
    assert refused.status_code == 409 and sent == []
    assert _missing(refused.json()["readiness"]) == [key]


async def test_a_leader_who_only_drafted_still_owes_the_input() -> None:
    w = await ex.complete()
    try:
        department = await lx.add_department(w, "Data")
        await lx.set_job_department(w, department, "Data")
        head = await lx.add_leader(w, "functional_head", department_id=department)
        async with jx.api(w) as api:
            owing = await _check(api)
            await lx.save(w, head, requirements=lx.FH_LINE)
            done = await _check(api)
    finally:
        await jx.drop(w)
    item = _items(owing)["department_leadership"]
    assert _missing(owing) == ["department_leadership"]
    assert item["owner"] == "Leader functional_head" and item["owner_role"] == "Head of Data"
    assert "draft does not count" in item["detail"]
    assert done["ready"] is True


async def test_an_administrator_completes_an_empty_leaders_seat_and_the_record_says_so() -> None:
    w = await ex.complete(leader=False)
    try:
        async with jx.api(w) as api:
            before = await _check(api)
            api.acting_as("rec", Role.recruiter)
            forbidden = await api.http.put(ON_BEHALF, json={"goals": lx.CEO_LINE})
            api.acting_as("admin", Role.recruitment_manager)
            seats = await api.http.get(ON_BEHALF)
            saved = await api.http.put(ON_BEHALF, json={"goals": lx.CEO_LINE})
            woken = jx.recorded("pickready.start_waiting_matching")
            after = await _check(api)
        rows = await jx.read(
            "SELECT author_user_id, author_role, on_behalf, version FROM leadership_profiles "
            "WHERE tenant_id = :t", t=w.tenant,
        )
    finally:
        await jx.drop(w)
    gap = _items(before)["company_leadership"]
    assert gap["owner"] is None and gap["detail"] == readiness.NOBODY
    assert forbidden.status_code == 403
    assert [seat["label"] for seat in seats.json()["seats"]] == ["Company leader"]
    assert saved.status_code == 200, saved.text
    assert len(woken) == 1
    item = _items(after)["company_leadership"]
    assert item["complete"] and item["completed_by"] == "Person admin"
    assert item["on_behalf_of"] == "Company leader"
    assert rows == [
        {"author_user_id": w.users["admin"], "author_role": "ceo", "on_behalf": True, "version": 1}
    ]


async def test_nobody_writes_for_a_seat_somebody_holds() -> None:
    w = await ex.complete()
    try:
        async with jx.api(w) as api:
            refused = await api.http.put(ON_BEHALF, json={"goals": lx.CEO_LINE})
    finally:
        await jx.drop(w)
    assert refused.status_code == 409 and "Leader ceo" in refused.json()["detail"]


async def test_an_administrator_locks_the_settings_of_a_job_with_no_hiring_manager() -> None:
    w = await ex.complete(locked=False)
    try:
        async with jx.api(w) as api:
            api.acting_as("admin", Role.recruitment_manager)
            held = await api.http.post(SETTINGS.format(job=w.job) + "/lock")
            await jx.sql(w, "DELETE FROM job_assignments WHERE tenant_id = :t", t=w.tenant)
            gap = await _check(api)
            suggested = await api.http.post(SETTINGS.format(job=w.job) + "/suggest-outcomes")
            locked = await api.http.post(SETTINGS.format(job=w.job) + "/lock")
            after = await _check(api)
            api.acting_as("rec", Role.recruiter)
            never = await api.http.put(SETTINGS.format(job=w.job), json={"job_grade": "Junior"})
    finally:
        await jx.drop(w)
    assert held.status_code == 403, "somebody holds the seat"
    assert suggested.status_code == 202, suggested.text
    assert never.status_code == 404, "a recruiter who is not on the job"
    assert "company administrator" in _items(gap)["hiring_manager"]["detail"]
    assert locked.status_code == 200, locked.text
    assert after["ready"] is True
    for key in ("hiring_manager", "settings_locked"):
        assert _items(after)[key]["completed_by"] == "Person admin"
        assert _items(after)[key]["on_behalf_of"] == "Hiring Manager"


async def test_two_people_pressing_run_at_once_start_one_run() -> None:
    w = await ex.complete()
    try:
        async with jx.api(w) as api:
            first, second = await asyncio.gather(_run(api), _run(api))
            sent = jx.recorded("pickready.run_matching")
        cycles = await _cycles(w)
        audits = await jx.read(
            "SELECT 1 FROM audit_log WHERE tenant_id = :t AND action = 'matching_triggered'",
            t=w.tenant,
        )
    finally:
        await jx.drop(w)
    assert first.status_code == second.status_code == 202
    assert first.json()["task_id"] == second.json()["task_id"]
    assert len(sent) == len(cycles) == len(audits) == 1


async def test_a_later_edit_never_touches_the_cycle_and_a_person_starts_the_next() -> None:
    w = await ex.complete()
    try:
        async with jx.api(w) as api:
            await _run(api)
            await _finish_run(w)
            link = await ex.add_application(w)
            (first,) = await _cycles(w)
            await ex.bind(link, first["id"])
            await jx.sql(
                w, "UPDATE tenants SET industry = 'Insurance' WHERE id = :t", t=w.tenant
            )
            notice = await _check(api)
            await _run(api)
            await _finish_run(w)
            (same,) = await _cycles(w)
            await _run(api, new_cycle=True)
            await _finish_run(w)
            both = await _cycles(w)
            settled = await _check(api)
            await _run(api, new_cycle=True)
            still = await _cycles(w)
        async with fx.sessions()() as session, tenant_scope(session, w.tenant):
            own = await evaluation_cycles.for_application(session, link)
            assert own is not None
            contract = await evaluation_cycles.contract_of(session, own)
        (bound,) = await jx.read(
            "SELECT evaluation_cycle_id FROM job_candidate_links WHERE id = :l", l=link
        )
    finally:
        await jx.drop(w)
    assert notice["inputs_changed"] is True and notice["changed"] == ["Company profile"]
    assert notice["cycle"]["version"] == 1
    assert same["content_json"] == first["content_json"] and same["inputs_changed_at"]
    assert [row["version"] for row in both] == [1, 2]
    assert both[0]["content_json"]["company"]["industry"] == "Lending"
    assert both[1]["content_json"]["company"]["industry"] == "Insurance"
    assert settled["inputs_changed"] is False and settled["changed"] == []
    assert len(still) == 2, "nothing changed, so there is nothing new to freeze"
    assert bound["evaluation_cycle_id"] == first["id"]
    # The earlier cycle still reads back whole, through the function questions,
    # grading and the report use.
    assert (own.version, own.digest, own.content) == (1, first["digest"], first["content_json"])
    assert contract.digest == first["content_json"]["contract"]["digest"]


async def test_a_cycle_nobody_was_matched_in_is_replaced_by_the_next_run() -> None:
    w = await ex.complete()
    try:
        async with jx.api(w) as api:
            await _run(api)
            await _finish_run(w)
            await jx.sql(w, "UPDATE jobs SET title = 'Data Lead' WHERE id = :j", j=w.job)
            await _run(api)
        cycles = await _cycles(w)
    finally:
        await jx.drop(w)
    assert [row["content_json"]["job"]["title"] for row in cycles] == [
        "Senior Data Engineer", "Data Lead",
    ]


async def test_another_company_sees_neither_the_checklist_nor_the_cycle() -> None:
    w, other = await ex.complete(), await fx.seed()
    try:
        async with jx.api(w) as api:
            await _run(api)
        async with jx.api(other) as api:
            read = await api.http.get(CHECK.format(job=w.job))
            run = await api.http.post(RUN.format(job=w.job))

        async with fx.sessions()() as session:
            async with session.begin():
                async with tenant_scope(session, other.tenant):
                    seen = (
                        await session.execute(text("SELECT count(*) FROM job_evaluation_cycles"))
                    ).scalar_one()
    finally:
        await jx.drop(w)
        await jx.drop(other)
    assert read.status_code == run.status_code == 404
    assert seen == 0


@pytest.mark.parametrize(
    "statement",
    [
        "UPDATE job_evaluation_cycles SET content_json = '{}'::jsonb WHERE job_id = :j",
        "UPDATE job_evaluation_cycles SET digest = repeat('0', 64), inputs_changed_at = now() "
        "WHERE job_id = :j",
        "DELETE FROM job_evaluation_cycles WHERE job_id = :j",
    ],
)
async def test_the_database_refuses_to_rewrite_a_cycle(statement: str) -> None:
    w = await ex.complete()
    try:
        await ex.freeze(w.job)
        with pytest.raises(Exception, match="insert-only"):
            await jx.sql(w, statement, j=w.job)
        assert len(await _cycles(w)) == 1
    finally:
        await jx.drop(w)


# ── What never waits, and what waits quietly ─────────────────────────────────


async def test_publishing_never_waits_and_the_run_starts_with_the_last_input() -> None:
    w = await ex.complete(published=False, locked=False)
    await jx.sql(w, "UPDATE jobs SET lifecycle_state = 'FINALIZED' WHERE id = :j", j=w.job)
    try:
        async with jx.api(w) as api:
            api.acting_as("admin", Role.recruitment_manager)
            published = await api.http.post(f"/api/v1/jobs/{w.job}/publish")
            asked = jx.recorded("pickready.start_waiting_matching")
            quiet = await _start_waiting(w)
            assert jx.recorded("pickready.run_matching") == []
            api.acting_as("hm", Role.hiring_manager)
            await api.http.post(SETTINGS.format(job=w.job) + "/lock")
            woken = jx.recorded("pickready.start_waiting_matching")
            started = await _start_waiting(w)
            again = await _start_waiting(w)
            sent = jx.recorded("pickready.run_matching")
        cycles = await _cycles(w)
    finally:
        await jx.drop(w)
    assert published.status_code == 200, published.text
    assert len(asked) == 1 and quiet == 0
    assert len(woken) == 2 and (started, again) == (1, 0)
    assert len(sent) == len(cycles) == 1


async def _start_waiting(w: fx.World) -> int:
    """As the task runs it: under the RLS role, inside this company."""
    async with tenant_worker_session(w.tenant) as session:
        return await readiness.start_waiting(session, w.tenant)


async def test_the_wake_task_starts_its_own_companys_jobs_and_no_other() -> None:
    w, other = await ex.complete(), await ex.complete()
    try:
        async with jx.api(w):
            await asyncio.to_thread(tasks.start_waiting_matching, str(w.tenant))
            sent = jx.recorded("pickready.run_matching")
        started, untouched = await _cycles(w), await _cycles(other)
    finally:
        await jx.drop(w)
        await jx.drop(other)
    assert len(sent) == len(started) == 1
    assert untouched == []


async def test_a_saved_input_wakes_nothing_when_no_job_is_waiting() -> None:
    w = await ex.complete()
    try:
        await ex.freeze(w.job)
        async with jx.api(w) as api:
            await api.http.put("/api/v1/companies/me/profile/facts", json={"industry": "Banking"})
            assert jx.recorded("pickready.start_waiting_matching") == []
    finally:
        await jx.drop(w)


async def test_applicants_are_visible_on_a_job_that_is_not_ready() -> None:
    w = await fx.seed()
    try:
        await ex.publish(w)
        link = await ex.add_application(w)
        async with jx.api(w) as api:
            body = await _check(api)
            listed = await api.http.get(f"/api/v1/jobs/{w.job}/candidates")
    finally:
        await jx.drop(w)
    assert body["ready"] is False
    assert listed.status_code == 200 and str(link) in listed.text


async def test_a_job_is_created_published_and_applied_to_with_inputs_missing(monkeypatch) -> None:
    """B1 over the real routes: only the run waits. The skills are written as
    Save Skills leaves them, which its own suite pins."""
    from app.api import portal

    async def _resume(_upload, _user):
        return fake_asset("early")

    monkeypatch.setattr(portal, "_claim_resume", _resume)
    w = await fx.seed()
    await jx.demo(w)
    person = await create_candidate_session(fx.sessions(), full_name="Early Applicant")
    await complete_profile(fx.sessions(), person.candidate_id)
    try:
        async with jx.api(w) as api:
            created = await api.http.post(
                jx.JOBS,
                json={"title": "Ledger Engineer", "grade": "Junior", "jd_markdown": fx.JD_MARKDOWN},
            )
            assert created.status_code == 201, created.text
            w.job = uuid.UUID(created.json()["id"])
            await jx.sql(
                w,
                "INSERT INTO job_competencies (id, tenant_id, job_id, category, name, required_level, "
                "ordinal, is_active, authored_by, observable_evidence, description) VALUES "
                "(gen_random_uuid(), :t, :j, 'must_have', 'Kafka', 82, 1, true, 'sutra', 'Ran it.', 'Ran it.')",
                t=w.tenant, j=w.job,
            )
            await jx.sql(
                w,
                "UPDATE jobs SET framework_approved_at = now(), lifecycle_state = 'FINALIZED', "
                "assessment_context_json = '{\"role_summary\": \"Owns the ledger.\"}' WHERE id = :j",
                j=w.job,
            )
            # Publish waits for the five agreed results the company confirmed.
            await jx.sql(
                w,
                "UPDATE job_vhint_settings SET outcomes_json = CAST(:o AS jsonb), "
                "results_confirmed_at = now() WHERE job_id = :j",
                o=json.dumps(ex.OUTCOMES), j=w.job,
            )
            before = await _check(api)
            published = await api.http.post(f"{jx.JOBS}/{w.job}/publish")
        with TestClient(app, cookies=person.cookies()) as portal_client:
            applied = portal_client.post(
                f"/api/v1/portal/jobs/{w.job}/apply",
                data={
                    "validation": VALIDATION_PAYLOAD, "reuse_previous": "false",
                    "resume_upload_id": str(uuid.uuid4()),
                },
                headers=person.headers(activity=True),
            )
        async with jx.api(w) as api:
            after = await _check(api)
            listed = await api.http.get(f"/api/v1/jobs/{w.job}/candidates")
            refused = await _run(api)
    finally:
        await get_engine().dispose()
        await jx.drop(w)
        await close_candidate_session(fx.sessions(), person)
    assert before["ready"] is False
    assert published.status_code == 200, published.text
    assert applied.status_code == 201, applied.text
    still = [
        "company_facts", "company_about", "hiring_manager", "company_leadership",
        "grades_agreed", "joining_and_stay", "settings_locked",
    ]
    assert _missing(after) == still
    assert "Early Applicant" in listed.text
    assert refused.status_code == 409 and _missing(refused.json()["readiness"]) == still


async def test_a_job_from_before_the_company_profile_reads_the_profile() -> None:
    """It holds no copy of the company's words, so its Skills and its report
    take them from the profile. What the job says itself still wins."""
    about = "We run payment rails for small lenders."
    w = await ex.complete()
    try:
        link = await ex.add_application(w)
        await jx.sql(w, "UPDATE jobs SET about_company = NULL, work_life = ' ' WHERE id = :j", j=w.job)
        await jx.sql(
            w, "UPDATE companies SET work_life = 'Two days at home.' WHERE tenant_id = :t", t=w.tenant
        )
        await ex.bind(link, await ex.freeze(w.job))
        async with tenant_worker_session(w.tenant) as session:
            read = await sutra._narrative(session, await session.get(Job, w.job))
            reported = (await evaluation_cycles.inputs_for(session, link)).about_the_employer
        await jx.sql(w, "UPDATE jobs SET about_company = 'The lending desk.' WHERE id = :j", j=w.job)
        async with tenant_worker_session(w.tenant) as session:
            own = await sutra._narrative(session, await session.get(Job, w.job))
    finally:
        await jx.drop(w)
    assert read == {"about_company": about, "work_life": "Two days at home."}
    assert reported == about
    assert own["about_company"] == "The lending desk."


async def test_the_job_says_when_an_invited_candidate_waits_for_a_run() -> None:
    """Applications from before cycles whose job kept no contract (0166)."""
    w = await ex.complete()
    try:
        first, second = await ex.add_application(w), await ex.add_application(w)
        async with jx.api(w) as api:
            nobody = (await _check(api))["waiting"]
            await jx.sql(
                w, "UPDATE job_candidate_links SET status = 'assessment_invited' WHERE job_id = :j",
                j=w.job,
            )
            both = (await _check(api))["waiting"]
            cycle = await ex.freeze(w.job)
            await ex.bind(first, cycle)
            one = (await _check(api))["waiting"]
            await ex.bind(second, cycle)
            none = (await _check(api))["waiting"]
    finally:
        await jx.drop(w)
    assert nobody is None and none is None
    assert both.startswith("2 invited candidates are waiting for AI Matching. Run it,")
    assert one.startswith("1 invited candidate is waiting for AI Matching. Run it,")


async def test_a_retired_department_with_no_head_asks_nobody() -> None:
    w = await ex.complete()
    try:
        department = await lx.add_department(w, "Data")
        await lx.set_job_department(w, department, "Data")
        await jx.sql(
            w, "UPDATE company_departments SET is_active = false WHERE id = :d", d=department
        )
        async with jx.api(w) as api:
            assert (await _check(api))["ready"] is True
    finally:
        await jx.drop(w)


