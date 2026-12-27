"""The section 15 rows of the Intelligence dashboard (build document 2026-12-27).

Step 15 of section 14 is complete when every row of section 15 is shown and,
for one test job, each number matches the job's own candidate list. The world
here is small enough to count by hand, and the main test reads the Candidates
list itself (`job_candidates.ranked_candidates`) and compares.
"""
from __future__ import annotations

import json
import uuid
from collections import Counter
from datetime import datetime
from typing import Any, Iterator

import pytest

from app.models.billing import SUBUNITS_PER_CREDIT
from app.services import intelligence_dictionary as dictionary
from app.services import job_candidates
from app.services.intelligence_dictionary import METRICS
from tests.dashboard_world import SKIP_REASON, schema_is_current
from tests.intelligence_world import Company, at, drop_companies, run

pytestmark = pytest.mark.skipif(not run(schema_is_current()), reason=SKIP_REASON)

#: Every row of section 15 and the measures that show it.
SECTION_15 = {
    "Job changes": ("job_changes_before_publishing", "jobs_activated_as_new", "new_job_days_added",
                    "new_job_candidates_carried"),
    "30-day rule": ("jobs_by_validity", "job_days_left", "job_days_on_hold", "jobs_activated_as_new"),
    "AI Match": ("ai_match_grades", "ai_match_sent"),
    "Assessments": ("assessments_sent", "assessments_completed", "assessment_status", "email_to_completion"),
    "V-HINT": ("vhint_overall_result", "ai_match_vhint_differ"),
    "Performance measures": ("agreed_results_source", "agreed_result_reached", "performance_after_joining"),
    "Decisions": ("report_to_decision", "waiting_for_decision"),
    "Not shortlisted": ("not_shortlisted_reasons",),
    "Compensation": ("compensation_fit",),
    "Join": ("join_grade_outcome",),
    "Credits": ("credits_used", "credit_balance", "credit_days_left", "reports_waiting_for_credits"),
}

#: The Candidates list's states, as the dashboard counts them.
LIST_STATE = {
    "invited": "Not started", "not_started": "Not started", "in_progress": "In progress",
    "stopped": "In progress", "writing": "Report being written", "waiting_credits": "Waiting for credits",
    "failed": "Report failed", "finished": "Report ready", "completed": "Report ready",
}


def _report(overall: str, *, join: str | None = None, perf: str | None = None,
            reached: tuple[tuple[str, str], ...] = ()) -> dict[str, Any]:
    """A Version 14 report: only what the dashboard reads."""
    parts = [{"key": key, "grade": overall, "items": []}
             for key in ("job_requirements", "functional_alignment", "business_match")]
    parts.append({
        "key": "performance_outcomes", "grade": perf or overall,
        "items": [{"name": name, "kind": "Agreed result", "reached": word} for name, word in reached],
        "after_joining": {"grade": perf} if perf else None,
    })
    return {"report_version": "5.0", "summary": {"overall": overall}, "parts": parts,
            "join_stay": {"join": {"grade": join}, "stay": {"grade": None}}}


class World(Company):
    """`intelligence_world.Company` with the facts section 15 reads."""

    def person_on(self, job: uuid.UUID, name: str, *, pre: float | None = None, pay: str | None = None,
                  status: str = "applied", archived: bool = False) -> uuid.UUID:
        link = self.application(job, candidate_id=self.candidate(name), created="2026-11-20")
        self.sql(
            "UPDATE job_candidate_links SET status = :s, yukti_status = :y, yukti_pre_score = :p, "
            "validation_json = CAST(:v AS jsonb), archived_at = CASE WHEN :a THEN now() END WHERE id = :l",
            s=status, y="scored" if pre is not None else "pending", p=pre,
            v=json.dumps({"expected_ctc": pay} if pay else {}), a=archived, l=link,
        )
        return link

    def invite(self, job: uuid.UUID, link: uuid.UUID, sent: datetime, *, match: str | None = None,
               started: datetime | None = None, completed: datetime | None = None, graded: bool = False) -> None:
        self.sql(
            "INSERT INTO assessment_conversations (id, tenant_id, job_id, job_candidate_link_id, grade, status, "
            "mode, next_question_index, invitation_sent_at, ai_match_at_send, started_at, completed_at, created_at) "
            "VALUES (gen_random_uuid(), :t, :j, :l, 'non_managerial', :st, 'conversational', 0, :sent, :m, :b, :c, "
            ":sent)",
            j=job, l=link, st="completed" if completed else "active", sent=sent, m=match, b=started, c=completed,
        )
        if graded:
            self.sql(
                "INSERT INTO functional_skills_reports (id, tenant_id, job_id, job_candidate_link_id, grade, "
                "overall_summary, overall_score, must_have_failed, synthesized_at) "
                "VALUES (gen_random_uuid(), :t, :j, :l, 'non_managerial', 'Summary.', 70, false, now())",
                j=job, l=link,
            )

    def analysed(self, job: uuid.UUID, link: uuid.UUID, phrase: str, day: str, content: dict[str, Any]) -> None:
        self.sql(
            "INSERT INTO vhint_analyses (id, tenant_id, job_id, job_candidate_link_id, report_version, "
            "settings_version, overall_phrase, recommendation, content_json, created_at) "
            "VALUES (gen_random_uuid(), :t, :j, :l, '5.0', 1, :p, 'Not given', CAST(:c AS jsonb), :at)",
            j=job, l=link, p=phrase, c=json.dumps(content), at=at(day),
        )

    def decide(self, link: uuid.UUID, status: str, day: str, *, reason: str | None = None,
               other: str | None = None) -> None:
        self.sql(
            "INSERT INTO pipeline_status (id, tenant_id, job_candidate_link_id, status, reason, remarks, set_by, at) "
            "VALUES (gen_random_uuid(), :t, :l, :s, :r, :o, :u, :at)",
            l=link, s=status, r=reason, o=other, u=self.owner.user_id, at=at(day),
        )
        self.sql("UPDATE job_candidate_links SET status = :s WHERE id = :l", s=status, l=link)

    def charge(self, link: uuid.UUID, credits: int, day: str) -> None:
        self.sql(
            "INSERT INTO credit_ledger (id, tenant_id, event_type, subunits_delta, job_candidate_link_id, "
            "idempotency_key, created_at) VALUES (gen_random_uuid(), :t, 'report_ready', :d, :l, :k, :at)",
            d=-credits * SUBUNITS_PER_CREDIT, l=link, k=f"report-ready:{link}", at=at(day),
        )

    def lot(self, credits: int, ends: str) -> None:
        self.sql(
            "INSERT INTO credit_lots (id, tenant_id, issued_at, expires_at, original_subunits, remaining_subunits, "
            "source) VALUES (gen_random_uuid(), :t, :i, :e, :u, :u, 'grant')",
            i=at("2026-11-01"), e=at(ends), u=credits * SUBUNITS_PER_CREDIT,
        )

    def event(self, job: uuid.UUID, kind: str, day: str, field: str | None = None) -> None:
        """A `job_lifecycle_events` row, as `job_lifecycle.record` writes it."""
        self.sql(
            "INSERT INTO job_lifecycle_events (tenant_id, job_id, kind, field, actor_user_id, occurred_at) "
            "VALUES (:t, :j, :k, :f, :u, :at)", j=job, k=kind, f=field, u=self.owner.user_id, at=at(day),
        )

    def words(self, metric_id: str, **filters: Any) -> dict[str, int]:
        return {s["word"]: s["value"] for s in self.detail(metric_id, **filters)["segments"]}

    def records(self, metric_id: str, word: str | None = None, **filters: Any) -> list[dict[str, Any]]:
        from tests.intelligence_world import NOW, _filters, engine

        chosen = _filters(filters)
        return self.scoped(lambda s: engine.detail(
            s, self.owner, metric_id, chosen, now=NOW, word=word))["records"]


@pytest.fixture
def co() -> Iterator[World]:
    yield World()
    drop_companies()


def _seed(co: World) -> tuple[uuid.UUID, dict[str, uuid.UUID]]:
    """One job with six candidates at every step, and a second job beside it."""
    job = co.job("Engineer")
    co.sql("UPDATE job_vhint_settings SET pay_max_inr = 1500000, pay_limit_inr = 1800000, "
           "outcomes_json = CAST(:o AS jsonb) WHERE job_id = :j",
           j=job, o=json.dumps([{"id": "o1", "text": "Revenue", "source": "kpi"},
                                {"id": "o2", "text": "Churn", "source": "ai"}]))
    people = {
        "asha": co.person_on(job, "Asha", pre=92, pay="12 LPA"),
        "bala": co.person_on(job, "Bala", pre=65, pay="17 LPA"),
        "chitra": co.person_on(job, "Chitra", pre=80, pay="25 LPA"),
        "dev": co.person_on(job, "Dev", pre=40),
        "esha": co.person_on(job, "Esha", pre=None, pay="10 LPA"),
        "farid": co.person_on(job, "Farid", pre=78, pay="14 LPA"),
        "gone": co.person_on(job, "Gone", pre=95, pay="9 LPA", archived=True),
    }
    asha, bala, chitra, esha, farid = (people[k] for k in ("asha", "bala", "chitra", "esha", "farid"))
    co.invite(job, asha, at("2026-12-01"), match="Highly Matching", started=at("2026-12-02"),
              completed=at("2026-12-03"), graded=True)
    co.analysed(job, asha, "High", "2026-12-04", _report(
        "High", join="High", perf="Medium", reached=(("Revenue", "Reached"), ("Churn", "Not clear"))))
    co.decide(asha, "shortlisted", "2026-12-06")
    co.sql("INSERT INTO application_offers (tenant_id, job_id, job_candidate_link_id, sent_at) "
           "VALUES (:t, :j, :l, :s)", j=job, l=asha, s=at("2026-12-10"))
    co.charge(asha, 2, "2026-12-04")
    co.invite(job, bala, at("2026-12-01"), match="Partly Matching", started=at("2026-12-01"),
              completed=at("2026-12-05"), graded=True)
    # Stored before the Final Build words: Highly Matching is Very High today.
    co.analysed(job, bala, "Highly Matching", "2026-12-06", _report("Very High", join="Medium"))
    co.charge(bala, 2, "2026-12-06")
    co.invite(job, chitra, at("2026-12-02"), match="Matching", started=at("2026-12-03"))
    co.invite(job, esha, at("2026-12-02"), started=at("2026-12-02"), completed=at("2026-12-04"), graded=True)
    co.sql("INSERT INTO report_credit_waits (tenant_id, job_candidate_link_id, job_id, job_level, credits_needed, "
           "created_at) VALUES (:t, :l, :j, 'Managerial', 2, :at)", l=esha, j=job, at=at("2026-12-04"))
    co.invite(job, farid, at("2026-12-03"), match="Matching", started=at("2026-12-03"),
              completed=at("2026-12-04"), graded=True)
    co.analysed(job, farid, "Low", "2026-12-05", _report("Low", join="Low"))
    co.decide(farid, "rejected", "2026-12-08", reason="other", other="Moving abroad")
    co.charge(farid, 2, "2026-12-05")
    other = co.job("Analyst")
    co.person_on(other, "Hari", pre=91)
    return job, people


def test_every_row_of_section_15_has_its_measures() -> None:
    for row, metric_ids in SECTION_15.items():
        for metric_id in metric_ids:
            assert metric_id in METRICS, (row, metric_id)


def test_new_words_only_and_never_a_rank() -> None:
    banned = ("score", "index", "prediction", "percentage match", "proctoring", "integrity", "rank", "hire")
    for metric_ids in SECTION_15.values():
        for metric_id in metric_ids:
            metric = METRICS[metric_id]
            words = " ".join((metric.title, metric.definition, metric.purpose, metric.formula, *metric.rules,
                              metric.empty_reason, metric.total)).lower()
            assert chr(8212) not in words, metric_id
            assert not [w for w in banned if w in words], metric_id
    assert "joining_prediction_accuracy" not in METRICS


def test_one_job_matches_its_own_candidate_list(co: World) -> None:
    job, people = _seed(co)
    page = co.scoped(lambda s: job_candidates.ranked_candidates(s, job, page_size=job_candidates.MAX_PAGE_SIZE))
    rows = page.rows
    assert len(rows) == 6  # the archived candidate is on neither

    def counted(key: str) -> Counter[str]:
        return Counter(r[key] for r in rows if r[key] is not None)

    mine = {"job_id": job}
    assert co.words("ai_match_grades", **mine) == {
        "Highly Matching": 1, "Matching": 2, "Partly Matching": 1, "Not Matching": 1, "Not matched yet": 1}
    assert Counter({k: v for k, v in co.words("ai_match_grades", **mine).items() if k != "Not matched yet"}) == \
        counted("ai_match_label")
    assert co.words("vhint_overall_result", **mine) == counted("vhint_grade") == {
        "Very High": 1, "High": 1, "Low": 1}
    assert co.words("compensation_fit", **mine) == counted("compensation_label") == {
        "Matching": 3, "Marginally matching": 1, "Not matching": 1, "Not stated": 1}
    invited = [r for r in rows if r["progress_state"] != job_candidates.STATE_NOT_INVITED]
    cards = co.cards(**mine)
    assert cards["assessments_sent"]["value"] == len(invited) == 5
    states = co.words("assessment_status", **mine)
    assert states == {"Report ready": 3, "In progress": 1, "Waiting for credits": 1}
    # Esha's report waits for credits (section 11). The list, merged with the credits
    # lane, reads the waiting sentence as a give-up and says Report failed: compare
    # the others with it, and hold Esha to section 11.
    others = [r for r in invited if r["link_id"] != people["esha"]]
    assert Counter(LIST_STATE[r["progress_state"]] for r in others) == Counter(states) - Counter({"Waiting for credits": 1})
    assert cards["assessments_completed"]["value"] == 4
    # Sent the assessment: Asha, Bala, Chitra and Farid by the grade they held; Esha had none.
    assert co.words("ai_match_sent", **mine) == {
        "Highly Matching": 1, "Partly Matching": 1, "Matching": 2, "Not matched yet": 1}
    waiting = [r for r in rows if r["progress_state"] == job_candidates.STATE_FINISHED and not r["decision_label"]]
    assert cards["waiting_for_decision"]["value"] == len(waiting) == 1
    assert cards["reports_waiting_for_credits"]["value"] == 1
    # Each number opens the candidates behind it.
    assert [r["label"] for r in co.records("vhint_overall_result", "Very High", **mine)] == ["Bala"]
    assert {r["label"] for r in co.records("assessments_sent", **mine)} == {
        "Asha", "Bala", "Chitra", "Esha", "Farid"}
    assert [r["label"] for r in co.records("waiting_for_decision", **mine)] == ["Bala"]
    # The other job counts apart.
    assert co.words("ai_match_grades")["Highly Matching"] == 2


def test_v_hint_performance_join_decisions_and_reasons(co: World) -> None:
    job, _ = _seed(co)
    mine = {"job_id": job}
    assert co.words("ai_match_vhint_differ", **mine) == {
        "AI Match Highly Matching, V-HINT High": 1, "AI Match Partly Matching, V-HINT Very High": 1,
        "AI Match Matching, V-HINT Low": 1}
    assert co.words("agreed_results_source", **mine) == {
        "Uploaded or pasted by the company": 1, "Recommended by our agents": 1}
    assert co.words("agreed_result_reached", **mine) == {"Revenue: Reached": 1, "Churn: Not clear": 1}
    assert co.words("performance_after_joining", **mine) == {"Medium": 1}
    assert co.words("join_grade_outcome", **mine) == {"High: Offer": 1}
    decided = co.detail("report_to_decision", **mine)
    # Asha: report 4 December, shortlisted 6 December. Farid: 5 to 8 December.
    assert (decided["sample_size"], decided["average"]) == (2, 2.5)
    reasons = co.records("not_shortlisted_reasons", "Other", **mine)
    assert [(r["label"], r["detail"]) for r in reasons] == [("Farid", "Other: Moving abroad")]
    completion = co.detail("email_to_completion", **mine)
    assert completion["sample_size"] == 4  # Chitra has not completed


def test_credits_by_job_level_and_month(co: World) -> None:
    job, _ = _seed(co)
    co.lot(30, "2027-02-01")
    co.lot(10, "2027-01-10")
    cards = co.cards()
    assert cards["credits_used"]["value"] == 6
    assert cards["credit_balance"]["value"] == 40
    # 21 December to 10 January: the credits that end first.
    assert cards["credit_days_left"]["value"] == 20
    by_month = co.detail("credits_used", segment_by="month")["segments"]
    assert [(s["label"], s["value"]) for s in by_month] == [("2026-12", 6)]
    by_level = co.detail("credits_used", segment_by="level")["segments"]
    assert [(s["label"], s["value"]) for s in by_level] == [("Managerial", 6)]
    # Company-wide: a job filter does not change the balance.
    assert co.cards(job_id=job)["credit_balance"]["value"] == 40


def test_job_changes_before_publishing_and_the_30_days(co: World) -> None:
    job = co.job("Engineer", approved="2026-12-10")
    co.event(job, "changed_before_publish", "2026-12-01", "title")
    co.event(job, "changed_before_publish", "2026-12-01", "department")
    co.event(job, "changed_before_publish", "2026-12-02", "location")
    co.event(job, "published", "2026-12-10")
    card = co.cards()["job_changes_before_publishing"]
    assert card["display"] == "3 changes"
    assert co.words("job_changes_before_publishing") == {"Job title": 1, "Department": 1, "Job location": 1}
    title = co.records("job_changes_before_publishing", "Job title")
    assert [r["detail"] for r in title] == [f"Job title, by {co.owner.name}"]
    co.sql("UPDATE jobs SET posting_start_date = :p WHERE id = :j", p=at("2026-12-10"), j=job)
    past = co.job("Old job", approved="2026-10-01")
    co.sql("UPDATE jobs SET posting_start_date = :p WHERE id = :j", p=at("2026-10-01"), j=past)
    closed = co.job("Closed job", approved="2026-12-01")
    co.sql("UPDATE jobs SET posting_start_date = :p, closed_at = :c WHERE id = :j",
           p=at("2026-12-01"), c=at("2026-12-15"), j=closed)
    held = co.job("Held job", approved="2026-12-05")
    co.sql("UPDATE jobs SET posting_start_date = :p, held_at = :h WHERE id = :j",
           p=at("2026-12-05"), h=at("2026-12-18"), j=held)
    co.event(held, "held", "2026-12-06")
    co.event(held, "hold_removed", "2026-12-09")
    co.event(held, "held", "2026-12-18")
    assert co.words("jobs_by_validity") == {"Active": 1, "Past 30 days": 1, "Closed": 1, "On hold": 1}
    left = co.detail("job_days_left")
    # Published 10 December: the 30 days end on 9 January, 19 days after 21 December.
    assert (left["sample_size"], left["value"]) == (1, 19)
    assert [r["label"] for r in co.records("jobs_by_validity", "Past 30 days")] == ["Old job"]
    # 6 to 9 December, then 18 December to today, 21 December.
    assert co.cards()["job_days_on_hold"]["value"] == 6


def test_a_job_activated_as_new_counts_once_and_links_the_earlier_one(co: World) -> None:
    earlier = co.job("Engineer", approved="2026-10-01")
    old_link = co.person_on(earlier, "Asha", pre=92)
    co.analysed(earlier, old_link, "High", "2026-10-10", _report("High"))
    renewed = co.job("Engineer", approved="2026-11-15")
    co.sql("UPDATE jobs SET previous_job_id = :p WHERE id = :j", p=earlier, j=renewed)
    carried = co.person_on(renewed, "Asha again", pre=92)
    co.sql("UPDATE job_candidate_links SET carried_from_link_id = :o WHERE id = :l", o=old_link, l=carried)
    co.event(renewed, "activated_as_new", "2026-11-14")
    cards = co.cards()
    assert cards["jobs_activated_as_new"]["value"] == 1
    assert cards["new_job_candidates_carried"]["value"] == 1
    # 1 October to 15 November.
    assert cards["new_job_days_added"]["value"] == 45
    assert [r["label"] for r in co.records("jobs_activated_as_new")] == ["Engineer, activated from Engineer"]
    # The earlier report is counted once, on the job it was written for.
    assert cards["vhint_overall_result"]["value"] == 1
    assert co.words("vhint_overall_result", job_id=renewed) == {}


def test_every_new_measure_is_honest_when_empty(co: World) -> None:
    cards = co.cards()
    for metric_ids in SECTION_15.values():
        for metric_id in metric_ids:
            card = cards[metric_id]
            assert card["value"] is None, metric_id
            assert card["status"] in (dictionary.WAITING, dictionary.NOT_APPLICABLE), metric_id


def test_an_earlier_job_outside_the_readers_scope_is_not_named(co: World) -> None:
    from app.models.enums import Role

    department = uuid.uuid4()
    co.sql("INSERT INTO company_departments (id, tenant_id, name, normalized_name) "
           "VALUES (:d, :t, 'Engineering', 'engineering')", d=department)
    earlier = co.job("Secret search", approved="2026-10-01", department="Finance")
    renewed = co.job("Engineer", approved="2026-11-15", department_id=department)
    co.sql("UPDATE jobs SET previous_job_id = :p WHERE id = :j", p=earlier, j=renewed)
    head = co.person(Role.functional_head, "Farah Head", department)
    co.sql("UPDATE users SET permissions_json = '{\"view_intelligence_dashboards\": true}' "
           "WHERE id = :u AND tenant_id = :t", u=head.user_id)
    from tests.intelligence_world import NOW, _filters, engine

    seen = co.scoped(lambda s: engine.detail(s, head, "jobs_activated_as_new", _filters({}), now=NOW))
    assert [r["label"] for r in seen["records"]] == ["Engineer"]
    assert "Secret search" not in json.dumps(seen, default=str)
    # Its publishing date is not read either, so no days added are made from it.
    assert co.cards(user=head)["new_job_days_added"]["value"] is None
    # The owner may see both jobs, whatever the filter.
    named = co.records("jobs_activated_as_new", job_id=renewed)
    assert [r["label"] for r in named] == ["Engineer, activated from Secret search"]
