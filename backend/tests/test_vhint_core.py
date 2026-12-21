"""V-HINT Analysis: words, limits, facts, grading, the lock and the routes.

Phase 4 plan steps 1 to 3 (docs/history/rebuild/phase-4-v-hint.md).
"""
from __future__ import annotations

import asyncio
import importlib.util
import json
import pathlib
import re
import uuid
from dataclasses import replace
from datetime import datetime, timezone

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from app.core.db import superadmin_scope
from app.models.enums import Role
from app.services import audit, bgv_runs, erasure, llm_router, rating, report_access
from app.services.siddhi import delivery
from app.services.vhint import facts, generation, grading, job_settings, join_stay, spec, text_rules
from app.workers import dispatch, tasks
from tests import conversation_world as cw
from tests import job_setup_api_fixtures as http
from tests import skills_fixtures as fx
from tests.candidate_session import close_candidate_session, create_candidate_session

OUTCOMES = [
    {"text": "Keep the nightly pipelines on time"},
    {"text": "Cut the repeat incidents"},
    {"text": "Hand over the on-call rota"},
    {"text": "Keep month-end close on schedule"},
    {"text": "Coach the junior engineers"},
]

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

#: The owner's sample shape (spec section 18.6): two jobs of about two years
#: left by choice, growth and manager style offered, pay path partly.
ANSWERS = {
    "notice": {"notice_days": 90, "negotiable": "Yes"},
    "other_offers": {"status": "None", "decision_date": None},
    "counter_offer": {"stance": "Would consider"},
    "interest_in_role": {"text": "The team lead path."},
    "keep_words": {"text": "A manager who teaches and a clear path."},
    "top_drivers": {"drivers": ["growth", "manager_style", "pay_path"]},
    "past_jobs": {"jobs": [
        {"employer": "Acme Labs", "from": "2019-01", "to": "2021-01",
         "reason": "Wanted to grow.", "ended_by": "My choice"},
        {"employer": "Beta Works", "from": "2021-02", "to": "2023-02",
         "reason": "No growth path left.", "ended_by": "My choice"},
    ]},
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
    assert module.DECISIONS == spec.DECISIONS


@pytest.mark.parametrize("limit", [spec.SUB_WORD_LIMIT, spec.PARAM_WORD_LIMIT])
def test_a_text_over_the_limit_is_a_defect_and_never_truncated(limit: int) -> None:
    assert not text_rules.check_text("word " * limit, location="x", limit=limit)
    found = text_rules.check_text("word " * (limit + 1), location="x", limit=limit)
    assert [d.type for d in found] == ["word_limit"]


def test_a_must_have_not_shown_caps_the_phrase() -> None:
    items = [grading.Item("Python", spec.MUST_HAVE_SUB, 95.0)]
    kwargs = dict(job_grade="Junior", items=items, outcome_statuses=["Reached"] * 5)
    assert grading.compute(must_have_failed=False, **kwargs).phrase == "Highly Matching"
    capped = grading.compute(must_have_failed=True, **kwargs)
    assert capped.phrase == "Partly Matching"
    assert capped.must_have_cap_applied


def test_facts_compare_in_words() -> None:
    out = facts.compute(
        application={"expected_ctc": "12 LPA", "notice_period": "90 days", "current_ctc": None},
        profile={"work_mode": ["Work From Home (WFH)"], "documents_available": ["PAN card"]},
        pay_min_inr=None,
        pay_max_inr=1_000_000,
        joining_window_days=30,
        work_mode=None,
        work_location=None,
    )
    assert out["expected_pay"]["vs_requirement"] == "Above range"
    assert out["notice"]["vs_requirement"] == "Longer than required"
    assert out["work_mode_location"]["vs_requirement"] == "Job requirement not set"
    assert out["current_pay"] == "Not answered"
    assert out["documents"]["pan"] == "Yes"


# ── A scripted model ─────────────────────────────────────────────────────────


class Model:
    """Answers the five V-HINT prompts from what each was sent. The first
    writing draft is one word over the sub-parameter limit; the first Join and
    Stay draft uses a banned word."""

    def __init__(self, *, long_drafts: int = 1) -> None:
        self.long_drafts = long_drafts
        self.writes = 0
        self.join_stay_writes = 0

    async def __call__(self, task_type, messages, *args, **kwargs):
        payload = json.loads(messages[1]["content"])
        if "join" in payload:
            self.join_stay_writes += 1
            opening = "A strong match." if self.join_stay_writes == 1 else "Open to a buy-out."
            return json.dumps({
                "join_paragraph": f"{opening} No other offer in progress.",
                "stay_paragraph": "Wants growth and a strong manager; the pay path is partly offered.",
                "next_round_questions": [
                    "What would a counter-offer need to include?",
                    "What growth plan would keep you here?",
                ],
            })
        if "six things" in messages[0]["content"]:
            return json.dumps({
                "role_offer": {
                    key: {"level": "Offered", "example": "Named in the description."}
                    for key in join_stay.DRIVER_KEYS
                }
            })
        if "evidence" in payload:
            return json.dumps(
                {
                    "tags": {i["id"]: "function_knowledge" for i in payload["items"]},
                    "outcomes": {o["id"]: "Reached" for o in payload["outcomes"]},
                }
            )
        if "parameters" not in payload:
            return json.dumps({"outcomes": [o["text"] for o in OUTCOMES]})
        self.writes += 1
        line = "Shown with a real example."
        long = "word " * (spec.SUB_WORD_LIMIT + 1)
        probes = ["Tell us about a recent example."] * spec.PROBE_MIN
        parameters = {
            key: {
                "summary": line,
                "probes": probes,
                "sub": {
                    sub: long if self.writes <= self.long_drafts else line
                    for sub, _ in spec.SUB_PARAMETERS[key]
                },
            }
            for key in ("A", "B", "C")
        }
        parameters["D"] = {
            "summary": line,
            "probes": probes,
            "outcomes": {o["id"]: line for o in payload["parameters"]["D"]["outcomes"]},
        }
        return json.dumps(
            {
                "overall_summary": line,
                "expected_at_grade": line,
                "parameters": parameters,
                "qa_remarks": {q["id"]: line for q in payload["qa"]},
            }
        )


# ── The database and the routes ──────────────────────────────────────────────


@pytest.fixture
async def world():
    w = await fx.seed(
        extra_users=[("recruiter", "recruiter"), ("hiring_manager", "hiring_manager")]
    )
    yield w
    await http.drop(w)


async def _application(w: fx.World) -> uuid.UUID:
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
                        },
                    )
    return link


def _settings_url(w: fx.World, suffix: str = "") -> str:
    return f"/api/v2/vhint/jobs/{w.job}/settings{suffix}"


def _no_numbers(payload) -> None:
    """Nothing in a response is a JSON number, and no score is written."""
    if isinstance(payload, dict):
        for value in payload.values():
            _no_numbers(value)
    elif isinstance(payload, list):
        for value in payload:
            _no_numbers(value)
    else:
        assert payload is None or isinstance(payload, (str, bool)), payload
        assert not re.search(r"\d\s*%|\b\d+\s*/\s*\d+\b", str(payload)), payload


async def test_lock_then_generate_then_decide(world, monkeypatch) -> None:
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
        monkeypatch.setattr(llm_router, "invoke_llm", model := Model())
        await asyncio.to_thread(tasks.generate_vhint_analysis, str(link))
        assert model.writes == 2, "the over-limit draft was regenerated once"
        assert model.join_stay_writes == 2, "the draft with a banned word was regenerated"

        report = await api.http.get(f"/api/v2/vhint/links/{link}")
        assert report.status_code == 200, report.text
        body = report.json()
        _no_numbers(body)
        section = body["join_stay"]
        assert section["footnote"] == join_stay.FOOTNOTE
        # Pay is "Not answered" here (open), so join reads Medium, not High.
        assert (section["join"]["line"], section["join"]["grade"]) == ("Likely to join", "Medium")
        assert (section["stay"]["line"], section["stay"]["grade"]) == (
            "Likely to stay for 3 years", "Medium"
        )
        assert [d["fit"] for d in section["stay"]["drivers"]] == ["Fits", "Fits", "Partly fits"]
        assert section["stay"]["own_words"] == ANSWERS["keep_words"]["text"]
        assert {row["source"] for row in section["stay"]["tenure"]} == {join_stay.SOURCE_CANDIDATE}
        assert "match" not in section["join"]["paragraph"].lower()

        # An employer's BGV confirmation retags that job when the report is read.
        async def confirmed(_session, _link_id, **_kwargs):
            return {"employers": [{"name": " acme labs ", "status": bgv_runs.EMPLOYER_CONFIRMED}]}

        with monkeypatch.context() as bgv:
            bgv.setattr(bgv_runs, "section", confirmed)
            retagged = (await api.http.get(f"/api/v2/vhint/links/{link}")).json()
        assert [row["source"] for row in retagged["join_stay"]["stay"]["tenure"]] == [
            join_stay.SOURCE_EMPLOYER, join_stay.SOURCE_CANDIDATE,
        ]
        assert body["overall"]["recommendation"] in rating.NEXT_ROUND_LABELS
        assert len(body["parameters"]["D"]["outcomes"]) == spec.OUTCOME_COUNT
        listed = (await api.http.get(f"/api/v2/vhint/jobs/{w.job}/analyses")).json()
        _no_numbers(listed)
        assert listed[0]["phrase"] == body["overall"]["phrase"]

        url = f"/api/v2/vhint/links/{link}/manager-decision"
        against = await api.http.post(url, json={"decision": "Do not proceed"})
        assert against.status_code == 422
        decided = await api.http.post(
            url, json={"decision": "Do not proceed", "reason": "The role changed this week."}
        )
        assert decided.json()["decision"]["choice"] == "Do not proceed"

        # With a reason the locked grade changes, as a new version.
        changed = await api.http.put(
            _settings_url(w), json={"job_grade": "Managerial", "reason": "The role grew."}
        )
        assert changed.status_code == 200, changed.text

        # The downloads (spec section 11). This application carries no download
        # tick, so the earlier retention consent governs it.
        pdf_url = f"/api/v2/vhint/links/{link}/pdf"
        qa_url = f"/api/v2/vhint/links/{link}/qa-pdf"
        for download in (pdf_url, qa_url):
            assert (await api.http.get(download)).status_code == 403
        await fx.run_as(
            w,
            lambda s, job: s.execute(
                text(
                    "UPDATE candidates SET retain_assessment_consent = true WHERE id = "
                    "(SELECT candidate_id FROM job_candidate_links WHERE id = :l)"
                ),
                {"l": link},
            ),
        )
        for download in (pdf_url, qa_url):
            got = await api.http.get(download)
            assert got.status_code == 200, got.text
            assert got.content.startswith(b"%PDF")
            assert got.headers["content-disposition"].startswith("attachment;")

        async def held(*_args):
            raise delivery.DeliveryBlocked(("held for review",))

        with monkeypatch.context() as gate:
            gate.setattr(delivery, "gate_delivery", held)
            assert (await api.http.get(pdf_url)).status_code == 409

    # Each file that left is a row, and it marks the copy for the access panel.
    async with fx.sessions()() as session:
        async with session.begin():
            async with superadmin_scope(session):
                rows = await session.execute(
                    text(
                        "SELECT metadata_json->>'document' FROM audit_log WHERE "
                        "application_id = :l AND action = :a ORDER BY 1"
                    ),
                    {"l": link, "a": audit.VHINT_PDF_DOWNLOADED},
                )
                assert rows.scalars().all() == ["analysis", "qa"]
                assert (await report_access.load_facts(session, link, None)).downloaded

    # The single report and the decision carry the list's gates: another
    # department reads a missing report, a closed job's data is gone.
    head = await _head_of_another_department(w)
    report_url = f"/api/v2/vhint/links/{link}"
    list_url = f"/api/v2/vhint/jobs/{w.job}/analyses"
    decision = {"decision": "Hold", "reason": "Waiting for the panel."}
    async with http.api(w) as api:
        api.user = replace(api.user, user_id=head, role=Role.functional_head)
        assert (await api.http.get(report_url)).status_code == 404
        assert (await api.http.get(f"{report_url}/pdf")).status_code == 404
        assert (await api.http.get(f"{report_url}/qa-pdf")).status_code == 404
        assert (await api.http.get(list_url)).status_code == 404
        refused = await api.http.post(f"{report_url}/manager-decision", json=decision)
        assert refused.status_code in (403, 404), refused.text
        await fx.run_as(
            w,
            lambda s, job: s.execute(
                text(
                    "UPDATE jobs SET closed_at = now(), "
                    "assessment_purge_due_at = now() + interval '30 days' WHERE id = :j"
                ),
                {"j": w.job},
            ),
        )
        api.acting_as("client", Role.client)
        assert (await api.http.get(report_url)).status_code == 410
        assert (await api.http.get(f"{report_url}/pdf")).status_code == 410
        assert (await api.http.get(f"{report_url}/qa-pdf")).status_code == 410
        assert (await api.http.get(list_url)).status_code == 410
        gone = await api.http.post(f"{report_url}/manager-decision", json=decision)
        assert gone.status_code == 410, gone.text

    with pytest.raises(DBAPIError):
        await fx.run_as(
            w, lambda s, job: s.execute(text("UPDATE job_vhint_settings SET locked_at = NULL"))
        )

    # Closure removal takes the insert-only rows with the report they were
    # written from (spec section 15, criterion 14).
    counts = text(
        "SELECT (SELECT count(*) FROM vhint_analyses WHERE job_candidate_link_id = :l), "
        "(SELECT count(*) FROM vhint_decisions WHERE job_candidate_link_id = :l), "
        "(SELECT count(*) FROM join_stay_answers WHERE job_candidate_link_id = :l)"
    )
    async with fx.sessions()() as session:
        async with session.begin():
            async with superadmin_scope(session):
                before = (await session.execute(counts, {"l": link})).one()
                assert min(before) > 0, before
                await erasure.job_closure_erasure(session, job_id=w.job)
                assert tuple((await session.execute(counts, {"l": link})).one()) == (0, 0, 0)


async def _head_of_another_department(w: fx.World) -> uuid.UUID:
    department, user = uuid.uuid4(), uuid.uuid4()
    async with fx.sessions()() as session:
        async with session.begin():
            async with superadmin_scope(session):
                await session.execute(
                    text(
                        "INSERT INTO company_departments (id, tenant_id, name, normalized_name) "
                        "VALUES (:d, :t, 'Finance', 'finance')"
                    ),
                    {"d": department, "t": w.tenant},
                )
                await session.execute(
                    text(
                        "INSERT INTO users (id, tenant_id, email, full_name, role, status, "
                        "department_id) VALUES (:u, :t, :e, 'Finance Head', "
                        "'functional_head', 'active', :d)"
                    ),
                    {"u": user, "t": w.tenant, "e": f"{user.hex}@vh.invalid", "d": department},
                )
    return user


def _recorded() -> list[tuple]:
    return [(entry.name, entry.args) for entry in dispatch.recorded()]


async def test_a_draft_that_never_fits_writes_nothing(world, monkeypatch) -> None:
    w = world
    link = await _application(w)

    async def _settings(session, job):
        await job_settings.save(
            session, job=job, user_id=None,
            change=job_settings.SettingsInput(
                job_grade="Junior", outcomes=OUTCOMES, **PAY,
                join_stay=JOIN_STAY | {"role_offer": ROLE_OFFER},
            ),
        )
        await job_settings.lock(session, job=job, user_id=None)

    await fx.run_as(w, _settings)
    monkeypatch.setattr(llm_router, "invoke_llm", Model(long_drafts=99))
    with pytest.raises(generation.VHintGenerationFailed):
        await fx.run_as(w, lambda session, job: generation.generate(session, link))


async def test_suggested_outcomes_are_five_plain_lines(monkeypatch) -> None:
    monkeypatch.setattr(llm_router, "invoke_llm", Model())
    job = type("J", (), {"title": "Data Engineer", "jd_markdown": "Run pipelines."})()
    texts = await generation.suggest_outcomes(None, job=job, job_grade="Junior")
    assert texts == [o["text"] for o in OUTCOMES]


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
    world = await cw.seed(factory, candidate_id=candidate.candidate_id)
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
            assert {q["section"] for q in body["questions"]} == {"About joining", "About staying"}
            counter = next(q for q in body["questions"] if q["key"] == "counter_offer")
            assert counter["options"] == ["Would stay", "Would consider", "Would leave"]
            # Never the horizon, the needed-by date or the role offer (V-55).
            for secret in ("2031-07-19", "stay_horizon", "needed_by", "role_offer",
                           "Reviewed once a year", "150000"):
                assert secret not in got.text, secret

            saved = client.put(url, json={"key": "notice", "answer": {"notice_days": 60, "negotiable": "Yes"}})
            assert saved.status_code == 200, saved.text
            assert client.put(url, json={"key": "notice", "answer": {"notice_days": 900}}).status_code == 422
            assert client.put(url, json={"key": "salary", "answer": None}).status_code == 422
            skipped = client.put(url, json={"key": "other_offers", "answer": None})
            assert skipped.json()["answers"]["other_offers"] == {"skipped": True}
            scrubbed = client.put(
                url, json={"key": "keep_words", "answer": {"text": "I got married last year. Growth keeps me."}}
            )
            assert scrubbed.json()["answers"]["keep_words"] == {"text": "Growth keeps me."}
            assert "2031-07-19" not in scrubbed.text

            # Once the first turn is open the step is no longer due.
            await cw.set_conversation(factory, world, turn_seq=1)
            assert client.get(url).json()["due"] is False
            done = client.post(f"{url}/finish")
            assert done.status_code == 200 and done.json()["finished"] is True

            await cw.set_conversation(factory, world, completed_at=datetime.now(timezone.utc))
            late = client.put(url, json={"key": "counter_offer", "answer": {"stance": "Would leave"}})
            assert late.status_code == 409, late.text
        rows = await cw.committed(
            factory,
            "SELECT answers_json, finished_at FROM join_stay_answers WHERE job_candidate_link_id = :l",
            l=str(world.link),
        )
        assert rows[0].finished_at is not None
        assert set(rows[0].answers_json) == {"notice", "other_offers", "keep_words"}
    finally:
        await cw.cleanup(factory, world)
