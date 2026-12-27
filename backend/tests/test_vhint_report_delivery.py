"""Reading and downloading the V-HINT report through the real routes and the
real database (register W-93 to W-96, checklist D10, D11, D13, D15, D16).

The file's own layout is in `test_vhint_pdf.py`; the conversion of an earlier
report is in `test_vhint_earlier_reports.py`.
"""
from __future__ import annotations

import asyncio
import importlib.util
import io
import json
import re
import typing
import uuid
from datetime import datetime, timedelta, timezone
from urllib.parse import unquote

import pytest
from pydantic import BaseModel
from pypdf import PdfReader

from app.schemas.proctoring import ProctoringReportOut, ProctoringStateOut
from app.schemas.vhint_report import VHintReport, VHintReportOut
from app.services import assessment_video_access as video_access
from app.services import audit, bgv_workflow, report_access
from app.services.proctoring import phrasing
from app.services.vhint import gate, generation, reading, spec
from app.workers import schedule, tasks
from app.workers.runtime import TaskContext
from tests.job_access_world import (  # noqa: F401 -- fixtures, re-exported
    API,
    V2,
    World,
    caller,
    execute,
    no_permission_cache,
    sql,
    world,
)
from tests.removal_sweep import BACKEND, sweep
from tests.vhint_report_fixture import payload

NOTHING_YET = "There is no V-HINT Analysis yet."


def url(world: World, suffix: str = "") -> str:  # noqa: F811
    return f"{V2}/vhint/links/{world.link}{suffix}"


def store(world: World, **changes) -> dict:  # noqa: F811
    """A version 4.0 analysis exactly as the engine writes it: background
    verification is left empty, because it is read live."""
    content = payload(4) | {
        "background": {"status": "Read from the live record.", "employers": []}
    } | changes
    sql(
        "INSERT INTO vhint_analyses (id, tenant_id, job_id, job_candidate_link_id, "
        " report_version, settings_version, overall_phrase, recommendation, content_json, "
        " source_report_id) VALUES (gen_random_uuid(), :t, :j, :l, '4.0', 1, 'Matching', "
        " 'Proceed', CAST(:c AS jsonb), (SELECT id FROM functional_skills_reports "
        " WHERE job_candidate_link_id = :l))",
        t=world.tenant, j=world.job, l=world.link, c=json.dumps(content),
    )
    return content


def consent(world: World, word: str, *, mode: str = "conversational", version: int = 2) -> None:  # noqa: F811
    sql(
        "INSERT INTO assessment_consents (id, tenant_id, candidate_id, job_candidate_link_id, "
        " assessment_mode, consent_status, consented_at, consent_version, "
        " privacy_policy_version, terms_version, report_download, report_download_version, "
        " report_download_digest) VALUES (gen_random_uuid(), :t, :c, :l, :m, 'granted', now(), "
        " 'v1', 'v1', 'v1', :w, :v, 'd')",
        t=world.tenant, c=world.candidate, l=world.link, m=mode, w=word, v=version,
    )


def employers(world: World) -> None:  # noqa: F811
    """Three previous employers: one answered, one asked, one never asked."""
    run = uuid.uuid4()
    sql(
        "INSERT INTO bgv_runs (id, tenant_id, job_candidate_link_id, job_id, candidate_id, "
        " day0_at, window_ends_at) VALUES (:r, :t, :l, :j, :c, now(), now() + interval '7 days')",
        r=run, t=world.tenant, l=world.link, j=world.job, c=world.candidate,
    )
    answers = {
        "employment_period_accurate": True, "job_title_accurate": True,
        "compensation_accurate": False, "education_verified_at_onboarding": True,
        "address_verified_at_onboarding": False,
    }
    for name, start, end, asked, said in (
        ("Newest Ltd", "2024-01-01", "2025-06-01", True, answers),
        ("Middle Ltd", "2021-02-01", "2023-12-01", True, None),
        ("Oldest Ltd", "2018-03-01", "2021-01-01", False, None),
    ):
        job = uuid.uuid4()
        sql(
            "INSERT INTO candidate_employments (id, candidate_id, employer_name, designation, "
            " started_on, ended_on, hr_name, hr_email) VALUES (:i, :c, :n, 'Engineer', "
            " CAST(CAST(:s AS text) AS date), CAST(CAST(:e AS text) AS date), 'HR', 'hr@example.com')",
            i=job, c=world.candidate, n=name, s=start, e=end,
        )
        if asked:
            sql(
                "INSERT INTO bgv_verifications (id, tenant_id, candidate_id, "
                " candidate_employment_id, bgv_run_id, status, created_at, responded_at, "
                " form_answers_json) VALUES (gen_random_uuid(), :t, :c, :e, :r, 'pending', now(), "
                " CASE WHEN CAST(:a AS text) IS NULL THEN NULL ELSE now() END, CAST(:a AS jsonb))",
                t=world.tenant, c=world.candidate, e=job, r=run,
                a=json.dumps(said) if said else None,
            )


def graded(world: World, *, days_ago: int, mode: str = "conversational", score: int = 82) -> None:  # noqa: F811
    """A finished and graded assessment with no V-HINT Analysis."""
    report = uuid.uuid4()
    sql(
        "INSERT INTO assessment_conversations (id, tenant_id, job_id, job_candidate_link_id, "
        " grade, status, mode, started_at, completed_at) VALUES (gen_random_uuid(), :t, :j, :l, "
        " 'non_managerial', 'completed', :m, now(), now())",
        t=world.tenant, j=world.job, l=world.link, m=mode,
    )
    sql(
        "INSERT INTO functional_skills_reports (id, tenant_id, job_id, job_candidate_link_id, "
        " grade, overall_summary, overall_score, must_have_failed, synthesized_at) VALUES "
        " (:r, :t, :j, :l, 'non_managerial', 'Tests carefully.', :s, false, "
        " now() - make_interval(days => :d))",
        r=report, t=world.tenant, j=world.job, l=world.link, s=score, d=days_ago,
    )
    sql(
        "INSERT INTO report_dimensions (id, tenant_id, report_id, category, name, score, "
        " remark, ordinal) VALUES (gen_random_uuid(), :t, :r, 'must_have', 'Python', :s, "
        " 'Shipped services.', 1)",
        t=world.tenant, r=report, s=score,
    )


# ── One shape, words only ────────────────────────────────────────────────────


def _numbers(model: type[BaseModel], path: str = "") -> set[str]:
    """Every field of the contract that can hold a number."""
    found: set[str] = set()
    for name, info in model.model_fields.items():
        pending, here = [info.annotation], f"{path}.{name}".lstrip(".")
        while pending:
            kind = pending.pop()
            if isinstance(kind, type) and issubclass(kind, BaseModel):
                found |= _numbers(kind, here)
            elif kind in (int, float):
                found.add(here)
            pending += typing.get_args(kind)
    return found


def test_the_position_of_a_question_is_the_only_number_in_the_contract() -> None:
    assert _numbers(VHintReportOut) == {"transcript.sections.items.number"}


def test_a_stored_report_reads_back_whole(world: World) -> None:  # noqa: F811
    content = store(world)
    answer = world.call("owner", "GET", url(world))
    assert answer.status_code == 200, answer.text
    body = answer.json()
    assert body["report_version"] == "4.0" and body["from_earlier_assessment"] is False
    assert {k: v for k, v in body.items() if k in content and k != "background"} == {
        k: v for k, v in content.items() if k != "background"
    }
    assert body["job_id"] == str(world.job)
    assert (body["decision"], body["can_decide"]) == (None, True)
    listed = world.call("owner", "GET", f"{V2}/vhint/jobs/{world.job}/analyses").json()
    assert [row["grades"] for row in listed] == [
        dict(zip("ABCD", ("Matching", "Highly Matching", "Partly Matching", "Matching")))
    ]


def test_the_list_shows_one_row_per_application_from_its_newest_analysis(world: World) -> None:  # noqa: F811
    """The newest settings version wins in SQL; the older one is never read."""
    store(world)
    newer = payload(4)
    newer["parameters"][0]["grade"] = "Not Matching"
    sql(
        "INSERT INTO vhint_analyses (id, tenant_id, job_id, job_candidate_link_id, "
        " report_version, settings_version, overall_phrase, recommendation, content_json) "
        " VALUES (gen_random_uuid(), :t, :j, :l, '4.0', 2, 'Partly Matching', 'Hold', "
        " CAST(:c AS jsonb))",
        t=world.tenant, j=world.job, l=world.link, c=json.dumps(newer),
    )
    listed = world.call("owner", "GET", f"{V2}/vhint/jobs/{world.job}/analyses").json()
    assert [(row["link_id"], row["phrase"], row["grades"]["A"]) for row in listed] == [
        (str(world.link), "Partly Matching", "Not Matching")
    ]


def test_a_report_nobody_declared_a_field_for_is_refused(world: World) -> None:  # noqa: F811
    """The number ban at the door: an undeclared key fails, it is not passed on."""
    content = payload(2)
    content["overall"]["score"] = 82
    store(world, overall=content["overall"])
    with pytest.raises(ValueError, match="score"):
        world.call("owner", "GET", url(world))


def _marked(kind: object, path: str) -> object:
    """A value of the contract whose every word is the path of its own key."""
    if isinstance(kind, type) and issubclass(kind, BaseModel):
        return {
            name: _marked(info.annotation, f"{path}.{name}".lstrip("."))
            for name, info in kind.model_fields.items()
        }
    if typing.get_origin(kind) is list:
        return [_marked(typing.get_args(kind)[0], path)]
    models = [part for part in typing.get_args(kind) if isinstance(part, type)
              and issubclass(part, BaseModel)]
    return _marked(models[0], path) if models else path


def _leaves(value: object) -> set[str]:
    if isinstance(value, dict):
        return set().union(*(_leaves(part) for part in value.values()))
    if isinstance(value, list):
        return set().union(*(_leaves(part) for part in value))
    return {str(value)}


#: Every key of the report a reader without `view_detailed_analysis` must not
#: receive. A key in neither this list nor `reading._WITHOUT_DETAIL` fails the
#: test below until somebody decides.
CLOSED_WITHOUT_DETAIL = {
    "overall.strengths", "overall.gaps", "overall.focus",
    "parameters.coverage", "parameters.aligned", "parameters.partial", "parameters.gaps",
    "parameters.contradictions", "parameters.assumptions", "parameters.probes",
    "parameters.groups.remarks", "parameters.groups.lines.finding",
    "parameters.groups.lines.evidence.source", "parameters.groups.lines.evidence.status",
    "parameters.groups.lines.evidence.text",
    *(f"{part}.{key}" for part in ("joining", "stay")
      for key in ("signals.label", "signals.reading", "unknowns", "probes")),
    "proctoring.events.at", "proctoring.events.label", "proctoring.events.detail",
    "transcript.note", "transcript.sections.key", "transcript.sections.label",
    *(f"transcript.sections.items.{key}" for key in (
        "number", "kind", "case_title", "situation", "question", "code.language", "code.text",
        "answer", "answer_code.language", "answer_code.text", "result", "correct_answer",
        "explanation", "extra_question", "extra_answer", "grade_word", "reason",
    )),
}


def test_every_key_of_the_report_is_decided_for_a_reader_without_the_detail(monkeypatch) -> None:
    whole = _marked(VHintReport, "")
    monkeypatch.setattr(reading, "_STATED_FACTS", {"candidate.facts.label"})
    shown = _leaves(reading.without_detail(whole)) & _leaves(whole)
    decided: set[str] = set()

    def walk(allowed: object, path: str) -> None:
        if isinstance(allowed, dict):
            for key, part in allowed.items():
                walk(part, f"{path}.{key}".lstrip("."))
        elif allowed is True:
            decided.add(path)

    walk(reading._WITHOUT_DETAIL, "")
    open_whole = {"header", "job", "scale", "overall.radar", "parameters.chart",
                  "proctoring.checks", "background"}
    assert {key for key in decided if key not in shown} == open_whole
    assert _leaves(whole) - shown == CLOSED_WITHOUT_DETAIL
    # A section opened whole is spelled out too, so a key added to one is seen.
    assert {key for key in shown if key.rpartition(".")[0] in open_whole} == {
        *(f"header.{k}" for k in ("title", "subtitle", "company", "legal_name", "confidentiality",
                                  "report_date", "candidate_reference", "job_reference")),
        *(f"job.{k}" for k in ("employer", "title", "grade_level", "location", "reporting_line",
                               "compensation", "joining_requirement")),
        "scale.grade", "scale.meaning", "overall.radar.key", "overall.radar.label",
        "overall.radar.grade", "parameters.chart.label", "parameters.chart.grade",
        "proctoring.checks.label", "proctoring.checks.status", "background.status",
    }


def test_a_key_nobody_decided_is_emptied() -> None:
    extended = payload(1)
    extended["overall"]["new_note"] = "SECRET"
    extended["new_section"] = {"text": "SECRET", "rows": ["SECRET"]}
    assert "SECRET" not in json.dumps(reading.without_detail(extended))


def test_without_the_detail_the_answers_and_findings_stay_closed(world: World) -> None:  # noqa: F811
    content = payload(4)
    content["candidate"]["facts"] += [
        {"label": "Resume review", "value": "Matches on Python."},
        {"label": "Notice period", "value": "60 days"},
    ]
    content = store(world, candidate=content["candidate"])
    world.assign("hiring_manager", "hiring_manager", view_detailed_analysis=False)
    body = world.call("hiring_manager", "GET", url(world)).json()
    # Every section and every skill keeps its match word.
    assert [
        [p["grade"], [[g["grade"], [(line["name"], line["grade"]) for line in g["lines"]]]
                      for g in p["groups"]]] for p in body["parameters"]
    ] == [
        [p["grade"], [[g["grade"], [(line["name"], line["grade"]) for line in g["lines"]]]
                      for g in p["groups"]]] for p in content["parameters"]
    ]
    assert body["overall"]["narrative"] == content["overall"]["narrative"]
    assert body["transcript"] == {"note": reading.DETAIL_WITHHELD, "sections": []}
    assert "Notice period" in {fact["label"] for fact in body["candidate"]["facts"]}
    shown = json.dumps(body)
    for closed in (
        content["transcript"]["sections"][0]["items"][0]["question"],
        content["parameters"][0]["groups"][0]["lines"][0]["finding"],
        content["parameters"][0]["probes"][0], content["overall"]["focus"][0],
        "Matches on Python.",
    ):
        assert closed not in shown


# ── Reading the answers is on the record ─────────────────────────────────────


def _transcript_reads(world: World) -> list[tuple]:  # noqa: F811
    return [
        (row["actor_user_id"], row["application_id"], row["candidate_id"], row["job_id"])
        for row in world.audit(audit.ASSESSMENT_TRANSCRIPT_VIEWED)
    ]


def test_every_way_the_answers_are_handed_over_is_audited_once(world: World) -> None:  # noqa: F811
    store(world)
    consent(world, "consented")
    row = (world.people["owner"], world.link, world.candidate, world.job)
    said = {"decision": "Hold", "reason": "Waiting for the panel."}
    for at, (method, suffix, body) in enumerate((
        ("GET", "", None), ("GET", "/pdf", None), ("POST", "/manager-decision", said),
    ), start=1):
        assert world.status("owner", method, url(world, suffix), json=body) == 200
        assert _transcript_reads(world) == [row] * at, suffix


def test_no_read_is_recorded_when_no_answer_was_handed_over(world: World, monkeypatch) -> None:  # noqa: F811
    from app.services.vhint import pdf

    store(world)
    consent(world, "consented")
    assert world.status("owner", "GET", url(world, "/state")) == 200
    world.assign("hiring_manager", "hiring_manager", view_detailed_analysis=False,
                 download_reports=True)
    for suffix in ("", "/pdf"):
        assert world.status("hiring_manager", "GET", url(world, suffix)) == 200

    def broken(_report: object) -> bytes:
        raise RuntimeError("the file could not be written")

    monkeypatch.setattr(pdf, "render", broken)
    with pytest.raises(RuntimeError):
        world.call("owner", "GET", url(world, "/pdf"))
    sql("UPDATE assessment_consents SET report_download = 'withdrawn' "
        "WHERE job_candidate_link_id = :l", l=world.link)
    assert world.status("owner", "GET", url(world)) == 403
    assert _transcript_reads(world) == []


# ── Background verification ──────────────────────────────────────────────────


def _reviewed(world: World, status: str) -> None:  # noqa: F811
    sql(
        "UPDATE bgv_verifications SET status = :s, form_submitted_at = now() "
        "WHERE candidate_id = :c AND responded_at IS NOT NULL", s=status, c=world.candidate,
    )


def test_every_previous_employer_is_a_row_and_only_a_confirmed_answer_verifies(world: World) -> None:  # noqa: F811
    store(world)
    employers(world)
    _reviewed(world, "verified")
    background = world.call("owner", "GET", url(world)).json()["background"]
    assert [row["employer"] for row in background["employers"]] == [
        "Newest Ltd", "Middle Ltd", "Oldest Ltd",
    ]
    answered, asked, never = background["employers"]
    assert answered == {
        "employer": "Newest Ltd", "response": "Employer confirmed",
        "period": "Jan 2024 to Jun 2025 (Verified)", "title": "Engineer (Verified)",
        "compensation": "Not confirmed", "education": "Yes",
        "address": "Not reported", "identity": "Not reported",
    }
    assert (asked["response"], asked["education"], asked["address"]) == (
        "Awaiting response", "Pending", "Pending"
    )
    assert never["response"] == "Not initiated"
    assert "Verified" not in json.dumps([asked, never])
    # Reading a verification finding is on the record.
    assert len(world.audit(bgv_workflow.AUDIT_FINDINGS_READ)) == 1
    # That form was sent back before it asked about an identity proof.
    sql(
        "UPDATE bgv_verifications SET form_answers_json = form_answers_json || "
        " '{\"identity_verified_at_onboarding\": true}' "
        "WHERE candidate_id = :c AND responded_at IS NOT NULL", c=world.candidate,
    )
    newer = world.call("owner", "GET", url(world)).json()["background"]["employers"][0]
    assert newer == {**answered, "identity": "Yes"}


@pytest.mark.parametrize(
    ("status", "response", "item"),
    [("pending", "Response received", "Response received"),
     ("not_verified", "Differs", "Not verified")],
)
def test_a_reply_nobody_confirmed_verifies_nothing(
    world: World, status: str, response: str, item: str  # noqa: F811
) -> None:
    """The employer said yes to every item; a person has not agreed, or did not."""
    store(world)
    consent(world, "consented")
    employers(world)
    if status != "pending":
        _reviewed(world, status)
    row = world.call("owner", "GET", url(world)).json()["background"]["employers"][0]
    assert row == {
        "employer": "Newest Ltd", "response": response,
        "period": f"Jan 2024 to Jun 2025 ({item})", "title": f"Engineer ({item})",
        "compensation": item, "education": item, "address": item, "identity": "Not reported",
    }
    # The verification section beside the report says the same word.
    section = world.call("owner", "GET", f"{V2}/report-access/links/{world.link}").json()["bgv"]
    assert section["employers"][0]["status"] == response


def test_a_reader_without_the_findings_is_told_so_and_sees_none(world: World) -> None:  # noqa: F811
    store(world)
    employers(world)
    world.assign("hiring_manager", "hiring_manager", view_bgv_findings=False)
    answer = world.call("hiring_manager", "GET", url(world))
    assert answer.json()["background"] == {"status": reading.BGV_WITHHELD, "employers": []}
    assert "Newest Ltd" not in answer.text


# ── Proctoring ───────────────────────────────────────────────────────────────


def _session_report(camera: str) -> ProctoringReportOut:
    clear = [phrasing.NO_ISSUES]
    return ProctoringReportOut(
        candidate="Asha", assessment="Role", date_line="1 December 2026", outcome="Completed.",
        summary="One moment was noted.",
        findings={"screen_browser": clear, "camera": [camera], "audio": clear,
                  "answer_patterns": clear},
        activity_log=[{"time": "10:14", "what_happened": "Second person seen",
                       "how_long": "A few seconds", "what_the_system_did": "Showed a warning."}],
        closing="Watch the moment before you decide.", monitoring_was_incomplete=False,
        generated_at=datetime.now(timezone.utc),
    )


def test_a_concern_is_shown_with_its_moment() -> None:
    ready = ProctoringStateOut(state="ready")
    said = reading.proctoring_words(_session_report("A second person was seen."), ready)
    assert said["status"] == "Flagged for review"
    assert {"label": "Camera", "status": "A second person was seen."} in said["checks"]
    assert said["events"] == [{
        "at": "10:14", "label": "Second person seen",
        "detail": "A few seconds. Showed a warning.",
    }]
    assert said["review_note"] == "Watch the moment before you decide."
    # The second is what reports stored before 2026-12-23 say.
    for line in (phrasing.NO_ISSUES, "No issues detected."):
        clear = reading.proctoring_words(_session_report(line), ready)
        assert (clear["status"], clear["review_note"]) == ("No flags observed", None)


def test_no_proctoring_report_is_said_and_not_read_as_clean() -> None:
    said = reading.proctoring_words(None, ProctoringStateOut(state="no_session"))
    assert (said["status"], said["summary"]) == ("Not captured", reading.NOT_MONITORED)


def test_a_flagged_session_still_opens_and_downloads(world: World) -> None:  # noqa: F811
    """D10, D13: the concern is on the page and closes nothing."""
    content = store(world)
    assert content["proctoring"]["status"] == "Flagged for review"
    consent(world, "consented")
    assert world.call("owner", "GET", url(world)).json()["proctoring"] == content["proctoring"]
    assert world.status("owner", "GET", url(world, "/pdf")) == 200


# ── Where the report stands ──────────────────────────────────────────────────


def _state(world: World) -> dict:  # noqa: F811
    answer = world.call("owner", "GET", url(world, "/state"))
    assert answer.status_code == 200, answer.text
    return answer.json()


def _conversation(world: World, **columns: str) -> None:  # noqa: F811
    values = {"grade": "'non_managerial'", "status": "'in_progress'", "started_at": "now()"} | columns
    sql("DELETE FROM assessment_conversations WHERE job_candidate_link_id = :l", l=world.link)
    sql(
        "INSERT INTO assessment_conversations (id, tenant_id, job_id, job_candidate_link_id, "
        f" {', '.join(values)}) VALUES (gen_random_uuid(), :t, :j, :l, {', '.join(values.values())})",
        t=world.tenant, j=world.job, l=world.link,
    )


def test_the_state_says_what_the_report_waits_for(world: World) -> None:  # noqa: F811
    assert _state(world) == {
        "state": "waiting", "message": NOTHING_YET, "waiting_for": [reading.WAIT_START]
    }
    _conversation(world)
    assert _state(world)["waiting_for"] == [reading.WAIT_FINISH]
    _conversation(world, status="'terminated'")
    assert _state(world)["waiting_for"] == [reading.WAIT_STOPPED]
    _conversation(world, status="'completed'", completed_at="now()")
    assert _state(world) == {
        "state": "being_written", "message": reading.REVIEWING_MESSAGE, "waiting_for": []
    }
    missing = world.call("owner", "GET", url(world))
    assert (missing.status_code, missing.json()["detail"]) == (404, reading.REVIEWING_MESSAGE)
    store(world)
    assert _state(world) == {
        "state": "ready", "message": reading.READY_MESSAGE, "waiting_for": []
    }


def _row(world: World) -> tuple:  # noqa: F811
    [found] = world.call("owner", "GET", f"{API}/jobs/{world.job}/candidates").json()["results"]
    return found["has_report"], found["vhint_report_status"], found["vhint_report_detail"]


def _dashboard_word(world: World) -> str:  # noqa: F811
    answer = world.call("owner", "GET", f"{API}/dashboard/candidates")
    assert answer.status_code == 200, answer.text
    return next(
        row["vhint_report_status"] for row in answer.json()["rows"]
        if row["link_id"] == str(world.link)
    )


def _analysis_run(world: World, state: str) -> None:  # noqa: F811
    sql(
        "INSERT INTO background_jobs (id, tenant_id, kind, route, state, resource_type, "
        " resource_id) VALUES (gen_random_uuid(), :t, :k, 'lambda', :s, 'job_candidate_link', :l)",
        t=world.tenant, k=gate.TASK, s=state, l=str(world.link),
    )


def _monitored(world: World) -> None:  # noqa: F811
    sql(
        "INSERT INTO proctoring_sessions (id, tenant_id, conversation_id, job_candidate_link_id, "
        " candidate_id, job_id, consented_at, ended_at, outcome) SELECT gen_random_uuid(), "
        " tenant_id, id, job_candidate_link_id, :c, job_id, now(), now(), 'completed' "
        " FROM assessment_conversations WHERE job_candidate_link_id = :l",
        c=world.candidate, l=world.link,
    )


@pytest.mark.parametrize("mode, days_ago, stored, opens", [
    ("paper", 0, False, False),
    ("paper", 0, True, True),
    ("paper", 40, False, False),
    ("conversational", 0, False, False),
    ("conversational", 40, False, True),
    ("video_interview", 40, False, True),
])
def test_a_row_offers_the_report_exactly_when_the_route_opens_it(
    world: World, mode, days_ago, stored, opens  # noqa: F811
) -> None:
    graded(world, days_ago=days_ago, mode=mode)
    if stored:
        store(world)
    consent(world, "consented")
    assert (world.status("owner", "GET", url(world)) == 200) is opens
    assert (_state(world)["state"] == "ready") is opens
    assert _row(world)[0] is opens
    assert (_dashboard_word(world) == "Available") is opens


def test_a_paper_ended_by_monitoring_counts_as_finished(world: World) -> None:  # noqa: F811
    _conversation(world, mode="'paper'", status="'terminated'", submit_reason="'session_ended'")
    assert _row(world) == (
        False, "Processing", "The assessment is finished. The V-HINT Analysis is being written."
    )
    assert _dashboard_word(world) == "Processing"


def _listed(world: World) -> list[tuple]:  # noqa: F811
    answer = world.call("owner", "GET", f"{V2}/vhint/jobs/{world.job}/analyses")
    assert answer.status_code == 200, answer.text
    return [(row["status"], row["detail"], row["grades"]) for row in answer.json()]


def test_the_job_list_says_an_analysis_is_being_written_as_the_table_does(world: World) -> None:  # noqa: F811
    assert _listed(world) == []
    _conversation(world)
    assert _listed(world) == []
    sql("DELETE FROM assessment_conversations WHERE job_candidate_link_id = :l", l=world.link)
    graded(world, days_ago=0, mode="paper")
    consent(world, "consented")
    assert _listed(world) == [_row(world)[1:] + (None,)] == [
        ("Processing", video_access.VHINT_STATUS_DETAIL["Processing"], None)
    ]
    for _ in range(gate.MAX_FAILURES):
        _analysis_run(world, "failed")
    assert _listed(world) == [("Not available", gate.WRITING_FAILED, None)]
    store(world)
    [(word, detail, grades)] = _listed(world)
    assert (word, detail, grades["A"]) == ("Available", None, "Matching")


@pytest.mark.parametrize("days_ago, failures", [(0, gate.MAX_FAILURES), (8, 0)])
def test_a_report_nothing_orders_any_more_says_what_the_company_can_do(
    world: World, days_ago, failures  # noqa: F811
) -> None:
    graded(world, days_ago=days_ago, mode="paper")
    consent(world, "consented")
    for _ in range(failures):
        _analysis_run(world, "failed")
    assert _state(world) == {
        "state": "failed", "message": gate.WRITING_FAILED, "waiting_for": []
    }
    missing = world.call("owner", "GET", url(world))
    assert (missing.status_code, missing.json()["detail"]) == (404, gate.WRITING_FAILED)
    assert _row(world) == (False, "Not available", gate.WRITING_FAILED)
    assert _dashboard_word(world) == "Not available"
    # A person ordered it again, as the sentence says.
    _analysis_run(world, "queued")
    assert _state(world)["message"] == reading.WRITING_MESSAGE
    assert _row(world)[1] == "Processing"


@pytest.mark.parametrize("monitored, days_ago, state, message", [
    (False, 0, "being_written", reading.WRITING_MESSAGE),
    (True, 0, "being_written", reading.SESSION_MESSAGE),
    (True, 8, "failed", gate.PROCTORING_FAILED),
])
def test_only_a_monitored_session_waits_for_its_record(
    world: World, monitored, days_ago, state, message  # noqa: F811
) -> None:
    graded(world, days_ago=days_ago, mode="paper")
    if monitored:
        _monitored(world)
    found = _state(world)
    assert (found["state"], found["message"]) == (state, message)
    assert world.status("owner", "GET", url(world)) == 404


def test_the_first_failed_analysis_is_ordered_once_more_the_same_day(
    world: World, monkeypatch  # noqa: F811
) -> None:
    async def fails(*_args):
        raise generation.VHintGenerationFailed("no draft met the rules")

    monkeypatch.setattr(generation, "generate", fails)
    graded(world, days_ago=0, mode="paper")

    def run() -> list:
        schedule.clear_recorded()
        for attempt in (1, 2):
            ctx = TaskContext(run_id="", name=gate.TASK, attempt=attempt, max_attempts=2)
            with pytest.raises(generation.VHintGenerationFailed):
                tasks.generate_vhint_analysis(ctx, str(world.link))
        return [(row.task, row.at) for row in schedule.recorded()]

    [(task, at)] = run()
    assert task == "pickready.release_held_assessments"
    assert at > datetime.now(timezone.utc) + timedelta(minutes=25)
    _analysis_run(world, "failed")
    assert run() == [], "a later failure waits for the nightly sweep"


def test_the_company_can_see_the_runs_the_sweep_ordered(world: World) -> None:  # noqa: F811
    """The failures are counted in the reader's own session, so a run ordered by
    a sweep carries its company."""
    graded(world, days_ago=0, mode="paper")
    tasks.release_held_assessments(str(world.tenant))
    [run] = sql(
        "SELECT tenant_id FROM background_jobs WHERE kind = :k AND resource_id = :l",
        k=gate.TASK, l=str(world.link),
    )
    assert run["tenant_id"] == world.tenant


# ── Earlier reports through the same route ───────────────────────────────────


def test_an_assessment_from_before_the_analysis_opens_in_the_same_shape(world: World) -> None:  # noqa: F811
    graded(world, days_ago=40)
    assert _state(world)["state"] == "ready"
    answer = world.call("owner", "GET", url(world))
    assert answer.status_code == 200, answer.text
    body = answer.json()
    assert body["from_earlier_assessment"] is True
    assert (body["overall"]["grade"], body["overall"]["narrative"]) == ("Matching", "Tests carefully.")
    assert [p["grade"] for p in body["parameters"]] == ["Matching"] + ["Not assessed"] * 3
    assert body["joining"]["likelihood"] == body["stay"]["likelihood"] == "Not assessed"
    # A decision is recorded against an analysis, and there is none.
    assert body["can_decide"] is False
    consent(world, "consented")
    assert world.status("owner", "GET", url(world, "/pdf")) == 200


def test_an_earlier_report_and_a_new_one_carry_the_same_header(world: World) -> None:  # noqa: F811
    """The owner's header on the page and on every sheet of the file, even for
    a report stored with other words."""
    consent(world, "consented")

    def head() -> dict:
        body = world.call("owner", "GET", url(world)).json()
        sheets = PdfReader(io.BytesIO(world.call("owner", "GET", url(world, "/pdf")).content)).pages
        for sheet in sheets:
            top = " ".join(sheet.extract_text().split())
            for words in (
                body["candidate"]["name"], f"Position: {body['job']['title']}",
                "Vivekium / Varpitech Private Limited", "V-HINT Analysis Report",
            ):
                assert words in top, words
        return {key: body["header"][key] for key in spec.REPORT_HEADER}

    graded(world, days_ago=40)
    earlier = head()
    store(world, header=payload(1)["header"] | {
        "subtitle": "Other words.", "confidentiality": "Other words.",
    })
    assert earlier == head() == spec.REPORT_HEADER
    # The sample company says the same words.
    demo = (BACKEND.parent / "frontend/lib/demo-sim/hiring-report.ts").read_text(encoding="utf-8")
    for key in ("title", "subtitle", "company", "confidentiality"):
        assert f'{key}: "{spec.REPORT_HEADER[key]}"' in demo, key


def test_a_version_three_analysis_opens_and_downloads(world: World) -> None:  # noqa: F811
    world.analysis()
    body = world.call("owner", "GET", url(world)).json()
    assert body["from_earlier_assessment"] is True
    assert [p["grade"] for p in body["parameters"]] == ["Matching"] * 4
    consent(world, "consented")
    assert world.status("owner", "GET", url(world, "/pdf")) == 200


# ── Who may download, and when ───────────────────────────────────────────────


@pytest.mark.parametrize("mode", ["conversational", "video_interview"])
def test_the_file_opens_as_soon_as_the_report_is_ready(world: World, mode: str) -> None:  # noqa: F811
    """No waiting day and no review gate (W-95), whatever the consent's mode."""
    store(world)
    consent(world, "consented", mode=mode)
    got = world.call("owner", "GET", url(world, "/pdf"))
    assert got.status_code == 200, got.text
    assert got.content.startswith(b"%PDF")
    assert got.headers["content-type"] == "application/pdf"
    assert got.headers["cache-control"] == "private, no-store"
    names = got.headers["content-disposition"]
    today = f"{datetime.now(timezone.utc):%Y%m%d}"
    assert names.startswith('attachment; filename="Vivekium_VHINT_')
    assert unquote(names.split("filename*=UTF-8''")[1]) == (
        f"Vivekium_VHINT_Kavya-Raghunathan_NRP-BKE_{today}.pdf"
    )
    [row] = world.audit(audit.VHINT_PDF_DOWNLOADED)
    assert (row["actor_user_id"], row["application_id"], row["candidate_id"], row["job_id"]) == (
        world.people["owner"], world.link, world.candidate, world.job,
    )
    assert world.status("owner", "GET", url(world, "/pdf")) == 200
    assert len(world.audit(audit.VHINT_PDF_DOWNLOADED)) == 2


def _accept_request(world: World) -> None:  # noqa: F811
    sql(
        "UPDATE assessment_consents SET access_request_status = 'accepted', "
        " access_requested_at = now(), access_undertaking_at = now(), access_answered_at = now() "
        "WHERE job_candidate_link_id = :l", l=world.link,
    )


@pytest.mark.parametrize("word", ["declined", "withdrawn"])
def test_a_refusal_closes_the_report_on_every_path(world: World, word: str) -> None:  # noqa: F811
    """The consent covers viewing and downloading, so its refusal closes both."""
    graded(world, days_ago=0)
    store(world)
    consent(world, word)
    reports = f"{V2}/assessments"
    closed = (403, {"detail": report_access.REPORT_NOT_SHARED})
    for method, path in (
        ("GET", url(world)), ("GET", url(world, "/state")), ("GET", url(world, "/pdf")),
        ("GET", f"{reports}/reports/links/{world.link}"),
        ("GET", f"{reports}/transcripts/links/{world.link}"),
        ("POST", url(world, "/manager-decision")),
    ):
        body = {"decision": "Hold", "reason": "Budget"} if method == "POST" else None
        refused = world.call("owner", method, path, json=body)
        assert (refused.status_code, refused.json()) == closed, path
    assert world.call("owner", "GET", f"{V2}/vhint/jobs/{world.job}/analyses").json() == []
    assert world.audit(audit.VHINT_PDF_DOWNLOADED) == []
    panel = world.call("owner", "GET", f"{V2}/report-access/links/{world.link}").json()["access"]
    assert (panel["viewable"], panel["download_open"], panel["message"], panel["can_request"]) == (
        False, False, report_access.REPORT_NOT_SHARED, True
    )
    # The existing request flow opens it, by the candidate's own answer.
    _accept_request(world)
    for suffix in ("", "/pdf"):
        assert world.status("owner", "GET", url(world, suffix)) == 200


@pytest.mark.parametrize("word", ["declined", "withdrawn"])
def test_a_refusal_of_the_earlier_download_text_leaves_the_report_to_read(world: World, word: str) -> None:  # noqa: F811
    store(world)
    consent(world, word, version=1)
    assert world.status("owner", "GET", url(world)) == 200
    refused = world.call("owner", "GET", url(world, "/pdf"))
    assert (refused.status_code, refused.json()["detail"]) == (
        403, report_access.NOT_CONSENTED_MESSAGE
    )
    _accept_request(world)
    assert world.status("owner", "GET", url(world, "/pdf")) == 200


def test_no_message_after_a_refusal_says_the_result_can_be_opened_here() -> None:
    now = datetime.now(timezone.utc)
    for word in (report_access.DECLINED, report_access.WITHDRAWN):
        for version in (1, report_access.VIDEO_VERSION):
            for request in (None, report_access.REQUEST_PENDING, report_access.REQUEST_DECLINED):
                shared = report_access.sharing(
                    report_access.AccessFacts(
                        report_download=word, request_status=request, decided_at=now,
                        job_purge_due_at=None, version=version,
                    ), now,
                )
                said = [
                    refusal[1]
                    for refusal in (shared.read, shared.download, shared.watch, shared.keep_video)
                    if refusal is not None
                ]
                assert len(said) >= 3
                for sentence in said:
                    assert "no current consent" in sentence
                    assert not re.search(r"\b(view|read|watch|open|candidate)", sentence, re.IGNORECASE), sentence


def test_an_application_with_no_recorded_choice_keeps_the_earlier_rule(world: World) -> None:  # noqa: F811
    store(world)
    refused = world.call("owner", "GET", url(world, "/pdf"))
    assert (refused.status_code, "view-only" in refused.json()["detail"]) == (403, True)
    sql("UPDATE candidates SET retain_assessment_consent = true WHERE id = :c", c=world.candidate)
    assert world.status("owner", "GET", url(world, "/pdf")) == 200


def test_the_window_after_closure_is_kept_and_then_everything_is_gone(world: World) -> None:  # noqa: F811
    store(world)
    consent(world, "consented")
    close = (
        "UPDATE jobs SET closed_at = now() - interval '31 days', "
        "assessment_purge_due_at = now() + CAST(:left AS interval) WHERE id = :j"
    )
    asyncio.run(_close(world, close, days=5))
    assert world.status("owner", "GET", url(world)) == 410
    assert world.status("owner", "GET", url(world, "/state")) == 410
    assert world.status("owner", "GET", url(world, "/pdf")) == 200
    asyncio.run(_close(world, close, days=-1))
    gone = world.call("owner", "GET", url(world, "/pdf"))
    assert (gone.status_code, gone.json()["detail"]) == (410, report_access.WINDOW_ENDED_MESSAGE)


async def _close(world: World, statement: str, *, days: int) -> None:  # noqa: F811
    from datetime import timedelta

    await execute(statement, left=timedelta(days=days), j=world.job)


def test_another_company_and_another_department_find_nothing(world: World) -> None:  # noqa: F811
    store(world)
    consent(world, "consented")
    head = world.functional_head()
    from app.models.enums import Role
    from tests.job_access_world import SEATS

    SEATS[head] = Role.functional_head
    try:
        for who in ("stranger", head):
            for suffix in ("", "/state", "/pdf"):
                assert world.status(who, "GET", url(world, suffix)) == 404, (who, suffix)
    finally:
        del SEATS[head]
    # Try again is no way in either: another company cannot order, or learn of, the report.
    assert world.status("stranger", "POST", url(world, "/retry")) == 404
    assert world.audit(audit.VHINT_PDF_DOWNLOADED) == []


def test_the_file_holds_what_its_reader_sees(world: World) -> None:  # noqa: F811
    content = store(world)
    consent(world, "consented")
    employers(world)
    world.assign(
        "hiring_manager", "hiring_manager", view_detailed_analysis=False,
        view_bgv_findings=False, download_reports=True,
    )

    def words(who: str) -> str:
        got = world.call(who, "GET", url(world, "/pdf"))
        assert got.status_code == 200, got.text
        pages = PdfReader(io.BytesIO(got.content)).pages
        return " ".join(" ".join(page.extract_text() for page in pages).split())

    question = content["transcript"]["sections"][0]["items"][0]["question"]
    whole, short = words("owner"), words("hiring_manager")
    assert question in whole and "Newest Ltd" in whole
    assert question not in short and "Newest Ltd" not in short
    assert reading.BGV_WITHHELD in short


def test_a_name_in_another_script_still_makes_a_file_name(world: World) -> None:  # noqa: F811
    person = payload(1)["candidate"] | {"name": "కావ్య / రఘు\"\r\n"}
    store(world, candidate=person)
    consent(world, "consented")
    names = world.call("owner", "GET", url(world, "/pdf")).headers["content-disposition"]
    assert 'filename="Vivekium_VHINT_NRP-BKE-K7Q2_NRP-BKE_' in names
    spelled = unquote(names.split("filename*=UTF-8''")[1])
    assert spelled.startswith("Vivekium_VHINT_క") and not set('/\\"\r\n ') & set(spelled)


# ── The session video follows the same consent ───────────────────────────────


OPEN, SHUT = 200, 403


def _recording(world: World) -> None:  # noqa: F811
    conversation = uuid.uuid4()
    sql(
        "INSERT INTO assessment_conversations (id, tenant_id, job_id, job_candidate_link_id, "
        " grade, status, mode, started_at, completed_at) VALUES (:i, :t, :j, :l, "
        " 'non_managerial', 'completed', 'conversational', now(), now())",
        i=conversation, t=world.tenant, j=world.job, l=world.link,
    )
    sql(
        "INSERT INTO video_recordings (id, tenant_id, conversation_id, candidate_id, "
        " job_candidate_link_id, status, source_format, stored_format, s3_compressed_key, "
        " raw_deleted, started_at) VALUES (gen_random_uuid(), :t, :i, :c, :l, 'ready', "
        " 'video/webm', 'mp4', 'assessment-video/x.mp4', true, now())",
        i=conversation, t=world.tenant, c=world.candidate, l=world.link,
    )


@pytest.mark.parametrize(
    ("word", "version", "earlier", "accepted", "play", "keep"),
    [
        ("consented", 2, None, False, OPEN, OPEN),
        ("consented", 2, False, False, OPEN, OPEN),
        ("declined", 2, True, False, SHUT, SHUT),
        ("withdrawn", 2, True, False, SHUT, SHUT),
        # An accepted request names the report, not the video.
        ("withdrawn", 2, True, True, SHUT, SHUT),
        # The earlier text named only the report: what that person agreed to
        # about the video stands, and a refusal is respected.
        ("consented", 1, None, False, OPEN, SHUT),
        ("consented", 1, False, False, OPEN, SHUT),
        ("consented", 1, True, False, OPEN, OPEN),
        ("declined", 1, True, False, SHUT, SHUT),
        ("withdrawn", 1, True, False, SHUT, SHUT),
        # No choice recorded: the earlier rule, unchanged.
        (None, 0, True, False, OPEN, OPEN),
        (None, 0, False, False, OPEN, SHUT),
        (None, 0, None, False, OPEN, SHUT),
    ],
)
def test_one_consent_decides_every_way_to_the_video(
    world: World, monkeypatch, word: str | None, version: int, earlier: bool | None,  # noqa: F811
    accepted: bool, play: int, keep: int,
) -> None:
    from app.services import object_storage

    signed: list[int] = []

    def sign(_key: str, *, ttl_seconds: int, filename: str | None = None) -> str:
        signed.append(ttl_seconds)
        return "https://media.invalid/v"

    monkeypatch.setattr(object_storage, "presigned_get_url", sign)
    _recording(world)
    if word is not None:
        consent(world, word, version=version)
    if accepted:
        _accept_request(world)
    sql("UPDATE candidates SET retain_video_consent = :e WHERE id = :c",
        e=earlier, c=world.candidate)
    path = f"{API}/videos/links/{world.link}"
    played = world.call("owner", "POST", f"{path}/preview")
    kept = world.call("owner", "POST", f"{path}/download")
    assert (played.status_code, kept.status_code) == (play, keep)
    # No address exists for what is closed, and one that exists lives minutes.
    assert len(signed) == [play, keep].count(OPEN)
    assert all(0 < seconds <= 600 for seconds in signed)

    facts = world.call("owner", "GET", path).json()
    assert (facts["preview_available"], facts["download_available"]) == (
        play == OPEN, keep == OPEN
    )
    [row] = world.call("owner", "GET", f"{API}/jobs/{world.job}/candidates").json()["results"]
    words = ("video_status", "video_status_detail")
    assert [row[key] for key in words] == [facts[key] for key in words]
    if play == SHUT:
        assert [row[key] for key in words] == ["Not shared", report_access.VIDEO_NOT_SHARED]
        assert facts["video_stage_detail"] == report_access.VIDEO_NOT_SHARED
        assert played.json()["detail"] == kept.json()["detail"] == report_access.VIDEO_NOT_SHARED
    else:
        assert row["video_status"] == "Ready"
        if keep == SHUT:
            assert facts["download_blocked_reason"] == kept.json()["detail"]


def test_the_table_offers_no_report_that_may_not_be_opened(world: World) -> None:  # noqa: F811
    graded(world, days_ago=0)
    store(world)
    consent(world, "consented")

    assert _row(world) == (True, "Available", None)
    sql("UPDATE assessment_consents SET report_download = 'withdrawn' "
        "WHERE job_candidate_link_id = :l", l=world.link)
    assert _row(world) == (False, "Not available", report_access.REPORT_NOT_SHARED)


def test_the_consent_recorded_today_is_the_one_that_opens_both() -> None:
    from app.models.dual_mode import AssessmentConsent
    from app.services import assessment_consent

    # The AI interview's text (3) opens the report and the transcript, and
    # names no video; the video text (2) opened both and is no longer taken.
    assert assessment_consent.SHARING_VERSION == report_access.VIDEO_VERSION + 1
    for word in ("consented", "declined", "withdrawn"):
        for version in (1, 2, 3):
            row = AssessmentConsent(report_download=word, report_download_version=version)
            facts = report_access.AccessFacts(word, None, None, None, version=version)
            shared = report_access.sharing(facts, datetime.now(timezone.utc))
            if version == assessment_consent.SHARING_VERSION:
                opened = (shared.read, shared.download) == (None, None)
                assert opened is assessment_consent.covers_sharing(row), (word, version)
            assert (shared.watch is None) is (word == "consented" and version in (1, 2))


def test_no_sentence_about_sharing_blames_the_candidate() -> None:
    for said in (report_access.REPORT_NOT_SHARED, report_access.VIDEO_NOT_SHARED):
        assert not re.search("candidate|refused|declined|withdr", said, re.IGNORECASE)


def test_the_second_file_the_older_route_and_the_waiting_day_are_gone(world: World) -> None:  # noqa: F811
    store(world)
    consent(world, "consented")
    assert world.status("owner", "GET", url(world, "/qa-pdf")) == 404
    assert world.status("owner", "GET", f"{V2}/assessments/reports/links/{world.link}/pdf") == 404
    for module in ("app.services.siddhi.delivery", "app.services.report_pdf"):
        assert importlib.util.find_spec(module) is None, module
    gone = re.compile(
        r"qa-pdf|render_qa_pdf|gate_delivery|DOWNLOAD_DAY|download_opens"
        # The separate tick (W-96), and the second and third deciders it left.
        r"|record_tick|TICK_TEXT|TICK_VERSION|tick_digest"
        r"|require_download\b|DOWNLOAD_WITHHELD_REASON|_download_consented"
    )
    assert sweep(gone, roots=(BACKEND / "app",)) == []


# ── The hiring manager's decision beside the report ──────────────────────────


def test_a_decision_against_the_recommendation_needs_a_reason(world: World) -> None:  # noqa: F811
    content = store(world)
    path = url(world, "/manager-decision")
    against = world.call("owner", "POST", path, json={"decision": "Do not proceed"})
    assert against.status_code == 422
    decided = world.call(
        "owner", "POST", path,
        json={"decision": "Do not proceed", "reason": "The role changed this week."},
    )
    assert decided.status_code == 200, decided.text
    assert decided.json()["decision"]["choice"] == "Do not proceed"
    body = world.call("owner", "GET", url(world)).json()
    assert body["decision"]["reason"] == "The role changed this week."
    # The decision changes nothing the report says.
    assert body["overall"] == content["overall"]


def test_a_closed_job_takes_no_decision_and_its_purge_removes_the_rows(world: World) -> None:  # noqa: F811
    from app.services import erasure
    from tests.dashboard_world import sessions
    from tests.job_access_world import superadmin_scope

    graded(world, days_ago=0)
    store(world)
    path = url(world, "/manager-decision")
    said = {"decision": "Hold", "reason": "Waiting for the panel."}
    assert world.status("owner", "POST", path, json=said) == 200
    asyncio.run(execute(
        "UPDATE jobs SET closed_at = now(), assessment_purge_due_at = now() + interval '30 days' "
        "WHERE id = :j", j=world.job,
    ))
    assert world.status("owner", "POST", path, json=said) == 410
    assert world.status("owner", "GET", f"{V2}/vhint/jobs/{world.job}/analyses") == 410

    async def purge() -> None:
        async with sessions()() as session, session.begin():
            async with superadmin_scope(session):
                await erasure.job_closure_erasure(session, job_id=world.job)

    asyncio.run(purge())
    for table in ("vhint_analyses", "vhint_decisions", "functional_skills_reports"):
        assert sql(
            f"SELECT 1 FROM {table} WHERE job_candidate_link_id = :l", l=world.link
        ) == [], table


def test_an_employers_confirmation_retags_the_stated_job(world: World) -> None:  # noqa: F811
    """The stated tenure of an earlier report is resolved when it is read."""
    world.analysis()

    def source() -> str:
        [row] = [
            row for row in world.call("owner", "GET", url(world)).json()["stay"]["signals"]
            if row["label"] == "PRIVATE Co"
        ]
        return row["reading"]

    assert source().endswith("(From the candidate)")
    employers(world)
    sql(
        "UPDATE candidate_employments SET employer_name = ' private co ' "
        "WHERE candidate_id = :c AND employer_name = 'Newest Ltd'", c=world.candidate,
    )
    sql(
        "UPDATE bgv_verifications SET status = 'verified', form_submitted_at = now() "
        "WHERE candidate_id = :c AND responded_at IS NOT NULL", c=world.candidate,
    )
    assert source().endswith("(Confirmed by employer)")
