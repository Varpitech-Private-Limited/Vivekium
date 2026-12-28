"""The job's team: who may seat whom, races for a seat, and every way somebody
might give themselves or a colleague more than they hold.

Over the real routes and committed rows, like `test_job_access.py`.
"""
from __future__ import annotations

import uuid
from concurrent.futures import ThreadPoolExecutor

import pytest

from app.models.enums import Role
from app.services import capabilities as caps
from tests.dashboard_world import caller, no_permission_cache  # noqa: F401
from tests.job_access_world import API, World, add, sql, team, world  # noqa: F401


def active(world: World, job: uuid.UUID | None = None) -> set[tuple[str, str]]:
    """(seat name, job role) of everybody on the job, as committed."""
    names = {user_id: seat for seat, user_id in world.people.items()}
    return {
        (names.get(row["user_id"], "?"), row["assignment_role"])
        for row in sql(
            "SELECT user_id, assignment_role FROM job_assignments WHERE job_id = :j AND active",
            j=job or world.job,
        )
    }


# ── Granting ─────────────────────────────────────────────────────────────────


def test_nobody_grants_what_they_do_not_hold(world: World) -> None:
    """An HR Head who is not on the job does not hold these on it."""
    refused = add(
        world, "hr_head", "hiring_manager", "hiring_manager", update_pipeline_status=True
    )
    assert refused.status_code == 403
    assert "Move candidates between stages" in refused.json()["detail"]
    assert active(world) == set()
    # Somebody who holds it may give it.
    granted = add(world, "admin", "hiring_manager", "hiring_manager", update_pipeline_status=True)
    assert granted.status_code == 201, granted.text
    [row] = sql("SELECT permissions_json FROM job_assignments WHERE job_id = :j", j=world.job)
    assert row["permissions_json"] == {"update_pipeline_status": True}


def test_nobody_grants_above_a_ceiling_the_owner_included(world: World) -> None:
    never = add(world, "owner", "recruiter", "recruiter", view_bgv_findings=True)
    assert never.status_code == 422
    world.refuse(Role.hiring_manager, caps.DOWNLOAD_PROFILES)
    company = add(world, "owner", "hiring_manager", "hiring_manager", download_profiles=True)
    assert company.status_code == 422 and "Your company" in company.json()["detail"]
    assert active(world) == set()


def test_an_unknown_permission_or_scope_is_refused_not_stored(world: World) -> None:
    assert add(world, "owner", "recruiter", "recruiter", manage_billing=True).status_code == 422
    body = {
        "user_id": str(world.people["recruiter"]), "job_role": "recruiter",
        "scope": {"anything": ["x"]},
    }
    assert world.status("owner", "POST", team(world), json=body) == 422
    assert active(world) == set()


def test_two_job_roles_never_combine_on_one_job(world: World) -> None:
    assert add(world, "admin", "hiring_manager", "hiring_manager").status_code == 201
    second = add(world, "admin", "hiring_manager", "coordinator")
    assert second.status_code == 409 and "already on this job" in second.json()["detail"]
    assert active(world) == {("hiring_manager", "hiring_manager")}


def test_an_account_does_not_gain_from_the_job_role_it_serves_in(world: World) -> None:
    """An Interviewer's account serving as Recruiter gets what BOTH allow."""
    assert add(world, "admin", "interviewer", "recruiter").status_code == 201
    mine = world.call("interviewer", "GET", f"{API}/jobs/{world.job}/access").json()["permissions"]
    account = {c for c, on in caps.DEFAULT_PERMISSION_MATRIX[Role.interview_manager].items() if on}
    assert mine and set(mine) <= account
    assert world.status("interviewer", "POST", f"{API}/jobs/{world.job}/publish") == 403


# ── Yourself, and people above you ───────────────────────────────────────────


def test_nobody_changes_their_own_access(world: World) -> None:
    mine = world.assign("admin", "hr_manager", decide_profile=False)
    path = f"{team(world)}/{mine}"
    body = {"permissions": {caps.DECIDE_PROFILE: True}}
    assert world.status("admin", "PATCH", path, json=body) == 403
    # Leaving would drop the refusal and fall back to company-wide authority.
    assert world.status("admin", "DELETE", path) == 403
    assert add(world, "hr_head", "hr_head", "recruiter").status_code == 403
    [row] = sql("SELECT permissions_json, active FROM job_assignments WHERE id = :i", i=mine)
    assert row == {"permissions_json": {"decide_profile": False}, "active": True}


def test_nobody_changes_a_senior_colleague_from_below(world: World) -> None:
    world.assign("recruiter", "recruiter", manage_job_team=True)
    ceo = world.assign("ceo", "ceo", view_review_screen=True)
    path = f"{team(world)}/{ceo}"
    assert world.status("recruiter", "DELETE", path) == 403
    body = {"permissions": {caps.VIEW_REVIEW_SCREEN: False}}
    assert world.status("recruiter", "PATCH", path, json=body) == 403
    # They may still put a junior colleague on the job, and no Recruiter.
    assert add(world, "recruiter", "coordinator", "coordinator").status_code == 201
    assert add(world, "recruiter", "other_recruiter", "recruiter").status_code == 403


def test_the_team_of_an_unreachable_job_cannot_be_touched(world: World) -> None:
    ours = world.assign("recruiter", "recruiter")
    for who in ("other_recruiter", "stranger", "ceo"):
        assert world.status(who, "GET", team(world)) == 404
        assert world.status(who, "DELETE", f"{team(world)}/{ours}") == 404
        assert add(world, who, "coordinator", "coordinator").status_code == 404
    # An assignment asked for under another job is not found.
    assert world.status("admin", "DELETE", f"{team(world, world.job_b)}/{ours}") == 404
    # A colleague of another company cannot be added.
    body = {"user_id": str(world.stranger), "job_role": "recruiter"}
    assert world.status("admin", "POST", team(world), json=body) == 404


# ── Names typed on the job form ──────────────────────────────────────────────


def _named(world: World, role: str, seat: str) -> dict:
    return {"role": role, "name": f"{seat} typed", "email": world.email(seat)}


def _create(world: World, who: str, hiring_team: list[dict], **extra):
    return world.call(
        who, "POST", f"{API}/jobs",
        json={
            "title": "Platform Engineer", "grade": "Managerial", "hiring_team": hiring_team,
            "jd_markdown": "# Platform Engineer\n\n## Responsibilities\n\n- Run the platform\n",
            **extra,
        },
    )


@pytest.fixture
def _open_company(monkeypatch):
    """Creating a job asks the company's credit and profile first, which have
    their own suites."""

    async def allowed(session, tenant_id):  # noqa: ANN001
        return None

    monkeypatch.setattr("app.api.jobs._require_credit", allowed)


def test_a_recruiter_runs_the_job_they_created_and_no_other(
    world: World, _open_company, monkeypatch
) -> None:
    """The specification's L, for what a Recruiter could always do: on, for the
    jobs they are on."""

    async def complete(session, job):  # noqa: ANN001
        return None

    async def no_freeze(session, job, **_kwargs):  # noqa: ANN001
        return None

    # Which setup steps a publication waits for is `test_job_publish_gate`'s,
    # and the lock it takes is `test_job_lock_at_publish`'s.
    monkeypatch.setattr("app.api.jobs._publication_blocked", complete)
    monkeypatch.setattr("app.api.jobs.assessment_contract.freeze_at_publish", no_freeze)
    created = _create(world, "recruiter", [])
    assert created.status_code == 201, created.text
    mine = created.json()["id"]
    sql("UPDATE jobs SET lifecycle_state = 'FINALIZED' WHERE id = :j", j=uuid.UUID(mine))
    steps = (
        ("PATCH", "", {"requirement_period": "Two months"}, 200),
        ("POST", "/publish", None, 200),
        # There is no Extend; a hold is put on and taken off within the 30 days.
        ("POST", "/put-on-hold", None, 200),
        ("POST", "/remove-hold", None, 200),
        ("POST", "/close", {"reason": "position_filled"}, 200),
        ("POST", "/archive", None, 200),
        ("POST", "/restore", None, 200),
    )
    for method, path, body, status in steps:
        answered = world.call("recruiter", method, f"{API}/jobs/{mine}{path}", json=body)
        assert answered.status_code == status, (path, answered.text)
    for method, path, body, _status in steps:
        theirs = f"{API}/jobs/{world.job}{path}"
        assert world.status("recruiter", method, theirs, json=body) == 404, path
    [job] = sql("SELECT closed_at, archived_at FROM jobs WHERE id = :j", j=world.job)
    assert job == {"closed_at": None, "archived_at": None}


@pytest.mark.parametrize("who", ["admin", "hr_head"])
def test_typing_your_own_name_on_the_form_seats_nobody(world: World, who: str) -> None:
    """The way round "you cannot add yourself": PATCH with your own address."""
    patched = world.call(
        who, "PATCH", f"{API}/jobs/{world.job}",
        json={"hiring_team": [_named(world, "recruiter", who), _named(world, "hr_head", who)]},
    )
    assert patched.status_code == 200, patched.text
    assert active(world) == set()
    # The form is saved all the same: a name is a name.
    assert {m["role"] for m in patched.json()["hiring_team"]} == {"recruiter", "hr_head"}


def test_creating_a_job_seats_its_creator_once_in_their_own_role(
    world: World, _open_company
) -> None:
    created = _create(world, "admin", [_named(world, "recruiter", "admin")])
    assert created.status_code == 201, created.text
    assert active(world, uuid.UUID(created.json()["id"])) == {("admin", "hr_manager")}
    # The owner needs no seat, and typing their name gives them none.
    mine = _create(world, "owner", [_named(world, "hr_head", "owner")])
    assert mine.status_code == 201, mine.text
    assert active(world, uuid.UUID(mine.json()["id"])) == set()


def test_naming_colleagues_puts_them_on_the_team(world: World, _open_company) -> None:
    created = _create(
        world, "recruiter",
        [
            _named(world, "hiring_manager", "hiring_manager"),
            {"role": "hr_head", "name": "No Account", "email": "nobody@example.com"},
        ],
    )
    assert created.status_code == 201, created.text
    job = uuid.UUID(created.json()["id"])
    assert active(world, job) == {
        ("recruiter", "recruiter"), ("hiring_manager", "hiring_manager"),
    }
    assert world.status("hiring_manager", "GET", f"{API}/jobs/{job}") == 200
    # The same on an existing job, and naming them twice adds nobody twice.
    for _ in range(2):
        body = {"hiring_team": [_named(world, "recruiter", "recruiter")]}
        assert world.status("admin", "PATCH", f"{API}/jobs/{world.job}", json=body) == 200
    assert active(world) == {("recruiter", "recruiter")}


def test_a_colleague_of_another_department_is_not_seated_by_name(world: World) -> None:
    finance = world.functional_head()
    body = {"hiring_team": [_named(world, "hiring_manager", finance)]}
    patched = world.call("admin", "PATCH", f"{API}/jobs/{world.job}", json=body)
    assert patched.status_code == 200, patched.text
    assert active(world) == set()
    direct = add(world, "admin", finance, "hiring_manager")
    assert direct.status_code == 409 and "another department" in direct.json()["detail"]


def test_a_name_in_a_taken_seat_stays_a_name(world: World) -> None:
    world.assign("recruiter", "recruiter")
    body = {"hiring_team": [_named(world, "recruiter", "other_recruiter")]}
    assert world.status("admin", "PATCH", f"{API}/jobs/{world.job}", json=body) == 200
    assert active(world) == {("recruiter", "recruiter")}


def test_a_hiring_manager_who_edits_the_form_cannot_seat_a_recruiter(world: World) -> None:
    """Editing the job is not assigning its Recruiter."""
    world.assign("hiring_manager", "hiring_manager")
    body = {"hiring_team": [_named(world, "recruiter", "recruiter")]}
    assert world.status("hiring_manager", "PATCH", f"{API}/jobs/{world.job}", json=body) == 200
    assert active(world) == {("hiring_manager", "hiring_manager")}


# ── Interviewers ─────────────────────────────────────────────────────────────


def _book(world: World, who: str, interviewer: str):
    return world.call(
        who, "POST", f"{API}/pipeline/applications/{world.link}/schedule-interview",
        json={
            "stage_name": "Round one", "scheduled_at": "2027-01-10T10:00:00Z",
            "interviewer_id": str(world.people[interviewer]),
        },
    )


def test_an_interviewer_booked_for_a_round_can_open_the_candidate(world: World) -> None:
    world.assign("recruiter", "recruiter")
    profile = f"{API}/candidates/{world.candidate}/profile"
    assert world.status("interviewer", "GET", profile) == 404
    booked = _book(world, "recruiter", "interviewer")
    assert booked.status_code == 201, booked.text
    assert world.status("interviewer", "GET", profile) == 200
    assert active(world) == {("recruiter", "recruiter"), ("interviewer", "interview_manager")}


def test_seating_somebody_passes_on_reach_and_nothing_their_account_lacks(world: World) -> None:
    """A Coordinator may not read a report, and books an interviewer whose own
    account may not either. The seat's template says yes; the account decides."""
    world.analysis()
    world.pin("interviewer", view_candidate_reports=False)
    world.assign("coordinator", "coordinator")
    assert _book(world, "coordinator", "interviewer").status_code == 201
    assert ("interviewer", "interview_manager") in active(world)
    assert world.status("interviewer", "GET", f"{API}/candidates/{world.candidate}/profile") == 200
    assert world.status("interviewer", "GET", f"/api/v2/vhint/links/{world.link}") == 403


def test_booking_yourself_as_the_interviewer_seats_nobody(world: World) -> None:
    """A Company Admin reaches the job without a seat, and gets none this way."""
    assert _book(world, "admin", "admin").status_code == 201
    assert active(world) == set()


# ── The seats ────────────────────────────────────────────────────────────────


def test_two_administrators_at_once_give_one_recruiter(world: World) -> None:
    bodies = [
        {"user_id": str(world.people[seat]), "job_role": "recruiter"}
        for seat in ("recruiter", "other_recruiter")
    ]
    world.caller.as_user(world.people["admin"], world.tenant, Role.recruitment_manager)
    with ThreadPoolExecutor(2) as pool:
        codes = sorted(
            pool.map(lambda b: world.caller.http.post(team(world), json=b).status_code, bodies)
        )
    assert codes == [201, 409]
    assert len(active(world)) == 1


def test_a_taken_seat_is_a_409(world: World) -> None:
    world.assign("recruiter", "recruiter")
    again = add(world, "admin", "other_recruiter", "recruiter")
    assert again.status_code == 409 and "already has a Recruiter" in again.json()["detail"]
    # The transaction survives the index's refusal: nothing else was undone.
    assert active(world) == {("recruiter", "recruiter")}


def test_every_team_change_names_who_changed_whom_and_no_candidate_detail(world: World) -> None:
    member = add(world, "admin", "hiring_manager", "hiring_manager").json()
    path = f"{team(world)}/{member['assignment_id']}"
    narrowed = {"permissions": {caps.SCHEDULE_INTERVIEWS: False}}
    assert world.status("admin", "PATCH", path, json=narrowed) == 200
    changed = world.call("admin", "PATCH", path, json={"job_role": "interview_manager"})
    assert changed.status_code == 200, changed.text
    assert changed.json()["assignment_id"] != member["assignment_id"]
    now = f"{team(world)}/{changed.json()['assignment_id']}"
    assert world.status("admin", "DELETE", now) == 204

    rows = [
        world.audit(f"job_team.member_{what}") for what in ("added", "changed", "removed")
    ]
    assert [len(found) for found in rows] == [1, 2, 1]
    for row in [entry for found in rows for entry in found]:
        assert (row["actor_user_id"], row["job_id"]) == (world.people["admin"], world.job)
        assert row["actor_role"] == "recruitment_manager" and row["at"] is not None
        state = row["new_state"] or row["previous_state"]
        assert state["user_id"] == str(world.people["hiring_manager"])
        assert set(state) == {"user_id", "job_role", "permissions"}
    first, second = rows[1]
    assert first["new_state"]["permissions"] == {caps.SCHEDULE_INTERVIEWS: False}
    # A new role starts from its own template.
    assert (second["previous_state"]["job_role"], second["new_state"]["job_role"]) == (
        "hiring_manager", "interview_manager",
    )
    assert second["new_state"]["permissions"] == {}


# ── What the screen reads ────────────────────────────────────────────────────


def test_the_picker_offers_active_colleagues_not_on_the_job(world: World) -> None:
    world.assign("recruiter", "recruiter")
    sql("UPDATE users SET status = 'disabled' WHERE id = :u", u=world.people["cxo"])
    found = world.call("admin", "GET", f"{team(world)}/candidates").json()
    assert {row["name"] for row in found} == set(world.people) - {"admin", "recruiter", "cxo"}
    assert {row["name"]: row["suggested_job_role"] for row in found}["hr_head"] == "head_hr"
    one = world.call("admin", "GET", f"{team(world)}/candidates?q=ceo").json()
    assert [row["name"] for row in one] == ["ceo"]
    world.assign("interviewer", "interview_manager")
    assert world.status("interviewer", "GET", f"{team(world)}/candidates") == 403


def test_the_template_says_what_this_person_may_grant(world: World) -> None:
    path = f"{team(world)}/template/hiring_manager"

    def rows(who: str) -> dict[str, dict]:
        return {p["code"]: p for p in world.call(who, "GET", path).json()["permissions"]}

    head, owner = rows("hr_head"), rows("owner")
    assert head[caps.DECIDE_PROFILE]["allowed"] is True
    assert head[caps.UPDATE_PIPELINE_STATUS]["allowed"] is False
    assert head[caps.UPDATE_PIPELINE_STATUS]["can_grant"] is False
    assert owner[caps.UPDATE_PIPELINE_STATUS]["can_grant"] is True
    assert owner[caps.PUBLISH_JOB]["source"] == "ceiling"
    assert world.status("hr_head", "GET", f"{team(world)}/template/emperor") == 422


def test_the_job_page_shows_the_team_that_stands(world: World) -> None:
    member = add(world, "admin", "recruiter", "recruiter").json()
    job = f"{API}/jobs/{world.job}"
    shown = world.call("admin", "GET", job).json()["hiring_team"]
    assert [(m["role"], m["name"]) for m in shown] == [("recruiter", "recruiter")]
    world.call("admin", "DELETE", f"{team(world)}/{member['assignment_id']}")
    assert world.call("admin", "GET", job).json()["hiring_team"] == []
