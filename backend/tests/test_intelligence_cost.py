"""Recruitment cost by hand: shared once, in one period, never with candidate pay."""
from __future__ import annotations

from datetime import date
from typing import Iterator

import pytest

from app.models.enums import Role
from app.services import intelligence_config
from app.services.intelligence_config import ConfigurationConflict, ConfigurationRefused
from app.services.intelligence_cost import months
from tests.dashboard_world import SKIP_REASON, schema_is_current
from tests.intelligence_world import Company, at, drop_companies, run

pytestmark = pytest.mark.skipif(not run(schema_is_current()), reason=SKIP_REASON)

NOVEMBER = {"since": "2026-11-01", "until": "2026-11-30"}


@pytest.fixture
def co() -> Iterator[Company]:
    yield Company()
    drop_companies()


def _team(co: Company, *, amount: int = 100000, method: str = "requisition_count") -> None:
    co.configure("recruitment_team_cost", team="Recruiters", amount=amount, basis="monthly")
    co.configure("recruitment_time_allocation", team="Recruiters", percent=50)
    co.configure("shared_cost_allocation", allocation_method=method)


def test_a_month_is_a_month_and_part_of_one_counts_by_days() -> None:
    assert months(date(2026, 11, 1), date(2026, 11, 30)) == 1
    assert months(date(2026, 1, 1), date(2026, 12, 31)) == pytest.approx(12)
    assert months(date(2026, 11, 16), date(2026, 12, 31)) == pytest.approx(1.5)


def test_nothing_configured_needs_hr_and_names_what(co: Company) -> None:
    job = co.job()
    co.application(job, joined="2026-11-20", accepted="2026-11-10")
    cards = co.cards()
    internal = cards["internal_recruitment_cost"]
    assert (internal["status"], internal["value"]) == ("needs_hr_input", None)
    assert internal["missing_inputs"] == ["Recruitment team cost", "How recruitment team cost is shared"]
    assert cards["external_recruitment_cost"]["missing_inputs"] == ["Recruitment expenses"]
    for metric_id in ("total_recruitment_cost", "cost_per_hire", "budget_variance", "sourcing_channel_cost",
                      "cost_of_vacancy"):
        assert (cards[metric_id]["status"], cards[metric_id]["value"]) == ("needs_hr_input", None), metric_id
        assert cards[metric_id]["missing_inputs"], metric_id


def test_no_joiner_is_not_applicable_never_zero(co: Company) -> None:
    job = co.job()
    co.spend(job, 50000)
    _team(co)
    for metric_id in ("cost_per_hire", "department_cost_per_hire", "agency_cost_per_hire",
                      "sourcing_channel_cost_per_hire"):
        card = co.cards()[metric_id]
        assert (card["status"], card["display"], card["value"]) == ("not_applicable", "N/A", None), metric_id


def test_cost_per_hire_by_hand_and_shared_cost_is_counted_once(co: Company) -> None:
    hired, waiting = co.job("Hired", positions=2), co.job("Waiting", department="Finance")
    for _ in range(2):
        co.application(hired, joined="2026-11-20", accepted="2026-11-15")
    _team(co)  # 100,000 a month, half on recruitment, over two requisitions: 25,000 each
    co.configure("job_portal_subscription", "2026-11-01", "2026-12-30", name="Portal", amount=60000,
                 allocation_method="requisition_count")  # 60 days; November is 30 of them: 15,000 each
    co.spend(hired, 10000, category="advertising")
    cards = co.cards(**NOVEMBER)
    assert cards["internal_recruitment_cost"]["value"] == 50000
    assert cards["external_recruitment_cost"]["value"] == 40000
    assert cards["total_recruitment_cost"]["value"] == 90000
    # Only the requisition that produced joiners: 25,000 + 15,000 + 10,000 over two people.
    per_hire = cards["cost_per_hire"]
    assert (per_hire["numerator"], per_hire["denominator"], per_hire["value"]) == (50000, 2, 25000)
    assert per_hire["display"] == "INR 25,000.00"
    departments = {s["label"]: s["display"] for s in co.detail("department_cost_per_hire", **NOVEMBER)["segments"]}
    assert departments == {"Engineering": "INR 25,000.00", "Finance": "N/A"}
    # Each job's share adds back to the pool: filtering never re-splits it.
    parts = [co.cards(job_id=job, **NOVEMBER)["total_recruitment_cost"]["value"] for job in (hired, waiting)]
    assert parts == [50000, 40000] and sum(parts) == 90000


@pytest.mark.parametrize("method,first,second", [
    ("requisition_count", 25000, 25000), ("joiner_count", 50000, 0), ("actual_usage", 37500, 12500),
    ("recruiter_time", 40000, 10000),
])
def test_each_allocation_method(co: Company, method: str, first: int, second: int) -> None:
    asha = co.person(Role.recruiter, "Asha")
    one, two = co.job("One"), co.job("Two")
    co.assign(one, asha, "recruiter", "2026-11-07")
    co.sql("UPDATE job_assignments SET assigned_at = :a WHERE job_id = :j", a=at("2026-11-07", 0), j=one)
    co.assign(two, asha, "recruiter", "2026-11-25")
    co.sql("UPDATE job_assignments SET assigned_at = :a WHERE job_id = :j", a=at("2026-11-25", 0), j=two)
    co.application(one, joined="2026-11-20", accepted="2026-11-10")
    co.application(one)
    co.application(one)
    co.application(two)
    _team(co, method=method)
    got = [co.cards(job_id=job, **NOVEMBER)["internal_recruitment_cost"]["value"] for job in (one, two)]
    assert got == [first, second]  # recruiter time: 24 days against 6


def test_a_pool_nobody_used_is_reported_not_spread(co: Company) -> None:
    co.job()
    _team(co, method="joiner_count")
    card = co.cards(**NOVEMBER)["internal_recruitment_cost"]
    assert (card["status"], card["value"]) == ("partial", 0)
    assert "Some shared cost could not be divided" in card["status_reason"]
    assert "50,000" not in card["status_reason"], "the company's figure is not every reader's"


def test_rates_change_on_their_effective_date(co: Company) -> None:
    co.job()
    co.configure("recruitment_team_cost", "2026-10-01", team="Recruiters", amount=100000, basis="monthly")
    co.configure("recruitment_team_cost", "2026-11-16", team="recruiters", amount=2400000, basis="annual")
    co.configure("recruitment_time_allocation", team="Recruiters", percent=100)
    co.configure("shared_cost_allocation", allocation_method="requisition_count")
    # Half of November at 100,000 a month and half at 200,000.
    assert co.cards(**NOVEMBER)["internal_recruitment_cost"]["value"] == 150000
    assert co.cards(since="2026-10-01", until="2026-10-31", )["internal_recruitment_cost"]["status"] == "partial"
    ended = co.one("SELECT effective_to FROM hr_configuration_items WHERE tenant_id = :t "
                   "AND kind = 'recruitment_team_cost' AND effective_from = '2026-10-01'")
    assert ended == date(2026, 11, 15)


def test_with_no_start_shared_cost_begins_at_the_first_requisition(co: Company) -> None:
    co.job(approved="2026-12-01")
    _team(co)  # configured since 2020
    # 1 to 21 December: 21 of 31 days of half of 100,000.
    assert co.cards()["internal_recruitment_cost"]["value"] == round(50000 * 21 / 31, 2)


def test_time_share_missing_for_a_team_is_partial(co: Company) -> None:
    co.job()
    _team(co)
    co.configure("recruitment_team_cost", team="Coordinators", amount=30000, basis="monthly")
    card = co.cards(**NOVEMBER)["internal_recruitment_cost"]
    assert (card["status"], card["value"], card["missing_inputs"]) == (
        "partial", 50000, ["Recruitment time for Coordinators"])


def test_agency_cost_counts_only_people_the_fee_names(co: Company) -> None:
    job = co.job(positions=2)
    through_agency = co.application(job, joined="2026-11-20", accepted="2026-11-10")
    co.application(job, joined="2026-11-21", accepted="2026-11-10")
    co.spend(job, 80000)
    unnamed = co.cards()["agency_cost_per_hire"]
    assert (unnamed["status"], unnamed["value"]) == ("needs_hr_input", None)
    co.spend(job, 120000, "2026-12-15", link_id=through_agency)  # invoiced after the joining
    card = co.cards(**NOVEMBER)["agency_cost_per_hire"]
    assert (card["value"], card["denominator"], card["status"]) == (120000, 1, "partial")
    channels = {s["label"]: s["sample_size"] for s in co.detail("sourcing_channel_cost_per_hire")["segments"]}
    assert channels == {"Agency": 1, "Vivekium job board": 1}


def test_channel_cost_reconciles_to_the_total(co: Company) -> None:
    job = co.job()
    co.application(job)
    co.application(job, application_source="external_link")
    co.application(job, application_source="external_link", joined="2026-12-01", accepted="2026-11-20")
    co.spend(job, 9000, category="advertising", channel="apply_link")
    co.spend(job, 3000, category="assessment")  # tied to no channel: one third to the board, two to the link
    detail = co.detail("sourcing_channel_cost")
    assert {s["label"]: s["value"] for s in detail["segments"]} == {
        "Public application link": 11000, "Vivekium job board": 1000}
    assert detail["value"] == 12000 == co.cards()["external_recruitment_cost"]["value"]


def test_planned_approved_committed_and_actual_stay_apart(co: Company) -> None:
    funded, unfunded = co.job("Funded", advertising_allocation=7000), co.job("Unfunded")
    for kind, amount in (("planned", 1000), ("approved", 100000), ("committed", 60000), ("actual", 40000)):
        co.spend(funded, amount, kind=kind, category="advertising")
    co.spend(unfunded, 5000, category="advertising")
    cards = co.cards()
    assert cards["external_recruitment_cost"]["value"] == 45000  # actual only
    variance, used = cards["budget_variance"], cards["budget_utilisation"]
    assert (variance["value"], used["value"], used["display"]) == (-60000, 40, "40.0%")
    assert "1 requisition(s) with no approved budget are left out" in variance["status_reason"]
    assert {s["label"]: s["value"] for s in co.detail("budget_variance")["segments"]} == {
        "Planned": 8000, "Approved budget": 100000, "Committed": 60000, "Actual": 40000}


def test_candidate_pay_never_enters_recruitment_cost(co: Company) -> None:
    job = co.job()  # its pay range starts at 1,000,000
    co.application(job, joined="2026-12-01", accepted="2026-11-20")
    co.sql("UPDATE jobs SET compensation_json = '{\"ctc\": 5000000}' WHERE id = :j", j=job)
    co.spend(job, 1000, category="advertising")
    assert co.cards()["cost_per_hire"]["value"] == 1000
    import inspect

    from app.services import intelligence_cost

    source = inspect.getsource(intelligence_cost)
    for column in ("pay_min", "pay_max", "compensation"):
        assert column not in source


def test_assessments_are_priced_once(co: Company) -> None:
    priced, invoiced = co.job("Priced"), co.job("Invoiced")
    for job in (priced, priced, invoiced):
        link = co.application(job)
        co.sql(
            "INSERT INTO assessment_conversations (id, tenant_id, job_id, job_candidate_link_id, grade, status, "
            "completed_at) VALUES (gen_random_uuid(), :t, :j, :l, 'managerial', 'completed', :c)",
            j=job, l=link, c=at("2026-11-10"),
        )
    unknown = co.cards()["external_recruitment_cost"]
    assert (unknown["status"], unknown["missing_inputs"]) == ("needs_hr_input", ["Assessment charges"])
    co.configure("assessment_charge", basis="package", amount=10000, units=100)  # 100 each
    co.spend(invoiced, 999, category="assessment")  # the invoice replaces the rate, never adds to it
    assert co.cards()["external_recruitment_cost"]["value"] == 200 + 999


def test_cost_of_vacancy_needs_an_approved_loss(co: Company) -> None:
    job = co.job(positions=2)  # approved 1 November
    co.application(job, joined="2026-11-11", accepted="2026-11-05")
    co.configure("vacancy_assumption", daily_contribution_loss=1000, daily_cover_cost=200, source="CFO, May 2026")
    card = co.cards()["cost_of_vacancy"]
    assert card["value"] == (10 + 50) * 1200  # one filled after 10 days, one open for 50


# ── Configuration rules ──────────────────────────────────────────────────────


def test_items_are_superseded_never_edited(co: Company) -> None:
    from sqlalchemy.exc import DBAPIError

    first = co.configure("time_target", "2026-01-01", days=60)
    co.configure("time_target", "2026-07-01", days=45)
    rows = co.sql("SELECT values_json, effective_to FROM hr_configuration_items WHERE tenant_id = :t "
                  "ORDER BY effective_from")
    assert [(r["values_json"]["days"], r["effective_to"]) for r in rows] == [(60, date(2026, 6, 30)), (45, None)]
    with pytest.raises(DBAPIError, match="superseded, never edited"):
        co.sql("UPDATE hr_configuration_items SET values_json = '{\"days\": 1}' WHERE id = :i", i=first)
    with pytest.raises(ConfigurationConflict, match="A later entry already starts on 2026-07-01"):
        co.configure("time_target", "2026-03-01", days=30)
    assert co.detail("time_to_fill")["target"] == {
        "value": 45, "source": "Time to fill targets", "effective_from": date(2026, 7, 1)}


@pytest.mark.parametrize("kind,values,message", [
    ("recruitment_team_cost", {"team": "R", "amount": -1, "basis": "monthly"}, "zero or more"),
    ("recruitment_team_cost", {"team": "R", "amount": 5}, "Fill in: This amount is"),
    ("recruitment_team_cost", {"team": "R", "amount": 5, "basis": "monthly", "currency": "USD"}, "kept in INR"),
    ("recruitment_time_allocation", {"team": "R", "percent": 101}, "above 100 percent"),
    ("outcome_window", {"days": "0"}, "1 to 730"),
    ("reporting_conventions", {"currency": "INR", "financial_year_start": 4, "day_basis": "calendar",
                               "tax_basis": "exclusive", "timezone": "Nowhere"}, "timezone"),
    ("job_portal_subscription", {"name": "P", "amount": 5, "allocation_method": "joiner_count"}, "end date"),
    ("metric_target", {"metric_id": "quality_of_hire", "value": 5, "source": "x"}, "listed values"),
    ("time_target", {"days": 5, "surprise": 1}, "Unknown field"),
    ("unheard_of", {}, "Unknown configuration kind"),
])
def test_bad_values_are_refused_in_plain_words(co: Company, kind: str, values: dict, message: str) -> None:
    with pytest.raises(ConfigurationRefused, match=message):
        co.configure(kind, **values)
    assert co.one("SELECT count(*) FROM hr_configuration_items WHERE tenant_id = :t") == 0


def test_one_currency_and_one_tax_treatment(co: Company) -> None:
    co.spend(co.job(), 100)
    conventions = {"financial_year_start": 4, "day_basis": "calendar", "timezone": "Asia/Kolkata"}
    with pytest.raises(ConfigurationConflict, match="another currency"):
        co.configure("reporting_conventions", currency="USD", tax_basis="exclusive", **conventions)
    with pytest.raises(ConfigurationConflict, match="other tax treatment"):
        co.configure("reporting_conventions", currency="INR", tax_basis="inclusive", **conventions)


def test_every_kind_unlocks_real_measures() -> None:
    from app.services.intelligence_dictionary import METRICS

    assert {m for kind in intelligence_config.KINDS.values() for m in kind.unlocks} <= set(METRICS)
    for metric in METRICS.values():
        for item in metric.inputs:
            assert item.kind is None or item.kind in intelligence_config.KINDS, metric.id
        for need in metric.needs:
            assert need.partition(":")[0] in intelligence_config.KINDS, metric.id
