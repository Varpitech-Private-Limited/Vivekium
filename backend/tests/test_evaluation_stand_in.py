"""Standing in for a role nobody holds (W-92): the company administrator's
alone, never a way to read a leader's words, past no refusal, over the moment
somebody holds the seat, and always under the writer's own name.
"""
from __future__ import annotations

import asyncio
import uuid

import pytest
from sqlalchemy import text

from app.core.db import superadmin_scope
from app.models.enums import Role
from app.services import capabilities as caps
from app.services import job_team, locks
from tests import evaluation_fixtures as ex
from tests import job_setup_api_fixtures as jx
from tests import leadership_fixtures as lx
from tests import skills_fixtures as fx

SETTINGS = "/api/v2/vhint/jobs/{job}/settings"
ON_BEHALF = "/api/v1/leadership/on-behalf"
WORDS = "Has closed a month end without a correction."


async def _no_hiring_manager(w: fx.World) -> None:
    await jx.sql(w, "DELETE FROM job_assignments WHERE tenant_id = :t", t=w.tenant)


async def _settings_calls(api: jx.Api, job: uuid.UUID) -> list[int]:
    """Every route that writes the settings, as status codes."""
    url = SETTINGS.format(job=job)
    return [
        (await api.http.put(url, json={"work_location": "Pune"})).status_code,
        (await api.http.post(f"{url}/suggest-outcomes")).status_code,
        (await api.http.post(f"{url}/suggest-join-stay")).status_code,
        (await api.http.post(f"{url}/kpi-file", json={"upload_id": str(uuid.uuid4())})).status_code,
        (await api.http.post(f"{url}/lock")).status_code,
    ]


# ── Standing in is not reading ───────────────────────────────────────────────


async def test_what_a_leader_wrote_before_leaving_is_not_shown_to_who_stands_in() -> None:
    w = await ex.complete()
    try:
        department = await lx.add_department(w, "Data")
        await lx.save(
            w, await lx.add_leader(w, "functional_head", department_id=department),
            requirements=lx.FH_LINE,
        )
        await jx.sql(
            w, "UPDATE users SET status = 'disabled' WHERE tenant_id = :t "
            "AND role IN ('functional_head', 'ceo')", t=w.tenant,
        )
        async with jx.api(w) as api:
            api.acting_as("admin", Role.recruitment_manager)
            seen = await api.http.get(ON_BEHALF)
            company = await api.http.put(ON_BEHALF, json={"goals": WORDS})
            api.acting_as("client", Role.client)
            owner = await api.http.get(ON_BEHALF)
            api.acting_as("admin", Role.recruitment_manager)
            own = await api.http.put(
                ON_BEHALF, json={"goals": WORDS, "department_id": str(department)}
            )
    finally:
        await jx.drop(w)
    for answer in (seen, company):
        assert answer.status_code == 200, answer.text
        assert lx.FH_LINE not in answer.text and "Leader functional_head" not in answer.text
        head = next(seat for seat in answer.json()["seats"] if seat["department"])
        assert head["saved_at"] and head["profile"] is None
    assert lx.CEO_LINE not in seen.text
    # The owner holds `view_leadership_intelligence`; what was written on behalf
    # is the administrator's own to read.
    assert lx.FH_LINE in owner.text
    mine = {seat["label"]: seat["profile"] for seat in own.json()["seats"]}
    assert mine["Company leader"]["goals"] == mine["Head of Data"]["goals"] == WORDS


# ── Past no refusal ──────────────────────────────────────────────────────────


async def _refuse_account(w: fx.World) -> None:
    await jx.overlay(w, "admin", {caps.EDIT_JOB_PHILOSOPHY: False})


async def _refuse_company(w: fx.World) -> None:
    await jx.sql(
        w, "INSERT INTO tenant_role_ceilings (tenant_id, role, capability) "
        "VALUES (:t, 'recruitment_manager', :c)", t=w.tenant, c=caps.EDIT_JOB_PHILOSOPHY,
    )


async def _refuse_job(w: fx.World) -> None:
    await jx.assign(w, "admin", "hr_manager")
    await jx.sql(
        w, "UPDATE job_assignments SET permissions_json = "
        "jsonb_build_object(CAST(:c AS text), false) WHERE user_id = :u",
        c=caps.EDIT_JOB_PHILOSOPHY, u=w.users["admin"],
    )


@pytest.mark.parametrize("refuse", [_refuse_account, _refuse_company, _refuse_job])
async def test_standing_in_steps_around_no_refusal(refuse) -> None:
    w = await ex.complete(locked=False)
    try:
        await _no_hiring_manager(w)
        async with jx.api(w) as api:
            api.acting_as("admin", Role.recruitment_manager)
            allowed = await api.http.put(
                SETTINGS.format(job=w.job), json={"work_location": "Pune"}
            )
            await refuse(w)
            refused = await _settings_calls(api, w.job)
            view = await api.http.get(SETTINGS.format(job=w.job))
    finally:
        await jx.drop(w)
    assert allowed.status_code == 200, allowed.text
    assert set(refused) == {403}
    assert view.json()["can_edit"] is False


async def test_standing_in_never_opens_locked_settings() -> None:
    w = await ex.complete(locked=False)
    try:
        await _no_hiring_manager(w)
        async with jx.api(w) as api:
            api.acting_as("admin", Role.recruitment_manager)
            locked = await api.http.post(SETTINGS.format(job=w.job) + "/lock")
            after = await _settings_calls(api, w.job)
    finally:
        await jx.drop(w)
    assert locked.status_code == 200 and locked.json()["can_edit"] is False
    assert set(after) == {403}


# ── Nobody else ──────────────────────────────────────────────────────────────


def test_no_grant_opens_standing_in_to_another_role() -> None:
    able = {
        role for role in caps.CLIENT_ROLES
        if caps.permits(caps.invariant_for(role, caps.COMPLETE_EVALUATION_INPUTS))
    }
    assert able == {Role.client, Role.recruitment_manager}


@pytest.mark.parametrize("role", [Role.recruiter, Role.interview_manager, Role.hr_manager])
async def test_nobody_but_an_administrator_stands_in_even_when_granted(role: Role) -> None:
    """The grant is in the account's own row, and the ceiling still refuses.
    (An HR Head edits settings by their own permission, so only the leaders'
    route is closed to them.)"""
    w = await ex.complete(locked=False, leader=False)
    try:
        await _no_hiring_manager(w)
        await jx.sql(
            w, "UPDATE users SET role = :r WHERE id = :u", r=role.value, u=w.users["rec"]
        )
        await jx.overlay(w, "rec", {caps.COMPLETE_EVALUATION_INPUTS: True})
        async with jx.api(w) as api:
            api.acting_as("rec", role)
            leaders = [
                (await api.http.get(ON_BEHALF)).status_code,
                (await api.http.put(ON_BEHALF, json={"goals": WORDS})).status_code,
            ]
            settings = [] if role is Role.hr_manager else await _settings_calls(api, w.job)
        written = await jx.read(
            "SELECT 1 FROM leadership_profiles WHERE tenant_id = :t", t=w.tenant
        )
    finally:
        await jx.drop(w)
    assert leaders == [403, 403] and written == []
    # An unassigned recruiter or interviewer cannot see the job at all: 404.
    assert set(settings) <= {403, 404}


async def test_an_administrator_of_another_company_is_refused() -> None:
    w, other = await ex.complete(locked=False, leader=False), await ex.complete(leader=False)
    try:
        await _no_hiring_manager(w)
        department = await lx.add_department(w, "Data")
        async with jx.api(other) as api:
            api.acting_as("admin", Role.recruitment_manager)
            settings = await _settings_calls(api, w.job)
            seat = await api.http.put(
                ON_BEHALF, json={"goals": WORDS, "department_id": str(department)}
            )
            seats = await api.http.get(ON_BEHALF)
        written = await jx.read(
            "SELECT 1 FROM leadership_profiles WHERE tenant_id = :t", t=w.tenant
        )
    finally:
        await jx.drop(w)
        await jx.drop(other)
    assert set(settings) == {404}
    assert seat.status_code == 404 and written == []
    assert "Head of Data" not in seats.text


# ── Over the moment somebody holds the seat ──────────────────────────────────


async def _while_somebody_takes_the_seat(take, press):
    """`press` starts while the change that fills the seat is not committed yet."""
    async with fx.sessions()() as session:
        async with session.begin():
            async with superadmin_scope(session):
                await take(session)
                pressed = asyncio.create_task(press())
                done, _ = await asyncio.wait({pressed}, timeout=1.5)
                assert not done, "the save did not wait for the seat to be settled"
    return await pressed


async def test_settings_are_refused_when_a_hiring_manager_joins_at_the_same_moment() -> None:
    w = await ex.complete(locked=False)

    async def take(session) -> None:
        await job_team.lock(session, w.job)
        await session.execute(
            text(
                "INSERT INTO job_assignments (tenant_id, job_id, user_id, assignment_role, "
                "active) VALUES (:t, :j, :u, 'hiring_manager', true)"
            ),
            {"t": w.tenant, "j": w.job, "u": w.users["hm"]},
        )

    try:
        await _no_hiring_manager(w)
        async with jx.api(w) as api:
            api.acting_as("admin", Role.recruitment_manager)
            url = SETTINGS.format(job=w.job)
            before = await api.http.get(url)
            answer = await _while_somebody_takes_the_seat(
                take, lambda: api.http.post(f"{url}/lock")
            )
        rows = await jx.read(
            "SELECT locked_at FROM job_vhint_settings WHERE job_id = :j", j=w.job
        )
    finally:
        await jx.drop(w)
    assert before.json()["can_edit"] is True
    assert answer.status_code == 403
    assert rows == [{"locked_at": None}]


async def test_a_leaders_input_is_refused_when_one_joins_at_the_same_moment() -> None:
    w = await ex.complete(leader=False)

    async def take(session) -> None:
        await locks.advisory_xact_lock(session, locks.STAFF_HIERARCHY, w.tenant)
        await session.execute(
            text("UPDATE users SET role = 'ceo' WHERE id = :u"), {"u": w.users["rec"]}
        )

    try:
        async with jx.api(w) as api:
            api.acting_as("admin", Role.recruitment_manager)
            before = await api.http.get(ON_BEHALF)
            answer = await _while_somebody_takes_the_seat(
                take, lambda: api.http.put(ON_BEHALF, json={"goals": WORDS})
            )
        written = await jx.read(
            "SELECT 1 FROM leadership_profiles WHERE tenant_id = :t", t=w.tenant
        )
    finally:
        await jx.drop(w)
    assert [seat["label"] for seat in before.json()["seats"]] == ["Company leader"]
    assert answer.status_code == 409 and written == []


# ── Under the writer's own name ──────────────────────────────────────────────


async def test_the_client_cannot_say_who_wrote_it() -> None:
    w = await ex.complete(locked=False, leader=False)
    somebody = str(w.users["hm"])
    try:
        await _no_hiring_manager(w)
        async with jx.api(w) as api:
            api.acting_as("admin", Role.recruitment_manager)
            forged = [
                (await api.http.put(ON_BEHALF, json={"goals": WORDS, field: value})).status_code
                for field, value in (
                    ("author_user_id", somebody), ("on_behalf", False), ("author_role", "md"),
                )
            ]
            url = SETTINGS.format(job=w.job)
            await api.http.put(
                url, json={"locked_by": somebody, "locked_on_behalf_of": None, "work_location": "Pune"}
            )
            locked = await api.http.post(f"{url}/lock", json={"locked_by": somebody})
        written = await jx.read(
            "SELECT 1 FROM leadership_profiles WHERE tenant_id = :t", t=w.tenant
        )
        rows = await jx.read(
            "SELECT locked_by, locked_on_behalf_of FROM job_vhint_settings WHERE job_id = :j",
            j=w.job,
        )
    finally:
        await jx.drop(w)
    assert forged == [422, 422, 422] and written == []
    assert locked.status_code == 200, locked.text
    assert rows == [
        {"locked_by": w.users["admin"], "locked_on_behalf_of": "hiring_manager"}
    ]
