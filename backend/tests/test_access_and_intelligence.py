"""Where job access and the Intelligence Dashboard meet, over the real routes:
whose figures a reader sees, whose names, what an approval records and whom a
pending action follows."""
from __future__ import annotations

import json
import uuid

from tests.dashboard_world import caller, no_permission_cache  # noqa: F401
from tests.job_access_world import API, World, add, sql, team, world  # noqa: F401
from tests.test_hiring_approvals import ask, decide, draft, require

RECEIVED = f"{API}/intelligence/metrics/applications_received"
GRADES = f"{API}/intelligence/metrics/vhint_overall_result"


def _jobs(world: World, who: str, path: str = RECEIVED) -> set[str]:
    shown = world.call(who, "GET", path)
    assert shown.status_code == 200, shown.text
    return {row["job_id"] for row in shown.json()["records"]}


def _analysis(world: World) -> None:
    sql(
        "INSERT INTO vhint_analyses (id, tenant_id, job_id, job_candidate_link_id, settings_version, "
        " overall_phrase, recommendation, content_json) "
        "VALUES (:id, :t, :j, :l, 1, 'Matching', 'Hold', CAST(:c AS jsonb))",
        id=uuid.uuid4(), t=world.tenant, j=world.job, l=world.link, c=json.dumps({"parameters": {}}),
    )


def test_figures_and_filters_cover_only_the_jobs_a_person_reaches(world: World) -> None:
    ours, other = str(world.job), str(world.job_b)
    assert _jobs(world, "owner") == {ours, other}
    assert _jobs(world, "recruiter") == set()
    world.assign("recruiter", "recruiter")
    assert _jobs(world, "recruiter") == {ours}
    # Naming the other job as a filter is not a way to count it.
    asked = world.call("recruiter", "GET", f"{RECEIVED}?job_id={other}").json()
    assert asked["records"] == [] and not asked["sample_size"]
    offered = json.dumps(world.call("recruiter", "GET", f"{API}/intelligence/filters").json())
    assert ours in offered and other not in offered
    assert world.status("recruiter", "GET", f"{API}/intelligence/jobs/{other}/requisition") == 404


def test_a_name_beside_a_grade_needs_the_report_permission(world: World) -> None:
    _analysis(world)
    world.assign("recruiter", "recruiter", view_candidate_reports=False)
    name = f"Candidate {world.candidate.hex[:6]}"
    assert name in world.call("owner", "GET", GRADES).text
    hidden = world.call("recruiter", "GET", GRADES)
    assert hidden.status_code == 200 and hidden.json()["records"], hidden.text
    assert name not in hidden.text
    # The same person still sees who applied: that is the profile permission.
    assert name in world.call("recruiter", "GET", RECEIVED).text


def test_the_last_approval_records_the_requisition_baseline(world: World) -> None:
    draft(world)
    world.assign("recruiter", "recruiter")
    require(world, requisition_approval_required=True)
    first, second = ask(world, "recruiter", "requisition", "hr_head", "chro").json()["items"]

    def approved() -> list[dict]:
        return sql(
            "SELECT approved_at FROM job_requisitions WHERE job_id = :j AND approved_at IS NOT NULL",
            j=world.job,
        )

    assert decide(world, "hr_head", first).status_code == 200
    assert approved() == [], "one step of two"
    assert decide(world, "chro", second).status_code == 200
    [row] = approved()
    [step] = sql("SELECT decided_at FROM approval_requests WHERE id = :i", i=second["id"])
    assert row["approved_at"] == step["decided_at"]
    assert len(sql("SELECT 1 FROM requisition_baselines WHERE job_id = :j", j=world.job)) == 1


def test_a_pending_action_follows_the_seat_and_keeps_its_history(world: World) -> None:
    held = add(world, "admin", "recruiter", "recruiter").json()
    chain, due = uuid.uuid4(), "2027-01-01T00:00:00+00:00"
    sql(
        "INSERT INTO workflow_actions (tenant_id, job_id, job_candidate_link_id, chain_id, action_type, "
        " owner_role, owner_user_id, started_at, due_at) VALUES (:t, :j, :l, :c, 'interview_scheduling', "
        " 'recruiter', :u, now(), CAST(CAST(:d AS text) AS timestamptz))",
        t=world.tenant, j=world.job, l=world.link, c=chain, u=world.people["recruiter"], d=due,
    )
    assert world.status("admin", "DELETE", f"{team(world)}/{held['assignment_id']}") == 204
    assert add(world, "admin", "other_recruiter", "recruiter").status_code == 201
    rows = sql(
        "SELECT owner_user_id, outcome, due_at FROM workflow_actions WHERE chain_id = :c ORDER BY started_at, id",
        c=chain,
    )
    assert rows[0]["owner_user_id"] == world.people["recruiter"] and rows[0]["outcome"] == "reassigned"
    [now] = [row for row in rows if row["outcome"] is None]
    assert now["owner_user_id"] == world.people["other_recruiter"]
    assert {row["due_at"] for row in rows} == {rows[0]["due_at"]}, "the due time never moves"


def test_alerts_count_a_persons_own_jobs_and_the_balance_needs_billing(world: World) -> None:
    sql("UPDATE job_candidate_links SET created_at = now() - interval '3 days' WHERE tenant_id = :t", t=world.tenant)
    path = f"{API}/intelligence/alerts"

    def waiting(who: str) -> list[str]:
        shown = world.call(who, "GET", path)
        assert shown.status_code == 200, shown.text
        return [a["detail"] for a in shown.json()["alerts"] if a["id"] == "hm-review-escalation"]

    assert waiting("owner")[0].startswith("2 submitted")
    assert waiting("recruiter") == []
    world.assign("recruiter", "recruiter")
    assert waiting("recruiter")[0].startswith("1 submitted")
    # One grant of reports, all used: the balance is a red alert for billing readers.
    sql(
        "INSERT INTO credit_ledger (id, tenant_id, event_type, subunits_delta, idempotency_key) "
        "VALUES (:a, :t, 'grant', 100, :k1), (:b, :t, 'completed_assessment', -100, :k2)",
        a=uuid.uuid4(), b=uuid.uuid4(), t=world.tenant, k1=uuid.uuid4().hex, k2=uuid.uuid4().hex,
    )

    def balance(who: str) -> bool:
        return any(a["id"].startswith("credits-") for a in world.call(who, "GET", path).json()["alerts"])

    assert balance("owner") is True
    assert balance("cxo") is False, "reads the dashboard, not billing"


def test_recording_joined_needs_the_permission_to_move_a_stage(world: World) -> None:
    world.assign("hiring_manager", "hiring_manager")
    sql("UPDATE job_candidate_links SET status = 'offer_extended' WHERE id = :l", l=world.link)
    path = f"{API}/intelligence/applications/{world.link}/offer"
    today = sql("SELECT (now() AT TIME ZONE 'Asia/Kolkata')::date::text AS d")[0]["d"]
    refused = world.call("hiring_manager", "POST", path, json={"event": "joined", "on": today})
    assert refused.status_code == 403 and "update_pipeline_status" in refused.json()["detail"]
    assert sql("SELECT status FROM job_candidate_links WHERE id = :l", l=world.link) == [{"status": "offer_extended"}]
