"""The Intelligence API and the workflow it listens to, over HTTP and real Postgres.

Each event is driven through the route a person uses and read back from another
connection, so a hook that is not wired fails here.
"""
from __future__ import annotations

import asyncio
import json
import uuid
from datetime import date, datetime, timedelta, timezone
from typing import Iterator

import pytest
from sqlalchemy import text

from app.models.enums import Role
from app.services import hiring_pipeline, intelligence_events
from app.services import intelligence_requisitions as requisitions
from tests.dashboard_world import (  # noqa: F401 -- fixtures
    SKIP_REASON, caller, no_permission_cache, schema_is_current,
)
from tests.intelligence_world import Company, _in, at, drop_companies, run
from tests.job_setup_api_fixtures import AGREED_RESULTS

pytestmark = pytest.mark.skipif(not run(schema_is_current()), reason=SKIP_REASON)

V1 = "/api/v1"
INTEL = f"{V1}/intelligence"
TODAY = datetime.now(timezone(timedelta(hours=5, minutes=30))).date()
JD = "# Role\nBuild the payments platform.\n\n# Responsibilities\nShip services."


class Api:
    def __init__(self, http, co: Company) -> None:
        self.state, self.co = http, co
        self.as_(co.owner)

    def as_(self, person) -> "Api":
        self.state.as_user(person.user_id, person.tenant_id, person.role)
        return self

    def __call__(self, method: str, path: str, status: int = 200, **kwargs):
        response = self.state.http.request(method, path, **kwargs)
        assert response.status_code == status, (path, response.status_code, response.text)
        return response.json()


@pytest.fixture
def co() -> Iterator[Company]:
    yield Company()
    drop_companies()


@pytest.fixture
def api(caller, co, monkeypatch) -> Api:  # noqa: F811
    from app.api import jobs as jobs_api

    async def _open(*_: object) -> None:
        return None

    # The credit and company-profile gates have their own suite.
    monkeypatch.setattr(jobs_api, "_require_credit", _open)
    return Api(caller, co)


# ── Who may read and write ───────────────────────────────────────────────────


def test_capabilities_gate_every_route(api: Api, co: Company) -> None:
    job = co.job()
    link = co.application(job)
    slot = co.one("SELECT id FROM position_slots WHERE job_id = :j", j=job)
    interviewer = co.person(Role.interview_manager, "Ivan")
    api.as_(interviewer)
    for path in ("overview", "metrics/open_positions", "filters", "alerts", "configuration", "expenses"):
        assert "view_intelligence_dashboards" in api("GET", f"{INTEL}/{path}", 403)["detail"], path
    recruiter = co.person(Role.recruiter, "Rita")
    api.as_(recruiter)
    # Not on the job: it does not exist for her.
    api("POST", f"{INTEL}/jobs/{job}/slots/{slot}/cancel", 404, json={"reason": "x"})
    co.assign(job, recruiter, "recruiter")
    writes = [
        ("configuration", {"kind": "time_target", "values": {"days": 5}, "effective_from": "2026-01-01"}),
        (f"configuration/{uuid.uuid4()}/end", {"effective_to": "2026-01-01"}),
        ("expenses", {"kind": "actual", "category": "other", "amount": 1, "spent_on": "2026-01-01"}),
        (f"expenses/{uuid.uuid4()}/void", {"reason": "x"}),
        (f"jobs/{job}/slots/{slot}/cancel", {"reason": "x"}),
        (f"applications/{link}/outcome", {"source": "Payroll"}),
    ]
    for path, body in writes:
        assert "manage_intelligence_configuration" in api("POST", f"{INTEL}/{path}", 403, json=body)["detail"], path
    api("PUT", f"{INTEL}/jobs/{job}/requisition", 403, json={"priority": "High"})  # approved: HR's record now
    assert api("GET", f"{INTEL}/overview")["sections"][0]["key"] == "demand"


def test_team_pay_is_not_for_every_viewer(api: Api, co: Company) -> None:
    co.configure("recruitment_team_cost", team="Recruiters", amount=123456, basis="monthly")
    mine = api("GET", f"{INTEL}/configuration")
    assert mine["can_edit"] is True and "123,456" in str(mine)
    seen = api.as_(co.person(Role.recruiter, "Rita"))("GET", f"{INTEL}/configuration")
    assert seen["can_edit"] is False
    assert "123" not in str(seen) and all(kind["items"] == [] for kind in seen["kinds"])


def test_another_company_gets_404_and_nothing_else(api: Api, co: Company) -> None:
    other = Company()
    job = other.job()
    link = other.application(job, sent=at("2026-11-10"))
    item = other.configure("time_target", days=5)
    api("GET", f"{INTEL}/jobs/{job}/requisition", 404)
    api("PUT", f"{INTEL}/jobs/{job}/requisition", 404, json={"priority": "High"})
    api("POST", f"{INTEL}/applications/{link}/offer", 404, json={"event": "accepted", "on": "2026-11-11"})
    api("POST", f"{INTEL}/applications/{link}/outcome", 404, json={"source": "x"})
    api("POST", f"{INTEL}/configuration/{item}/end", 404, json={"effective_to": "2026-01-01"})
    api("POST", f"{INTEL}/expenses", 404, json={
        "kind": "planned", "category": "other", "amount": 1, "spent_on": "2026-01-01", "job_id": str(job)})
    overview = api("GET", f"{INTEL}/overview", params={"job_id": str(job)})
    assert all(m["value"] is None for s in overview["sections"] for m in s["metrics"])


# ── Reading ──────────────────────────────────────────────────────────────────


def test_the_overview_has_the_contract_shape(api: Api, co: Company) -> None:
    co.job(positions=3)
    body = api("GET", f"{INTEL}/overview", params={"since": "2026-11-01", "location": "Chennai"})
    assert [(s["number"], s["key"]) for s in body["sections"]] == [
        (1, "demand"), (2, "speed"), (3, "cost"), (4, "funnel"), (5, "quality"), (6, "team"), (7, "governance")]
    assert set(body) == {"sections", "filters_applied", "conventions", "computed_at"}
    assert body["filters_applied"]["location"] == "Chennai"
    assert set(body["conventions"]) >= {"day_basis", "currency", "timezone", "tax_basis", "financial_year_start"}
    card = body["sections"][0]["metrics"][0]
    assert set(card) == {
        "id", "title", "unit", "status", "value", "display", "average", "median", "numerator", "denominator",
        "sample_size", "status_reason", "missing_inputs", "period", "last_updated", "section"}
    assert (card["id"], card["value"], card["period"]["since"]) == ("approved_positions", 3, "2026-11-01")
    assert chr(8212) not in str(body)
    detail = api("GET", f"{INTEL}/metrics/approved_positions", params={"segment_by": "level"})
    assert set(detail) >= set(card) | {
        "definition", "purpose", "formula", "required_inputs", "calculation_rules", "evidence", "segments", "records",
        "records_total", "target", "calculation_version"}
    # `word` and `job_id` name what a row opens; a level row opens no single job.
    assert detail["segments"] == [{"label": "Managerial", "value": 3, "display": "3", "numerator": None,
                                   "denominator": None, "sample_size": 3, "word": None, "job_id": None}]
    api("GET", f"{INTEL}/metrics/hm-sla-command-center", 404)
    api("GET", f"{INTEL}/overview", 422, params={"since": "2026-12-01", "until": "2026-11-01"})
    choices = api("GET", f"{INTEL}/filters")
    assert choices["levels"] == [{"value": "Managerial", "label": "Managerial"}]
    assert api("GET", f"{INTEL}/alerts")["alerts"] == []


def test_the_requisition_form_reads_names_only(api: Api, co: Company) -> None:
    recruiter = co.person(Role.recruiter, "Rita")
    body = api.as_(recruiter)("GET", f"{INTEL}/requisition-options")
    assert body["priorities"] == ["Critical", "High", "Medium", "Low"]
    assert {"value": "agency", "label": "Agency"} in body["channels"]
    co.configure("priority_values", names="P1, P2")
    assert api("GET", f"{INTEL}/requisition-options")["priorities"] == ["P1", "P2"]
    api.as_(co.person(Role.interview_manager, "Ivan"))("GET", f"{INTEL}/requisition-options", 403)


def test_the_alerts_ladder_stays(api: Api, co: Company) -> None:
    """18 hours nudges, 24 alerts, 48 escalates; the worst comes first."""
    job = co.job()
    for hours in (20, 30, 60):
        link = co.application(job)
        co.sql("UPDATE job_candidate_links SET created_at = now() - make_interval(hours => :h) WHERE id = :l",
               h=hours, l=link)
    alerts = {a["id"]: a["severity"] for a in api("GET", f"{INTEL}/alerts")["alerts"]}
    assert {k: alerts[k] for k in ("hm-review-escalation", "hm-review-alert", "hm-review-nudge")} == {
        "hm-review-escalation": "red", "hm-review-alert": "red", "hm-review-nudge": "amber"}


# ── Configuration and expenses ───────────────────────────────────────────────


def test_configuration_round_trip(api: Api) -> None:
    body = {"kind": "time_target", "values": {"days": 45}, "effective_from": "2026-04-01"}
    api("POST", f"{INTEL}/configuration", 201, json=body)
    kind = next(k for k in api("GET", f"{INTEL}/configuration")["kinds"] if k["kind"] == "time_target")
    item = kind["items"][0]
    assert (item["values"], item["summary"], item["status"], kind["missing"]) == (
        {"days": 45}, "Days to fill: 45", "current", False)
    assert kind["unlocks"] == ["Time to fill"]
    assert {f["key"]: f["type"] for f in kind["fields"]} == {"level": "select", "role_family": "text", "days": "number"}
    api("POST", f"{INTEL}/configuration", 409, json=body | {"effective_from": "2026-01-01"})
    assert api("POST", f"{INTEL}/configuration", 422, json=body | {"values": {}})["detail"] == "Fill in: Days to fill."
    ended = api("POST", f"{INTEL}/configuration/{item['id']}/end", json={"effective_to": "2026-06-30"})
    again = next(k for k in ended["kinds"] if k["kind"] == "time_target")
    assert (again["items"][0]["status"], again["missing"]) == ("ended", True)


def test_expenses_say_what_for_and_are_voided_not_deleted(api: Api, co: Company) -> None:
    job = co.job()
    link = co.application(job, sent=at("2026-11-10"), accepted="2026-11-12", joined="2026-12-01")
    stranger_link = co.application(co.job("Other"))
    actual = {"kind": "actual", "category": "agency_fee", "amount": 120000, "spent_on": "2026-12-01",
              "job_id": str(job), "link_id": str(link), "evidence_reference": "INV-22"}
    api("POST", f"{INTEL}/expenses", 201, json=actual)
    for wrong in (
        {"evidence_reference": None},  # no evidence it was spent
        {"job_id": None},  # an agency fee names its job
        {"allocation_method": "joiner_count"},  # one job, nothing to divide
        {"link_id": str(stranger_link)},  # somebody on another job
        {"spent_on": (TODAY + timedelta(days=2)).isoformat()},
    ):
        api("POST", f"{INTEL}/expenses", 422, json=actual | wrong)
    shared = {"kind": "actual", "category": "other", "amount": 500, "spent_on": "2026-12-01",
              "evidence_reference": "T-1", "allocation_method": "requisition_count"}
    api("POST", f"{INTEL}/expenses", 201, json=shared)
    body = api("GET", f"{INTEL}/expenses")
    fields = {f["key"]: f for f in body["fields"]}
    assert fields["link_id"]["type"] == "select"
    assert fields["link_id"]["options"] == [{"value": str(link), "label": "Asha Rao, Engineer"}]
    fee = next(i for i in body["items"] if i["category"] == "agency_fee")
    assert (fee["amount_display"], fee["job_title"], fee["kind_label"]) == ("INR 120,000.00", "Engineer", "Actual")
    api("POST", f"{INTEL}/expenses/{fee['id']}/void", json={"reason": "Entered twice"})
    api("POST", f"{INTEL}/expenses/{fee['id']}/void", 404, json={"reason": "Again"})
    row = co.sql("SELECT void_reason, voided_by FROM recruitment_expenses WHERE id = :i", i=fee["id"])[0]
    assert (row["void_reason"], row["voided_by"]) == ("Entered twice", co.owner.user_id)
    # A viewer who cannot edit sees no form and no shared company expense.
    rita = co.person(Role.recruiter, "Rita")
    assert api.as_(rita)("GET", f"{INTEL}/expenses")["items"] == [], "not on the job"
    co.assign(job, rita, "recruiter")
    seen = api("GET", f"{INTEL}/expenses")
    assert seen["fields"] == [] and {i["category"] for i in seen["items"]} == {"agency_fee"}


# ── Job Creation ─────────────────────────────────────────────────────────────


def _create(api: Api, status: int = 201, **extra):
    body = {"title": "Platform Engineer", "grade": "Managerial", "jd_markdown": JD}
    return api("POST", f"{V1}/jobs", status, json=body | extra)


def _publish(api: Api, co: Company, job_id: str) -> None:
    co.sql(
        "UPDATE jobs SET framework_approved_at = now(), assessment_context_json = "
        "'{\"role_summary\": \"\", \"generated_by\": \"sutra\"}', assessment_status = 'ready_for_candidates', "
        "lifecycle_state = 'FINALIZED' WHERE id = :j", j=job_id)
    co.sql(
        "INSERT INTO job_competencies (id, tenant_id, job_id, category, name, ordinal, is_active, observable_evidence, required_level) "
        "SELECT gen_random_uuid(), :t, :j, c, n, 1, true, 'Did it.', 82 "
        "FROM (VALUES ('must_have', 'Python'), ('behavioural', 'Ownership')) AS s(c, n)", j=job_id)
    # Publish waits for the five agreed results the company confirmed.
    co.sql(
        "UPDATE job_vhint_settings SET outcomes_json = CAST(:o AS jsonb), "
        "results_confirmed_at = now() WHERE job_id = :j", j=job_id, o=json.dumps(AGREED_RESULTS))
    api("POST", f"{V1}/jobs/{job_id}/publish")


REQUISITION = {
    "business_unit": "Payments", "role_family": "Engineering", "positions": 3, "priority": "High",
    "target_joining_date": "2027-02-01", "demand_type": "new", "agency_involved": False,
    "planned_channels": ["agency", "careers_board"], "other_expense_amount": 5000, "other_expense_note": "Travel",
}


def test_a_job_without_a_requisition_still_saves_and_reads_incomplete(api: Api, co: Company) -> None:
    recruiter = co.person(Role.recruiter, "Rita")
    job = _create(api.as_(recruiter))
    assert job["requisition"] is None
    _publish(api, co, job["id"])
    panel = api("GET", f"{INTEL}/jobs/{job['id']}/requisition")
    assert {"Business unit", "Role family", "Approved positions", "Hiring priority"} <= set(
        panel["completeness"]["missing"])
    assert [s["status"] for s in panel["slots"]] == ["open"]  # published: at least one position
    cards = co.cards(now=datetime.now(timezone.utc))
    assert cards["requirement_completeness"]["value"] < 100
    assert cards["fulfilment_rate"]["status"] == "needs_hr_input"


def test_create_publish_and_change_a_requisition(api: Api, co: Company) -> None:
    recruiter = co.person(Role.recruiter, "Rita")
    co.configure("time_target", level="Managerial", days=40)
    assert _create(api.as_(recruiter), 422, requisition=REQUISITION | {"priority": "Whenever"})["detail"] == (
        "Choose a priority: Critical, High, Medium, Low.")
    job = _create(api, requisition=REQUISITION)
    assert job["requisition"]["positions"] == 3
    assert job["requisition"]["target_days_to_fill"] == 40  # HR's default for the level
    url = f"{INTEL}/jobs/{job['id']}/requisition"
    draft = api("GET", url)
    assert (draft["slots"], draft["approved_at"], draft["can_edit"]) == ([], None, True)
    api("PUT", url, json={"positions": 2})  # a draft changes freely, and nothing is recorded
    _publish(api, co, job["id"])
    panel = api("GET", url)
    assert [s["number"] for s in panel["slots"]] == [1, 2] and panel["changes"] == []
    assert (panel["approval_source"], panel["can_edit"]) == ("publication", False)
    # Approved now: HR changes it, with a reason, and the slots follow.
    api.as_(co.owner)
    assert api("PUT", url, 422, json={"positions": 4})["detail"] == (
        "Say why the number of approved positions changed.")
    grown = api("PUT", url, json={"positions": 4, "change_reason": "Second team approved"})
    assert len(grown["slots"]) == 4
    change = grown["changes"][0]
    assert (change["field_label"], change["from"], change["to"], change["reason"], change["material"],
            change["changed_by_name"]) == ("Approved positions", "2", "4", "Second team approved", True, "Olive Owner")
    assert api("GET", url) == grown  # PUT answers exactly what GET does
    ivan = co.person(Role.interview_manager, "Ivan")
    assert api.as_(ivan).state.http.get(url).status_code == 404
    co.assign(job["id"], ivan, "interview_manager")
    seen = api.state.http.get(url)
    assert seen.status_code == 200 and seen.json()["requisition"]["other_expense_amount"] is None
    assert grown["requisition"]["other_expense_amount"] == 5000
    api.as_(co.owner)
    shrunk = api("PUT", url, json={"positions": 1, "change_reason": "Budget cut"})
    assert [s["status"] for s in shrunk["slots"]] == ["open", "cancelled", "cancelled", "cancelled"]
    assert shrunk["slots"][3]["reason"] == "Budget cut"
    slot = shrunk["slots"][0]["id"]
    closed = api("POST", f"{INTEL}/jobs/{job['id']}/slots/{slot}/close", json={"reason": "Filled internally"})
    assert (closed["slots"][0]["status"], closed["slots"][0]["reason"]) == ("closed", "Filled internally")
    api("POST", f"{INTEL}/jobs/{job['id']}/slots/{slot}/cancel", 409, json={"reason": "x"})
    api("POST", f"{INTEL}/jobs/{job['id']}/slots/{uuid.uuid4()}/cancel", 404, json={"reason": "x"})
    # The recorded baseline is the approved one and cannot be rewritten.
    from sqlalchemy.exc import DBAPIError

    facts = co.one("SELECT facts FROM requisition_baselines WHERE job_id = :j", j=job["id"])
    assert (facts["positions"], facts["must_have_skills"], facts["level"]) == ("2", "Python", "Managerial")
    with pytest.raises(DBAPIError, match="insert-only"):
        co.sql("UPDATE requisition_baselines SET facts = '{}' WHERE job_id = :j", j=job["id"])


def test_editing_the_job_itself_records_the_change(api: Api, co: Company) -> None:
    """Build document section 15: how often a job was changed before
    publishing, what and by whom. Once published it is locked (section 9): an
    edit of a locked field is refused and records nothing."""
    events = ("SELECT kind, field, old_value, new_value, actor_user_id FROM job_lifecycle_events "
              "WHERE job_id = :j ORDER BY occurred_at, id")
    draft = co.job(approved=None)
    api("PATCH", f"{V1}/jobs/{draft}", json={"department": "Platform"})
    assert [tuple(r.values()) for r in co.sql(events, j=draft)] == [
        ("changed_before_publish", "department", "Engineering", "Platform", co.owner.user_id)
    ]
    published = co.job()
    before = (co.sql(events, j=published), co.sql("SELECT id FROM requisition_changes WHERE job_id = :j", j=published))
    api("PATCH", f"{V1}/jobs/{published}", 409, json={"title": "Staff Engineer"})
    after = (co.sql(events, j=published), co.sql("SELECT id FROM requisition_changes WHERE job_id = :j", j=published))
    assert after == before


def test_an_approval_date_is_typed_only_for_an_imported_job(api: Api, co: Company) -> None:
    new, legacy = co.job("New"), co.job("Old", legacy=True)
    api("PUT", f"{INTEL}/jobs/{new}/requisition", 422, json={"approval_date": "2026-10-01"})
    api("PUT", f"{INTEL}/jobs/{legacy}/requisition", 422, json={"approval_date": "2026-11-02"})  # after publishing
    body = api("PUT", f"{INTEL}/jobs/{legacy}/requisition", json={"approval_date": "2026-10-22"})
    assert body["approval_source"] == "hr_entered"
    assert co.cards(job_id=legacy)["open_position_ageing"]["value"] == 60


def test_closing_archiving_and_restoring_move_the_open_positions(api: Api, co: Company) -> None:
    job = co.job(positions=2)
    co.application(job)
    status = "SELECT status FROM position_slots WHERE job_id = :j ORDER BY number"
    api("POST", f"{V1}/jobs/{job}/archive")
    assert [r["status"] for r in co.sql(status, j=job)] == ["closed", "closed"]
    api("POST", f"{V1}/jobs/{job}/restore")
    assert [r["status"] for r in co.sql(status, j=job)] == ["open", "open"]
    before = co.one("SELECT approved_at FROM job_requisitions WHERE job_id = :j", j=job)
    assert before == at("2026-11-01")  # reopening keeps the original approval
    assert co.one("SELECT count(*) FROM requisition_changes WHERE job_id = :j AND change_type = 'reopened'", j=job) == 1
    assert co.one("SELECT action_type FROM workflow_actions WHERE job_id = :j AND ended_at IS NULL", j=job) == (
        "profile_review")
    if co.one("SELECT closed_at IS NULL FROM jobs WHERE id = :j", j=job):
        assert co.cards()["cancelled_positions"]["value"] == 0


# ── The workflow ─────────────────────────────────────────────────────────────


def _move(api: Api, link, status: str, code: int = 200, **extra):
    return api("POST", f"{V1}/pipeline/applications/{link}/change-status", code,
               json={"status": status, "send_email": False} | extra)


def _actions(co: Company, link) -> list[tuple]:
    return [
        (r["action_type"], r["outcome"], r["name"])
        for r in co.sql(
            "SELECT a.action_type, a.outcome, u.full_name AS name FROM workflow_actions a "
            "LEFT JOIN users u ON u.id = a.owner_user_id WHERE a.job_candidate_link_id = :l "
            "ORDER BY a.started_at, a.action_type", l=link)
    ]


def test_a_hire_from_shortlist_to_joining(api: Api, co: Company) -> None:
    recruiter, manager = co.person(Role.recruiter, "Rita"), co.person(Role.hiring_manager, "Hari")
    interviewer = co.person(Role.interview_manager, "Ivan")
    job = co.job(positions=2)
    co.assign(job, recruiter, "recruiter")
    co.assign(job, manager, "hiring_manager")
    co.configure("action_sla", action_type="interview_feedback", hours=24)
    link = co.application(job, created="2026-12-01")
    co.scoped(lambda s: intelligence_events.on_application(
        s, tenant_id=co.id, job_id=job, link_id=link, at=at("2026-12-01")))
    # A decision needs a finished V-HINT Analysis (build document 2026-12-27).
    co.analysis(job, link, "Matching", join="High")
    _move(api, link, "shortlisted")
    api("POST", f"{V1}/pipeline/applications/{link}/schedule-interview", 201, json={
        "scheduled_at": datetime.now(timezone.utc).isoformat(), "interviewer_id": str(interviewer.user_id)})
    _move(api, link, "interview_completed")
    assert _actions(co, link) == [
        ("profile_review", "completed", "Rita"), ("interview_scheduling", "completed", "Rita"),
        ("interview_feedback", None, "Ivan"), ("selection_decision", None, "Hari")]
    interview = co.sql("SELECT status, completed_at FROM interviews WHERE job_candidate_link_id = :l", l=link)[0]
    assert interview["status"] == "completed" and interview["completed_at"] is not None
    due = co.sql("SELECT due_at - started_at AS allowed FROM workflow_actions WHERE job_candidate_link_id = :l "
                 "AND action_type = 'interview_feedback'", l=link)[0]["allowed"]
    assert due == timedelta(hours=24)
    # The interviewer's own review is the feedback; somebody else's is not.
    co.scoped(lambda s: intelligence_events.on_feedback(s, link_id=link, user_id=manager.user_id))
    assert ("interview_feedback", None, "Ivan") in _actions(co, link)
    co.scoped(lambda s: intelligence_events.on_feedback(s, link_id=link, user_id=interviewer.user_id))
    assert ("interview_feedback", "completed", "Ivan") in _actions(co, link)

    offer = f"{INTEL}/applications/{link}/offer"
    today, future = TODAY.isoformat(), (TODAY + timedelta(days=1)).isoformat()
    assert api("POST", offer, 409, json={"event": "accepted", "on": today})["detail"] == (
        "No offer has been sent for this application.")
    _move(api, link, "offer_extended")
    yesterday = (TODAY - timedelta(days=1)).isoformat()
    assert "before the offer was sent" in api("POST", offer, 409, json={"event": "accepted", "on": yesterday})["detail"]
    assert "future" in api("POST", offer, 409, json={"event": "accepted", "on": future})["detail"]
    api("POST", offer, json={"event": "declined", "on": today, "reason": "Another offer"})
    # A declined offer cannot turn into a joining by either door.
    assert "declined or withdrawn" in _move(api, link, "joined", 409)["detail"]
    assert "declined or withdrawn" in api("POST", offer, 409, json={"event": "joined", "on": today})["detail"]
    accepted = api("POST", offer, json={"event": "accepted", "on": today})
    assert (accepted["accepted_on"], accepted["declined_on"]) == (today, None)
    outcome = f"{INTEL}/applications/{link}/outcome"
    api("POST", outcome, 409, json={"source": "Payroll"})  # not joined yet
    joined = api("POST", offer, json={"event": "joined", "on": today})
    assert joined["joined_on"] == today
    assert co.one("SELECT status FROM job_candidate_links WHERE id = :l", l=link) == "joined"
    slots = co.sql("SELECT status, job_candidate_link_id FROM position_slots WHERE job_id = :j ORDER BY number", j=job)
    assert [(s["status"], s["job_candidate_link_id"]) for s in slots] == [("filled", link), ("open", None)]
    api("POST", offer, 409, json={"event": "withdrawn", "on": today})  # already joined
    api("POST", outcome, 409, json={"source": "Payroll", "exited_on": yesterday})  # before joining
    api("POST", outcome, 409, json={"source": "Payroll", "exited_on": future})
    assert api("POST", outcome, 201, json={"source": "Payroll", "exited_on": today})["exited_on"] == today


def test_an_offer_on_a_job_outside_the_readers_reach_is_404(api: Api, co: Company) -> None:
    department = uuid.uuid4()
    co.sql("INSERT INTO company_departments (id, tenant_id, name, normalized_name) VALUES (:d, :t, 'Sales', 'sales')",
           d=department)
    link = co.application(co.job(), sent=at("2026-11-10"))
    head = co.person(Role.functional_head, "Farah", department)
    co.sql("INSERT INTO role_permissions (id, tenant_id, role, capability, allowed) "
           "VALUES (gen_random_uuid(), :t, 'functional_head', 'decide_profile', true)")
    response = api.as_(head).state.http.post(
        f"{INTEL}/applications/{link}/offer", json={"event": "accepted", "on": "2026-11-11"})
    assert response.status_code in (403, 404), response.text
    assert co.one("SELECT accepted_on FROM application_offers WHERE job_candidate_link_id = :l", l=link) is None


def test_reassignment_keeps_history_and_the_due_time(co: Company) -> None:
    rita, ravi = co.person(Role.recruiter, "Rita"), co.person(Role.recruiter, "Ravi")
    job = co.job()
    co.assign(job, rita, "recruiter")
    co.configure("action_sla", action_type="profile_review", hours=48)
    link = co.application(job)
    co.scoped(lambda s: intelligence_events.on_application(
        s, tenant_id=co.id, job_id=job, link_id=link, at=at("2026-11-05")))
    co.sql("UPDATE job_assignments SET active = false, revoked_at = now() WHERE job_id = :j", j=job)
    co.assign(job, ravi, "recruiter")
    co.scoped(lambda s: intelligence_events.on_assignment_changed(s, job))
    co.scoped(lambda s: intelligence_events.on_assignment_changed(s, job))  # nothing changed: nothing written
    rows = co.sql("SELECT chain_id, owner_user_id, due_at, started_at, ended_at, outcome FROM workflow_actions "
                  "WHERE job_candidate_link_id = :l ORDER BY started_at", l=link)
    assert [(r["owner_user_id"], r["outcome"]) for r in rows] == [(rita.user_id, "reassigned"), (ravi.user_id, None)]
    assert rows[0]["chain_id"] == rows[1]["chain_id"]
    assert rows[0]["due_at"] == rows[1]["due_at"] == at("2026-11-07")
    assert rows[1]["started_at"] == rows[0]["ended_at"]
    # It was due while Rita held it: the miss is hers, the overdue work is Ravi's.
    now = datetime.now(timezone.utc)
    sla = co.detail("stakeholder_sla_compliance", now=now)["segments"]
    assert [(s["label"], s["numerator"], s["denominator"]) for s in sla] == [("Rita (Recruiter)", 0, 1)]
    assert [s["label"] for s in co.detail("overdue_actions", now=now)["segments"]] == ["Ravi (Recruiter)"]


def test_a_new_deadline_never_blames_the_past(co: Company) -> None:
    job = co.job()
    link = co.application(job)
    co.action(job, link, None, started=at("2026-11-05"))
    before = datetime.now(timezone.utc)
    co.configure("action_sla", action_type="profile_review", hours=10)
    due = co.one("SELECT due_at FROM workflow_actions WHERE job_candidate_link_id = :l", l=link)
    assert due >= before + timedelta(hours=10)


def test_concurrent_joins_fill_each_position_once(co: Company) -> None:
    job = co.job(positions=2)
    links = [co.application(job, sent=at("2026-11-10"), history=[("offer_extended", at("2026-11-10"))])
             for _ in range(5)]

    async def _race() -> list:
        gate = asyncio.Event()

        async def _join(link):
            async def _work(session):
                await session.execute(text("SELECT 1"))
                await gate.wait()
                await hiring_pipeline.apply_transition(session, link_id=link, tenant_id=co.id, target="joined")
                await asyncio.sleep(0.05)  # hold the transaction open so the others really contend

            await _in(co.id, _work)

        tasks = [asyncio.create_task(_join(link)) for link in links]
        await asyncio.sleep(0.5)
        gate.set()
        return await asyncio.gather(*tasks)

    run(_race())
    slots = co.sql("SELECT status, job_candidate_link_id FROM position_slots WHERE job_id = :j", j=job)
    assert [s["status"] for s in slots] == ["filled", "filled"]
    assert len({s["job_candidate_link_id"] for s in slots}) == 2
    assert co.one("SELECT count(*) FROM job_candidate_links WHERE job_id = :j AND status = 'joined'", j=job) == 5
    assert co.one("SELECT count(*) FROM intelligence_exceptions WHERE job_id = :j "
                  "AND kind = 'joined_without_open_position'", j=job) == 3
    assert co.cards(now=datetime.now(timezone.utc))["exception_rate"]["value"] == 100
    # HR approves two more: the people who joined first take them.
    co.scoped(lambda s: requisitions.save(
        s, job, requisitions.RequisitionIn(positions=4, change_reason="Joined over the count"),
        actor_user_id=co.owner.user_id))
    slots = co.sql("SELECT status FROM position_slots WHERE job_id = :j", j=job)
    assert [s["status"] for s in slots] == ["filled"] * 4
    # And the count can no longer go below the people in it.
    with pytest.raises(requisitions.RequisitionConflict, match="already filled or closed"):
        co.scoped(lambda s: requisitions.save(
            s, job, requisitions.RequisitionIn(positions=1, change_reason="Too many"),
            actor_user_id=co.owner.user_id))


def test_a_stated_joining_date_is_the_one_that_counts(co: Company) -> None:
    job = co.job()
    link = co.application(job, sent=at("2026-11-10"), history=[("offer_extended", at("2026-11-10"))])
    co.scoped(lambda s: intelligence_events.record_offer_event(
        s, tenant_id=co.id, link_id=link, event="joined", on=date(2026, 11, 21), reason=None,
        actor_user_id=co.owner.user_id))
    assert co.cards(now=datetime.now(timezone.utc))["time_to_fill"]["value"] == 20
