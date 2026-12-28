"""A candidate who withdrew leaves no trace of the assessment's result (W-96).

The sweep reads every GET route of the API as the company's owner, before and
after a result is written for a candidate who withdrew: nothing may change. A
new route that forgets `report_access` changes, and fails here by name.
"""
from __future__ import annotations

import json
import re
import uuid

import pytest

from app.main import app
from app.services import report_access
from app.services.calibration import CALIBRATION_DIVERGENCE_RAISED
from app.services.dashboard import SORT_KEYS
from app.services.hiring import gates
from app.services.intelligence_dictionary import METRICS
from app.services.rating import GRADES
from tests.job_access_world import (  # noqa: F401 -- fixtures, re-exported
    API,
    V2,
    World,
    caller,
    no_permission_cache,
    sql,
    world,
)
from tests.test_vhint_report_delivery import _session_report, consent, store

NOTE = "Owns a comparable production migration end to end."
#: Read by a candidate, the platform's own staff or nobody signed in, and the
#: second address of a router already read under `/api/v1`.
_NOT_THE_COMPANY = tuple(
    [f"{API}/{area}" for area in (
        "admin", "auth", "bd", "company-onboarding", "portal", "provider", "telemetry",
    )]
    + [f"{V2}/{area}" for area in (
        "bd", "companies", "emails", "jobs", "matching", "pipeline", "provider",
    )]
)
#: Seconds and signatures differ between two reads of the same thing.
_VOLATILE = re.compile(r'\d{4}-\d\d-\d\dT[\d:.]+(?:Z|[+-]\d\d:\d\d)?|X-Amz-[^"&]+')


def _sit(world: World) -> None:  # noqa: F811
    """The assessment is sat and nothing about it is written yet. A second
    applicant's resume ranks between this one's resume and assessment."""
    conversation, other = uuid.uuid4(), world.another_applicant()
    for link, score in ((world.link, 40), (other, 60)):
        sql(
            "UPDATE job_candidate_links SET yukti_status = 'scored', yukti_pre_score = :s "
            "WHERE id = :l", l=link, s=score,
        )
    sql(
        "INSERT INTO assessment_conversations (id, tenant_id, job_id, job_candidate_link_id, "
        " grade, status, mode, started_at, completed_at) VALUES (:i, :t, :j, :l, "
        " 'non_managerial', 'completed', 'conversational', now(), now())",
        i=conversation, t=world.tenant, j=world.job, l=world.link,
    )
    sql(
        "INSERT INTO proctoring_sessions (id, tenant_id, conversation_id, job_candidate_link_id, "
        " candidate_id, job_id, consented_at, started_at, outcome) "
        "VALUES (:c, :t, :c, :l, :cand, :j, now(), now(), 'completed')",
        c=conversation, t=world.tenant, l=world.link, cand=world.candidate, j=world.job,
    )


def _result(world: World, *, flagged: bool = False) -> None:  # noqa: F811
    """Everything the assessment writes, all of it better than the resume."""
    report = uuid.uuid4()
    sql(
        "INSERT INTO functional_skills_reports (id, tenant_id, job_id, job_candidate_link_id, "
        " grade, overall_summary, overall_score, must_have_failed, synthesized_at) VALUES "
        " (:r, :t, :j, :l, 'non_managerial', 'Tests carefully.', 95, false, now())",
        r=report, t=world.tenant, j=world.job, l=world.link,
    )
    sql(
        "INSERT INTO report_dimensions (id, tenant_id, report_id, category, name, score, "
        " remark, ordinal) VALUES (gen_random_uuid(), :t, :r, 'must_have', 'Python', 95, "
        " 'Shipped services.', 1)", t=world.tenant, r=report,
    )
    found = [{"gate": gates.G3, "passed": False, "blocking": False, "reasons": ["Partial."]}]
    sql(
        "INSERT INTO evaluations (id, tenant_id, job_id, link_id, aggregate_json, "
        " dimension_scores, gate_results_json, confidence) VALUES (gen_random_uuid(), :t, :j, :l, "
        " CAST(:a AS jsonb), '{}', CAST(:g AS jsonb), 'high')",
        t=world.tenant, j=world.job, l=world.link, g=json.dumps(found if flagged else []),
        a=json.dumps({"overall_grade": "Highly Matching", "why_this_candidate": NOTE}),
    )
    sql(
        "INSERT INTO proctoring_reports (id, tenant_id, proctoring_session_id, generated_at, "
        " report_content, report_version) SELECT gen_random_uuid(), tenant_id, id, now(), "
        " CAST(:c AS jsonb), '1.0' FROM proctoring_sessions WHERE job_candidate_link_id = :l",
        l=world.link, c=json.dumps(_session_report("The camera was on.").model_dump(
            mode="json", exclude={"generated_at"}
        )),
    )
    store(world)


def _paths(world: World) -> list[str]:  # noqa: F811
    known = {
        "link_id": world.link, "job_id": world.job, "candidate_id": world.candidate,
        "profile_id": world.profile,
    }
    found = []
    for path, methods in app.openapi()["paths"].items():
        if path.startswith(_NOT_THE_COMPANY) or "/me/links/" in path:
            continue
        names = re.findall(r"{(\w+)}", path)
        if "get" in methods and path.startswith("/api/v") and set(names) <= set(known):
            found.append(path.format(**known))
    # An order, a filter and a count each tell a grade as plainly as its word.
    found += [f"{API}/jobs/{world.job}/candidates?ai_match={grade}" for grade in GRADES]
    found.append(f"{API}/search?q=Candidate")
    found += [f"{API}/dashboard/candidates?sort={key}&direction=desc" for key in SORT_KEYS]
    found += [
        f"{API}/intelligence/metrics/{metric.id}" for metric in METRICS.values()
        if metric.relation in ("analyses", "parameters", "predictions", "people", "reached")
    ]
    return found


def _read(world: World, paths: list[str]) -> dict[str, tuple[int, str]]:  # noqa: F811
    answers = {}
    for path in paths:
        got = world.call("owner", "GET", path)
        answers[path] = (got.status_code, _VOLATILE.sub("*", got.text))
    return answers


def _choose(world: World, word: str) -> None:  # noqa: F811
    sql("UPDATE assessment_consents SET report_download = :w WHERE job_candidate_link_id = :l",
        w=word, l=world.link)


@pytest.mark.timeout(600)
def test_no_company_route_tells_the_result_of_somebody_who_withdrew(world: World) -> None:  # noqa: F811
    _sit(world)
    consent(world, "withdrawn")
    paths = _paths(world)
    before = _read(world, paths)
    _result(world)
    after = _read(world, paths)
    assert [path for path in paths if before[path] != after[path]] == []

    # The sweep can see a result: with the consent standing, these routes tell it.
    _choose(world, "consented")
    candidate = f"{API}/dashboard/jobs/{world.job}/candidates/{world.link}"
    # The Candidates list is not here: its AI Match is the resume check alone
    # (build document 2026-12-27, item 8), and its V-HINT grade needs an
    # Analysis this world does not write.
    tells = [
        f"{API}/dashboard/candidates", f"{candidate}/profile",
        f"{API}/intelligence/metrics/vhint_overall_result",
        f"{V2}/proctoring/links/{world.link}/report",
        f"{V2}/vhint/links/{world.link}", f"{V2}/vhint/jobs/{world.job}/analyses",
        f"{V2}/assessments/reports/links/{world.link}",
    ]
    shared = _read(world, tells)
    assert [path for path in tells if shared[path] == after[path]] == []


def test_the_rows_fall_back_to_the_resume_and_say_why(world: World) -> None:  # noqa: F811
    _sit(world)
    _result(world)
    consent(world, "withdrawn")
    ranked = world.call("owner", "GET", f"{API}/jobs/{world.job}/candidates").json()
    names = [row["link_id"] for row in ranked["results"]]
    assert names.index(str(world.link)) == 1  # below the better resume
    row = ranked["results"][1]
    assert (row["ai_match_label"], row["vhint_grade"], row["join_grade"], row["has_report"]) == (
        "Not Matching", None, None, False
    )
    [cells] = [
        row for row in world.call("owner", "GET", f"{API}/dashboard/candidates").json()["rows"]
        if row["link_id"] == str(world.link)
    ]
    assert cells["ranking_label"] == cells["ai_match_label"] == "Not Matching"
    assert (cells["confidence"], cells["profile"]) == (None, None)
    assert cells["note"] == cells["profile_pending_reason"] == report_access.REPORT_NOT_SHARED


def test_an_open_finding_still_holds_the_stage_and_is_not_named(world: World) -> None:  # noqa: F811
    """Withdrawing must not clear an integrity lock, nor show what it is."""
    from app.api.dashboard import STAGE_DISABLED_NOT_SHARED

    _sit(world)
    _result(world, flagged=True)
    consent(world, "withdrawn")
    world.assign("recruiter", "recruiter")
    path = f"{API}/dashboard/jobs/{world.job}/candidates/{world.link}/stage"
    seen = world.call("recruiter", "GET", path).json()
    assert (seen["can_move"], seen["under_integrity_review"], seen["disabled_reason"]) == (
        False, False, STAGE_DISABLED_NOT_SHARED
    )
    assert world.call("hr_head", "GET", path).json()["under_integrity_review"] is True
    refused = world.call("owner", "POST", path, json={"status": "hold"})
    assert (refused.status_code, refused.json()["detail"]) == (403, STAGE_DISABLED_NOT_SHARED)
    # The Candidates table moves a stage by its own route, and is held the same.
    table = world.call(
        "owner", "POST", f"{API}/pipeline/applications/{world.link}/change-status", json={"status": "hold"}
    )
    assert (table.status_code, table.json()["detail"]) == (403, STAGE_DISABLED_NOT_SHARED)


@pytest.mark.parametrize("flagged", [True, False])
@pytest.mark.parametrize("given", [True, False])
def test_the_hold_follows_the_finding_never_the_consent(  # noqa: F811
    world: World, flagged: bool, given: bool
) -> None:
    """A finding holds the stage with or without the consent; no finding, no hold."""
    from app.api.dashboard import STAGE_DISABLED_NOT_SHARED, STAGE_DISABLED_UNDER_REVIEW

    _sit(world)
    _result(world, flagged=flagged)
    if not given:
        consent(world, "withdrawn")
    seen = world.call(
        "owner", "GET", f"{API}/dashboard/jobs/{world.job}/candidates/{world.link}/stage"
    ).json()
    held = STAGE_DISABLED_UNDER_REVIEW if given else STAGE_DISABLED_NOT_SHARED
    assert (seen["can_move"], seen["disabled_reason"]) == (
        (False, held) if flagged else (True, None)
    )
    joined = world.call(
        "owner", "POST", f"{API}/intelligence/applications/{world.link}/offer",
        json={"event": "joined", "on": "2026-12-01"},
    )
    if flagged:
        assert (joined.status_code, joined.json()["detail"]) == (403, held)
    else:
        assert joined.status_code != 403


def test_a_team_review_copies_no_grade_after_a_withdrawal(world: World) -> None:  # noqa: F811
    """A calibration record and its audit row both hold the grade."""
    copies = (
        "SELECT (SELECT count(*) FROM calibration_records WHERE job_id = :j) AS records, "
        "(SELECT count(*) FROM audit_log WHERE job_id = :j AND action = :a) AS audited"
    )
    of = {"j": world.job, "a": CALIBRATION_DIVERGENCE_RAISED}
    review = f"{API}/dashboard/jobs/{world.job}/candidates/{world.link}/team-review"
    body = {"verdict": "reject", "remarks": "Not strong enough on the case."}
    _sit(world)
    _result(world)
    consent(world, "withdrawn")
    assert world.call("owner", "PUT", review, json=body).status_code == 200
    assert dict(sql(copies, **of)[0]) == {"records": 0, "audited": 0}

    _choose(world, "consented")
    assert world.call("owner", "PUT", review, json=body).status_code == 200
    assert dict(sql(copies, **of)[0]) == {"records": 1, "audited": 1}


@pytest.mark.parametrize("word", [None, "consented", "declined", "withdrawn"])
def test_the_tables_and_the_page_make_the_same_decision(world: World, word: str | None) -> None:  # noqa: F811
    """`MAY_READ_SQL` is `sharing().read`, for every row that can be stored."""
    for version in (None, 1, 2, 3):
        for request in (None, "pending", "accepted", "declined"):
            [row] = sql(
                "WITH consent AS (SELECT CAST(:w AS text) AS report_download, "
                " CAST(:v AS int) AS report_download_version, "
                " CAST(:r AS text) AS access_request_status) "
                f"SELECT consent.*, {report_access.MAY_READ_SQL} AS open FROM consent",
                w=word, v=version, r=request,
            )
            assert row["open"] is (report_access.row_sharing(row).read is None), row
