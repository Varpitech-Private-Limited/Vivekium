"""Approvals: who may ask, who may decide, in what order, and what waits for it.

Owner specification 2026-12-21, sections 9, 11 and 12 (Approval workflow), over
the real routes and committed rows.
"""
from __future__ import annotations

import asyncio
import uuid
from concurrent.futures import ThreadPoolExecutor

import pytest
from sqlalchemy import text

from app.core.db import superadmin_scope
from app.models.enums import Role
from app.services import capabilities as caps
from app.services import hiring_approvals, hiring_pipeline, locks
from tests.dashboard_world import caller, no_permission_cache, sessions  # noqa: F401
from tests.job_access_world import API, V2, World, sql, world  # noqa: F401

POLICY = f"{API}/companies/me/access/policy"


def require(world: World, *, self_approve: bool = False, **required: bool) -> None:
    body = {
        "requisition_approval_required": False, "framework_approval_required": False,
        "decision_approval_required": False, "requester_may_approve": self_approve, **required,
    }
    assert world.status("owner", "PUT", POLICY, json=body) == 200


def ask(world: World, who: str, workflow: str, *seats: str, link: uuid.UUID | None = None):
    body = {
        "workflow_type": workflow, "approver_user_ids": [str(world.people[s]) for s in seats],
    }
    if link is not None:
        body["link_id"] = str(link)
    return world.call(who, "POST", f"{API}/jobs/{world.job}/approvals", json=body)


def decide(world: World, who: str, item: dict, decision: str = "approved", **extra):
    return world.call(
        who, "POST", f"{API}/approvals/{item['id']}/decide", json={"decision": decision, **extra}
    )


def draft(world: World) -> None:
    """The job as it is before publication."""
    sql(
        "UPDATE jobs SET ratified_at = NULL, status = 'draft', lifecycle_state = 'FINALIZED' "
        "WHERE id = :j", j=world.job,
    )


# ── The policy ───────────────────────────────────────────────────────────────


def test_no_policy_means_no_approval_and_everybody_may_read_it(world: World) -> None:
    for who in ("owner", "recruiter", "cxo"):
        shown = world.call(who, "GET", POLICY)
        assert shown.status_code == 200 and set(shown.json().values()) == {False}, who
    body = {**world.call("owner", "GET", POLICY).json(), "requester_may_approve": True}
    for who, code in (("recruiter", 403), ("ceo", 403), ("chro", 403), ("admin", 200)):
        assert world.status(who, "PUT", POLICY, json=body) == code, who
    [row] = world.audit("access.policy_changed")
    assert row["previous_state"]["requester_may_approve"] is False
    assert row["new_state"]["requester_may_approve"] is True


def _setup_complete(monkeypatch) -> None:  # noqa: ANN001
    """The setup steps and the lock at publication have their own suites
    (`test_job_publish_gate`, `test_job_lock_at_publish`)."""

    async def complete(session, job):  # noqa: ANN001
        return None

    async def no_freeze(session, job, **_kwargs):  # noqa: ANN001
        return None

    monkeypatch.setattr("app.api.jobs._publication_blocked", complete)
    monkeypatch.setattr("app.api.jobs.assessment_contract.freeze_at_publish", no_freeze)


def test_publishing_waits_for_the_requisition_only_where_asked(
    world: World, monkeypatch
) -> None:
    _setup_complete(monkeypatch)
    draft(world)
    world.assign("recruiter", "recruiter")
    world.assign("ceo", "ceo")
    require(world, requisition_approval_required=True)
    publish = f"{API}/jobs/{world.job}/publish"
    waiting = world.call("recruiter", "POST", publish)
    assert waiting.status_code == 409
    assert waiting.json()["detail"] == hiring_approvals.REQUISITION_REQUIRED

    asked = ask(world, "recruiter", "requisition", "ceo")
    assert asked.status_code == 201, asked.text
    [step] = asked.json()["items"]
    assert (step["status"], step["mine"], step["can_decide"]) == ("pending", False, False)
    assert world.status("recruiter", "POST", publish) == 409, "asking is not approving"
    # The approver reads the draft they are asked about.
    assert world.status("ceo", "GET", f"{API}/jobs/{world.job}") == 200
    assert decide(world, "ceo", step).status_code == 200
    assert world.status("recruiter", "POST", publish) == 200
    [job] = sql("SELECT ratified_at FROM jobs WHERE id = :j", j=world.job)
    assert job["ratified_at"] is not None
    [row] = world.audit("approval.decided")
    assert (row["actor_user_id"], row["job_id"]) == (world.people["ceo"], world.job)


# ── Who may ask, and whom ────────────────────────────────────────────────────


def test_a_requisition_sent_for_approval_holds_publication_without_the_policy(
    world: World, monkeypatch
) -> None:
    """Build document section 1, item 12: a job went live before its
    requisition was approved. A requisition somebody sent for approval is not
    approved by publishing past it, even where the company's policy does not
    require one; the setup checklist says so before anybody clicks."""
    _setup_complete(monkeypatch)
    draft(world)
    world.assign("recruiter", "recruiter")
    world.assign("ceo", "ceo")
    require(world)  # the policy asks for nothing
    asked = ask(world, "recruiter", "requisition", "ceo")
    assert asked.status_code == 201, asked.text
    [step] = asked.json()["items"]
    publish = f"{API}/jobs/{world.job}/publish"
    refused = world.call("recruiter", "POST", publish)
    assert refused.status_code == 409
    assert refused.json()["detail"] == hiring_approvals.REQUISITION_REQUIRED
    setup = world.call("recruiter", "GET", f"{V2}/assessments/jobs/{world.job}/setup")
    assert setup.status_code == 200, setup.text
    assert setup.json()["publish_blocked_reason"] == hiring_approvals.REQUISITION_REQUIRED
    [job] = sql("SELECT ratified_at FROM jobs WHERE id = :j", j=world.job)
    assert job["ratified_at"] is None
    assert decide(world, "ceo", step).status_code == 200
    assert world.status("recruiter", "POST", publish) == 200


def test_the_approver_list_is_who_can_give_this_approval_here(world: World) -> None:
    path = f"{API}/jobs/{world.job}/approvers?workflow_type=requisition"
    # Unassigned, and another company: the job does not exist.
    for who in ("recruiter", "stranger"):
        assert world.status(who, "GET", path) == 404, who
    world.assign("recruiter", "recruiter")
    world.assign("interviewer", "interview_manager")
    assert world.status("interviewer", "GET", path) == 403
    listed = world.call("recruiter", "GET", path)
    assert listed.status_code == 200, listed.text
    # The CEO holds the approval and is not on this job, so cannot be asked.
    assert {p["name"] for p in listed.json()} == {"owner", "admin", "hr_head", "chro"}
    assert set(listed.json()[0]) == {"user_id", "name", "title"}
    world.assign("ceo", "ceo")
    world.assign("cxo", "cxo", approve_requisition=False)
    names = {p["name"] for p in world.call("recruiter", "GET", path).json()}
    assert names == {"owner", "admin", "hr_head", "chro", "ceo"}
    # The asker is left out, unless the company lets people approve their own.
    mine = {p["name"] for p in world.call("admin", "GET", path).json()}
    assert "admin" not in mine
    require(world, self_approve=True)
    assert "admin" in {p["name"] for p in world.call("admin", "GET", path).json()}


def test_the_list_is_a_convenience_and_the_request_checks_again(world: World) -> None:
    world.assign("recruiter", "recruiter")
    for seats in (("ceo",), ("interviewer",), ("admin", "ceo")):
        assert ask(world, "recruiter", "requisition", *seats).status_code == 422, seats
    body = {"workflow_type": "requisition", "approver_user_ids": [str(world.stranger)]}
    assert world.status("recruiter", "POST", f"{API}/jobs/{world.job}/approvals", json=body) == 422
    assert ask(world, "recruiter", "requisition", "admin", "admin").status_code == 422
    assert ask(world, "other_recruiter", "requisition", "admin").status_code == 404
    # A decision is about a candidate of this job, and a requisition is not.
    assert ask(world, "recruiter", "hiring_decision", "admin").status_code == 422
    assert ask(world, "recruiter", "requisition", "admin", link=world.link).status_code == 422
    other = ask(world, "recruiter", "hiring_decision", "admin", link=world.link_b)
    assert other.status_code == 404
    # The framework is asked for by whoever may save it: not a Recruiter.
    assert ask(world, "recruiter", "framework", "admin").status_code == 403
    assert sql("SELECT 1 FROM approval_requests WHERE job_id = :j", j=world.job) == []


def test_nobody_approves_their_own_request_unless_the_company_says_so(world: World) -> None:
    assert ask(world, "admin", "requisition", "admin").status_code == 422
    require(world, self_approve=True)
    [step] = ask(world, "admin", "requisition", "admin").json()["items"]
    # The policy is read again when it is decided.
    require(world)
    assert decide(world, "admin", step).status_code == 403
    require(world, self_approve=True)
    assert decide(world, "admin", step).status_code == 200


# ── Deciding ─────────────────────────────────────────────────────────────────


def test_only_the_named_approver_decides_in_turn(world: World) -> None:
    world.assign("recruiter", "recruiter")
    first, second = ask(world, "recruiter", "requisition", "hr_head", "chro").json()["items"]
    assert (first["sequence"], second["sequence"]) == (1, 2)
    assert decide(world, "admin", first).status_code == 403, "holds it, was not asked"
    assert decide(world, "recruiter", first).status_code == 403, "may not approve at all"
    assert decide(world, "other_recruiter", first).status_code == 404
    assert decide(world, "stranger", first).status_code == 404
    assert decide(world, "chro", second).status_code == 409, "an earlier step is open"

    def mine(who: str) -> dict[str, bool]:
        items = world.call(who, "GET", f"{API}/approvals").json()["items"]
        return {i["id"]: i["can_decide"] for i in items if i["mine"]}

    assert mine("hr_head") == {first["id"]: True} and mine("chro") == {second["id"]: False}
    assert decide(world, "hr_head", first).status_code == 200
    assert mine("chro") == {second["id"]: True}
    assert decide(world, "hr_head", first).status_code == 409, "already decided"
    assert decide(world, "chro", second).status_code == 200


def test_an_approver_who_lost_the_right_cannot_decide(world: World) -> None:
    world.assign("recruiter", "recruiter")
    seat = world.assign("ceo", "ceo")
    [step] = ask(world, "recruiter", "requisition", "ceo").json()["items"]
    world.refuse(Role.ceo, caps.APPROVE_REQUISITION)
    assert decide(world, "ceo", step).status_code == 403
    sql(
        "UPDATE job_assignments SET active = false, revoked_at = now() WHERE id = :i", i=seat
    )
    assert decide(world, "ceo", step).status_code == 404
    assert world.call("ceo", "GET", f"{API}/approvals").json()["items"] == []
    # The job is not stuck with somebody who cannot answer.
    again = ask(world, "recruiter", "requisition", "chro")
    assert again.status_code == 201, again.text
    rows = sql("SELECT status FROM approval_requests WHERE job_id = :j", j=world.job)
    assert sorted(row["status"] for row in rows) == ["cancelled", "pending"]


def test_returning_needs_a_reason_and_ends_the_round(world: World) -> None:
    world.assign("recruiter", "recruiter")
    first, second = ask(world, "recruiter", "requisition", "hr_head", "chro").json()["items"]
    assert ask(world, "recruiter", "requisition", "admin").status_code == 409, "one at a time"
    assert decide(world, "hr_head", first, "returned").status_code == 422
    returned = decide(world, "hr_head", first, "returned", reason="The band is too low")
    assert returned.status_code == 200 and returned.json()["reason"] == "The band is too low"
    assert decide(world, "chro", second).status_code == 409
    rows = sql(
        "SELECT status, decided_at FROM approval_requests WHERE job_id = :j ORDER BY sequence",
        j=world.job,
    )
    assert [row["status"] for row in rows] == ["returned", "cancelled"]
    assert ask(world, "recruiter", "requisition", "admin").status_code == 201


def test_two_decisions_at_once_are_one_decision(world: World) -> None:
    world.assign("recruiter", "recruiter")
    [step] = ask(world, "recruiter", "requisition", "chro").json()["items"]
    world.caller.as_user(world.people["chro"], world.tenant, Role.chro)
    bodies = [{"decision": "approved"}, {"decision": "returned", "reason": "No budget"}]
    with ThreadPoolExecutor(2) as pool:
        codes = sorted(
            pool.map(
                lambda body: world.caller.http.post(
                    f"{API}/approvals/{step['id']}/decide", json=body
                ).status_code,
                bodies,
            )
        )
    assert codes == [200, 409]
    assert len(world.audit("approval.decided")) == 1


def test_an_approver_removed_while_they_decide_does_not_decide(world: World) -> None:
    """The removal has the job's lock and has not committed when the decision
    arrives. The decision waits for it and is taken by nobody."""
    world.assign("recruiter", "recruiter")
    seat = world.assign("ceo", "ceo")
    [step] = ask(world, "recruiter", "requisition", "ceo").json()["items"]
    world.caller.as_user(world.people["ceo"], world.tenant, Role.ceo)

    def deciding() -> int:
        return world.caller.http.post(
            f"{API}/approvals/{step['id']}/decide", json={"decision": "approved"}
        ).status_code

    async def remove_meanwhile(pool: ThreadPoolExecutor) -> int:
        async with sessions()() as session, session.begin():
            async with superadmin_scope(session):
                await locks.advisory_xact_lock(session, locks.JOB_TEAM, world.job)
                await session.execute(
                    text(
                        "UPDATE job_assignments SET active = false, revoked_at = now() "
                        "WHERE id = :i"
                    ),
                    {"i": seat},
                )
                answer = pool.submit(deciding)
                await asyncio.sleep(2)
                assert not answer.done(), "the decision did not wait for the removal"
        return await asyncio.wrap_future(answer)

    with ThreadPoolExecutor(1) as pool:
        assert asyncio.run(remove_meanwhile(pool)) == 404
    [row] = sql("SELECT status FROM approval_requests WHERE job_id = :j", j=world.job)
    assert row["status"] == "pending"
    assert world.audit("approval.decided") == []


def test_the_approver_list_does_not_cost_a_query_per_colleague(world: World) -> None:
    """Forty more people who cannot approve add nothing to it."""
    from sqlalchemy import event
    from sqlalchemy.engine import Engine

    world.assign("recruiter", "recruiter")
    path = f"{API}/jobs/{world.job}/approvers?workflow_type=requisition"

    def cost() -> tuple[int, int]:
        statements: list[str] = []

        def count(conn, cursor, statement, *rest) -> None:  # noqa: ANN001
            statements.append(statement)

        event.listen(Engine, "before_cursor_execute", count)
        try:
            listed = world.call("recruiter", "GET", path)
        finally:
            event.remove(Engine, "before_cursor_execute", count)
        assert listed.status_code == 200, listed.text
        return len(listed.json()), len(statements)

    before = cost()
    sql(
        "INSERT INTO users (id, tenant_id, role, email, full_name, status) "
        "SELECT gen_random_uuid(), :t, CASE WHEN n % 2 = 0 THEN 'recruiter' ELSE 'cxo' END, "
        " 'many-' || n || '-' || gen_random_uuid() || '@example.com', 'Many', 'active' "
        "FROM generate_series(1, 40) n", t=world.tenant,
    )
    assert cost() == before


def test_two_requests_at_once_open_one_round(world: World) -> None:
    world.caller.as_user(world.people["admin"], world.tenant, Role.recruitment_manager)
    body = {"workflow_type": "requisition", "approver_user_ids": [str(world.people["chro"])]}
    with ThreadPoolExecutor(2) as pool:
        codes = sorted(
            pool.map(
                lambda _: world.caller.http.post(
                    f"{API}/jobs/{world.job}/approvals", json=body
                ).status_code,
                range(2),
            )
        )
    assert codes == [201, 409]
    assert len(sql("SELECT 1 FROM approval_requests WHERE job_id = :j", j=world.job)) == 1


# ── The hiring decision and the framework ────────────────────────────────────


async def _offer(world: World) -> hiring_pipeline.TransitionResult:
    from app.core.db import tenant_scope

    async with sessions()() as session, session.begin():
        async with tenant_scope(session, world.tenant):
            return await hiring_pipeline.apply_transition(
                session, link_id=world.link, tenant_id=world.tenant, target="offer_extended"
            )


def test_an_offer_waits_for_the_hiring_decision(world: World) -> None:
    """At the one place every stage control reaches (`apply_transition`)."""
    sql(
        "UPDATE job_candidate_links SET status = 'interview_completed' WHERE id = :l", l=world.link
    )
    sql(
        "UPDATE candidates SET employment_background = 'fresher', "
        "employment_history_finalized_at = now() WHERE id = :c", c=world.candidate,
    )
    world.assign("recruiter", "recruiter")
    world.assign("cxo", "cxo")
    require(world, decision_approval_required=True)
    with pytest.raises(hiring_pipeline.InvalidTransition, match="approved hiring decision"):
        asyncio.run(_offer(world))
    [step] = ask(world, "recruiter", "hiring_decision", "cxo", link=world.link).json()["items"]
    assert step["link_id"] == str(world.link)
    # The approver has to know whose hire it is, without the profile.
    [shown] = world.call("cxo", "GET", f"{API}/approvals").json()["items"]
    assert shown["candidate_name"] and shown["mine"] and shown["can_decide"]
    assert world.status("cxo", "GET", f"{API}/candidates/{world.candidate}/profile") == 403
    assert decide(world, "cxo", step).status_code == 200
    assert asyncio.run(_offer(world)).status == "offer_extended"


def test_the_framework_is_approved_as_it_stands(world: World) -> None:
    draft(world)
    world.assign("hiring_manager", "hiring_manager")
    require(world, framework_approval_required=True)
    save = f"{V2}/assessments/jobs/{world.job}/skills/save"
    refused = world.call("hiring_manager", "POST", save)
    assert refused.status_code == 409
    assert refused.json()["detail"] == hiring_approvals.FRAMEWORK_REQUIRED
    [step] = ask(world, "hiring_manager", "framework", "hr_head").json()["items"]
    assert decide(world, "hr_head", step).status_code == 200
    # Past the approval, the save answers for itself: there are no skills yet.
    passed = world.call("hiring_manager", "POST", save)
    assert passed.status_code == 422, passed.text
    # A skill written after the approval was not part of it.
    written = world.call(
        "hiring_manager", "POST", f"{V2}/assessments/jobs/{world.job}/skills",
        json={"bucket": "must_have", "name": "Python"},
    )
    assert written.status_code in (200, 201), written.text
    assert world.status("hiring_manager", "POST", save) == 409
