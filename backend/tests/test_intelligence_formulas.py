"""Every relational measure on a world small enough to compute by hand.

Owner specification 2026-12-21, sections 3, 5 and 9. "Today" is 21 December 2026
in Asia/Kolkata (`intelligence_world.NOW`).
"""
from __future__ import annotations

from typing import Iterator

import pytest
from sqlalchemy import event

from app.models.enums import Role
from app.services import intelligence_dictionary as dictionary
from app.services.intelligence_dictionary import METRICS, SECTIONS
from tests.dashboard_world import SKIP_REASON, schema_is_current
from tests.intelligence_world import NOW, Company, at, drop_companies, run

pytestmark = pytest.mark.skipif(not run(schema_is_current()), reason=SKIP_REASON)


@pytest.fixture
def co() -> Iterator[Company]:
    yield Company()
    drop_companies()


# ── The dictionary ───────────────────────────────────────────────────────────


def test_seven_sections_and_every_measure_is_explained() -> None:
    assert [s.number for s in SECTIONS] == [1, 2, 3, 4, 5, 6, 7]
    assert {m.section for m in METRICS.values()} == {s.key for s in SECTIONS}
    for metric in METRICS.values():
        assert metric.definition and metric.purpose and metric.formula and metric.inputs, metric.id
        words = " ".join((metric.title, metric.definition, metric.purpose, metric.formula, metric.reason,
                          metric.empty_reason, *metric.rules, *(i.label for i in metric.inputs)))
        assert chr(8212) not in words, metric.id
        if metric.shape == "fixed":
            assert metric.status in (dictionary.NEEDS_EXTERNAL, dictionary.NOT_MEASURABLE) and metric.reason


def test_an_empty_company_shows_no_number_anywhere(co: Company) -> None:
    for metric_id, card in co.cards().items():
        assert card["value"] is None, metric_id
        assert card["status"] not in ("available", "partial"), metric_id
        assert card["status_reason"], metric_id
        assert "0" not in card["display"], metric_id


# ── 1. Demand ────────────────────────────────────────────────────────────────


def test_three_positions_one_joiner_is_three_one_two(co: Company) -> None:
    job = co.job(positions=3)
    co.application(job, sent=at("2026-11-20"), accepted="2026-11-22", joined="2026-12-01")
    cards = co.cards()
    assert (cards["approved_positions"]["value"], cards["filled_positions"]["value"],
            cards["open_positions"]["value"]) == (3, 1, 2)
    rate = cards["fulfilment_rate"]
    assert (rate["value"], rate["numerator"], rate["denominator"], rate["sample_size"]) == (33.3, 1, 3, 3)
    assert rate["display"] == "33.3%" and rate["status"] == "available"
    ageing = cards["open_position_ageing"]
    assert (ageing["median"], ageing["average"], ageing["sample_size"]) == (50, 50, 2)
    assert cards["open_requisition_age"]["value"] == 50


def test_a_cancelled_position_leaves_open_and_stays_reported(co: Company) -> None:
    from app.services import intelligence_requisitions as r

    job = co.job(positions=2)
    slot = co.one("SELECT id FROM position_slots WHERE job_id = :j AND number = 2", j=job)
    co.scoped(lambda s: r.end_slot(s, job_id=job, slot_id=slot, status="cancelled", reason="Team merged",
                                   actor_user_id=co.owner.user_id))
    cards = co.cards()
    assert (cards["approved_positions"]["value"], cards["open_positions"]["value"],
            cards["cancelled_positions"]["value"]) == (2, 1, 1)
    detail = co.detail("cancelled_positions")
    assert [s["label"] for s in detail["segments"]] == ["Cancelled: Team merged"]
    assert detail["records"][0]["detail"] == "Cancelled, Team merged"
    # The approved count moved with it, and the change kept its reason.
    assert cards["demand_change"]["value"] == -1
    assert cards["demand_change_rate"]["value"] == -50.0


def test_an_unknown_position_count_is_said_never_guessed(co: Company) -> None:
    co.job(positions=None, legacy=True)
    cards = co.cards()
    approved = cards["approved_positions"]
    assert (approved["status"], approved["value"]) == ("partial", 1)
    assert approved["missing_inputs"] == ["Number of approved positions"]
    assert cards["fulfilment_rate"]["status"] == "needs_hr_input"
    assert cards["fulfilment_rate"]["value"] is None


# ── 2. Speed ─────────────────────────────────────────────────────────────────


def _hire(co: Company, job, *, created: str = "2026-11-05", joined: str = "2026-12-01", **extra):
    history = [
        ("shortlisted", at("2026-11-08")), ("interview_scheduled", at("2026-11-09")),
        ("interview_completed", at("2026-11-12", 10)), ("offer_extended", at("2026-11-13", 16)),
        ("joined", at("2026-12-01")),
    ]
    return co.application(job, created, history=history, sent=at("2026-11-13", 16), joined=joined, **extra)


def test_time_to_fill_ends_on_the_joining_date(co: Company) -> None:
    _hire(co, co.job(), accepted="2026-11-15")
    cards = co.cards()
    assert cards["time_to_fill"]["value"] == 30  # 1 November to 1 December, not to the offer
    assert cards["time_to_hire"]["value"] == 10  # 5 to 15 November
    assert cards["offer_to_joining"]["value"] == 16
    assert cards["time_to_shortlist"]["value"] == 3
    assert cards["time_to_interview"]["value"] == 4
    assert cards["interview_decision_turnaround"]["value"] == 30  # hours
    assert cards["interview_decision_turnaround"]["display"] == "30 hours"
    assert cards["profile_review_turnaround"]["value"] == 72


def test_median_and_average_are_both_reported(co: Company) -> None:
    for day in ("2026-11-02", "2026-11-04", "2026-11-13"):
        co.application(co.job(), joined=day, accepted="2026-11-01")
    card = co.cards()["time_to_fill"]
    assert (card["median"], card["average"], card["value"], card["sample_size"]) == (3, 5.33, 3, 3)


def test_business_days_skip_weekends_and_say_so(co: Company) -> None:
    co.configure("reporting_conventions", currency="INR", financial_year_start=4, day_basis="business",
                 tax_basis="exclusive", timezone="Asia/Kolkata")
    _hire(co, co.job(approved="2026-11-06"), accepted="2026-11-16")  # a Friday
    cards = co.cards()
    assert cards["time_to_fill"]["value"] == 17  # 6 November to 1 December, weekdays only
    detail = co.detail("time_to_fill")
    assert any("business days" in rule for rule in detail["calculation_rules"])
    assert detail["conventions"]["day_basis"] == "business"


def test_business_hours_stop_at_the_weekend(co: Company) -> None:
    co.configure("reporting_conventions", currency="INR", financial_year_start=4, day_basis="business",
                 tax_basis="exclusive", timezone="Asia/Kolkata")
    # Friday 6 November 18:00 to Monday 9 November 10:00 is 16 working hours.
    co.application(co.job(), "2026-11-05", history=[
        ("shortlisted", at("2026-11-06", 9)), ("interview_completed", at("2026-11-06", 18)),
        ("offer_extended", at("2026-11-09", 10))], sent=at("2026-11-09", 10))
    assert co.cards()["interview_decision_turnaround"]["value"] == 16


def test_an_impossible_duration_is_an_exception_not_an_average(co: Company) -> None:
    job = co.job(approved="2026-11-20", positions=2)
    co.application(job, joined="2026-11-10", accepted="2026-11-09")  # before approval
    co.application(job, joined="2026-11-30", accepted="2026-11-22")
    card = co.cards()["time_to_fill"]
    assert (card["value"], card["sample_size"]) == (10, 1)
    assert card["status_reason"].startswith("1 left out as a data exception")
    details = [r["detail"] for r in co.detail("time_to_fill")["records"]]
    assert any("Left out: the end is before the start" in d for d in details)


def test_a_joiner_without_an_acceptance_makes_time_to_hire_partial(co: Company) -> None:
    job = co.job(positions=2)
    co.application(job, joined="2026-12-01", sent=at("2026-11-20"))
    only = co.cards()["time_to_hire"]
    assert (only["status"], only["missing_inputs"]) == ("needs_hr_input", ["Offer acceptance date"])
    co.application(job, joined="2026-12-01", accepted="2026-11-25", sent=at("2026-11-20"))
    both = co.cards()["time_to_hire"]
    assert (both["status"], both["value"], both["sample_size"]) == ("partial", 20, 1)


def test_stage_turnaround_per_stage(co: Company) -> None:
    _hire(co, co.job(), accepted="2026-11-15")
    segments = {s["label"]: s["value"] for s in co.detail("stage_turnaround")["segments"]}
    assert segments == {
        "Application received": 3, "Shortlisted": 1, "Interview scheduled": 3, "Interview complete": 1,
        "Offer extended": 18,
    }


def test_offer_approval_and_release(co: Company) -> None:
    link = co.application(co.job(), sent=at("2026-11-22", 12))
    co.sql(
        "INSERT INTO approval_requests (tenant_id, job_id, job_candidate_link_id, workflow_type, approver_user_id, "
        "status, requested_at, decided_at) SELECT tenant_id, job_id, id, 'offer', :u, 'approved', :a, :b "
        "FROM job_candidate_links WHERE id = :l",
        u=co.owner.user_id, l=link, a=at("2026-11-20", 12), b=at("2026-11-21", 12),
    )
    cards = co.cards()
    assert cards["offer_approval_turnaround"]["value"] == 24
    assert cards["offer_release_turnaround"]["value"] == 24
    assert cards["approval_turnaround"]["value"] == 24


# ── 4. Funnel ────────────────────────────────────────────────────────────────


def _funnel(co: Company, job) -> None:
    """Five applications: one joins, one declines, one is rejected after interview,
    one is rejected at review, one still waits."""
    interview = [("shortlisted", at("2026-11-08")), ("interview_completed", at("2026-11-10"))]
    co.application(job, history=[*interview, ("offer_extended", at("2026-11-12")), ("joined", at("2026-12-01"))],
                   sent=at("2026-11-12"), accepted="2026-11-14", joined="2026-12-01")
    co.application(job, history=[*interview, ("offer_extended", at("2026-11-12"))],
                   sent=at("2026-11-12"), declined="2026-11-14")
    co.application(job, history=[*interview, ("rejected", at("2026-11-12"))])
    co.application(job, history=[("rejected", at("2026-11-07"))])
    co.application(job)


def test_the_funnel_by_hand(co: Company) -> None:
    _funnel(co, co.job(positions=2))
    cards = co.cards()
    expected = {
        "shortlist_rate": (3, 5, 60.0), "interview_rate": (3, 3, 100.0),
        "interview_to_selection_rate": (2, 3, 66.7), "offer_rate": (2, 2, 100.0),
        "offer_acceptance_rate": (1, 2, 50.0), "offer_to_join_rate": (1, 2, 50.0),
        "accepted_offer_to_join_rate": (1, 1, 100.0),
    }
    assert cards["applications_received"]["value"] == 5
    for metric_id, (num, den, value) in expected.items():
        card = cards[metric_id]
        assert (card["numerator"], card["denominator"], card["value"]) == (num, den, value), metric_id
        assert card["sample_size"] == den, metric_id
    # Entered: five received, three shortlisted, three interviewed, two offered.
    # Lost: one at review, one after interview.
    assert (cards["stage_drop_off_rate"]["numerator"], cards["stage_drop_off_rate"]["denominator"]) == (2, 13)
    assert cards["stage_conversion_rate"]["numerator"] == 3 + 3 + 2 + 1


def test_one_person_on_three_jobs_is_three_applications(co: Company) -> None:
    person = co.candidate()
    for title in ("One", "Two", "Three"):
        co.application(co.job(title), candidate_id=person)
    assert co.cards()["applications_received"]["value"] == 3


def test_a_profile_that_never_applied_is_not_an_application(co: Company) -> None:
    job = co.job()
    co.application(job, history=[("sourced", at("2026-11-05"))], source_type="databank")
    co.application(job, history=[("sourced", at("2026-11-05")), ("rejected", at("2026-11-06"))])
    co.application(job, history=[("sourced", at("2026-11-05")), ("applied", at("2026-11-07"))])
    assert co.cards()["applications_received"]["value"] == 1


def test_a_zero_denominator_is_not_applicable_and_a_real_zero_is_zero(co: Company) -> None:
    co.application(co.job())
    cards = co.cards()
    assert (cards["shortlist_rate"]["value"], cards["shortlist_rate"]["display"]) == (0, "0.0%")
    for metric_id in ("interview_rate", "interview_to_selection_rate", "offer_rate", "offer_acceptance_rate"):
        card = cards[metric_id]
        assert (card["status"], card["display"], card["value"]) == ("not_applicable", "N/A", None), metric_id


def test_numerator_and_denominator_use_one_cohort(co: Company) -> None:
    """Received in October and shortlisted in November: never a November shortlist over
    November applications."""
    job = co.job(approved="2026-10-01")
    co.application(job, "2026-10-20", history=[("shortlisted", at("2026-11-05"))])
    co.application(job, "2026-11-10")
    november = co.cards(since="2026-11-01", until="2026-11-30")["shortlist_rate"]
    assert (november["numerator"], november["denominator"]) == (0, 1)
    october = co.cards(since="2026-10-01", until="2026-10-31")["shortlist_rate"]
    assert (october["numerator"], october["denominator"]) == (1, 1)


def test_the_period_follows_the_reporting_timezone_at_a_month_edge(co: Company) -> None:
    """00:30 on 1 November in India is still 31 October in UTC."""
    link = co.application(co.job(approved="2026-10-01"))
    co.sql("UPDATE job_candidate_links SET created_at = :c WHERE id = :l", c=at("2026-11-01", 0, 30), l=link)
    assert co.cards(since="2026-11-01", until="2026-11-30")["applications_received"]["value"] == 1
    assert co.cards(until="2026-10-31")["applications_received"]["value"] == 0 or (
        co.cards(until="2026-10-31")["applications_received"]["value"] is None
    )


# ── Filters and reach ────────────────────────────────────────────────────────


def test_every_filter_narrows_both_halves(co: Company) -> None:
    kept = co.job("Kept", positions=2, business_unit="Payments", role_family="Engineering")
    other = co.job("Other", positions=5, department="Finance", level="Junior", location="Pune",
                   business_unit="Lending", role_family="Finance")
    co.application(kept, joined="2026-12-01", accepted="2026-11-20")
    co.application(other)
    for name, value in {
        "location": "Chennai", "level": "Managerial", "role_family": "Engineering", "business_unit": "Payments",
        "job_id": kept,
    }.items():
        rate = co.cards(**{name: value})["fulfilment_rate"]
        assert (rate["numerator"], rate["denominator"]) == (1, 2), name
    assert co.cards()["fulfilment_rate"]["denominator"] == 7


def test_another_company_is_invisible(co: Company) -> None:
    co.job(positions=4)
    stranger = Company()
    assert stranger.cards()["approved_positions"]["value"] is None
    # Even a session of the other tenant asking for this tenant's rows sees none.
    rows = stranger.scoped(lambda s: s.execute(__import__("sqlalchemy").text(
        "SELECT count(*) FROM position_slots WHERE tenant_id = :t"), {"t": str(co.id)}))
    assert rows.scalar_one() == 0


def test_a_department_reader_sees_only_that_department(co: Company) -> None:
    import uuid

    department = uuid.uuid4()
    co.sql("INSERT INTO company_departments (id, tenant_id, name, normalized_name) VALUES (:d, :t, 'Engineering', 'engineering')", d=department)
    co.job("Mine", positions=2, department_id=department)
    co.job("Theirs", positions=5, department="Finance")
    head = co.person(Role.functional_head, "Farah Head", department)
    # Not theirs by default: nothing is counted until somebody grants it.
    assert co.cards(user=head)["approved_positions"]["value"] is None
    co.sql(
        "UPDATE users SET permissions_json = '{\"view_intelligence_dashboards\": true}' "
        "WHERE id = :u AND tenant_id = :t", u=head.user_id,
    )
    assert co.cards(user=head)["approved_positions"]["value"] == 2
    records = co.detail("approved_positions", user=head)["records"]
    assert {r["job_title"] for r in records} == {"Mine"}


# ── 5. Quality ───────────────────────────────────────────────────────────────


def test_vhint_is_counted_in_its_own_words(co: Company) -> None:
    job = co.job(positions=4)
    for phrase, earlier in (("Matching", True), ("Matching", False), ("Not Matching", False),
                            ("Not assessed", False)):
        co.analysis(job, co.application(job), phrase, earlier=earlier)
    # A grade stored in the 4.0 Matching words reads in the V-HINT words (build
    # document section 15: only AI Match and Compensation use "Matching").
    card = co.cards()["vhint_overall_result"]
    assert (card["value"], card["display"], card["sample_size"]) == ("High", "High (2 of 4)", 4)
    detail = co.detail("vhint_overall_result")
    assert [(s["label"], s["value"]) for s in detail["segments"]] == [
        ("High", 2), ("Low", 1), ("Not enough information", 1),
    ]
    parameters = co.detail("vhint_parameter_result")
    # An earlier report's High and a 4.0 report's Matching are one count, one vocabulary.
    assert {s["label"]: s["value"] for s in parameters["segments"]}["Business match: High"] == 4


def test_prediction_accuracy_waits_for_hr_then_counts_known_outcomes(co: Company) -> None:
    job = co.job(positions=5)
    joined = co.application(job, sent=at("2026-11-12"), accepted="2026-11-14", joined="2026-12-01")
    declined = co.application(job, sent=at("2026-11-12"), declined="2026-11-14")
    pending = co.application(job, sent=at("2026-11-12"))
    for link in (joined, declined, pending):
        co.analysis(job, link, "Matching", join="High", stay="High", earlier=link == joined)
    before = co.cards()["joining_prediction_accuracy"]
    assert (before["status"], before["value"], before["missing_inputs"]) == (
        "needs_hr_input", None, ["Prediction words"])
    co.configure("prediction_rule", prediction="joining", positive_words=["Very High", "High"])
    after = co.cards()["joining_prediction_accuracy"]
    # Predicted yes for all three; one joined, one declined, one is not known yet.
    assert (after["numerator"], after["denominator"], after["value"]) == (1, 2, 50.0)


def test_early_attrition_counts_only_matured_joiners(co: Company) -> None:
    job = co.job(approved="2026-01-01", positions=5)
    left = co.application(job, "2026-01-05", joined="2026-02-01", accepted="2026-01-20")
    stayed = co.application(job, "2026-01-05", joined="2026-02-01", accepted="2026-01-20")
    co.application(job, "2026-01-05", joined="2026-12-01", accepted="2026-11-20")  # 20 days in: not matured
    assert co.cards()["early_attrition_rate"]["status"] == "needs_hr_input"  # no window yet
    co.configure("outcome_window", days="90, 180")
    unknown = co.cards()["early_attrition_rate"]
    assert (unknown["status"], unknown["missing_inputs"]) == ("needs_hr_input", ["Post-joining outcome"])
    _outcome(co, left, exited="2026-06-15")  # 134 days: after 90, within 180
    partial = co.cards()["early_attrition_rate"]
    assert (partial["status"], partial["numerator"], partial["denominator"]) == ("partial", 0, 2)
    _outcome(co, stayed)
    done = co.cards()["early_attrition_rate"]
    assert (done["status"], done["value"], done["denominator"]) == ("available", 0, 2)
    segments = {s["label"]: (s["numerator"], s["denominator"]) for s in co.detail("early_attrition_rate")["segments"]}
    assert segments == {"Within 90 days": (0, 2), "Within 180 days": (1, 2)}


def _outcome(co: Company, link, exited: str | None = None) -> None:
    from datetime import date

    co.sql(
        "INSERT INTO post_joining_outcomes (tenant_id, job_id, job_candidate_link_id, exited_on, observed_on, source) "
        "SELECT tenant_id, job_id, id, :e, :o, 'Payroll' FROM job_candidate_links WHERE id = :l",
        l=link, e=date.fromisoformat(exited) if exited else None, o=NOW.date(),
    )


def test_stay_prediction_uses_matured_recorded_joiners(co: Company) -> None:
    job = co.job(approved="2026-01-01", positions=3)
    links = [co.application(job, "2026-01-05", joined=day, accepted="2026-01-20")
             for day in ("2026-02-01", "2026-02-01", "2026-12-01")]
    for link in links:
        co.analysis(job, link, "Matching", join="High", stay="High")
    co.configure("outcome_window", days="90")
    co.configure("prediction_rule", prediction="stay", positive_words=["High"])
    _outcome(co, links[0])
    _outcome(co, links[1], exited="2026-03-01")
    _outcome(co, links[2])
    card = co.cards()["stay_prediction_accuracy"]
    assert (card["numerator"], card["denominator"], card["value"]) == (1, 2, 50.0)


# ── 6. Team ──────────────────────────────────────────────────────────────────


def test_an_action_belongs_to_whoever_held_it_when_it_was_due(co: Company) -> None:
    import uuid

    co.configure("action_sla", action_type="profile_review", hours=48)
    asha, bala = co.person(Role.recruiter, "Asha"), co.person(Role.recruiter, "Bala")
    job = co.job()
    links = [co.application(job) for _ in range(5)]
    d = lambda day, hour=12: at(f"2026-11-{day:02d}", hour)  # noqa: E731
    # 1: reassigned before it was due; Bala finished late. Bala's miss, not Asha's.
    chain = uuid.uuid4()
    co.action(job, links[0], asha, chain=chain, started=d(5), due=d(7), ended=d(6), outcome="reassigned")
    co.action(job, links[0], bala, chain=chain, started=d(6), due=d(7), ended=d(8), outcome="completed")
    # 2: Asha held it when it came due; Bala finished it later. Asha's miss.
    chain = uuid.uuid4()
    co.action(job, links[1], asha, chain=chain, started=d(5), due=d(7), ended=d(9), outcome="reassigned")
    co.action(job, links[1], bala, chain=chain, started=d(9), due=d(7), ended=d(9, 14), outcome="completed")
    # 3: Asha on time. 4: cancelled before it was due, not counted. 5: overdue with Bala now.
    co.action(job, links[2], asha, started=d(5), due=d(7), ended=d(6), outcome="completed")
    co.action(job, links[3], asha, started=d(5), due=d(7), ended=d(6), outcome="cancelled")
    co.action(job, links[4], bala, started=d(5), due=d(7))
    cards = co.cards()
    assert (cards["sla_compliance"]["numerator"], cards["sla_compliance"]["denominator"]) == (1, 4)
    segments = {s["label"]: (s["numerator"], s["denominator"])
                for s in co.detail("stakeholder_sla_compliance")["segments"]}
    assert segments == {"Asha (Recruiter)": (1, 2), "Bala (Recruiter)": (0, 2)}
    assert cards["overdue_actions"]["value"] == 1
    # Asha 24 + 96 + 24 hours; Bala 48 + 2 and the pending one since 5 November.
    waiting = {s["label"]: s["value"] for s in co.detail("stakeholder_waiting_time")["segments"]}
    assert waiting["Asha (Recruiter)"] == 144
    assert waiting["Bala (Recruiter)"] == 50 + (NOW - d(5)).total_seconds() / 3600


def test_without_deadlines_overdue_needs_hr(co: Company) -> None:
    job = co.job()
    co.action(job, co.application(job), None, started=at("2026-11-05"))
    card = co.cards()["overdue_actions"]
    assert (card["status"], card["missing_inputs"]) == ("needs_hr_input", ["Action deadlines"])


def test_recruiter_workload_is_two_figures_and_delivery_is_side_by_side(co: Company) -> None:
    asha = co.person(Role.recruiter, "Asha")
    job = co.job(positions=2)
    co.assign(job, asha, "recruiter")
    _funnel(co, job)
    co.action(job, co.application(job), asha, started=at("2026-11-05"))
    cards = co.cards()
    assert cards["recruiter_active_requisitions"]["value"] == 1
    assert cards["recruiter_open_applications"]["value"] == 1
    delivery = {s["label"]: s["value"] for s in co.detail("recruiter_delivery")["segments"]}
    assert delivery == {
        "Asha: Assigned requisitions": 1, "Asha: Profiles reviewed": 4, "Asha: Shortlisted applications": 3,
        "Asha: Interviewed applications": 3, "Asha: Offers sent": 2, "Asha: Joiners": 1,
    }


# ── 7. Governance ────────────────────────────────────────────────────────────


def test_completeness_counts_only_fields_that_apply(co: Company) -> None:
    # Title, department, location, level, positions: 5 of the 12 that always apply.
    bare = co.job("Bare")
    card = co.cards(job_id=bare)["requirement_completeness"]
    assert (card["numerator"], card["denominator"], card["value"]) == (5, 12, 41.7)
    # A replacement also needs its reference: one more field applies, and it is missing.
    replacement = co.job("Replacement", demand_type="replacement", priority="High")
    card = co.cards(job_id=replacement)["requirement_completeness"]
    assert (card["numerator"], card["denominator"]) == (7, 13)


def test_scope_change_compares_with_the_approved_baseline(co: Company) -> None:
    from sqlalchemy import text

    from app.services import intelligence_requisitions as r

    job = co.job(positions=2, priority="High")

    def _change(statement: str, reason: str | None = None) -> None:
        async def _work(session):
            await session.execute(text(statement), {"j": str(job)})
            await r.record_changes(session, job, actor_user_id=co.owner.user_id, reason=reason)

        co.scoped(_work)

    _change("UPDATE jobs SET title = 'Senior Engineer' WHERE id = :j")  # wording
    _change("UPDATE jobs SET experience_max_years = 6 WHERE id = :j", "Harder to find")
    _change("UPDATE jobs SET experience_max_years = 7 WHERE id = :j", "Still hard")  # the same field again
    _change("UPDATE job_requisitions SET priority = 'Critical' WHERE job_id = :j")
    cards = co.cards()
    # Baseline: title, department, level, location, positions, priority, experience, compensation.
    assert (cards["scope_change_rate"]["numerator"], cards["scope_change_rate"]["denominator"]) == (2, 8)
    assert cards["priority_change_count"]["value"] == 1
    assert cards["exception_rate"]["value"] == 0  # both material changes had a reason
    _change("UPDATE job_vhint_settings SET work_location = 'Pune' WHERE job_id = :j")
    assert co.cards()["exception_rate"]["value"] == 100
    kinds = co.sql("SELECT field, change_type, old_value, new_value, changed_by FROM requisition_changes "
                   "WHERE job_id = :j ORDER BY changed_at", j=job)
    assert [(k["field"], k["change_type"]) for k in kinds] == [
        ("title", "wording"), ("experience", "material"), ("experience", "material"), ("priority", "other"),
        ("location", "material")]
    assert (kinds[1]["old_value"], kinds[1]["new_value"]) == ("2 to 5", "2 to 6")
    assert {k["changed_by"] for k in kinds} == {co.owner.user_id}


def test_approval_compliance_needs_an_approval_before_sourcing(co: Company) -> None:
    from app.services import intelligence_requisitions as r

    assert co.cards()["approval_compliance"]["status"] == "waiting"
    co.job("No policy")
    assert co.cards()["approval_compliance"]["status"] == "not_applicable"
    co.sql("INSERT INTO tenant_access_policies (tenant_id, requisition_approval_required) VALUES (:t, true)")
    co.job("Skipped it")
    good = co.job("Followed it", approved=None)
    co.sql(
        "INSERT INTO approval_requests (tenant_id, job_id, workflow_type, approver_user_id, status, requested_at, "
        "decided_at) VALUES (:t, :j, 'requisition', :u, 'approved', :a, :b)",
        j=good, u=co.owner.user_id, a=at("2026-11-02"), b=at("2026-11-03"),
    )
    assert co.scoped(lambda s: r.approve(s, good, actor_user_id=co.owner.user_id)) is True
    co.sql("UPDATE jobs SET ratified_at = :d WHERE id = :j", d=at("2026-11-05"), j=good)
    card = co.cards()["approval_compliance"]
    assert (card["numerator"], card["denominator"]) == (1, 2)
    source = co.sql("SELECT approval_source, approved_at FROM job_requisitions WHERE job_id = :j", j=good)[0]
    assert (source["approval_source"], source["approved_at"]) == ("approval_workflow", at("2026-11-03"))


# ── The read itself ──────────────────────────────────────────────────────────


def test_the_overview_is_a_handful_of_queries_whatever_the_size(co: Company) -> None:
    from sqlalchemy.engine import Engine

    def _count() -> int:
        seen: list[str] = []

        def _listen(conn, cursor, statement, *_):  # noqa: ANN001
            seen.append(statement)

        event.listen(Engine, "before_cursor_execute", _listen)
        try:
            co.cards()
        finally:
            event.remove(Engine, "before_cursor_execute", _listen)
        return len([s for s in seen if s.lstrip().upper().startswith(("SELECT", "WITH")) and "set_config" not in s])

    co.cards()  # role templates are cached across requests; count without that first read
    small = _count()
    for i in range(4):
        _funnel(co, co.job(f"Job {i}", positions=2))
    # Ten for the figures, the rest for who is asking.
    assert _count() == small <= 12


@pytest.mark.parametrize("metric_id", sorted(METRICS))
def test_every_measure_opens_its_panel(metric_id: str, world: Company) -> None:
    detail = world.detail(metric_id)
    card = world.cards()[metric_id]
    assert {k: detail[k] for k in ("value", "status", "numerator", "denominator")} == {
        k: card[k] for k in ("value", "status", "numerator", "denominator")}
    assert detail["calculation_version"] and detail["calculation_rules"] and detail["required_inputs"]
    assert all(i["entered_by"] in ("HR", "System", "External provider") for i in detail["required_inputs"])
    for option in detail["segment_options"]:
        world.detail(metric_id, segment_by=option["value"])
    if METRICS[metric_id].shape == "ratio" and METRICS[metric_id].den == "1" and card["value"] is not None:
        assert detail["records_total"] == card["denominator"]
        assert sum(r["detail"].endswith(METRICS[metric_id].words[0]) for r in detail["records"]) >= card["numerator"]


@pytest.fixture(scope="module")
def world() -> Company:
    drop_companies()
    company = Company()
    asha = company.person(Role.recruiter, "Asha")
    job = company.job(positions=4)
    company.assign(job, asha, "recruiter")
    company.configure("action_sla", action_type="profile_review", hours=48)
    company.configure("outcome_window", days="5")
    company.configure("prediction_rule", prediction="joining", positive_words=["High"])
    company.configure("prediction_rule", prediction="stay", positive_words=["High"])
    _funnel(company, job)
    link = company.application(job)
    company.analysis(job, link, "Matching", join="High", stay="High")
    company.action(job, link, asha, started=at("2026-11-05"), due=at("2026-11-07"))
    company.spend(job, 5000, category="advertising")
    return company
