"""The Candidates list, asserted on the RESPONSE JSON of the real route.

Build document 2026-12-27, section 10 and items 8, 9 and 18. Every assertion
goes through `GET /jobs/{job_id}/candidates` over a real database, entered with
the production RLS scope, because a serializer test cannot see a field the
schema drops (PLAN-p2 NF-1).

What is pinned:
* the seven columns arrive as words: AI Match, V-HINT (Overall Analysis), Join
  (Likely to join), Compensation, Resume, and the decision state;
* an unfinished candidate carries the exact words of where they stand;
* the order: finished reports by V-HINT grade, then under process, then not
  invited by AI Match, then name and id (a total order across pages);
* AI Match is the resume check alone (item 8), one row per person (item 18),
  and pay, notice and education are read from the form, then the resume
  (item 9);
* a renamed skill moves the label and never the order;
* no number reaches the payload, and an undeclared key FAILS.
"""
from __future__ import annotations

import re
import uuid
from typing import Any, Iterator

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.schemas.ranking import RankedCandidateOut, RankedCandidatesOut
from tests.ranking_world import (
    Tenant,
    add_link,
    client_for,
    current_digest,
    execute,
    run,
    set_pay,
    tenant_world,
)


@pytest.fixture
def tenant_a() -> Iterator[Tenant]:
    yield from tenant_world()


#: The only integer fields a page may carry: the pager's own counts.
_COUNT_KEYS = frozenset(
    {"total", "page", "page_size", "total_pages", "range_start", "range_end",
     "under_process"}
)
_SCORE_SHAPED = re.compile(r"score|percent|rank|weight|tier", re.IGNORECASE)


@pytest.fixture
def client(tenant_a: Tenant) -> Iterator[TestClient]:
    yield from client_for(tenant_a)


def _page(client: TestClient, tenant: Tenant, **params: Any) -> dict[str, Any]:
    response = client.get(f"/api/v1/jobs/{tenant.job}/candidates", params=params)
    assert response.status_code == 200, response.text
    return response.json()


def _row(page: dict[str, Any], link: uuid.UUID) -> dict[str, Any]:
    for row in page["results"]:
        if row["link_id"] == str(link):
            return row
    raise AssertionError(f"link {link} is not on the page")


def _provenance(tenant: Tenant, **extra: Any) -> dict[str, Any]:
    record = {
        "contract_digest": current_digest(tenant),
        "contract_version": 0,
        "components_present": ["must_have_evidenced", "experience_level", "role_fit"],
        "components_excluded": {},
        "validation_parts": {},
        "degraded": False,
    }
    record.update(extra)
    return record


def _skill_tag(tenant: Tenant, name: str, polarity: str = "positive") -> dict[str, Any]:
    tag: dict[str, Any] = {
        "kind": "skill",
        "skill_id": str(tenant.skills[name]),
        "polarity": polarity,
    }
    if polarity == "positive":
        tag.update({"strength": "strong", "quote": "Five years of Python services."})
    return tag


# ── The seven columns ────────────────────────────────────────────────────────


def test_a_finished_row_carries_its_seven_columns_as_words(client, tenant_a) -> None:
    set_pay(tenant_a, pay_max=2_500_000, pay_limit=3_000_000)
    link = add_link(
        tenant_a, name="Asha Rao", yukti_status="scored", pre=82.0,
        tags=[_skill_tag(tenant_a, "Python")], provenance=_provenance(tenant_a),
        validation={"expected_ctc": "28,00,000", "notice_period": "30 days"},
        invited_days_ago=3, completed=True, analysis=("Matching", "Medium"),
    )
    row = _row(_page(client, tenant_a), link)
    assert row["ai_match_label"] == "Matching"
    assert row["vhint_grade"] == "High"
    assert row["join_grade"] == "Medium"
    assert row["compensation_label"] == "Marginally matching"
    assert row["has_resume"] is True
    assert row["progress_state"] == "finished"
    assert row["progress"] is None
    assert row["can_compare"] is True
    assert [o["label"] for o in row["decision_options"]] == [
        "Shortlist", "Hold", "Not shortlisted"
    ]
    # The AI Match line says what the resume showed, and nothing about answers.
    assert "Resume check: skills, experience and the role, read from the resume." in row[
        "provenance"
    ]
    assert not any(line.startswith("Application answers") for line in row["provenance"])


def test_a_stored_grade_reads_in_todays_words(client, tenant_a) -> None:
    """The stored Overall phrase is the database's word; the list says it in
    section 7's words (Very High, High, Medium, Low)."""
    link = add_link(tenant_a, name="Earlier", invited_days_ago=3, completed=True,
                    analysis=("Highly Matching", "High"))
    assert _row(_page(client, tenant_a), link)["vhint_grade"] == "Very High"


@pytest.mark.parametrize(
    "expected, word",
    [("20 LPA", "Matching"), ("30,00,000", "Marginally matching"),
     ("40 LPA", "Not matching"), (None, "Not stated")],
)
def test_compensation_against_the_budget_and_the_limit(client, tenant_a, expected, word) -> None:
    set_pay(tenant_a, pay_max=2_500_000, pay_limit=3_000_000)
    link = add_link(tenant_a, name="Pay", validation={"expected_ctc": expected} if expected else {})
    assert _row(_page(client, tenant_a), link)["compensation_label"] == word


def test_pay_notice_and_education_read_from_the_form_then_the_resume(client, tenant_a) -> None:
    """Item 9: a fact the candidate gave never reads "Not stated"."""
    from_form = add_link(
        tenant_a, name="Form", validation={"expected_ctc": "18 LPA"},
        profile_form={"notice_period": "60 days",
                      "education": {"graduation": {"course": "B.Tech", "institute": "NIT"}}},
    )
    from_resume = add_link(
        tenant_a, name="Resume",
        parsed_fields={"education": [{"degree": "MBA", "institution": "IIM"}]},
    )
    page = _page(client, tenant_a)
    form_row, resume_row = _row(page, from_form), _row(page, from_resume)
    assert (form_row["expected_pay"], form_row["notice_period"], form_row["education"]) == (
        "18 LPA", "60 days", "B.Tech, NIT"
    )
    assert resume_row["education"] == "MBA, IIM"
    assert resume_row["expected_pay"] is None


def test_an_uploaded_resume_states_its_expected_pay_in_crore(client, tenant_a) -> None:
    """The owner's report: two Data Bank uploads stating "Rs 1.15 crore" read
    "Not stated" and "Matching". The resume's own statement (read by code at
    parse time) is shown, and 1.15 crore is above a 25 lakh budget."""
    from app.services.recruiter_columns import RESUME_EXPECTED_PAY_KEY

    set_pay(tenant_a, pay_max=2_500_000, pay_limit=3_000_000)
    uploaded = add_link(
        tenant_a, name="Uploaded", parsed_fields={RESUME_EXPECTED_PAY_KEY: "Rs 1.15 crore"},
    )
    typed = add_link(tenant_a, name="Typed", validation={"expected_ctc": "Rs 1.15 crore"})
    page = _page(client, tenant_a)
    assert _row(page, uploaded)["expected_pay"] == "Rs 1.15 crore"
    assert _row(page, uploaded)["compensation_label"] == "Not matching"
    assert _row(page, typed)["compensation_label"] == "Not matching"


# ── Where an unfinished candidate stands ─────────────────────────────────────


def test_each_unfinished_candidate_says_exactly_where_they_stand(client, tenant_a) -> None:
    not_invited = add_link(tenant_a, name="Not invited", matched=True)
    invited = add_link(tenant_a, name="Invited", invited_days_ago=2)
    started = add_link(tenant_a, name="Started", invited_days_ago=2, started=True)
    writing = add_link(tenant_a, name="Writing", invited_days_ago=2, completed=True)
    page = _page(client, tenant_a)
    assert _row(page, not_invited)["progress"] == "Not invited"
    assert _row(page, not_invited)["can_send_assessment"] is True
    assert _row(page, invited)["progress"].startswith("Invitation sent ")
    assert _row(page, invited)["can_send_assessment"] is False
    assert _row(page, started)["progress"] == "In progress"
    assert _row(page, writing)["progress"] in (
        "Report being written", "Buy a plan to receive the report"
    )
    for link in (not_invited, invited, started, writing):
        assert _row(page, link)["decision_options"] == []
        assert _row(page, link)["can_compare"] is False
    assert page["under_process"] == 3


def test_invitation_sent_only_once_the_email_service_accepted_it(client, tenant_a) -> None:
    """Owner 2026-12-30: "Invitation sent" only after the email service
    accepts it; otherwise "Email not delivered", which can be sent again."""
    sent = add_link(tenant_a, name="Sent", invited_days_ago=2)
    invited = {"status": "assessment_invited", "invited_days_ago": 2}
    bounced = add_link(tenant_a, name="Bounced", **invited, invitation_email="bounced")
    queued = add_link(tenant_a, name="Queued", status="assessment_invited",
                      invited_days_ago=0.001, invitation_email="queued", email_minutes_ago=1)
    stuck = add_link(tenant_a, name="Stuck", **invited, invitation_email="processing")
    none = add_link(tenant_a, name="No email", **invited, invitation_email=None)
    # Moved on from the invitation: the words stay, Send again does not.
    moved = add_link(tenant_a, name="Moved", status="shortlisted", invited_days_ago=2,
                     invitation_email="failed")
    page = _page(client, tenant_a)
    words = {
        link: (_row(page, link)["progress_state"], _row(page, link)["progress"],
               _row(page, link)["can_send_again"])
        for link in (bounced, queued, stuck, none, moved)
    }
    assert _row(page, sent)["progress"].startswith("Invitation sent ")
    assert _row(page, sent)["can_send_again"] is False
    assert words == {
        bounced: ("not_delivered", "Email not delivered", True),
        queued: ("sending", "Sending invitation", False),
        stuck: ("not_delivered", "Email not delivered", True),
        none: ("not_delivered", "Email not delivered", True),
        moved: ("not_delivered", "Email not delivered", False),
    }
    assert page["under_process"] == 6


def test_an_invitation_after_the_jobs_30_days_reads_not_started(client, tenant_a) -> None:
    link = add_link(tenant_a, name="Late", invited_days_ago=2)
    run(execute(
        "UPDATE jobs SET posting_start_date = now() - interval '40 days' WHERE id = :id",
        {"id": str(tenant_a.job)},
    ))
    assert _row(_page(client, tenant_a), link)["progress"] == "Assessment not started"


# ── The order ────────────────────────────────────────────────────────────────


def test_finished_by_grade_then_under_process_then_not_invited_by_ai_match(
    client, tenant_a
) -> None:
    low = add_link(tenant_a, name="Low report", yukti_status="scored", pre=95.0,
                   provenance=_provenance(tenant_a), invited_days_ago=4, completed=True,
                   analysis=("Not Matching", "Low"))
    very_high = add_link(tenant_a, name="Very high report", yukti_status="scored", pre=61.0,
                         provenance=_provenance(tenant_a), invited_days_ago=4, completed=True,
                         analysis=("Highly Matching", "High"))
    waiting = add_link(tenant_a, name="Under process", yukti_status="scored", pre=99.0,
                       provenance=_provenance(tenant_a), invited_days_ago=1)
    best = add_link(tenant_a, name="Best resume", yukti_status="scored", pre=91.0,
                    provenance=_provenance(tenant_a))
    weaker = add_link(tenant_a, name="Weaker resume", yukti_status="scored", pre=72.0,
                      provenance=_provenance(tenant_a))
    unread = add_link(tenant_a, name="Not read yet")
    order = [row["link_id"] for row in _page(client, tenant_a)["results"]]
    assert order == [str(very_high), str(low), str(waiting), str(best), str(weaker), str(unread)]


def test_ai_match_is_the_resume_check_alone(client, tenant_a) -> None:
    """Item 8: an assessment that went badly never moves the AI Match."""
    link = add_link(tenant_a, name="Assessed", yukti_status="scored", pre=95.0,
                    provenance=_provenance(tenant_a), overall=40, must_have_failed=True,
                    validation={"notice_period": "90 days"})
    row = _row(_page(client, tenant_a), link)
    assert row["ai_match_label"] == "Highly Matching"
    assert not any("Tatva Assessment" in line for line in row["provenance"])


def test_one_row_per_person_on_a_job(client, tenant_a) -> None:
    """Item 18: a databank upload and an application of one person are one row."""
    sourced = add_link(tenant_a, name="Ananya", email="ananya@rk.invalid", status="sourced",
                       source_type="databank", yukti_status="scored", pre=80.0,
                       provenance=_provenance(tenant_a))
    applied = add_link(tenant_a, name="Ananya", email="Ananya@RK.invalid",
                       yukti_status="scored", pre=80.0, provenance=_provenance(tenant_a))
    page = _page(client, tenant_a)
    assert [row["link_id"] for row in page["results"]] == [str(applied)]
    assert page["total"] == 1
    assert str(sourced) not in {row["link_id"] for row in page["results"]}


def test_ten_to_a_page() -> None:
    from app.services import job_candidates

    assert job_candidates.PAGE_SIZE == 10


def test_equal_keys_order_by_name_then_id_across_pages(client, tenant_a) -> None:
    second = add_link(tenant_a, name="Bina", yukti_status="scored", pre=80.0,
                      provenance=_provenance(tenant_a), created_days_ago=6)
    first = add_link(tenant_a, name="Arun", yukti_status="scored", pre=80.0,
                     provenance=_provenance(tenant_a), created_days_ago=2)
    one = _page(client, tenant_a, page=1, page_size=1)
    two = _page(client, tenant_a, page=2, page_size=1)
    assert [r["link_id"] for r in one["results"]] == [str(first)]
    assert [r["link_id"] for r in two["results"]] == [str(second)]


def test_equal_keys_and_equal_names_order_by_id_across_pages(client, tenant_a) -> None:
    """The trailing `id` is what makes the order TOTAL: three rows with the
    same key AND the same name still page in one stable order, each exactly
    once. Postgres compares a uuid bytewise, which is the order of its
    lowercase hex text."""
    links = [
        add_link(tenant_a, name="Twin", yukti_status="scored", pre=80.0,
                 provenance=_provenance(tenant_a), created_days_ago=3)
        for index in range(3)
    ]
    seen = [
        _page(client, tenant_a, page=page, page_size=1)["results"][0]["link_id"]
        for page in (1, 2, 3)
    ]
    assert seen == sorted(str(link) for link in links)


# ── Renames move the label, never the order ──────────────────────────────────


def test_a_renamed_skill_changes_the_tag_text_and_never_the_order(client, tenant_a) -> None:
    first = add_link(tenant_a, name="First", yukti_status="scored", pre=88.0,
                     tags=[_skill_tag(tenant_a, "Python"),
                           _skill_tag(tenant_a, "Kafka", "negative")],
                     provenance=_provenance(tenant_a))
    second = add_link(tenant_a, name="Second", yukti_status="scored", pre=76.0,
                      tags=[_skill_tag(tenant_a, "Kafka")],
                      provenance=_provenance(tenant_a))
    before = _page(client, tenant_a)
    assert _row(before, first)["evidence_tags"] == [
        {"text": "Python", "polarity": "positive", "skill_group": "must_have",
         "shown_in_row": True, "source": "resume"},
        {"text": "Kafka", "polarity": "negative", "skill_group": "nice_to_have",
         "shown_in_row": True, "source": "resume"},
    ]

    run(execute(
        "UPDATE job_competencies SET name = 'Python services' WHERE id = :id",
        {"id": str(tenant_a.skills["Python"])},
    ))
    after = _page(client, tenant_a)
    assert [r["link_id"] for r in after["results"]] == [
        r["link_id"] for r in before["results"]
    ] == [str(first), str(second)]
    assert [r["ai_match_label"] for r in after["results"]] == [
        r["ai_match_label"] for r in before["results"]
    ]
    renamed = _row(after, first)
    assert renamed["evidence_tags"][0]["text"] == "Python services"
    # The digest the reading was made against no longer describes the skills.
    assert renamed["ai_match_stale"] is True
    assert (
        "The skills or the leadership input changed after this check. Run AI Matching to "
        "refresh."
        in renamed["provenance"]
    )


def test_a_reading_of_another_resume_is_out_of_date(client, tenant_a) -> None:
    link = add_link(tenant_a, name="Swapped resume", yukti_status="scored", pre=80.0,
                    provenance=_provenance(tenant_a), read_other_profile=True)
    row = _row(_page(client, tenant_a), link)
    assert row["ai_match_stale"] is True
    assert "The resume changed after this check. Run AI Matching to refresh." in row["provenance"]


def test_a_legacy_row_is_graded_and_asks_for_a_refresh(client, tenant_a) -> None:
    link = add_link(tenant_a, name="Legacy", yukti_status="legacy", pre=91.0)
    row = _row(_page(client, tenant_a), link)
    assert row["ai_match_label"] == "Highly Matching"
    assert row["ai_match_stale"] is True
    assert row["evidence_tags"] == []
    assert "Checked before evidence tags existed. Run AI Matching to refresh." in row["provenance"]


# ── Databank rows ────────────────────────────────────────────────────────────


def test_a_databank_row_says_it_is_not_an_applicant(client, tenant_a) -> None:
    link = add_link(
        tenant_a, name="Found in the databank", status="sourced", source_type="databank",
        yukti_status="scored", pre=78.0, provenance=_provenance(tenant_a), matched=True,
    )
    row = _row(_page(client, tenant_a), link)
    assert row["applicant_label"] == "Databank, not an applicant"
    assert row["status"] == "sourced"
    # Section 10: the assessment email goes to databank candidates too.
    assert row["can_send_assessment"] is True


# ── Select all and Compare ───────────────────────────────────────────────────


def test_select_all_lists_the_not_invited_best_ai_match_first(client, tenant_a) -> None:
    weaker = add_link(tenant_a, name="Weaker", yukti_status="scored", pre=70.0,
                      provenance=_provenance(tenant_a), matched=True)
    better = add_link(tenant_a, name="Better", yukti_status="scored", pre=90.0,
                      provenance=_provenance(tenant_a), matched=True)
    add_link(tenant_a, name="Invited", yukti_status="scored", pre=99.0,
             provenance=_provenance(tenant_a), matched=True, invited_days_ago=1)
    add_link(tenant_a, name="Not matched", yukti_status="scored", pre=95.0,
             provenance=_provenance(tenant_a))
    response = client.get(f"/api/v1/jobs/{tenant_a.job}/candidates/invitable")
    assert response.status_code == 200, response.text
    assert response.json()["link_ids"] == [str(better), str(weaker)]


def test_compare_orders_by_overall_then_name_with_no_rank(client, tenant_a) -> None:
    medium = add_link(tenant_a, name="Zara", invited_days_ago=3, completed=True,
                      analysis=("Partly Matching", "High"))
    high_b = add_link(tenant_a, name="Bala", invited_days_ago=3, completed=True,
                      analysis=("Matching", "High"))
    high_a = add_link(tenant_a, name="Anil", invited_days_ago=3, completed=True,
                      analysis=("Matching", "Low"))
    response = client.get(
        f"/api/v1/jobs/{tenant_a.job}/candidates/compare",
        params={"link_ids": [str(medium), str(high_b), str(high_a)]},
    )
    assert response.status_code == 200, response.text
    results = response.json()["results"]
    assert [r["link_id"] for r in results] == [str(high_a), str(high_b), str(medium)]
    assert results[0] == {
        "link_id": str(high_a), "report_link_id": str(high_a), "full_name": "Anil",
        "vhint_grade": "High", "reason": "Anil has shown the work this job needs.",
    }


def test_compare_refuses_one_an_eleventh_and_an_unfinished(client, tenant_a) -> None:
    done = add_link(tenant_a, name="Done", invited_days_ago=3, completed=True,
                    analysis=("Matching", "High"))
    open_ = add_link(tenant_a, name="Open", invited_days_ago=3)
    url = f"/api/v1/jobs/{tenant_a.job}/candidates/compare"
    assert client.get(url, params={"link_ids": [str(done)]}).status_code == 422
    eleven = [str(uuid.uuid4()) for _ in range(11)]
    assert client.get(url, params={"link_ids": eleven}).status_code == 422
    refused = client.get(url, params={"link_ids": [str(done), str(open_)]})
    assert refused.status_code == 422
    assert refused.json()["detail"] == (
        "Only candidates with a finished V-HINT Analysis can be compared."
    )


# ── No number, and nothing undeclared ────────────────────────────────────────


def _numeric_leaves(value: Any, path: str = "") -> list[str]:
    if isinstance(value, bool):
        return []
    if isinstance(value, (int, float)):
        return [path]
    if isinstance(value, dict):
        return [
            leaf
            for key, child in value.items()
            for leaf in _numeric_leaves(child, f"{path}.{key}" if path else key)
        ]
    if isinstance(value, list):
        return [
            leaf for index, child in enumerate(value)
            for leaf in _numeric_leaves(child, f"{path}[{index}]")
        ]
    return []


def _pairs(value: Any) -> list[tuple[str, Any]]:
    if isinstance(value, dict):
        return list(value.items()) + [p for child in value.values() for p in _pairs(child)]
    if isinstance(value, list):
        return [p for child in value for p in _pairs(child)]
    return []


def test_no_number_and_no_score_shaped_key_reaches_the_page(client, tenant_a) -> None:
    add_link(tenant_a, name="Scored", yukti_status="scored", pre=83.7,
             tags=[_skill_tag(tenant_a, "Python")], provenance=_provenance(tenant_a))
    add_link(tenant_a, name="Assessed", yukti_status="scored", pre=64.2,
             provenance=_provenance(tenant_a), overall=77, must_have_failed=True)
    page = _page(client, tenant_a)
    leaves = [leaf for leaf in _numeric_leaves(page) if leaf not in _COUNT_KEYS]
    assert leaves == [], leaves
    # A score-shaped KEY may carry only words; anything else under such a key
    # is a number or a structure that could hold one.
    shaped = sorted(
        key for key, value in _pairs(page)
        if _SCORE_SHAPED.search(key) and not isinstance(value, str)
    )
    assert shaped == [], shaped


def test_an_undeclared_row_key_fails_instead_of_vanishing() -> None:
    """The exact production bug, turned around: a key the serializer adds
    without declaring it must fail the request, not be dropped."""
    base = {
        "link_id": uuid.uuid4(), "candidate_id": uuid.uuid4(), "full_name": "A",
        "status": "applied", "progress_state": "not_invited", "ai_match_status": "pending",
        "consent_label": "Consent pending",
    }
    RankedCandidateOut.model_validate(base)
    with pytest.raises(ValidationError):
        RankedCandidateOut.model_validate({**base, "match_percent": 87})
    with pytest.raises(ValidationError):
        RankedCandidatesOut.model_validate(
            {"job_id": uuid.uuid4(),
             "results": [], "total": 0, "page": 1, "page_size": 10, "total_pages": 0,
             "has_next": False, "has_previous": False, "range_start": 0, "range_end": 0,
             "level": "CXO"}
        )


def test_the_schemas_declare_no_number_field() -> None:
    """Belt to the JSON walk's braces: no declared row field is numeric, and
    the page's integers are exactly the pager's counts."""
    for name, field in RankedCandidateOut.model_fields.items():
        annotation = str(field.annotation)
        assert "int" not in annotation and "float" not in annotation, name
    integers = {
        name for name, field in RankedCandidatesOut.model_fields.items()
        if field.annotation is int
    }
    assert integers == _COUNT_KEYS


# ── Carried from the earlier job (build document section 9) ─────────────────


def _carry(tenant: Tenant, link: uuid.UUID, phrase: str) -> uuid.UUID:
    """An earlier job this one was activated from, the same candidate's
    application on it with a V-HINT Analysis, and `link` carried from it."""
    earlier_job, earlier_link = uuid.uuid4(), uuid.uuid4()
    run(execute(
        "INSERT INTO jobs (id, tenant_id, title, jd_json, jd_markdown, status, lifecycle_state, "
        " assessment_grade, created_at) SELECT :e, tenant_id, title, jd_json, jd_markdown, status, "
        " lifecycle_state, assessment_grade, created_at - interval '40 days' FROM jobs WHERE id = :j",
        {"e": str(earlier_job), "j": str(tenant.job)},
    ))
    run(execute(
        "INSERT INTO job_candidate_links (id, tenant_id, job_id, candidate_id, source, status) "
        "SELECT :el, tenant_id, :e, candidate_id, source, 'assessment_completed' "
        "FROM job_candidate_links WHERE id = :l",
        {"el": str(earlier_link), "e": str(earlier_job), "l": str(link)},
    ))
    run(execute(
        "INSERT INTO vhint_analyses (id, tenant_id, job_id, job_candidate_link_id, report_version, "
        " settings_version, overall_phrase, recommendation, content_json) VALUES "
        " (gen_random_uuid(), :t, :e, :el, '4.0', 1, :p, 'Proceed', CAST(:c AS jsonb))",
        {"t": str(tenant.id), "e": str(earlier_job), "el": str(earlier_link), "p": phrase,
         "c": '{"overall": {"narrative": "Shipped the ledger move."}, "joining": {"likelihood": "High"}}'},
    ))
    run(execute(
        "UPDATE job_candidate_links SET carried_from_link_id = :el WHERE id = :l",
        {"el": str(earlier_link), "l": str(link)},
    ))
    run(execute(
        "UPDATE jobs SET previous_job_id = :e WHERE id = :j",
        {"e": str(earlier_job), "j": str(tenant.job)},
    ))
    return earlier_link


def test_a_carried_report_reads_from_the_earlier_job_and_a_new_email_can_go(
    client, tenant_a
) -> None:
    link = add_link(tenant_a, name="Carried", yukti_status="scored", pre=80.0,
                    provenance=_provenance(tenant_a), matched=True)
    earlier = _carry(tenant_a, link, "Matching")
    row = _row(_page(client, tenant_a), link)
    assert (row["vhint_grade"], row["join_grade"], row["earlier_report"]) == ("High", "High", True)
    assert row["report_link_id"] == str(earlier)
    assert row["has_report"] is True
    # The details differ from the earlier job (it has no skills): view only.
    assert row["can_compare"] is False
    # Not completed on THIS job: one new assessment email can go.
    assert row["can_send_assessment"] is True
    assert row["decision_options"] == []


def test_a_carried_report_is_compared_only_when_the_details_match(
    client, tenant_a, monkeypatch
) -> None:
    from app.services import job_lifecycle

    carried = add_link(tenant_a, name="Carried", matched=True)
    _carry(tenant_a, carried, "Highly Matching")
    fresh = add_link(tenant_a, name="Fresh", invited_days_ago=3, completed=True,
                     analysis=("Matching", "High"))
    url = f"/api/v1/jobs/{tenant_a.job}/candidates/compare"
    ids = {"link_ids": [str(carried), str(fresh)]}
    assert client.get(url, params=ids).status_code == 422

    async def same(_session, _job):
        return True

    monkeypatch.setattr(job_lifecycle, "same_details_as_earlier", same)
    assert _row(_page(client, tenant_a), carried)["can_compare"] is True
    compared = client.get(url, params=ids)
    assert compared.status_code == 200, compared.text
    assert [r["vhint_grade"] for r in compared.json()["results"]] == ["Very High", "High"]


def test_a_carried_report_whose_consent_was_withdrawn_neither_shows_nor_orders(
    client, tenant_a
) -> None:
    """The earlier application's consent rule holds in the SQL order as well as
    the row: a withdrawn earlier report sorts as if there were none."""
    from app.services import report_access

    withdrawn = add_link(tenant_a, name="Aaron Withdrawn", yukti_status="scored", pre=40.0,
                         provenance=_provenance(tenant_a), matched=True)
    earlier = _carry(tenant_a, withdrawn, "Highly Matching")
    better = add_link(tenant_a, name="Zed Better", yukti_status="scored", pre=90.0,
                      provenance=_provenance(tenant_a), matched=True)
    run(execute(
        "INSERT INTO assessment_consents (id, tenant_id, candidate_id, job_candidate_link_id, "
        "assessment_mode, consent_status, consented_at, consent_version, privacy_policy_version, "
        "terms_version, report_download, report_download_version) SELECT gen_random_uuid(), "
        "tenant_id, candidate_id, id, 'conversational', 'granted', now(), 'v1', 'v1', 'v1', :d, :v "
        "FROM job_candidate_links WHERE id = :el",
        {"el": str(earlier), "d": report_access.WITHDRAWN, "v": report_access.VIEWING_VERSION},
    ))
    page = _page(client, tenant_a)
    row = _row(page, withdrawn)
    assert (row["vhint_grade"], row["join_grade"], row["earlier_report"]) == (None, None, False)
    order = [r["link_id"] for r in page["results"]]
    # Not invited, by AI Match: the better resume first, the withdrawn report unread.
    assert order.index(str(better)) < order.index(str(withdrawn))


def test_a_version_five_report_gives_the_join_column(client, tenant_a) -> None:
    """Likely to join is read from the 5.0 report shape (`join_stay.join.grade`)."""
    link = add_link(tenant_a, name="Five", invited_days_ago=3, completed=True,
                    analysis=("Matching", "Low"))
    # Insert-only: a later version of the analysis, as Agent D writes one.
    run(execute(
        "INSERT INTO vhint_analyses (id, tenant_id, job_id, job_candidate_link_id, report_version, "
        " settings_version, overall_phrase, recommendation, content_json) SELECT gen_random_uuid(), "
        " tenant_id, job_id, job_candidate_link_id, '5.0', 2, overall_phrase, recommendation, "
        " CAST(:c AS jsonb) FROM vhint_analyses WHERE job_candidate_link_id = :l",
        {"l": str(link), "c": '{"overall": {"narrative": "Shipped."}, '
                              '"join_stay": {"join": {"grade": "Very High"}}}'},
    ))
    assert _row(_page(client, tenant_a), link)["join_grade"] == "Very High"


def test_a_report_waiting_for_credits_says_so_and_never_failed(client, tenant_a) -> None:
    """Build document section 11: the candidate is never stopped; only the report
    waits, and the list says so in the owner's words, never "Report failed"."""
    link = add_link(tenant_a, name="Waiting", invited_days_ago=12, completed=True)
    run(execute(
        "INSERT INTO report_credit_waits (id, tenant_id, job_candidate_link_id, job_id, job_level, "
        " credits_needed) SELECT gen_random_uuid(), tenant_id, id, job_id, 'Junior', 1 "
        "FROM job_candidate_links WHERE id = :l",
        {"l": str(link)},
    ))
    row = _row(_page(client, tenant_a), link)
    assert (row["progress_state"], row["progress"], row["has_report"]) == (
        "waiting_credits", "Assessment completed. Buy a plan to receive the report.", False
    )


def test_the_address_can_be_corrected_until_there_is_an_account(client, tenant_a) -> None:
    """Change document 2026-12-31, section 11. A delivered email offers the
    correction; once the address was corrected (from another job), the email
    can go again; an account on the record ends the correction."""
    link = add_link(tenant_a, name="Delivered", status="assessment_invited", invited_days_ago=2)

    def offered() -> tuple[bool, bool]:
        row = _row(_page(client, tenant_a), link)
        return row["can_correct_email"], row["can_send_again"]

    def change(statement: str, **params) -> None:
        run(execute(statement, params))

    holder = "(SELECT candidate_id FROM job_candidate_links WHERE id = :l)"
    on = str(link)
    assert offered() == (True, False)
    change(f"UPDATE candidates SET email = 'corrected@rk.invalid' WHERE id = {holder}", l=on)
    assert offered() == (True, True)
    user = str(uuid.uuid4())
    change(
        "INSERT INTO users (id, email, full_name, role, status) "
        "VALUES (CAST(:u AS uuid), :e, 'Signed Up', 'candidate', 'active')",
        u=user, e=f"{user[:8]}@rk.invalid",
    )
    change(f"UPDATE candidates SET user_id = CAST(:u AS uuid) WHERE id = {holder}", u=user, l=on)
    try:
        assert offered()[0] is False
    finally:
        change("DELETE FROM users WHERE id = CAST(:u AS uuid)", u=user)
