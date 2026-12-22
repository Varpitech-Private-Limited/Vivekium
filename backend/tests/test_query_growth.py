"""The same number of statements for one row and for many.

Real routes on real Postgres, every row committed. Each test counts what one
request sends to the database, grows the data, and counts again. The answer is
checked at the larger size too, so a set-based statement that touched the wrong
rows would not pass for a cheap one.
"""
from __future__ import annotations

import uuid
from collections.abc import Iterator
from contextlib import contextmanager

from sqlalchemy import event
from sqlalchemy.engine import Engine

from app.models.enums import Role
from tests.dashboard_world import caller, no_permission_cache  # noqa: F401
from tests.job_access_world import API, World, add, sql, team, world  # noqa: F401


@contextmanager
def statements() -> Iterator[list[str]]:
    sent: list[str] = []

    def record(conn, cursor, statement, *rest) -> None:  # noqa: ANN001
        sent.append(statement)

    event.listen(Engine, "before_cursor_execute", record)
    try:
        yield sent
    finally:
        event.remove(Engine, "before_cursor_execute", record)


def hire(world: World, role: Role, count: int, prefix: str) -> list[str]:  # noqa: F811
    """`count` more active colleagues in one role, by seat name."""
    seats = [f"{prefix}{n}" for n in range(count)]
    for seat in seats:
        world.people[seat] = uuid.uuid4()
        sql(
            "INSERT INTO users (id, tenant_id, role, email, full_name, status) "
            "VALUES (:id, :t, :r, :e, :n, 'active')",
            id=world.people[seat], t=world.tenant, r=role.value, n=seat,
            e=f"{seat}-{world.people[seat].hex[:8]}@example.com",
        )
    return seats


def test_the_team_page(world: World) -> None:  # noqa: F811
    world.assign("recruiter", "recruiter", download_profiles=False)

    def members() -> tuple[int, dict[str, dict]]:
        with statements() as sent:
            shown = world.call("owner", "GET", team(world))
        assert shown.status_code == 200, shown.text
        return len(sent), {m["name"]: m for m in shown.json()["members"]}

    cost, one = members()
    assert set(one) == {"recruiter"}

    world.assign("hiring_manager", "hiring_manager")
    world.assign("ceo", "ceo", view_company_jobs=False)
    world.assign("coordinator", "interview_manager")  # not their own role
    world.pin("coordinator", download_profiles=True)
    for seat in hire(world, Role.interview_manager, 6, "panel"):
        world.assign(seat, "interview_manager")
        world.assign(seat, "interview_manager", world.job_b)
    # Two who left: still listed, holding nothing.
    for seat in ("panel0", "coordinator"):
        sql("UPDATE users SET status = 'disabled' WHERE id = :u", u=world.people[seat])
    more, many = members()
    assert len(many) == 10
    assert more == cost

    def allowed(seat: str) -> set[str]:
        return {p["code"] for p in many[seat]["permissions"] if p["allowed"]}

    assert many["recruiter"] == one["recruiter"]
    assert allowed("panel0") == allowed("coordinator") == set()
    assert allowed("panel1") == allowed("panel5") != set()
    assert "view_company_jobs" in allowed("hiring_manager") - allowed("ceo")


def test_the_approver_list(world: World) -> None:  # noqa: F811
    world.assign("recruiter", "recruiter")

    def approvers() -> tuple[int, set[str]]:
        with statements() as sent:
            listed = world.call(
                "recruiter", "GET", f"{API}/jobs/{world.job}/approvers?workflow_type=requisition"
            )
        assert listed.status_code == 200, listed.text
        return len(sent), {p["name"] for p in listed.json()}

    cost, few = approvers()
    assert few == {"owner", "admin", "hr_head", "chro"}
    joined = {*hire(world, Role.chro, 5, "chro_"), *hire(world, Role.hr_manager, 5, "hr_")}
    # Unlike a sixth CHRO, who is refused it on this job.
    [refused] = hire(world, Role.chro, 1, "refused_")
    world.assign(refused, "chro", approve_requisition=False)
    assert approvers() == (cost, few | joined)


def test_the_approvals_waiting_for_me(world: World) -> None:  # noqa: F811
    def ask(link: uuid.UUID, *approvers: tuple[str, str], days_ago: int = 0) -> list[str]:
        """One round about a candidate: (approver, status) in step order."""
        return [
            str(row["id"])
            for number, (seat, status) in enumerate(approvers, start=1)
            for row in sql(
                "INSERT INTO approval_requests (tenant_id, job_id, job_candidate_link_id, "
                " workflow_type, sequence, approver_user_id, status, requested_by, requested_at, "
                " decided_at) VALUES (:t, :j, :l, 'offer', :n, :u, :s, :by, "
                " date_trunc('day', now()) - make_interval(days => :ago), "
                " CASE WHEN :pending THEN NULL ELSE now() END) RETURNING id",
                t=world.tenant, j=world.job, l=link, n=number, u=world.people[seat], s=status,
                by=world.people["recruiter"], ago=days_ago, pending=status == "pending",
            )
        ]

    def mine() -> tuple[int, dict[str, bool]]:
        with statements() as sent:
            listed = world.call("owner", "GET", f"{API}/approvals")
        assert listed.status_code == 200, listed.text
        items = listed.json()["items"]
        return len(sent), {i["id"]: i["can_decide"] for i in items if i["status"] == "pending"}

    [alone] = ask(world.link, ("owner", "pending"))
    cost, answer = mine()
    assert answer == {alone: True}

    # Behind an open step, behind an approved one, and first in line; and an old
    # round that was returned does not hold up the new one.
    behind, after, first, renewed = (world.another_applicant() for _ in range(4))
    _, blocked = ask(behind, ("chro", "pending"), ("owner", "pending"))
    _, my_turn = ask(after, ("chro", "approved"), ("owner", "pending"))
    leading, _ = ask(first, ("owner", "pending"), ("chro", "pending"))
    ask(renewed, ("chro", "returned"), ("owner", "cancelled"), days_ago=3)
    _, again = ask(renewed, ("chro", "approved"), ("owner", "pending"))
    assert mine() == (
        cost, {alone: True, blocked: False, my_turn: True, leading: True, again: True}
    )


def _open_actions(world: World) -> list[dict]:  # noqa: F811
    return sql(
        "SELECT * FROM workflow_actions WHERE job_id = :j AND ended_at IS NULL", j=world.job
    )


def test_a_team_change_with_many_open_actions(world: World) -> None:  # noqa: F811
    def waiting(link: uuid.UUID) -> None:
        sql(
            "INSERT INTO workflow_actions (tenant_id, job_id, job_candidate_link_id, chain_id, "
            " action_type, owner_role, started_at, due_at) "
            "SELECT :t, :j, :l, gen_random_uuid(), kind, role, now() - interval '1 day', "
            " now() + interval '1 day' FROM (VALUES ('profile_review', 'recruiter'), "
            " ('assessment_review', 'hiring_manager')) AS v(kind, role)",
            t=world.tenant, j=world.job, l=link,
        )

    def join() -> tuple[int, str]:
        with statements() as sent:
            added = add(world, "owner", "recruiter", "recruiter")
        assert added.status_code == 201, added.text
        return len(sent), added.json()["assignment_id"]

    waiting(world.link)
    cost, seat = join()
    assert world.status("owner", "DELETE", f"{team(world)}/{seat}") == 204
    for _ in range(8):
        waiting(world.another_applicant())
    before = {
        (row["chain_id"], row["due_at"], row["job_candidate_link_id"], row["action_type"])
        for row in _open_actions(world)
    }
    assert len(before) == 18
    assert join()[0] == cost
    after = _open_actions(world)
    assert {
        (row["chain_id"], row["due_at"], row["job_candidate_link_id"], row["action_type"])
        for row in after
    } == before
    # With no hiring manager on the job, the recruiter is next in line for theirs.
    assert {(row["owner_role"], row["owner_user_id"]) for row in after} == {
        ("recruiter", world.people["recruiter"])
    }
    ended = sql(
        "SELECT chain_id, ended_at FROM workflow_actions WHERE job_id = :j "
        "AND outcome = 'reassigned' ORDER BY ended_at", j=world.job,
    )
    last = {row["chain_id"]: row["ended_at"] for row in ended}
    assert {row["chain_id"]: row["started_at"] for row in after} == last


def test_restoring_a_job_with_many_applications(world: World) -> None:  # noqa: F811
    world.assign("recruiter", "recruiter")
    world.assign("hiring_manager", "hiring_manager")
    sql(
        "INSERT INTO hr_configuration_items (tenant_id, kind, scope_key, values_json, effective_from) "
        "VALUES (:t, 'action_sla', 'profile_review', "
        " '{\"action_type\": \"profile_review\", \"hours\": 48}', '2020-01-01')", t=world.tenant,
    )

    def restore() -> int:
        assert world.status("owner", "POST", f"{API}/jobs/{world.job}/archive") == 200
        assert _open_actions(world) == []
        with statements() as sent:
            assert world.status("owner", "POST", f"{API}/jobs/{world.job}/restore") == 200
        return len(sent)

    decided = world.another_applicant()
    sql("UPDATE job_candidate_links SET status = 'shortlisted' WHERE id = :l", l=world.link)
    sql("UPDATE job_candidate_links SET status = 'assessment_completed' WHERE id = :l", l=decided)
    late = world.another_applicant()
    cost = restore()
    links = {late: "profile_review", world.link: "interview_scheduling", decided: "assessment_review"}
    links |= {world.another_applicant(): "profile_review" for _ in range(8)}
    gone = world.another_applicant()
    sql("UPDATE job_candidate_links SET status = 'rejected' WHERE id = :l", l=gone)
    assert restore() == cost
    opened = _open_actions(world)
    assert {row["job_candidate_link_id"]: row["action_type"] for row in opened} == links
    assert len(opened) == len(links)
    for row in opened:
        seat = "hiring_manager" if row["action_type"] == "assessment_review" else "recruiter"
        assert (row["owner_role"], row["owner_user_id"]) == (seat, world.people[seat])
        assert (row["due_at"] is not None) == (row["action_type"] == "profile_review")
