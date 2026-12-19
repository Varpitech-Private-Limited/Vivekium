"""Hear the leaders, set the results, and the gate, through the real routes.

Real Postgres, the RLS application role for the company's side, and every
stored fact read back from a SECOND connection. No email is sent: the outbox
row and its recorded dispatch are what is asserted.
"""
from __future__ import annotations

import asyncio
import importlib.util
import json
import pathlib
import re
import uuid
from datetime import datetime, timedelta, timezone

import httpx
import pytest
from sqlalchemy.exc import DBAPIError

from app.api.deps import get_candidate_db, get_current_candidate, get_public_db
from app.core.db import superadmin_scope
from app.main import app
from app.models.enums import Role
from app.services.leadership import job_inputs, role_gate
from tests import job_setup_api_fixtures as http
from tests import skills_fixtures as fx
from tests.role_fixtures import confirm_role_committed

SKILLS = [
    ("must_have", "Python", True, "sutra", None, "Shipped a Python service."),
    ("behavioural", "Ownership", True, "sutra", None, "Owned an incident end to end."),
]
CEO_ANSWERS = {
    "business_direction": "Open two new lending regions this year.",
    "leadership_expectations": "Explains trade-offs to the board in plain words.",
    "judged_on": "Settlement files are reconciled before the next posting run.",
    "expected_results": [{"outcome": "Cut the settlement backlog", "measure": "to 10 open breaks"}],
}
HEAD_ANSWERS = {
    "function_mandate": "Own every settlement pipeline from file to ledger.",
    "leadership_expectations": "Explains trade-offs to the engineers and the board.",
    "judged_on": "Settlement files are reconciled before the next posting run.",
    "expected_results": [{"outcome": "Cut the settlement backlog", "measure": "to 50 open breaks"}],
}


@pytest.fixture
async def world():
    worlds: list[fx.World] = []

    async def _make(**kwargs) -> fx.World:
        kwargs.setdefault("role_confirmed", False)
        kwargs.setdefault("skills", SKILLS)
        kwargs.setdefault("saved", True)
        kwargs.setdefault("lifecycle_state", "FINALIZED")
        kwargs.setdefault(
            "extra_users",
            [(role, role) for role in (
                "recruiter", "hr_manager", "recruitment_manager", "hiring_manager",
                "interview_manager", "ceo", "md",
            )],
        )
        w = await fx.seed(**kwargs)
        worlds.append(w)
        return w

    async def _public_db():
        async with fx.sessions()() as session:
            async with session.begin():
                async with superadmin_scope(session):
                    yield session

    app.dependency_overrides[get_public_db] = _public_db
    yield _make
    app.dependency_overrides.pop(get_public_db, None)
    for w in worlds:
        await http.drop(w)


def _leaders(w: fx.World, suffix: str = "") -> str:
    return f"{http.JOBS}/{w.job}/leaders{suffix}"


def _brief(w: fx.World, suffix: str = "") -> str:
    return f"{http.JOBS}/{w.job}/role-brief{suffix}"


async def _invite(api: http.Api, w: fx.World, leader_type: str = "ceo", **extra) -> dict:
    email = f"{leader_type}-{uuid.uuid4().hex[:8]}@example.com"
    response = await api.http.post(
        _leaders(w),
        json={"leader_type": leader_type, "name": f"Leader {leader_type}", "email": email, **extra},
    )
    assert response.status_code == 201, response.text
    return next(i for i in response.json()["invites"] if i["email"] == email)


async def _mail(w: fx.World, email_type: str) -> list[dict]:
    return await http.read(
        "SELECT recipient_email, subject, body, status, candidate_id FROM email_log "
        "WHERE tenant_id = :t AND email_type = :e ORDER BY created_at, id",
        t=w.tenant, e=email_type,
    )


async def _token(w: fx.World, email: str) -> str:
    """The link as its holder has it: out of the latest email to them."""
    bodies = await http.read(
        "SELECT body FROM email_log WHERE tenant_id = :t AND recipient_email = :r "
        "AND email_type IN ('leader_invite', 'leader_reminder') ORDER BY created_at",
        t=w.tenant, r=email,
    )
    return re.search(r"/leader/(\S+)", bodies[-1]["body"]).group(1)


async def _put(api: http.Api, token: str, answers: dict, *, submit: bool) -> httpx.Response:
    return await api.http.put(
        f"/api/v1/leader-inputs/{token}", json={"answers": answers, "submit": submit}
    )


async def _confirm(api: http.Api, w: fx.World) -> dict:
    brief = (await api.http.get(_leaders(w))).json()["brief"]
    texts = {t["topic"]: t["text"] for t in brief["topics"]}
    edits = {
        "function_mandate": "Own the settlement pipelines.",
        "judged_on": "Files are reconciled before the next posting run.",
        "expected_results": "Settlement backlog cut: to 10 open breaks",
    }
    missing = {t: text for t, text in edits.items() if not texts.get(t)}
    if missing:
        edited = await api.http.put(
            _brief(w), json={"version": brief["version"], "topics": missing}
        )
        assert edited.status_code == 200, edited.text
        brief = edited.json()["brief"]
    response = await api.http.post(_brief(w, "/confirm"), json={"version": brief["version"]})
    assert response.status_code == 200, response.text
    return response.json()["brief"]


# ── The invitation's life ────────────────────────────────────────────────────


async def test_a_leader_is_invited_answers_and_may_change_the_answer(world) -> None:
    w = await world()
    async with http.api(w) as api:
        invite = await _invite(api, w)
        assert invite["status"] == "invited"
        (mail,) = await _mail(w, "leader_invite")
        assert mail["recipient_email"] == invite["email"] and mail["candidate_id"] is None
        assert http.recorded("pickready.send_lifecycle_email")
        token = await _token(w, invite["email"])
        stored = await http.read(
            "SELECT token_hash FROM job_leader_invites WHERE job_id = :j", j=w.job
        )
        assert token not in str(stored)

        opened = await api.http.get(f"/api/v1/leader-inputs/{token}")
        assert opened.status_code == 200, opened.text
        assert opened.json()["job_title"] == "Senior Data Engineer"
        assert [q["topic"] for q in opened.json()["questions"]] == list(
            job_inputs.TOPICS_FOR_TYPE["ceo"]
        )
        assert (await api.http.get(_leaders(w))).json()["invites"][0]["status"] == "opened"

        # Autosave keeps a half-written answer and puts nothing in the brief.
        draft = await _put(api, token, {"business_direction": "Open"}, submit=False)
        assert draft.status_code == 200 and draft.json()["has_unsent_changes"] is True
        assert (await api.http.get(_leaders(w))).json()["brief"]["version"] == 0
        short = await _put(api, token, {"business_direction": "Open"}, submit=True)
        assert short.status_code == 422 and "Business direction" in short.json()["detail"]

        sent = await _put(api, token, CEO_ANSWERS, submit=True)
        assert sent.status_code == 200 and sent.json()["submitted_at"]
        changed = {**CEO_ANSWERS, "judged_on": "The ledger closes on the first working day."}
        assert (await _put(api, token, changed, submit=True)).status_code == 200
        out = (await api.http.get(_leaders(w))).json()

    versions = await http.read(
        "SELECT version, answers_json, submitted_at FROM job_leader_inputs "
        "WHERE job_id = :j ORDER BY version",
        j=w.job,
    )
    assert [v["version"] for v in versions] == [1, 2]
    assert versions[0]["answers_json"]["judged_on"] == CEO_ANSWERS["judged_on"]
    assert out["invites"][0]["status"] == "submitted"
    judged = next(t for t in out["brief"]["topics"] if t["topic"] == "judged_on")
    assert judged["text"] == changed["judged_on"]
    assert [s["name"] for s in judged["said"]] == ["Leader ceo"]
    assert len(await _mail(w, "leader_submitted")) == 2


async def test_a_submission_cannot_be_rewritten_in_the_database(world) -> None:
    w = await world()
    async with http.api(w) as api:
        invite = await _invite(api, w)
        await _put(api, await _token(w, invite["email"]), CEO_ANSWERS, submit=True)
    with pytest.raises(DBAPIError, match="insert-only|permission denied"):
        await http.sql(w, "UPDATE job_leader_inputs SET version = 9 WHERE job_id = :j", j=w.job)


async def test_expired_replaced_and_withdrawn_links_answer_410_in_words(world) -> None:
    w = await world()
    async with http.api(w) as api:
        invite = await _invite(api, w)
        first = await _token(w, invite["email"])
        assert (await _put(api, first, {"judged_on": "kept"}, submit=False)).status_code == 200
        assert (await api.http.post(_leaders(w, f"/{invite['id']}/resend"))).status_code == 200
        second = await _token(w, invite["email"])
        replaced = await api.http.get(f"/api/v1/leader-inputs/{first}")
        assert (replaced.status_code, replaced.json()["detail"]) == (410, job_inputs.LINK_REPLACED)
        live = await api.http.get(f"/api/v1/leader-inputs/{second}")
        assert live.json()["answers"]["judged_on"] == "kept"

        await http.sql(
            w, "UPDATE job_leader_invites SET expires_at = now() - interval '1 minute' "
            "WHERE job_id = :j", j=w.job,
        )
        expired = await _put(api, second, CEO_ANSWERS, submit=True)
        assert (expired.status_code, expired.json()["detail"]) == (410, job_inputs.LINK_EXPIRED)

        await http.sql(
            w, "UPDATE job_leader_invites SET expires_at = now() + interval '1 day' "
            "WHERE job_id = :j", j=w.job,
        )
        assert (await api.http.post(_leaders(w, f"/{invite['id']}/revoke"))).status_code == 200
        revoked = await api.http.get(f"/api/v1/leader-inputs/{second}")
        assert (revoked.status_code, revoked.json()["detail"]) == (410, job_inputs.LINK_REVOKED)

        forged = second[:-4] + ("0000" if not second.endswith("0000") else "1111")
        for wrong in (forged, "nonsense", f"{uuid.uuid4().hex}.1.abc"):
            assert (await api.http.get(f"/api/v1/leader-inputs/{wrong}")).status_code == 404


async def test_a_seat_past_its_due_date_is_overdue_and_a_new_date_reopens_it(world) -> None:
    w = await world()
    async with http.api(w) as api:
        invite = await _invite(api, w)
        await http.sql(
            w, "UPDATE job_leader_invites SET due_at = now() - interval '1 hour' "
            "WHERE job_id = :j", j=w.job,
        )
        assert (await api.http.get(_leaders(w))).json()["invites"][0]["status"] == "overdue"
        later = (datetime.now(timezone.utc) + timedelta(days=3)).isoformat()
        moved = await api.http.patch(_leaders(w, f"/{invite['id']}"), json={"due_at": later})
        assert moved.status_code == 200 and moved.json()["invites"][0]["status"] == "invited"
        past = await api.http.patch(
            _leaders(w, f"/{invite['id']}"), json={"due_at": "2020-01-01T00:00:00Z"}
        )
        again = await api.http.post(
            _leaders(w),
            json={"leader_type": "md", "name": "Again", "email": invite["email"].upper()},
        )
    assert past.status_code == 422
    assert again.status_code == 409


async def test_the_sweep_reminds_a_quiet_leader_with_the_same_link_and_marks_the_late(world) -> None:
    from app.workers.tasks_leader_inputs import remind_job_leaders

    w = await world()
    async with http.api(w) as api:
        invite = await _invite(api, w)
        token = await _token(w, invite["email"])
        await asyncio.to_thread(remind_job_leaders)
        assert await _mail(w, "leader_reminder") == []
        await http.sql(
            w, "UPDATE job_leader_invites SET created_at = now() - interval '4 days', "
            "due_at = now() - interval '1 hour' WHERE job_id = :j", j=w.job,
        )
        await asyncio.to_thread(remind_job_leaders)
        await asyncio.to_thread(remind_job_leaders)
        assert len(await _mail(w, "leader_reminder")) == 1
        assert await _token(w, invite["email"]) == token
    rows = await http.read(
        "SELECT status, reminder_count FROM job_leader_invites WHERE job_id = :j", j=w.job
    )
    assert rows == [{"status": "overdue", "reminder_count": 1}]


# ── The brief, its disagreements and its confirmation ────────────────────────


async def test_a_disagreement_blocks_confirmation_until_the_company_decides(world) -> None:
    w = await world()
    async with http.api(w) as api:
        ceo = await _invite(api, w, "ceo")
        head = await _invite(api, w, "functional_head")
        await _put(api, await _token(w, ceo["email"]), CEO_ANSWERS, submit=True)
        await _put(api, await _token(w, head["email"]), HEAD_ANSWERS, submit=True)
        brief = (await api.http.get(_leaders(w))).json()["brief"]
        assert [c["topic"] for c in brief["conflicts"]] == ["expected_results"]
        assert {s["text"] for s in brief["conflicts"][0]["statements"]} == {
            "Cut the settlement backlog: to 10 open breaks",
            "Cut the settlement backlog: to 50 open breaks",
        }
        assert len(await _mail(w, "leader_conflict")) == 1
        refused = await api.http.post(_brief(w, "/confirm"), json={"version": brief["version"]})
        assert refused.status_code == 409
        assert "settle the disagreement on: Expected results" in refused.json()["detail"]

        settled = await api.http.put(
            _brief(w),
            json={
                "version": brief["version"],
                "topics": {"expected_results": "Cut the settlement backlog: to 20 open breaks"},
            },
        )
        assert settled.status_code == 200 and settled.json()["brief"]["conflicts"] == []
        stale = await api.http.post(_brief(w, "/confirm"), json={"version": brief["version"]})
        assert stale.status_code == 409 and "changed while you were reading" in stale.json()["detail"]
        version = settled.json()["brief"]["version"]
        confirmed = await api.http.post(_brief(w, "/confirm"), json={"version": version})
        assert confirmed.status_code == 200, confirmed.text
        assert confirmed.json()["brief"]["confirmed_by"] == "Person client"

        # Confirmed is final, for the company and for the leader.
        late = await _put(api, await _token(w, ceo["email"]), CEO_ANSWERS, submit=True)
        assert late.status_code == 409
        view = await api.http.get(f"/api/v1/leader-inputs/{await _token(w, ceo['email'])}")
        assert view.json()["role_confirmed"] is True
        edit = await api.http.put(
            _brief(w), json={"version": version, "topics": {"judged_on": "Something else"}}
        )
        assert edit.status_code == 409
    assert {m["recipient_email"] for m in await _mail(w, "role_confirmed")} == {
        ceo["email"], head["email"],
    }
    assert "\u2014" not in json.dumps([m["body"] for m in await _mail(w, "role_confirmed")])


async def test_withdrawing_a_leader_takes_their_words_out_of_the_brief(world) -> None:
    w = await world()
    async with http.api(w) as api:
        ceo = await _invite(api, w, "ceo")
        head = await _invite(api, w, "functional_head")
        await _put(api, await _token(w, ceo["email"]), CEO_ANSWERS, submit=True)
        await _put(api, await _token(w, head["email"]), HEAD_ANSWERS, submit=True)
        out = (await api.http.post(_leaders(w, f"/{head['id']}/revoke"))).json()
    assert out["brief"]["conflicts"] == []
    results = next(t for t in out["brief"]["topics"] if t["topic"] == "expected_results")
    assert [s["name"] for s in results["said"]] == ["Leader ceo"]
    kept = await http.read("SELECT id FROM job_leader_inputs WHERE job_id = :j", j=w.job)
    assert len(kept) == 2


# ── Who may do what ──────────────────────────────────────────────────────────


@pytest.mark.parametrize("role", ["recruiter", "interview_manager", "ceo", "md"])
async def test_the_other_roles_are_refused_everything(world, role) -> None:
    w = await world()
    body = {"leader_type": "ceo", "name": "Someone", "email": "someone@example.com"}
    async with http.api(w) as api:
        api.acting_as(role, Role(role))
        answers = [
            await api.http.get(_leaders(w)),
            await api.http.post(_leaders(w), json=body),
            await api.http.put(_brief(w), json={"version": 0, "topics": {"judged_on": "x"}}),
            await api.http.post(_brief(w, "/confirm"), json={"version": 0}),
        ]
    assert [a.status_code for a in answers] == [403] * 4


async def test_a_hiring_manager_reads_and_the_managers_run_it(world) -> None:
    w = await world()
    body = {"leader_type": "ceo", "name": "Someone", "email": "someone@example.com"}
    async with http.api(w) as api:
        api.acting_as("hiring_manager", Role.hiring_manager)
        assert (await api.http.get(_leaders(w))).status_code == 200
        assert (await api.http.post(_leaders(w), json=body)).status_code == 403
        assert (
            await api.http.post(_brief(w, "/confirm"), json={"version": 0})
        ).status_code == 403
        for role in ("hr_manager", "recruitment_manager"):
            api.acting_as(role, Role(role))
            await _invite(api, w, "cxo")
    assert len(await _mail(w, "leader_invite")) == 2


async def test_another_tenants_job_is_a_404_and_its_rows_are_invisible(world) -> None:
    mine, theirs = await world(), await world()
    async with http.api(theirs) as api:
        await _invite(api, theirs)
    async with http.api(mine) as api:
        assert (await api.http.get(_leaders(theirs))).status_code == 404
        assert (await api.http.get(_leaders(mine))).json()["invites"] == []


# ── THE GATE ─────────────────────────────────────────────────────────────────


async def _applicant(w: fx.World, status: str) -> tuple[uuid.UUID, uuid.UUID]:
    candidate, link = uuid.uuid4(), uuid.uuid4()
    await http.sql(
        w, "INSERT INTO candidates (id, full_name, email, consent_databank, created_at) "
        "VALUES (:c, 'John Doe', :e, false, now() - interval '1 day')",
        c=candidate, e=f"{candidate.hex[:10]}@example.com",
    )
    await http.sql(
        w, "INSERT INTO job_candidate_links (id, tenant_id, job_id, candidate_id, source, status) "
        "VALUES (:l, :t, :j, :c, 'fresh', :s)",
        l=link, t=w.tenant, j=w.job, c=candidate, s=status,
    )
    return candidate, link


async def test_publish_is_refused_until_the_role_is_confirmed(world) -> None:
    w = await world()
    async with http.api(w) as api:
        refused = await api.http.post(f"{http.JOBS}/{w.job}/publish")
        assert refused.status_code == 409
        assert refused.json()["detail"] == (
            "Before this job can be published, confirm the role on the Leaders tab."
        )
        setup = (await api.http.get(http.SETUP.format(job=w.job))).json()
        assert setup["publish_blocked_reason"] == refused.json()["detail"]
        assert http.recorded("pickready.run_matching") == []
        await _confirm(api, w)
        allowed = await api.http.post(f"{http.JOBS}/{w.job}/publish")
    assert allowed.status_code == 200, allowed.text


async def test_no_path_reaches_a_candidate_before_the_role_is_confirmed(world) -> None:
    """One job in the state a direct database write could leave: live, with
    applicants, and never confirmed. Every path refuses; confirming opens them."""
    w = await world()
    await http.demo(w)
    await http.sql(
        w, "UPDATE jobs SET ratified_at = now(), status = 'ratified', posting_start_date = now(), "
        "lifecycle_state = 'PUBLISHED', assessment_status = 'ready_for_candidates' WHERE id = :j",
        j=w.job,
    )
    _c1, applied = await _applicant(w, "applied")
    _c2, sourced = await _applicant(w, "sourced")
    compose = {
        "job_id": str(w.job), "link_ids": [str(applied)], "mode": "manual",
        "subject": "Hello", "body": "About the role.",
    }
    later = (datetime.now(timezone.utc) + timedelta(days=2)).isoformat()
    interview = {"stage_name": "First round", "scheduled_at": later}

    async def _staff(api: http.Api) -> dict[str, httpx.Response]:
        post = api.http.post
        return {
            "outreach_preview": await post("/api/v1/outreach/preview", json=compose),
            "outreach_send": await post("/api/v1/outreach/send", json=compose),
            "email_draft": await post(
                "/api/v1/emails/draft",
                json={"email_type": "shortlist", "link_ids": [str(applied)]},
            ),
            "databank_invite": await post(
                f"{http.JOBS}/{w.job}/candidates/databank/invite",
                json={"link_ids": [str(sourced)]},
            ),
            "interview": await post(
                f"/api/v1/candidates/links/{applied}/interviews", json={"scheduled_at": later}
            ),
            "interview_round": await post(
                f"/api/v1/pipeline/applications/{applied}/schedule-interview", json=interview
            ),
            "assessment_invite": await post(
                f"/api/v1/pipeline/jobs/{w.job}/select-candidates",
                json={"link_ids": [str(applied)]},
            ),
        }

    async with http.api(w) as api:
        before = await _staff(api)
        assert {k: r.status_code for k, r in before.items()} == dict.fromkeys(before, 409), {
            k: r.text for k, r in before.items()
        }
        assert {r.json()["detail"] for r in before.values()} == {role_gate.NOT_CONFIRMED_DETAIL}
        assert (await api.http.get(f"{http.JOBS}/public/{w.job}")).status_code == 404
        assert await http.read(
            "SELECT id FROM email_log WHERE job_id = :j", j=w.job
        ) == []
        assert http.dispatch.recorded() == []

        await _confirm(api, w)
        after = await _staff(api)
        assert all(r.status_code < 300 for r in after.values()), {
            k: r.text for k, r in after.items() if r.status_code >= 300
        }
        assert (await api.http.get(f"{http.JOBS}/public/{w.job}")).status_code == 200


async def test_the_portal_hides_an_unconfirmed_job_and_refuses_an_application(world) -> None:
    from app.api.deps import CurrentUser
    from app.core.security import AUDIENCE_CANDIDATE

    w = await world()
    await http.sql(
        w, "UPDATE jobs SET ratified_at = now(), status = 'ratified', posting_start_date = now() "
        "WHERE id = :j", j=w.job,
    )
    person = uuid.uuid4()
    await http.sql(
        w, "INSERT INTO users (id, email, full_name, role, status) "
        "VALUES (:u, :e, 'John Doe', 'candidate', 'active')",
        u=person, e=f"{person.hex[:10]}@example.com",
    )
    candidate, _link = await _applicant(w, "sourced")
    await http.sql(w, "UPDATE candidates SET user_id = :u WHERE id = :c", u=person, c=candidate)

    async def _db():
        async with fx.sessions()() as session:
            async with session.begin():
                async with superadmin_scope(session):
                    yield session

    async def _seen(api: http.Api) -> list[int | bool]:
        board = (await api.http.get("/api/v1/portal/jobs?all_jobs=true")).json()
        apply = await api.http.post(f"/api/v1/portal/jobs/{w.job}/apply", data={"validation": "{}"})
        return [
            str(w.job) in json.dumps(board),
            (await api.http.get(f"/api/v1/portal/jobs/{w.job}")).status_code,
            (await api.http.get(f"/api/v1/portal/jobs/{w.job}/apply-context")).status_code,
            apply.status_code,
        ]

    try:
        async with http.api(w) as api:
            app.dependency_overrides[get_current_candidate] = lambda: CurrentUser(
                user_id=person, tenant_id=None, role=Role.candidate, audience=AUDIENCE_CANDIDATE
            )
            app.dependency_overrides[get_candidate_db] = _db
            assert await _seen(api) == [False, 404, 404, 404]
            await confirm_role_committed(fx.sessions(), w.job)
            board, job, context, apply = await _seen(api)
            assert (board, job, context) == (True, 200, 200)
            # Past the gate: refused now only for the answers it did not send.
            assert apply == 422
    finally:
        await http.sql(w, "DELETE FROM candidates WHERE id = :c", c=candidate)
        await http.sql(w, "DELETE FROM users WHERE id = :u", u=person)


async def test_the_outbox_itself_refuses_a_candidate_email_about_an_unconfirmed_job(world) -> None:
    from app.services import email_outbox

    w = await world()
    candidate, link = await _applicant(w, "applied")

    async def _queue(session, job):
        return await email_outbox.queue_candidate_email(
            session, tenant_id=w.tenant, email_type="shortlist", recipient_email="x@example.com",
            candidate_id=candidate, job_id=w.job, link_id=link, subject="s", body="b",
            generated_by_ai=False, edited_by_human=False, sent_by=None,
        )

    with pytest.raises(role_gate.RoleNotConfirmed):
        await fx.run_as(w, _queue)
    await confirm_role_committed(fx.sessions(), w.job)
    assert await fx.run_as(w, _queue) is not None


# ── The brief reaches the questions ──────────────────────────────────────────


async def test_the_confirmed_brief_reaches_the_question_writers_request(world, monkeypatch) -> None:
    """Confirmed AFTER Save Skills: the contract is re-frozen with the brief,
    and the text is in the request the question writer is sent."""
    from app.services import assessment_contract, llm_router
    from app.services.assessment_formats import composition
    from app.services.assessment_questions import generate

    w = await world()
    sent: list[dict] = []

    async def _model(_task, messages, **_kwargs):
        sent.append(json.loads(messages[1]["content"]))
        return json.dumps({"questions": [{"index": 0, "prompt": "Tell me about a pipeline you fixed, what you decided and what happened next."}]})

    monkeypatch.setattr(llm_router, "invoke_llm", _model)

    async def _before(session, _job):
        return await assessment_contract.load_contract(session, w.job)

    unconfirmed = await fx.run_as(w, _before)
    assert unconfirmed.leadership is None
    async with http.api(w) as api:
        ceo = await _invite(api, w, "ceo")
        await _put(api, await _token(w, ceo["email"]), CEO_ANSWERS, submit=True)
        await _confirm(api, w)

    async def _write(session, job):
        contract = await assessment_contract.load_contract(session, w.job)
        skill = contract.skills[0]
        slot = composition.Slot(
            index=0, competency_id=skill.id, skill_name=skill.name, category=skill.bucket,
            question_type="conversational", planned_family="conversational", weight=1.0,
            time_allocation_seconds=180,
        )
        await generate._write_prose(
            session, job=job, contract=contract, slots=[slot],
            skills={s.id: s for s in contract.skills}, resume_excerpt="", resume_text="",
            project_evidence="",
        )
        return contract

    contract = await fx.run_as(w, _write)
    assert contract.digest != unconfirmed.digest
    lines = {(line["topic"], line["text"]) for line in sent[0]["role_brief"]}
    assert ("What the role will be judged on", CEO_ANSWERS["judged_on"]) in lines
    assert ("Expected results", "Cut the settlement backlog: to 10 open breaks") in lines
    assert ("The function's mandate", "Own the settlement pipelines.") in lines
    assert {line["parameter"] for line in sent[0]["role_brief"]} == {
        "Job-based requirements", "Functional alignment", "Business match", "Performance outcomes",
    }


# ── The closed role, and the migration ───────────────────────────────────────


async def test_closing_a_role_emails_each_live_applicant_once(world) -> None:
    from app.workers.tasks_leader_inputs import send_closure_emails

    w = await world(role_confirmed=True)
    _c1, applied = await _applicant(w, "applied")
    await _applicant(w, "rejected")
    await _applicant(w, "sourced")
    async with http.api(w) as api:
        assert (await api.http.post(f"{http.JOBS}/{w.job}/publish")).status_code == 200
        closed = await api.http.post(f"{http.JOBS}/{w.job}/close", json={"reason": "Filled"})
        assert closed.status_code == 200, closed.text
        (task,) = http.recorded("pickready.send_closure_emails")
        await asyncio.to_thread(send_closure_emails, *task.args)
        await asyncio.to_thread(send_closure_emails, *task.args)
    rows = await http.read(
        "SELECT job_candidate_link_id FROM email_log WHERE job_id = :j "
        "AND email_type = 'application_closed'", j=w.job,
    )
    assert rows == [{"job_candidate_link_id": applied}]


async def test_the_migration_confirms_only_the_jobs_that_were_already_published(world) -> None:
    path = pathlib.Path(__file__).parents[1] / "alembic/versions/0153_leader_inputs.py"
    spec = importlib.util.spec_from_file_location("m0153", path)
    migration = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(migration)
    live, draft = await world(), await world()
    await http.sql(live, "UPDATE jobs SET ratified_at = now() WHERE id = :j", j=live.job)
    await http.sql(live, migration.BACKFILL_SQL)
    rows = await http.read(
        "SELECT job_id, confirmed_by, confirmed_at IS NOT NULL AS confirmed, note "
        "FROM job_role_briefs WHERE job_id IN (:a, :b)", a=live.job, b=draft.job,
    )
    assert rows == [{
        "job_id": live.job, "confirmed_by": None, "confirmed": True,
        "note": "confirmed before leader inputs existed",
    }]
