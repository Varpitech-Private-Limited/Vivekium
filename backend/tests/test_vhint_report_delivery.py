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
from datetime import datetime, timezone
from urllib.parse import unquote

import pytest
from pydantic import BaseModel
from pypdf import PdfReader

from app.schemas.proctoring import ProctoringReportOut, ProctoringStateOut
from app.schemas.vhint_report import VHintReportOut
from app.services import audit, bgv_workflow, report_access
from app.services.proctoring import phrasing
from app.services.vhint import reading
from tests.job_access_world import (  # noqa: F401 -- fixtures, re-exported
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


def test_a_report_nobody_declared_a_field_for_is_refused(world: World) -> None:  # noqa: F811
    """The number ban at the door: an undeclared key fails, it is not passed on."""
    content = payload(2)
    content["overall"]["score"] = 82
    store(world, overall=content["overall"])
    with pytest.raises(ValueError, match="score"):
        world.call("owner", "GET", url(world))


def test_without_the_detail_the_answers_and_findings_stay_closed(world: World) -> None:  # noqa: F811
    content = store(world)
    world.assign("hiring_manager", "hiring_manager", view_detailed_analysis=False)
    body = world.call("hiring_manager", "GET", url(world)).json()
    assert [p["grade"] for p in body["parameters"]] == [p["grade"] for p in content["parameters"]]
    assert body["overall"]["narrative"] == content["overall"]["narrative"]
    assert body["transcript"] == {"note": reading.DETAIL_WITHHELD, "sections": []}
    shown = json.dumps(body)
    assert content["transcript"]["sections"][0]["items"][0]["question"] not in shown
    assert content["parameters"][0]["groups"][0]["lines"][0]["finding"] not in shown
    assert content["parameters"][0]["probes"][0] not in shown


# ── Background verification ──────────────────────────────────────────────────


def test_every_previous_employer_is_a_row_and_only_an_answer_verifies(world: World) -> None:  # noqa: F811
    store(world)
    employers(world)
    background = world.call("owner", "GET", url(world)).json()["background"]
    assert [row["employer"] for row in background["employers"]] == [
        "Newest Ltd", "Middle Ltd", "Oldest Ltd",
    ]
    answered, asked, never = background["employers"]
    assert answered == {
        "employer": "Newest Ltd", "response": "Responded",
        "period": "Jan 2024 to Jun 2025 (Verified)", "title": "Engineer (Verified)",
        "compensation": "Not confirmed", "education": "Yes",
        "address": "Not reported", "identity": "Not reported",
    }
    assert (asked["response"], asked["education"], asked["address"]) == ("Pending",) * 3
    assert never["response"] == "Not initiated"
    assert "Verified" not in json.dumps([asked, never])
    # Reading a verification finding is on the record.
    assert len(world.audit(bgv_workflow.AUDIT_FINDINGS_READ)) == 1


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
    clear = reading.proctoring_words(_session_report(phrasing.NO_ISSUES), ready)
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


def test_a_paper_graded_today_is_being_written_and_not_read_early(world: World) -> None:  # noqa: F811
    graded(world, days_ago=0)
    assert _state(world)["state"] == "being_written"
    assert world.status("owner", "GET", url(world)) == 404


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


@pytest.mark.parametrize("word", ["declined", "withdrawn"])
def test_a_refusal_leaves_the_report_to_read_and_not_to_keep(world: World, word: str) -> None:  # noqa: F811
    store(world)
    consent(world, word)
    assert world.status("owner", "GET", url(world)) == 200
    refused = world.call("owner", "GET", url(world, "/pdf"))
    assert (refused.status_code, refused.json()["detail"]) == (
        403, report_access.NOT_CONSENTED_MESSAGE
    )
    assert world.audit(audit.VHINT_PDF_DOWNLOADED) == []
    # The existing request flow still opens it, by the candidate's own answer.
    sql(
        "UPDATE assessment_consents SET access_request_status = 'accepted', "
        " access_requested_at = now(), access_undertaking_at = now(), access_answered_at = now() "
        "WHERE job_candidate_link_id = :l", l=world.link,
    )
    assert world.status("owner", "GET", url(world, "/pdf")) == 200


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


@pytest.mark.parametrize(
    ("word", "version", "earlier", "allowed"),
    [
        ("consented", 2, None, True),
        ("declined", 2, True, False),
        ("withdrawn", 2, True, False),
        # A consent that named only the report does not cover the video.
        ("consented", 1, None, False),
        ("consented", 1, True, True),
        (None, 0, True, True),
        (None, 0, None, False),
    ],
)
def test_the_video_may_be_kept_when_the_consent_names_it(
    world: World, word: str | None, version: int, earlier: bool | None, allowed: bool  # noqa: F811
) -> None:
    if word is not None:
        consent(world, word, version=version)
    sql(
        "UPDATE candidates SET retain_video_consent = :e WHERE id = :c",
        e=earlier, c=world.candidate,
    )

    async def ask() -> bool:
        from app.core.db import superadmin_scope
        from app.models.candidate import Candidate
        from tests.dashboard_world import sessions

        async with sessions()() as session, session.begin():
            async with superadmin_scope(session):
                candidate = await session.get(Candidate, world.candidate)
                return await report_access.video_download_allowed(session, world.link, candidate)

    assert asyncio.run(ask()) is allowed


# ── What was removed stays removed ───────────────────────────────────────────


def test_the_second_file_the_older_route_and_the_waiting_day_are_gone(world: World) -> None:  # noqa: F811
    store(world)
    consent(world, "consented")
    assert world.status("owner", "GET", url(world, "/qa-pdf")) == 404
    assert world.status("owner", "GET", f"{V2}/assessments/reports/links/{world.link}/pdf") == 404
    for module in ("app.services.siddhi.delivery", "app.services.report_pdf"):
        assert importlib.util.find_spec(module) is None, module
    gone = re.compile(r"qa-pdf|render_qa_pdf|gate_delivery|DOWNLOAD_DAY|download_opens")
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
