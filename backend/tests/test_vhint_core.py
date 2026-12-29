"""V-HINT Analysis: words, limits, facts, grading, the lock and the routes.

Phase 4 plan steps 1 to 3 (docs/history/rebuild/phase-4-v-hint.md).
"""
from __future__ import annotations

import asyncio
import io
import importlib.util
import json
import pathlib
import uuid
from datetime import datetime, timezone

import pytest
from pypdf import PdfReader
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from app.core.db import superadmin_scope
from app.models.enums import Role
from app.schemas.vhint_report import VHintReport
from app.services import erasure, llm_router, rating
from app.services.vhint import facts, generation, join_stay, pdf, spec, text_rules
from app.workers import dispatch, tasks
from app.workers.runtime import TaskContext
from harness.doubles.vhint_model import OUTCOMES, Model
from tests import conversation_world as cw
from tests import interview_world as iw
from tests import job_setup_api_fixtures as http
from tests import skills_fixtures as fx
from tests.candidate_session import close_candidate_session, create_candidate_session

#: What the runtime hands a task on its first attempt.
FIRST = TaskContext(run_id="", name="", attempt=1, max_attempts=1)

#: The hiring manager's Join and Stay inputs (spec section 18.3), less the
#: role offer, which the suggestion fills and the manager then edits.
JOIN_STAY = {
    "stay_horizon_years": 3,
    "needed_by_date": "2031-07-19",
    "max_notice_days": 30,
    "notice_buyout_allowed": True,
    "notice_buyout_limit_inr": 150000,
    "decision_days_after_final_round": 5,
}
ROLE_OFFER = {
    key: {"level": "Offered", "example": None} for key in join_stay.DRIVER_KEYS
} | {"pay_path": {"level": "Partly", "example": "Reviewed once a year"}}
PAY = {"pay_min_inr": 1_000_000, "pay_max_inr": 1_400_000}

#: Words a candidate typed into private answers: no employer account may ever
#: read them (build document section 6, step 5).
PRIVATE = "Kavitha in payroll said the night shifts are brutal"
ANSWERS = {
    "urgency": {"choices": ["I am waiting for the right role"], "explanation": "Stable job now."},
    "top_three": {"choices": ["Career growth", "Role", "Pay"], "explanation": PRIVATE},
    "leave_reason": {"choices": ["Growth"], "explanation": PRIVATE},
    "counter_fix": {"choices": ["I might stay"], "explanation": PRIVATE},
    "other_offers": {"choices": ["No"], "explanation": None},
    "two_offers": {"choices": ["Role"], "explanation": PRIVATE},
    "heard": {"choices": ["Work hours and load"], "explanation": PRIVATE},
    "growth": {"choices": ["Leading a team"], "explanation": None},
    "manager": {"choices": ["Close guidance"], "explanation": None},
    "must_be_true": {"choices": ["A clear path to grow", "A supportive manager"],
                     "explanation": "A manager who teaches."},
}


# ── Pure rules ───────────────────────────────────────────────────────────────


def test_the_migration_carries_the_same_words_as_the_code() -> None:
    path = pathlib.Path(__file__).parents[1] / "alembic/versions/0140_vhint_core_data_model.py"
    module = importlib.util.module_from_spec(
        found := importlib.util.spec_from_file_location("m0140", path)
    )
    found.loader.exec_module(module)
    assert module.WORK_MODES == spec.WORK_MODES
    assert module.PHRASES == rating.GRADES
    assert module.RECOMMENDATIONS == rating.NEXT_ROUND_LABELS
    latest = pathlib.Path(__file__).parents[1] / "alembic/versions/0179_vhint_v14.py"
    later = importlib.util.module_from_spec(
        found := importlib.util.spec_from_file_location("m0179", latest)
    )
    found.loader.exec_module(later)
    assert set(spec.DECISIONS) <= {*module.DECISIONS, *later.NEW_DECISIONS}
    assert spec.NO_RECOMMENDATION == later.NOT_GIVEN


@pytest.mark.parametrize("limit", [spec.PROBE_MAX_WORDS, spec.OUTCOME_MAX_WORDS])
def test_a_text_over_the_limit_is_a_defect_and_never_truncated(limit: int) -> None:
    assert not text_rules.check_text("word " * limit, location="x", limit=limit)
    found = text_rules.check_text("word " * (limit + 1), location="x", limit=limit)
    assert [d.type for d in found] == ["word_limit"]


def test_facts_compare_in_words() -> None:
    out = facts.compute(
        application={"expected_ctc": "12 LPA", "notice_period": "90 days", "current_ctc": None},
        profile={"work_mode": ["Work From Home (WFH)"], "documents_available": ["PAN card"]},
        pay_min_inr=None,
        pay_max_inr=1_000_000,
        joining_window_days=30,
        work_mode=None,
        work_location=None,
        parsed_fields=None,
    )
    assert out["expected_pay"]["vs_requirement"] == "Above range"
    assert out["notice"]["vs_requirement"] == "Longer than required"
    assert out["work_mode_location"]["vs_requirement"] == "Job requirement not set"
    assert out["current_pay"] == "Not answered"
    assert out["documents"]["pan"] == "Yes"


# ── The database and the routes ──────────────────────────────────────────────


@pytest.fixture
async def world():
    w = await fx.seed(
        extra_users=[("recruiter", "recruiter"), ("hiring_manager", "hiring_manager")]
    )
    # The writer reserves the report's credits before its model call; a
    # demonstration tenant is never refused, so the analysis is written.
    await http.demo(w)
    yield w
    await http.drop(w)


async def _application(w: fx.World) -> uuid.UUID:
    """One graded application: a finished conversation on a job whose one skill
    is a Must-have, and its functional report."""
    candidate, profile, link, report = (uuid.uuid4() for _ in range(4))
    async with fx.sessions()() as session:
        async with session.begin():
            async with superadmin_scope(session):
                for statement in (
                    "INSERT INTO candidates (id, tenant_id, email, full_name) "
                    "VALUES (:c, :t, :e, 'Asha Rao')",
                    "INSERT INTO profiles (id, candidate_id, resume_text) "
                    "VALUES (:p, :c, 'Python.')",
                    "INSERT INTO job_candidate_links (id, tenant_id, job_id, candidate_id, "
                    "profile_id, source, status) VALUES (:l, :t, :j, :c, :p, 'fresh', 'applied')",
                    "INSERT INTO job_competencies (id, tenant_id, job_id, category, name, "
                    "required_level, ordinal, is_active, authored_by, observable_evidence, "
                    "description) SELECT CAST(:k AS uuid), CAST(:t AS uuid), CAST(:j AS uuid), "
                    "'must_have', 'Python', 82, 1, true, "
                    "'human', 'Ships services.', 'Ships services.' WHERE NOT EXISTS "
                    "(SELECT 1 FROM job_competencies WHERE job_id = CAST(:j AS uuid))",
                    "INSERT INTO assessment_conversations (id, tenant_id, job_id, "
                    "job_candidate_link_id, grade, status, completed_at) "
                    "VALUES (:v, :t, :j, :l, 'non_managerial', 'completed', now())",
                    "INSERT INTO functional_skills_reports (id, tenant_id, job_id, "
                    "job_candidate_link_id, grade, overall_summary, overall_score, "
                    "must_have_failed, synthesized_at) VALUES (:r, :t, :j, :l, "
                    "'non_managerial', 'Summary.', 82, false, now())",
                    "INSERT INTO report_dimensions (id, tenant_id, report_id, category, name, "
                    "score, remark, ordinal) VALUES (:d, :t, :r, 'must_have', 'Python', 82, "
                    "'Shipped services.', 1)",
                ):
                    await session.execute(
                        text(statement),
                        {
                            "c": candidate, "t": w.tenant, "e": f"{candidate.hex}@vh.invalid",
                            "p": profile, "l": link, "j": w.job, "r": report, "d": uuid.uuid4(),
                            "k": uuid.uuid4(), "v": uuid.uuid4(),
                        },
                    )
    return link


def _settings_url(w: fx.World, suffix: str = "") -> str:
    return f"/api/v2/vhint/jobs/{w.job}/settings{suffix}"


async def test_lock_then_generate(world, monkeypatch) -> None:
    w = world
    link = await _application(w)
    async with http.api(w) as api:
        # The Recruiter may not set the grade or lock (HM-controlled).
        await http.assign(w, "recruiter", "recruiter")
        api.acting_as("recruiter", Role.recruiter)
        assert (await api.http.put(_settings_url(w), json={"job_grade": "Junior"})).status_code == 403
        api.acting_as("client", Role.client)
        assert (await api.http.post(_settings_url(w, "/lock"))).status_code == 409
        graded = await api.http.put(_settings_url(w), json={"job_grade": "Junior"})
        assert graded.status_code == 200, graded.text
        monkeypatch.setattr(llm_router, "invoke_llm", Model())
        await asyncio.to_thread(tasks.suggest_vhint_outcomes, str(w.job))
        suggested = (await api.http.get(_settings_url(w))).json()["outcomes"]
        assert [o["source"] for o in suggested] == ["ai"] * spec.OUTCOME_COUNT

        # Section 3: the agents leave every target to the company, so the five
        # cannot be confirmed, and the lock waits for the confirmation.
        assert all("target" not in o for o in suggested)
        unconfirmed = await api.http.put(_settings_url(w), json={"results_confirmed": True})
        assert unconfirmed.status_code == 422 and "target" in unconfirmed.json()["detail"]
        refused = await api.http.post(_settings_url(w, "/lock"))
        assert refused.json()["detail"] == "Confirm the 5 agreed results before locking."
        confirmed = await api.http.put(
            _settings_url(w), json={"outcomes": OUTCOMES, "results_confirmed": True}
        )
        assert confirmed.json()["results_confirmed"] is True, confirmed.text
        refused = await api.http.post(_settings_url(w, "/lock"))
        assert refused.json()["detail"] == "Agree the meaning of the grades before locking."
        agreed = await api.http.put(_settings_url(w), json={"grades_agreed": True})
        assert agreed.json()["grades_agreed"] is True, agreed.text

        # Join and Stay (V-55): the lock waits for the pay range and the inputs.
        refused = await api.http.post(_settings_url(w, "/lock"))
        assert refused.status_code == 409
        assert refused.json()["detail"].startswith(
            "Answer the Join and Stay questions before locking: the pay range,"
        ), refused.text
        bad = await api.http.put(_settings_url(w), json={"join_stay": {"max_notice_days": 400}})
        assert bad.status_code == 422, bad.text
        queued = await api.http.post(_settings_url(w, "/suggest-join-stay"))
        assert queued.status_code == 202, queued.text
        await asyncio.to_thread(tasks.suggest_vhint_join_stay, str(w.job))
        offered = (await api.http.get(_settings_url(w))).json()["join_stay"]["role_offer"]
        assert set(offered) == set(join_stay.DRIVER_KEYS)
        assert {entry["level"] for entry in offered.values()} == {"Offered"}
        filled = await api.http.put(
            _settings_url(w), json=PAY | {"join_stay": JOIN_STAY | {"role_offer": ROLE_OFFER}}
        )
        assert filled.status_code == 200, filled.text
        assert filled.json()["join_stay"]["notice_buyout_limit_inr"] == 150000
        # Money stays with the people who may see pay.
        api.acting_as("recruiter", Role.recruiter)
        seen = await api.http.get(_settings_url(w))
        if seen.status_code == 200:
            assert seen.json()["join_stay"]["notice_buyout_limit_inr"] is None
            assert seen.json()["pay_min_inr"] is None
        api.acting_as("client", Role.client)

        locked = await api.http.post(_settings_url(w, "/lock"))
        assert locked.json()["lock_status"] == "Locked", locked.text
        assert [name for name, *_ in _recorded()][-1] == "pickready.generate_vhint_analysis"
        assert (await api.http.post(_settings_url(w, "/suggest-join-stay"))).status_code == 409
        # A grade or Join and Stay change after lock needs a reason.
        refused = await api.http.put(_settings_url(w), json={"job_grade": "Managerial"})
        assert refused.status_code == 422, refused.text
        refused = await api.http.put(
            _settings_url(w), json={"join_stay": {"stay_horizon_years": 5}}
        )
        assert refused.status_code == 422, refused.text

        await fx.run_as(
            w,
            lambda s, job: s.execute(
                text(
                    "INSERT INTO join_stay_answers (id, tenant_id, job_id, "
                    "job_candidate_link_id, answers_json, finished_at) VALUES "
                    "(:i, :t, :j, :l, CAST(:a AS jsonb), now())"
                ),
                {"i": uuid.uuid4(), "t": w.tenant, "j": w.job, "l": link,
                 "a": json.dumps(ANSWERS)},
            ),
        )
        monkeypatch.setattr(llm_router, "invoke_llm", Model())
        await asyncio.to_thread(tasks.generate_vhint_analysis, FIRST, str(link))
        content = await fx.run_as(
            w,
            lambda s, job: s.scalar(
                text("SELECT content_json FROM vhint_analyses WHERE job_candidate_link_id = :l"),
                {"l": link},
            ),
        )
        # Seven checks a part, each a grade word and one line of reason; the
        # questions and answers end with Join and Stay; no private words anywhere.
        block = content["join_stay"]
        for part in ("join", "stay"):
            assert len(block[part]["checks"]) == 7
            assert block[part]["grade"] in (*join_stay.GRADES, join_stay.NOT_ENOUGH)
        assert block["stay"]["label"] == "Likely to stay for 3 years"
        items = content["questions_answers"]["items"]
        js = [i for i in items if i["ref"].startswith("J")]
        assert js and js[0]["ref"] == "J1" and items[-len(js):] == js
        heard = next(i for i in js if i["question"].startswith("What have you heard"))
        assert heard["answer"] is None
        # The bare topic: the page and the PDF print the sentence around it once.
        assert heard["private_topic"] == "work hours and load"
        assert PRIVATE not in json.dumps(content) and "Kavitha" not in json.dumps(content)
        # Step 5: no employer account reads the words, on any route that shows answers.
        for path in (f"/api/v2/vhint/links/{link}", f"/api/v2/assessments/transcripts/links/{link}"):
            read = await api.http.get(path)
            assert read.status_code == 200, (path, read.text[:300])
            assert "Kavitha" not in read.text and "brutal" not in read.text, path
            assert "work hours and load" in read.text, path
        assert len(content["parts"][3]["items"]) == spec.OUTCOME_COUNT

        # With a reason the locked grade changes, as a new version.
        changed = await api.http.put(
            _settings_url(w), json={"job_grade": "Managerial", "reason": "The role grew."}
        )
        assert changed.status_code == 200, changed.text

    with pytest.raises(DBAPIError):
        await fx.run_as(
            w, lambda s, job: s.execute(text("UPDATE job_vhint_settings SET locked_at = NULL"))
        )

    # Closure removal takes the insert-only rows with the report they were
    # written from (spec section 15, criterion 14).
    counts = text(
        "SELECT (SELECT count(*) FROM vhint_analyses WHERE job_candidate_link_id = :l), "
        "(SELECT count(*) FROM join_stay_answers WHERE job_candidate_link_id = :l)"
    )
    async with fx.sessions()() as session:
        async with session.begin():
            async with superadmin_scope(session):
                before = (await session.execute(counts, {"l": link})).one()
                assert min(before) > 0, before
                await erasure.job_closure_erasure(session, job_id=w.job)
                assert tuple((await session.execute(counts, {"l": link})).one()) == (0, 0)


def _recorded() -> list[tuple]:
    return [(entry.name, entry.args) for entry in dispatch.recorded()]


async def test_suggested_outcomes_are_five_checkable_results_without_targets(monkeypatch) -> None:
    monkeypatch.setattr(llm_router, "invoke_llm", Model())
    job = type("J", (), {"title": "Data Engineer", "jd_markdown": "Run pipelines."})()
    suggested = await generation.suggest_outcomes(None, job=job, job_grade="Junior")
    assert [r["text"] for r in suggested.results] == [o["text"] for o in OUTCOMES]
    # The company sets every target: the agents never write one.
    assert all("target" not in r for r in suggested.results)
    assert suggested.capabilities == ["Teamwork"]


# ── Join and Stay: the candidate's step (spec section 18.4) ──────────────────


@pytest.fixture
async def candidate():
    if not await cw.reachable():
        pytest.skip("no database reachable")
    factory = cw.sessions()
    person = await create_candidate_session(factory)
    try:
        yield person
    finally:
        await close_candidate_session(factory, person)


async def test_the_candidate_answers_join_and_stay_without_seeing_the_employer_inputs(
    candidate,
) -> None:
    factory = cw.sessions()
    # An interview of the current format: an older one is restarted when it is
    # opened, which would clear the start this test sets.
    world = await iw.seed(factory, candidate_id=candidate.candidate_id)
    url = f"{cw.BASE}/conversations/links/{world.link}/join-stay"
    try:
        async with factory() as s:
            async with s.begin():
                async with superadmin_scope(s):
                    await s.execute(
                        text(
                            "INSERT INTO job_vhint_settings (id, tenant_id, job_id, "
                            "join_stay_json) VALUES (:i, :t, :j, CAST(:js AS jsonb))"
                        ),
                        {"i": uuid.uuid4(), "t": world.tenant, "j": world.job,
                         "js": json.dumps(JOIN_STAY | {"role_offer": ROLE_OFFER})},
                    )
        with cw.client(candidate) as client:
            got = client.get(url)
            assert got.status_code == 200, got.text
            body = got.json()
            assert body["due"] and not body["finished"] and body["answers"] == {}
            assert body["intro"] == join_stay.INTRO
            assert [q["key"] for q in body["questions"]] == list(join_stay.QUESTION_KEYS)
            assert {q["part"] for q in body["questions"]} == {"join", "stay"}
            counter = next(q for q in body["questions"] if q["key"] == "counter_fix")
            assert counter["options"] == ["Yes, I would stay", "I might stay", "No, I would still leave"]
            heard = next(q for q in body["questions"] if q["key"] == "heard")
            assert heard["private"] and heard["notice"] == join_stay.PRIVATE_NOTICE
            # Only the expected years cross; never the date, the offer or money.
            assert any("stay for 3 years" in q["text"] for q in body["questions"])
            for secret in ("2031-07-19", "stay_horizon", "needed_by", "role_offer",
                           "Reviewed once a year", "150000"):
                assert secret not in got.text, secret

            saved = client.put(url, json={"key": "urgency", "answer": {"choices": ["I am only exploring"]}})
            assert saved.status_code == 200, saved.text
            assert client.put(url, json={"key": "urgency", "answer": {"choices": ["Soon"]}}).status_code == 422
            assert client.put(url, json={"key": "salary", "answer": None}).status_code == 422
            skipped = client.put(url, json={"key": "other_offers", "answer": None})
            assert skipped.json()["answers"]["other_offers"] == {"skipped": True}
            scrubbed = client.put(url, json={"key": "heard", "answer": {
                "choices": ["Leadership"],
                "explanation": "I got married last year. Mr. Verma said the boss shouts.",
            }})
            assert scrubbed.json()["answers"]["heard"] == {
                "choices": ["Leadership"], "explanation": "[name removed] said the boss shouts.",
            }
            assert "2031-07-19" not in scrubbed.text

            # Once the assessment has begun the step is no longer due.
            await cw.set_conversation(factory, world, started_at=datetime.now(timezone.utc))
            assert client.get(url).json()["due"] is False
            done = client.post(f"{url}/finish")
            assert done.status_code == 200 and done.json()["finished"] is True

            await cw.set_conversation(factory, world, completed_at=datetime.now(timezone.utc))
            late = client.put(url, json={"key": "counter_fix", "answer": {"choices": ["I might stay"]}})
            assert late.status_code == 409, late.text
        rows = await cw.committed(
            factory,
            "SELECT answers_json, finished_at FROM join_stay_answers WHERE job_candidate_link_id = :l",
            l=str(world.link),
        )
        assert rows[0].finished_at is not None
        assert set(rows[0].answers_json) == {"urgency", "other_offers", "heard"}
    finally:
        await cw.cleanup(factory, world)
