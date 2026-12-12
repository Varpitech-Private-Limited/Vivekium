"""V-HINT Analysis: words, limits, facts, grading, the lock and the routes.

Phase 4 plan steps 1 to 3 (docs/engineering/rebuild/phase-4-v-hint.md).
"""
from __future__ import annotations

import asyncio
import importlib.util
import json
import pathlib
import re
import uuid
from dataclasses import replace

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from app.core.db import superadmin_scope
from app.models.enums import Role
from app.services import audit, erasure, llm_router, rating, report_access
from app.services.siddhi import delivery
from app.services.vhint import facts, generation, grading, job_settings, spec, text_rules
from app.workers import dispatch, tasks
from tests import job_setup_api_fixtures as http
from tests import skills_fixtures as fx

OUTCOMES = [
    {"text": "Keep the nightly pipelines on time"},
    {"text": "Cut the repeat incidents"},
    {"text": "Hand over the on-call rota"},
    {"text": "Keep month-end close on schedule"},
    {"text": "Coach the junior engineers"},
]


# ── Pure rules ───────────────────────────────────────────────────────────────


def test_the_migration_carries_the_same_words_as_the_code() -> None:
    path = pathlib.Path(__file__).parents[1] / "alembic/versions/0140_vhint_core_data_model.py"
    module = importlib.util.module_from_spec(
        found := importlib.util.spec_from_file_location("m0140", path)
    )
    found.loader.exec_module(module)
    assert module.JOB_GRADES == spec.JOB_GRADES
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
    kwargs = dict(job_grade="Mid", items=items, outcome_statuses=["Reached"] * 5)
    assert grading.compute(must_have_failed=False, **kwargs).phrase == "Highly Matching"
    capped = grading.compute(must_have_failed=True, **kwargs)
    assert capped.phrase == "Partly Matching"
    assert capped.must_have_cap_applied


def test_facts_compare_in_words() -> None:
    out = facts.compute(
        application={"expected_ctc": "12 LPA", "notice_period": "90 days", "current_ctc": None},
        profile={"work_mode": ["Work From Home (WFH)"], "doc_pan": "Yes"},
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
    """Answers the three V-HINT prompts from what each was sent. The first
    writing draft is one word over the sub-parameter limit."""

    def __init__(self, *, long_drafts: int = 1) -> None:
        self.long_drafts = long_drafts
        self.writes = 0

    async def __call__(self, task_type, messages, *args, **kwargs):
        payload = json.loads(messages[1]["content"])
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
        api.acting_as("recruiter", Role.recruiter)
        assert (await api.http.put(_settings_url(w), json={"job_grade": "Mid"})).status_code == 403
        api.acting_as("client", Role.client)
        assert (await api.http.post(_settings_url(w, "/lock"))).status_code == 409
        graded = await api.http.put(_settings_url(w), json={"job_grade": "Mid"})
        assert graded.status_code == 200, graded.text
        monkeypatch.setattr(llm_router, "invoke_llm", Model())
        await asyncio.to_thread(tasks.suggest_vhint_outcomes, str(w.job))
        suggested = (await api.http.get(_settings_url(w))).json()["outcomes"]
        assert [o["source"] for o in suggested] == ["ai"] * spec.OUTCOME_COUNT
        locked = await api.http.post(_settings_url(w, "/lock"))
        assert locked.json()["lock_status"] == "Locked"
        assert [name for name, *_ in _recorded()] == ["pickready.generate_vhint_analysis"]
        # A grade change after lock needs a reason.
        refused = await api.http.put(_settings_url(w), json={"job_grade": "Senior"})
        assert refused.status_code == 422, refused.text

        monkeypatch.setattr(llm_router, "invoke_llm", model := Model())
        await asyncio.to_thread(tasks.generate_vhint_analysis, str(link))
        assert model.writes == 2, "the over-limit draft was regenerated once"

        report = await api.http.get(f"/api/v2/vhint/links/{link}")
        assert report.status_code == 200, report.text
        body = report.json()
        _no_numbers(body)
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
            _settings_url(w), json={"job_grade": "Senior", "reason": "The role grew."}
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
        "(SELECT count(*) FROM vhint_decisions WHERE job_candidate_link_id = :l)"
    )
    async with fx.sessions()() as session:
        async with session.begin():
            async with superadmin_scope(session):
                before = (await session.execute(counts, {"l": link})).one()
                assert min(before) > 0, before
                await erasure.job_closure_erasure(session, job_id=w.job)
                assert tuple((await session.execute(counts, {"l": link})).one()) == (0, 0)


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
            change=job_settings.SettingsInput(job_grade="Mid", outcomes=OUTCOMES),
        )
        await job_settings.lock(session, job=job, user_id=None)

    await fx.run_as(w, _settings)
    monkeypatch.setattr(llm_router, "invoke_llm", Model(long_drafts=99))
    with pytest.raises(generation.VHintGenerationFailed):
        await fx.run_as(w, lambda session, job: generation.generate(session, link))


async def test_suggested_outcomes_are_five_plain_lines(monkeypatch) -> None:
    monkeypatch.setattr(llm_router, "invoke_llm", Model())
    job = type("J", (), {"title": "Data Engineer", "jd_markdown": "Run pipelines."})()
    texts = await generation.suggest_outcomes(None, job=job, job_grade="Mid")
    assert texts == [o["text"] for o in OUTCOMES]
