"""Job access end to end: the owner's acceptance scenarios (specification
2026-12-21, section 12), over the real routes. The team itself (seats, races,
escalation) is `test_job_team.py`; approvals are `test_hiring_approvals.py`.

Every assertion is an HTTP answer or a committed row read from a second
connection. See `job_access_world`.
"""
from __future__ import annotations

import re
import uuid

import pytest
from fastapi.routing import APIRoute

from app.main import app
from app.models.enums import Role
from app.services import capabilities as caps
from app.services import job_access
from app.services.vhint import spec
from tests.dashboard_world import caller, no_permission_cache  # noqa: F401
from tests.direct_upload_fixtures import FakeUploads
from tests.job_access_world import API, V2, World, add, sql, team, world  # noqa: F401
from tests.route_tree import mounted_routes

DOWNLOAD = f"{API}/candidates/profiles/{{}}/resume-file?download=true"


@pytest.fixture(autouse=True)
def _stored_resume(monkeypatch):
    """The object store holds the resume. A double for S3, not for a decision."""

    async def fetch(profile):  # noqa: ANN001
        return b"%PDF-1.4"

    monkeypatch.setattr("app.api.candidates.fetch_resume_bytes", fetch)


# ── 1. Tenant isolation ──────────────────────────────────────────────────────


def test_another_company_gets_the_answer_of_a_missing_id(world: World) -> None:
    """Every job-bound read, by a stranger's Company Owner and with an id that
    was never real: the same status and the same body."""
    missing = uuid.uuid4()
    for path in (
        f"{API}/jobs/{{job}}", f"{API}/jobs/{{job}}/team", f"{API}/jobs/{{job}}/access",
        f"{API}/jobs/{{job}}/candidates", f"{API}/candidates/{{candidate}}/profile",
        f"{API}/candidates/profiles/{{profile}}/resume-file", f"{V2}/vhint/links/{{link}}",
        f"{V2}/vhint/links/{{link}}/pdf", f"{API}/pipeline/applications/{{link}}/status",
        f"{API}/bgv/candidates/{{candidate}}",
    ):
        real = path.format(
            job=world.job, candidate=world.candidate, profile=world.profile, link=world.link
        )
        never = path.format(job=missing, candidate=missing, profile=missing, link=missing)
        foreign, absent = world.call("stranger", "GET", real), world.call("stranger", "GET", never)
        assert foreign.status_code == absent.status_code == 404, path
        assert foreign.json() == absent.json(), path


# ── 2. Unassigned job ────────────────────────────────────────────────────────


def test_an_unassigned_job_does_not_exist(world: World) -> None:
    for who in ("recruiter", "hiring_manager", "interviewer", "ceo", "cxo", "bgv", "coordinator"):
        refused = world.call(who, "GET", f"{API}/jobs/{world.job}")
        absent = world.call(who, "GET", f"{API}/jobs/{uuid.uuid4()}")
        assert refused.status_code == absent.status_code == 404, who
        assert refused.json() == absent.json(), who
        assert world.call(who, "GET", f"{API}/jobs").json() == [], who
        assert world.call(who, "GET", f"{API}/dashboard/summary").json()["jobs"] == [], who


def test_company_wide_scope_reaches_every_job(world: World) -> None:
    for who in ("owner", "admin", "hr_head", "chro"):
        listed = {row["id"] for row in world.call(who, "GET", f"{API}/jobs").json()}
        assert listed == {str(world.job), str(world.job_b)}, who
        assert world.status(who, "GET", f"{API}/jobs/{world.job}") == 200, who


def test_lists_and_search_hold_only_assigned_jobs(world: World) -> None:
    world.assign("recruiter", "recruiter")
    assert [j["id"] for j in world.call("recruiter", "GET", f"{API}/jobs").json()] == [
        str(world.job)
    ]
    page = world.call("recruiter", "GET", f"{API}/dashboard/candidates").json()
    assert [row["job_id"] for row in page["rows"]] == [str(world.job)]
    found = world.call("recruiter", "GET", f"{API}/search?q=Candidate").json()
    assert [hit["job_id"] for hit in found["candidates"]] == [str(world.job)]
    assert world.status("recruiter", "GET", f"{API}/dashboard/summary?job_id={world.job_b}") == 404
    # Another job's application under this job's id is not found either.
    path = f"{API}/dashboard/jobs/{world.job}/candidates/{world.link_b}/profile"
    assert world.status("recruiter", "GET", path) == 404


# ── 3, 4. View does not include download, or forward ─────────────────────────


def test_view_without_download(world: World) -> None:
    world.assign("recruiter", "recruiter", download_profiles=False, download_reports=False)
    assert world.status("recruiter", "GET", f"{API}/candidates/{world.candidate}/profile") == 200
    shown = f"{API}/candidates/profiles/{world.profile}/resume-file"
    assert world.status("recruiter", "GET", shown) == 200
    assert world.status("recruiter", "GET", DOWNLOAD.format(world.profile)) == 403
    assert world.status("recruiter", "GET", f"{V2}/vhint/links/{world.link}/pdf") == 403
    # Readable, and simply not written yet: the answer says what it waits for.
    unwritten = world.call("recruiter", "GET", f"{V2}/vhint/links/{world.link}")
    assert (unwritten.status_code, unwritten.json()["detail"]) == (
        404, "There is no V-HINT Analysis yet. The candidate has not started the assessment.",
    )


def test_no_view_means_no_resume_in_a_tab(world: World) -> None:
    """The tab the resume opens in is refused like the screen it came from.
    The address carries no token, so nothing but this check stands between a
    remembered link and the file."""
    world.assign("recruiter", "recruiter", view_review_screen=False)
    for reading in ("resume-file", "resume-preview"):
        path = f"{API}/candidates/profiles/{world.profile}/{reading}"
        assert world.status("recruiter", "GET", path) == 403, reading


def test_a_download_is_audited_and_a_refused_one_is_not(world: World) -> None:
    world.assign("recruiter", "recruiter")
    world.assign("interviewer", "interview_manager")
    assert world.status("interviewer", "GET", DOWNLOAD.format(world.profile)) == 403
    assert world.audit("candidate_profile.downloaded") == []
    assert world.status("recruiter", "GET", DOWNLOAD.format(world.profile)) == 200
    [row] = world.audit("candidate_profile.downloaded")
    assert (row["actor_user_id"], row["job_id"], row["candidate_id"]) == (
        world.people["recruiter"], world.job, world.candidate,
    )


def test_view_without_forward(world: World, monkeypatch) -> None:
    sent = []
    monkeypatch.setattr(
        "app.api.job_access.dispatch_after_commit", lambda *a, **k: sent.append(k["args"])
    )
    world.assign("recruiter", "recruiter")
    world.assign("hiring_manager", "hiring_manager")
    path = f"{API}/applications/{world.link}/share"
    body = {"item": "profile", "user_id": str(world.people["hiring_manager"])}
    assert world.status("recruiter", "POST", path, json=body) == 403
    assert sent == [] and world.audit("access.candidate_shared") == []

    sql(
        "UPDATE job_assignments SET permissions_json = CAST('{\"share_profiles\" : true}' AS jsonb) "
        "WHERE user_id = :u", u=world.people["recruiter"],
    )
    assert world.status("recruiter", "POST", path, json=body) == 204
    [row] = world.audit("access.candidate_shared")
    assert row["metadata_json"] == {"recipient_user_id": body["user_id"]}
    assert len(sent) == 1
    # A share opens nothing: somebody who may not see the candidate, a
    # colleague off the job, and another company's user are all refused.
    for outsider in (world.people["other_recruiter"], world.people["ceo"], world.stranger):
        refused = {"item": "profile", "user_id": str(outsider)}
        assert world.status("recruiter", "POST", path, json=refused) == 422
    assert len(sent) == 1


# ── 5. Modify restriction ────────────────────────────────────────────────────


def test_a_hiring_manager_without_modify_reads_and_evaluates_only(world: World) -> None:
    world.assign("hiring_manager", "hiring_manager", edit_job_description=False)
    who = "hiring_manager"
    assert world.status(who, "GET", f"{API}/jobs/{world.job}") == 200
    assert world.status(who, "GET", f"{API}/jobs/{world.job}/candidates") == 200
    renamed = {"requirement_period": "Two months"}
    assert world.status(who, "PATCH", f"{API}/jobs/{world.job}", json=renamed) == 403
    assert world.status(who, "DELETE", f"{API}/candidates/links/{world.link}") == 403
    assert world.status(who, "POST", f"{API}/jobs/{world.job}/archive") == 403
    [row] = sql("SELECT requirement_period, archived_at FROM jobs WHERE id = :j", j=world.job)
    assert row == {"requirement_period": None, "archived_at": None}


# ── 6. Role default ──────────────────────────────────────────────────────────


def test_a_recruiter_is_added_with_the_recruiter_template(world: World) -> None:
    created = add(world, "admin", "recruiter", "recruiter")
    assert created.status_code == 201, created.text
    member = created.json()
    assert member["job_role"] == "recruiter" and member["can_edit"] is True
    allowed = {p["code"] for p in member["permissions"] if p["allowed"]}
    template = {
        code for code, on in caps.DEFAULT_PERMISSION_MATRIX[Role.recruiter].items()
        if on and code in caps.JOB_PERMISSIONS
    }
    assert allowed == template
    assert not allowed & {caps.MANAGE_JOB_TEAM, caps.APPROVE_DECISION, caps.VIEW_BGV_FINDINGS}
    never = next(p for p in member["permissions"] if p["code"] == caps.VIEW_BGV_FINDINGS)
    assert never["source"] == "ceiling" and never["locked_reason"]
    mine = world.call("recruiter", "GET", f"{API}/jobs/{world.job}/access").json()
    assert set(mine["permissions"]) == template
    assert (mine["job_role"], mine["reach"]) == ("recruiter", "assigned")
    [row] = sql("SELECT permissions_json FROM job_assignments WHERE job_id = :j", j=world.job)
    assert row["permissions_json"] == {}, "a default is followed, not copied"


def test_the_seat_decides_the_template_not_the_persons_own_role(world: World) -> None:
    """A Company Admin serving as Interviewer holds the Interviewer's set on
    that job, and stays an administrator elsewhere."""
    assert add(world, "owner", "admin", "interview_manager").status_code == 201
    move = f"{API}/pipeline/applications/{{}}/change-status"
    body = {"status": "rejected", "reason": "candidate_withdrew", "send_email": False}
    world.finished(world.link_b)
    assert world.status("admin", "POST", move.format(world.link), json=body) == 403
    assert world.status("admin", "POST", move.format(world.link_b), json=body) == 200


# ── 7. Job-specific override ─────────────────────────────────────────────────


def test_one_recruiter_two_jobs_two_sets(world: World) -> None:
    world.assign("recruiter", "recruiter")
    world.assign("recruiter", "recruiter", world.job_b, decide_profile=False)
    move = f"{API}/pipeline/applications/{{}}/change-status"
    body = {"status": "rejected", "reason": "candidate_withdrew", "send_email": False}
    world.finished(world.link)
    assert world.status("recruiter", "POST", move.format(world.link_b), json=body) == 403
    assert world.status("recruiter", "GET", f"{API}/jobs/{world.job_b}/candidates") == 200
    assert world.status("recruiter", "POST", move.format(world.link), json=body) == 200
    rows = sql("SELECT id, status FROM job_candidate_links WHERE tenant_id = :t", t=world.tenant)
    assert {row["id"]: row["status"] for row in rows} == {
        world.link: "rejected", world.link_b: "applied",
    }


def test_deciding_a_profile_is_not_moving_the_pipeline(world: World) -> None:
    """The owner's matrix gives a Hiring Manager the shortlist and the
    rejection, and leaves every other stage off."""
    world.assign("hiring_manager", "hiring_manager")
    path = f"{API}/pipeline/applications/{world.link}/change-status"
    world.finished(world.link)
    for status, code in (("offer_extended", 403), ("interview_completed", 403), ("rejected", 200)):
        body = {"status": status, "reason": "candidate_withdrew", "send_email": False}
        assert world.status("hiring_manager", "POST", path, json=body) == code, status


# ── 8. Permission ceiling ────────────────────────────────────────────────────


def test_a_lowered_ceiling_applies_on_the_next_request(world: World) -> None:
    """Over a job grant and over a personal setting alike, and `/access` says
    the same as the route."""
    world.assign("hiring_manager", "hiring_manager", download_profiles=True)
    world.pin("hiring_manager", download_profiles=True)
    download = DOWNLOAD.format(world.profile)
    assert world.status("hiring_manager", "GET", download) == 200
    put = world.call(
        "hr_head", "PUT", f"{API}/companies/me/access/ceilings",
        json={"role": "hiring_manager", "denied": [caps.DOWNLOAD_PROFILES]},
    )
    assert put.status_code == 200, put.text
    [entry] = [
        c for role in put.json()["roles"] if role["role"] == "hiring_manager"
        for c in role["capabilities"] if c["code"] == caps.DOWNLOAD_PROFILES
    ]
    assert entry["denied"] and entry["allowed_by_product"]
    assert world.status("hiring_manager", "GET", download) == 403
    mine = world.call("hiring_manager", "GET", f"{API}/jobs/{world.job}/access").json()
    assert caps.DOWNLOAD_PROFILES not in mine["permissions"]
    [row] = world.audit("access.role_ceiling_changed")
    assert row["new_state"]["denied"] == [caps.DOWNLOAD_PROFILES]


def test_the_ceiling_of_a_job_role_binds_whoever_serves_in_it(world: World) -> None:
    world.assign("admin", "recruiter")
    world.refuse(Role.recruiter, caps.DOWNLOAD_PROFILES)
    assert world.status("admin", "GET", DOWNLOAD.format(world.profile)) == 403
    assert world.status("admin", "GET", DOWNLOAD.format(world.profile_b)) == 200


def test_a_ceiling_is_set_from_above_and_never_binds_the_owner(world: World) -> None:
    path = f"{API}/companies/me/access/ceilings"
    for who, role, status in (
        ("hr_head", "hr_manager", 403), ("hr_head", "ceo", 403), ("admin", "client", 403),
        ("recruiter", "hiring_manager", 403), ("owner", "ceo", 200), ("owner", "client", 403),
        ("owner", "nobody", 422),
    ):
        body = {"role": role, "denied": []}
        assert world.status(who, "PUT", path, json=body) == status, (who, role)
    # A row somebody wrote for the owner by hand locks nobody out.
    world.refuse(Role.client, caps.VIEW_COMPANY_JOBS)
    assert world.status("owner", "GET", f"{API}/jobs/{world.job}") == 200


def test_giving_back_a_refused_permission_needs_holding_it(world: World) -> None:
    world.refuse(Role.recruiter, caps.SEND_OUTREACH)
    body = {"role": "recruiter", "denied": []}
    path = f"{API}/companies/me/access/ceilings"
    # Head HR does not contact candidates; the Company Admin does.
    assert world.status("hr_head", "PUT", path, json=body) == 403
    assert world.status("admin", "PUT", path, json=body) == 200


# ── 9. Senior designation ────────────────────────────────────────────────────


def test_a_ceo_on_the_job_sees_no_candidate_data_until_granted(world: World) -> None:
    assert add(world, "admin", "ceo", "ceo").status_code == 201
    assert world.status("ceo", "GET", f"{API}/jobs/{world.job}") == 200
    closed = (
        f"{API}/jobs/{world.job}/candidates", f"{API}/candidates/{world.candidate}/profile",
        f"{V2}/vhint/links/{world.link}", f"{API}/bgv/candidates/{world.candidate}",
        f"{API}/candidates/{world.candidate}/bgv",
    )
    for path in closed:
        assert world.status("ceo", "GET", path) == 403, path
    [member] = world.call("admin", "GET", team(world)).json()["members"]
    patched = world.call(
        "admin", "PATCH", f"{team(world)}/{member['assignment_id']}",
        json={"permissions": {caps.VIEW_REVIEW_SCREEN: True}},
    )
    assert patched.status_code == 200, patched.text
    assert world.status("ceo", "GET", closed[0]) == 200
    assert world.status("ceo", "GET", closed[1]) == 200
    for path in closed[2:]:
        assert world.status("ceo", "GET", path) == 403, path
    listed = world.call("ceo", "GET", f"{API}/dashboard/summary").json()["jobs"]
    assert [j["job_id"] for j in listed] == [str(world.job)]


# ── 10. Background verification ──────────────────────────────────────────────


def test_the_report_does_not_open_verification_findings(world: World) -> None:
    world.assign("hiring_manager", "hiring_manager")
    world.assign("bgv", "bgv_officer")
    findings = f"{API}/candidates/{world.candidate}/bgv"
    panel = f"{V2}/report-access/links/{world.link}"
    assert world.status("hiring_manager", "GET", findings) == 403
    shown = world.call("hiring_manager", "GET", panel)
    assert shown.status_code == 200 and shown.json()["bgv"]["employers"] == []
    assert world.audit("bgv.findings_read") == []
    # The status is its own permission.
    assert world.status("hiring_manager", "GET", f"{API}/bgv/candidates/{world.candidate}") == 200
    assert world.status("interviewer", "GET", f"{API}/bgv/candidates/{world.candidate}") == 404
    assert world.status("bgv", "GET", findings) == 200
    assert world.status("bgv", "GET", f"{V2}/vhint/links/{world.link}") == 403
    [row] = world.audit("bgv.findings_read")
    assert (row["actor_user_id"], row["candidate_id"]) == (world.people["bgv"], world.candidate)


def test_an_employers_thread_is_findings_and_a_candidates_thread_is_not(world: World) -> None:
    open_thread = f"{API}/conversations/candidate/{world.candidate}"
    assert world.status("recruiter", "POST", open_thread) == 404
    world.assign("recruiter", "recruiter")
    world.assign("bgv", "bgv_officer")
    talk = world.call("recruiter", "POST", open_thread)
    assert talk.status_code == 200, talk.text
    employer = world.employer_thread()
    messages = f"{API}/conversations/{{}}/messages"
    assert world.status("recruiter", "GET", messages.format(talk.json()["id"])) == 200
    assert world.status("recruiter", "GET", messages.format(employer)) == 403
    assert world.status("bgv", "GET", messages.format(employer)) == 200
    assert world.status("bgv", "GET", messages.format(talk.json()["id"])) == 403
    assert world.status("other_recruiter", "GET", messages.format(employer)) == 404

    def listed(who: str) -> list[str]:
        return [row["id"] for row in world.call(who, "GET", f"{API}/conversations").json()]

    assert listed("bgv") == [str(employer)]
    assert listed("chro") == [str(employer)]
    # A thread nobody wrote in is not listed, and the employer's is not theirs.
    assert listed("recruiter") == listed("other_recruiter") == listed("admin") == []
    assert world.status("interviewer", "GET", f"{API}/conversations") == 403


def test_writing_in_a_thread_is_decided_on_the_job(world: World, monkeypatch) -> None:
    """Sending, attaching a file and marking read, each by somebody never on the
    job, somebody removed from it, somebody on it without the permission, and
    somebody who may. A refusal writes nothing."""
    uploads = FakeUploads().install(monkeypatch)
    world.assign("recruiter", "recruiter")
    world.assign("hiring_manager", "hiring_manager", use_conversations=False)
    world.assign("interviewer", "interview_manager")
    removed = world.assign("other_recruiter", "coordinator")
    talk = world.call("recruiter", "POST", f"{API}/conversations/candidate/{world.candidate}")
    thread = f"{API}/conversations/{talk.json()['id']}"

    def say(who: str) -> int:
        body = {"body": f"Hello from {who}", "client_token": f"token-{who}-1"}
        return world.status(who, "POST", f"{thread}/messages", json=body)

    def attach(who: str) -> int:
        upload = uploads.add(
            "chat-attachment", b"%PDF-1.4 plan", "plan.pdf", tenant_id=world.tenant
        )
        form = {"upload_id": upload, "caption": f"A file from {who}"}
        return world.status(who, "POST", f"{thread}/attachments", data=form)

    def read(who: str) -> int:
        return world.status(who, "POST", f"{thread}/read")

    def written() -> tuple:
        messages = sql(
            "SELECT author_user_id FROM conversation_messages WHERE conversation_id = :c "
            "ORDER BY created_at", c=uuid.UUID(talk.json()["id"]),
        )
        marks = sql(
            "SELECT user_id, last_read_at FROM conversation_participants "
            "WHERE conversation_id = :c ORDER BY user_id", c=uuid.UUID(talk.json()["id"]),
        )
        files = sql(
            "SELECT count(*) AS n FROM conversation_attachments WHERE tenant_id = :t",
            t=world.tenant,
        )
        return [m["author_user_id"] for m in messages], marks, files[0]["n"]

    # While they are on the job, the colleague who will be removed may write.
    assert (say("other_recruiter"), attach("other_recruiter"), read("other_recruiter")) == (
        200, 200, 200,
    )
    sql("UPDATE job_assignments SET active = false, revoked_at = now() WHERE id = :i", i=removed)
    before = written()
    assert before[0] == [world.people["other_recruiter"]] * 2 and before[2] == 1

    for who, status in (("coordinator", 404), ("other_recruiter", 404), ("hiring_manager", 403)):
        assert (say(who), attach(who)) == (status, status), who
    # Marking read is reading, so it follows the permission to view the thread:
    # an Interviewer holds neither, and the Hiring Manager may still read.
    for who, status in (("coordinator", 404), ("other_recruiter", 404), ("interviewer", 403)):
        assert read(who) == status, who
    assert written() == before
    assert read("hiring_manager") == 200

    assert (say("recruiter"), attach("recruiter"), read("recruiter")) == (200, 200, 200)
    after = written()
    assert after[0] == before[0] + [world.people["recruiter"]] * 2 and after[2] == 2


# ── What a list or a page may carry ──────────────────────────────────────────


def test_the_analysis_without_detail_carries_no_answer_and_no_evidence(world: World) -> None:
    world.analysis()
    world.assign("hiring_manager", "hiring_manager", view_detailed_analysis=False)
    world.assign("recruiter", "recruiter", view_detailed_analysis=False)
    world.assign("interviewer", "interview_manager")
    path = f"{V2}/vhint/links/{world.link}"
    full = world.call("interviewer", "GET", path)
    assert full.status_code == 200 and "PRIVATE a" in full.text
    short = world.call("hiring_manager", "GET", path)
    assert short.status_code == 200
    body = short.json()
    # The names of the skills and the job's own outcomes keep their match words;
    # nothing else is there.
    assert set(re.findall("PRIVATE [a-z]+", short.text)) == {"PRIVATE sub", "PRIVATE outcome"}
    # What the page reads is still there: every grade, as the full view has it
    # (the Version 14 shape, build document section 8); no answer is.
    whole = full.json()
    assert body["summary"]["overall"] == whole["summary"]["overall"]
    assert [part["grade"] for part in body["parts"]] == [part["grade"] for part in whole["parts"]]
    assert body["join_stay"]["join"]["grade"] == whole["join_stay"]["join"]["grade"]
    assert body["questions_answers"]["items"] == []
    # The rest of the detail stays closed to the Recruiter.
    for path in (
        f"{V2}/assessments/reports/links/{world.link}",
        f"{V2}/assessments/transcripts/links/{world.link}",
        f"{API}/dashboard/jobs/{world.job}/candidates/{world.link}/profile",
    ):
        assert world.status("recruiter", "GET", path) == 403, path


def test_a_recommendation_does_not_answer_with_the_report(world: World) -> None:
    """A CXO recommends by default and reads no report until granted."""
    world.analysis()
    world.assign("cxo", "cxo")
    path = f"{V2}/vhint/links/{world.link}"
    assert world.status("cxo", "GET", path) == 403
    given = world.call(
        "cxo", "POST", f"{path}/manager-decision", json={"decision": "Hold", "reason": "Budget"}
    )
    assert given.status_code == 200, given.text
    assert set(given.json()) == {"job_id", "decision", "can_decide"}
    assert given.json()["decision"]["choice"] == "Hold"
    # There is no V-HINT recommendation to agree with (build document section
    # 10): the answer depends on the word alone and carries nothing of the report.
    said = {
        word: world.call("cxo", "POST", f"{path}/manager-decision", json={"decision": word})
        for word in spec.DECISIONS
    }
    assert {word: answer.status_code for word, answer in said.items()} == {
        spec.DECISION_SHORTLIST: 200, spec.DECISION_HOLD: 200, spec.DECISION_NOT_SHORTLISTED: 422,
    }
    assert said[spec.DECISION_NOT_SHORTLISTED].json()["detail"] == "Give a short reason for Not shortlisted."
    for word in (spec.DECISION_SHORTLIST, spec.DECISION_HOLD):
        assert set(said[word].json()) == {"job_id", "decision", "can_decide"}


def test_downloading_the_analysis_takes_the_right_to_read_it(world: World) -> None:
    world.analysis()
    world.assign("recruiter", "recruiter", view_candidate_reports=False)
    refused = world.call("recruiter", "GET", f"{V2}/vhint/links/{world.link}/pdf")
    assert refused.status_code == 403 and "view_candidate_reports" in refused.json()["detail"]


def test_the_candidate_table_shows_no_grade_and_no_order_by_grade(world: World) -> None:
    """The best grade applied last. Without the grades on this job the table is
    in order of arrival, says "Not shown", and answers no question about them."""
    stronger = world.another_applicant()
    for link, score in ((world.link, 20), (stronger, 95)):
        sql(
            "UPDATE job_candidate_links SET yukti_status = 'scored', yukti_pre_score = :s "
            "WHERE id = :l", s=score, l=link,
        )
    world.assign("recruiter", "recruiter")
    world.assign("hiring_manager", "hiring_manager", view_candidate_ratings=False, view_bgv=False)
    path = f"{API}/jobs/{world.job}/candidates"

    seen = world.call("recruiter", "GET", path).json()
    assert [row["link_id"] for row in seen["results"]] == [str(stronger), str(world.link)]
    assert all(row["ai_match_label"] for row in seen["results"])
    word = seen["results"][0]["ai_match_label"]
    assert world.status("recruiter", "GET", f"{path}?ai_match={word}") == 200

    hidden = world.call("hiring_manager", "GET", path).json()
    assert [row["link_id"] for row in hidden["results"]] == [str(world.link), str(stronger)]
    for row in hidden["results"]:
        assert row["ai_match_label"] is None and row["ai_match_status"] == "withheld"
        assert row["evidence_tags"] == row["provenance"] == []
        assert row["vhint_grade"] is None and row["join_grade"] is None
        assert row["ai_match_status_word"] == "Not shown"
    assert world.status("hiring_manager", "GET", f"{path}?ai_match={word}") == 403
    assert world.call("hiring_manager", "GET", f"{API}/dashboard/candidates").json()["rows"] == []


# ── 11. Revocation ───────────────────────────────────────────────────────────


def test_a_removed_member_loses_the_job_and_every_saved_link(world: World) -> None:
    member = add(world, "admin", "recruiter", "recruiter").json()
    saved = [
        f"{API}/jobs/{world.job}", f"{API}/candidates/{world.candidate}/profile",
        # The document opens on its own address, with no token in it.
        DOWNLOAD.format(world.profile),
    ]
    for url in saved:
        assert world.status("recruiter", "GET", url) == 200, url
    gone = world.call("admin", "DELETE", f"{team(world)}/{member['assignment_id']}")
    assert gone.status_code == 204 and not gone.content
    for url in saved:
        assert world.status("recruiter", "GET", url) == 404, url
    [row] = sql(
        "SELECT active, revoked_at, revoked_by FROM job_assignments WHERE job_id = :j", j=world.job
    )
    assert row["active"] is False and row["revoked_at"]
    assert row["revoked_by"] == world.people["admin"]
    # The seat is free again, and the old row stays as history.
    assert add(world, "admin", "recruiter", "recruiter").status_code == 201
    assert len(sql("SELECT 1 FROM job_assignments WHERE job_id = :j", j=world.job)) == 2


def test_a_deactivated_person_holds_nothing(world: World) -> None:
    world.assign("recruiter", "recruiter")
    sql(
        "UPDATE users SET status = 'disabled' WHERE id IN (:a, :b)",
        a=world.people["recruiter"], b=world.people["admin"],
    )
    for who in ("recruiter", "admin"):
        assert world.status(who, "GET", f"{API}/jobs/{world.job}") == 404
        assert world.status(who, "GET", f"{API}/jobs") == 403


# ── Personal settings ────────────────────────────────────────────────────────


def test_a_personal_setting_cannot_reach_past_the_product(world: World) -> None:
    for seat in ("recruiter", "interviewer"):
        world.pin(seat, view_bgv_findings=True, view_all_jobs=True)
    # `view_all_jobs` is grantable to a Recruiter and never to an Interviewer.
    assert world.status("recruiter", "GET", f"{API}/jobs/{world.job}") == 200
    assert world.status("interviewer", "GET", f"{API}/jobs/{world.job}") == 404
    assert world.status("recruiter", "GET", f"{API}/candidates/{world.candidate}/bgv") == 403


# ── No route is missed ───────────────────────────────────────────────────────

_GATES = ("require_capability", "require_organisation_wide", "require_authorized")

#: Job-bound paths with no capability gate, and why each is right.
EXEMPT = {
    "/jobs/public/{job_id}": "the public posting of a published job",
    "/job-status/{job_id}": "a background job's id; `_visible` checks what it is about",
    "/job-status/{job_id}/retry": "a background job's id; `_visible` checks what it is about",
    "/assessments/reports/links/{link_id}": "PATCH, PUT and DELETE refuse everybody",
}


def _calls(dependant) -> list:
    out = []
    for child in dependant.dependencies:
        out.append(child.call)
        out.extend(_calls(child))
    return out


def test_every_route_that_names_a_job_goes_through_the_gate() -> None:
    swept, ungated = 0, []
    for path, route, inherited in mounted_routes(app.routes):
        if not isinstance(route, APIRoute):
            continue
        names = {part.strip("{}") for part in path.split("/") if part.startswith("{")}
        if not names & set(job_access.JOB_BOUND_PARAMS):
            continue
        swept += 1
        gates = [
            getattr(call, "__qualname__", "") for call in (*inherited, *_calls(route.dependant))
        ]
        # The candidate portal and the Provider console have their own
        # audiences: neither session can be a company user's.
        if {"get_current_candidate", "get_optional_candidate", "get_superadmin_db"} & set(gates):
            continue
        if any(gate.startswith(_GATES) for gate in gates):
            continue
        if path.replace("/api/v1", "").replace("/api/v2", "") not in EXEMPT:
            ungated.append(f"{sorted(route.methods)} {path}")
    assert swept > 90, "the sweep has to find the routes to mean anything"
    assert not ungated, f"routes that name a job and ask nobody: {ungated}"


def test_a_download_asks_for_a_download_permission() -> None:
    """A route that hands over a file asks for that, not for a look at it."""
    wanted = {
        "/pdf": caps.DOWNLOAD_REPORTS,
        "/candidates/{candidate_id}/bgv": caps.VIEW_BGV_FINDINGS,
    }
    checked = 0
    for path, route, _inherited in mounted_routes(app.routes):
        for ending, capability in wanted.items():
            if isinstance(route, APIRoute) and path.endswith(ending):
                asked = {
                    cell.cell_contents
                    for call in _calls(route.dependant)
                    for cell in (getattr(call, "__closure__", None) or ())
                    if isinstance(cell.cell_contents, str)
                }
                assert capability in asked, path
                checked += 1
    # Two routes since the video download went (owner, 2026-12-28).
    assert checked >= 2


# ── The pure decision ────────────────────────────────────────────────────────


def _access(
    role: Role, job_role: str | None, **permissions: bool
) -> tuple[uuid.UUID, job_access.Access]:
    job = uuid.uuid4()

    def defaults(account: Role) -> frozenset[str]:
        return frozenset(c for c, on in caps.DEFAULT_PERMISSION_MATRIX[account].items() if on)

    if job_role is None:
        return job, job_access.Access(user_id=uuid.uuid4(), role=role, account=defaults(role))
    return job, job_access.Access(
        user_id=uuid.uuid4(),
        role=role,
        account=defaults(role),
        templates={job_role: defaults(caps.JOB_ROLES[job_role][1])},
        assignments={job: job_access.Assignment(uuid.uuid4(), job, job_role, permissions)},
    )


@pytest.mark.parametrize("role", caps.CLIENT_ROLES)
def test_the_decision_never_passes_the_ceiling(role: Role) -> None:
    """Every capability granted explicitly, in every job role: what comes back
    allowed is inside the product ceiling."""
    everything = dict.fromkeys(caps.JOB_PERMISSIONS, True)
    for job_role in caps.JOB_ROLES:
        job, access = _access(role, job_role, **everything)
        for capability in caps.JOB_PERMISSIONS:
            if access.allows(capability, job):
                assert caps.permits(caps.invariant_for(role, capability)), (role, capability)


@pytest.mark.parametrize("role", caps.CLIENT_ROLES)
def test_the_list_and_the_route_agree(role: Role) -> None:
    """`scope` (what a list shows) and `allows` (what a route permits) are one
    decision, assigned or not."""
    for job_role in (None, *caps.JOB_ROLES):
        job, access = _access(role, job_role, view_review_screen=False)
        for capability in caps.PERMISSION_CATALOGUE:
            scope = access.scope(capability)
            for asked in (job, uuid.uuid4()):
                if access.reaches(asked, None):
                    listed = (asked in scope.job_ids) is not scope.everywhere
                    assert listed is access.allows(capability, asked), (job_role, capability)
