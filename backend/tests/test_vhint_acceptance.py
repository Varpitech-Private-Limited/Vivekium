"""V-HINT acceptance criteria 1, 2, 5, 8, 12, 15 and 18 against the database
(docs/spec/V_HINT_ANALYSIS.md section 15; the record is
docs/history/verification/VHINT_ACCEPTANCE_2026-12-12.md).

The scripted model, the seeded application and the job settings come from
`test_vhint_core.py`, so both files exercise the same world.
"""
from __future__ import annotations

import asyncio
import re
import uuid

import pytest
from sqlalchemy import text

from app.core.db import superadmin_scope
from app.models.enums import Role
from app.services import (
    assessment_media_retention,
    llm_router,
    report_access,
    resume_parsing,
)
from app.services.vhint import generation, job_settings, pdf, spec
from app.workers import tasks
from tests import fake_s3
from tests import job_setup_api_fixtures as http
from tests import skills_fixtures as fx
from tests.direct_upload_fixtures import FakeUploads
from tests.test_vhint_core import (
    JOIN_STAY,
    OUTCOMES,
    PAY,
    ROLE_OFFER,
    Model,
    _application,
    _no_numbers,
    _settings_url,
)
from tests.test_vhint_pdf import NOW, _words

#: A grade written as a number, a percentage or a fraction (criterion 2).
_NUMBER_GRADE = re.compile(r"\d\s*%|\b\d+\s*/\s*\d+\b|\bscore", re.IGNORECASE)


@pytest.fixture
async def world():
    w = await fx.seed(
        extra_users=[("recruiter", "recruiter"), ("hiring_manager", "hiring_manager")]
    )
    yield w
    await http.drop(w)


async def _lock(w: fx.World, grade: str = "Junior", outcomes: list | None = None) -> None:
    async def _settings(session, job):
        await job_settings.save(
            session, job=job, user_id=None,
            change=job_settings.SettingsInput(
                job_grade=grade, outcomes=outcomes or OUTCOMES, **PAY,
                join_stay=JOIN_STAY | {"role_offer": ROLE_OFFER},
            ),
        )
        await job_settings.lock(session, job=job, user_id=None)

    await fx.run_as(w, _settings)


async def _sql(statement: str, **params) -> list:
    async with fx.sessions()() as session:
        async with session.begin():
            async with superadmin_scope(session):
                result = await session.execute(text(statement), params)
                return list(result.all()) if result.returns_rows else []


async def _copy(table: str, where: str, value, **overrides) -> None:
    """Copy one row with new values for `overrides`, skipping generated columns."""
    names = [
        row[0]
        for row in await _sql(
            "SELECT column_name FROM information_schema.columns WHERE table_name = :t "
            "AND is_generated = 'NEVER' ORDER BY ordinal_position",
            t=table,
        )
    ]
    picked = ", ".join(f":{name}" if name in overrides else name for name in names)
    await _sql(
        f"INSERT INTO {table} ({', '.join(names)}) SELECT {picked} FROM {table} "
        f"WHERE {where} = :where_value",
        where_value=value, **overrides,
    )


# ── Criteria 1 and 2: every job grade, the fixed order, words only ───────────


@pytest.mark.parametrize("grade", spec.JOB_GRADES)
async def test_each_job_grade_reads_in_the_fixed_order_in_words(world, monkeypatch, grade) -> None:
    w = world
    link = await _application(w)
    await _lock(w, grade)
    monkeypatch.setattr(llm_router, "invoke_llm", Model(short_drafts=0))
    await asyncio.to_thread(tasks.generate_vhint_analysis, str(link))
    async with http.api(w) as api:
        got = await api.http.get(f"/api/v2/vhint/links/{link}")
    assert got.status_code == 200, got.text
    body = got.json()
    _no_numbers(body)
    assert {"job", "overall", "parameters", "facts", "join_stay"} <= set(body), list(body)
    assert set(body["parameters"]) == set(spec.PARAMETER_KEYS)
    # Section 3 order, as this grade's own report renders it (the stored JSON
    # keeps no key order; the page and the PDF fix it).
    words = _words(
        pdf.render_analysis_pdf(
            body, {"state": "No previous employer", "employers": []},
            tenant_name="Acme", generated_at=NOW,
        )
    )
    headings = [
        "Overall analysis",
        *(spec.PARAMETER_LABELS[key] for key in spec.PARAMETER_KEYS),
        "Facts for the decision",
        "Hiring manager's decision",
        "Join and Stay",
        "Background verification",
    ]
    positions = [words.index(heading) for heading in headings]
    assert positions == sorted(positions), words
    assert not _NUMBER_GRADE.search(words), words
    assert body["job"]["grade"] == grade
    assert body["overall"]["phrase"] and body["overall"]["recommendation"]
    assert len(body["parameters"]["D"]["outcomes"]) == spec.OUTCOME_COUNT


# ── Criterion 5: the KPI or KRA file ─────────────────────────────────────────


async def test_a_kpi_file_is_condensed_into_the_outcomes_then_deleted_at_the_lock(
    world, monkeypatch
) -> None:
    w = world
    store = fake_s3.install(monkeypatch)
    uploads = FakeUploads(store).install(monkeypatch)
    upload_id = uploads.add("kpi-file", b"%PDF-1.4 kpis", "kpis.pdf", tenant_id=w.tenant)
    monkeypatch.setattr(
        resume_parsing, "extract_text", lambda data, _name: "KPI: cut delivery time by a third."
    )
    seen: list[dict] = []
    model = Model()

    async def recording(task_type, messages, *args, **kwargs):
        import json

        seen.append(json.loads(messages[1]["content"]))
        return await model(task_type, messages, *args, **kwargs)

    monkeypatch.setattr(llm_router, "invoke_llm", recording)
    attach = _settings_url(w, "/kpi-file")
    async with http.api(w) as api:
        api.acting_as("client", Role.client)
        # The grade comes first: the suggestion is written for a grade.
        assert (await api.http.post(attach, json={"upload_id": upload_id})).status_code == 409
        assert (await api.http.put(_settings_url(w), json={"job_grade": "Junior"})).status_code == 200
        await http.assign(w, "recruiter", "recruiter")
        api.acting_as("recruiter", Role.recruiter)
        assert (await api.http.post(attach, json={"upload_id": upload_id})).status_code == 403
        api.acting_as("client", Role.client)
        wrong = uploads.add("kpi-file", b"not a pdf", "kpis.pdf", tenant_id=w.tenant)
        assert (await api.http.post(attach, json={"upload_id": wrong})).status_code == 422
        queued = await api.http.post(attach, json={"upload_id": upload_id})
        assert queued.status_code == 202, queued.text
        assert (await api.http.get(_settings_url(w))).json()["kpi_file_attached"] is True
        await asyncio.to_thread(tasks.suggest_vhint_outcomes, str(w.job))
        suggested = (await api.http.get(_settings_url(w))).json()["outcomes"]
        assert [o["source"] for o in suggested] == ["kpi"] * spec.OUTCOME_COUNT
        assert seen[-1]["kpis"] == "KPI: cut delivery time by a third."

        key = (await _sql("SELECT kpi_file_key FROM job_vhint_settings WHERE job_id = :j", j=w.job))[0][0]
        assert key in store.objects
        # The closure purge would delete it if the lock never came.
        async with fx.sessions()() as session:
            async with session.begin():
                async with superadmin_scope(session):
                    entries = await assessment_media_retention.object_keys_for_job(session, w.job)
        assert {"key": key, "kind": "vhint_kpi_file"} in entries

        filled = await api.http.put(
            _settings_url(w), json=PAY | {"join_stay": JOIN_STAY | {"role_offer": ROLE_OFFER}}
        )
        assert filled.status_code == 200, filled.text
        locked = await api.http.post(_settings_url(w, "/lock"))
        assert locked.status_code == 200, locked.text
        assert locked.json()["kpi_file_attached"] is False
        assert key not in store.objects
        # Only the five outcomes stay, and nothing more can be attached.
        assert len(locked.json()["outcomes"]) == spec.OUTCOME_COUNT
        assert (await api.http.post(attach, json={"upload_id": upload_id})).status_code == 409
    rows = await _sql("SELECT kpi_file_key FROM job_vhint_settings WHERE job_id = :j", j=w.job)
    assert rows[0][0] is None


# ── Criterion 8: proofs ──────────────────────────────────────────────────────


async def test_a_proof_adds_the_note_and_changes_no_grade(world, monkeypatch) -> None:
    w = world
    plain, proved = await _application(w), await _application(w)
    await _sql(
        "INSERT INTO candidate_projects (id, candidate_id, name, description, "
        "submission_kind, status, processed_at) SELECT :i, candidate_id, 'Ledger', "
        "'A ledger service.', 'repository', 'processed', now() - interval '1 hour' "
        "FROM job_candidate_links WHERE id = :l",
        i=uuid.uuid4(), l=proved,
    )
    await _lock(w)
    monkeypatch.setattr(llm_router, "invoke_llm", Model(short_drafts=0))

    async def _written(session, _job):
        return [
            (await generation.generate(session, link)).content_json for link in (plain, proved)
        ]

    without, with_proof = await fx.run_as(w, _written)
    assert without["proof"] == {"attached": False, "note": None}
    assert with_proof["proof"] == {"attached": True, "note": spec.PROOF_NOTE}
    assert "consistent with the candidate's account" in spec.PROOF_NOTE.lower()

    def grades(content: dict) -> list:
        return [content["overall"]["phrase"], content["overall"]["recommendation"]] + [
            content["parameters"][key]["grade"] for key in spec.PARAMETER_KEYS
        ]

    assert grades(with_proof) == grades(without)


# ── Criterion 12: the employer's request with the undertaking ────────────────


async def test_the_employer_asks_with_the_undertaking_once(world) -> None:
    w = world
    link = await _application(w)
    await _sql(
        "INSERT INTO assessment_consents (id, tenant_id, candidate_id, job_candidate_link_id, "
        "assessment_mode, consent_status, consented_at, consent_version, "
        "privacy_policy_version, terms_version, report_download, report_download_version, "
        "report_download_digest) SELECT :i, tenant_id, candidate_id, id, 'conversational', "
        "'granted', now(), 'v1', 'v1', 'v1', 'declined', :v, :d "
        "FROM job_candidate_links WHERE id = :l",
        i=uuid.uuid4(), l=link, v=report_access.TICK_VERSION, d=report_access.tick_digest(),
    )
    url = f"/api/v2/report-access/links/{link}/request"
    async with http.api(w) as api:
        api.acting_as("client", Role.client)
        panel = (await api.http.get(f"/api/v2/report-access/links/{link}")).json()
        assert panel["access"]["can_request"] is True
        assert panel["access"]["download_open"] is False
        assert panel["access"]["undertaking"] == report_access.UNDERTAKING_TEXT
        assert (await api.http.post(url, json={})).status_code == 422
        sent = await api.http.post(url, json={"undertaking": True})
        assert sent.status_code == 200, sent.text
        body = sent.json()
        assert body["consent"]["employer_request"] == {"sent": True, "status": "Pending"}
        assert body["access"]["can_request"] is False
        assert body["access"]["viewable"] is True and body["access"]["download_open"] is False
        assert (await api.http.post(url, json={"undertaking": True})).status_code == 409
    mails = await _sql("SELECT subject, body FROM email_log WHERE job_candidate_link_id = :l", l=link)
    assert len(mails) == 1
    assert report_access.UNDERTAKING_TEXT in mails[0].body
    # Criterion 2: the email names no grade as a number.
    assert not _NUMBER_GRADE.search(mails[0].subject + mails[0].body), mails[0]
    actions = await _sql(
        "SELECT action FROM audit_log WHERE application_id = :l AND action = 'report_access.requested'",
        l=link,
    )
    assert len(actions) == 1


# ── Criteria 15 and 18: never reused; the earlier report still opens ─────────


async def test_a_new_job_starts_again_and_the_earlier_report_still_opens(world, monkeypatch) -> None:
    w = world
    link = await _application(w)
    await _lock(w)
    async with http.api(w) as api:
        before = await api.http.get(f"/api/v2/assessments/reports/links/{link}")
        assert before.status_code == 200, before.text
        monkeypatch.setattr(llm_router, "invoke_llm", Model(short_drafts=0))
        await asyncio.to_thread(tasks.generate_vhint_analysis, str(link))
        # The report written before V-HINT opens as it did (criterion 18).
        after = await api.http.get(f"/api/v2/assessments/reports/links/{link}")
        assert after.status_code == 200, after.text
        assert after.json() == before.json()

    # The same candidate on a second locked job: no report there, so nothing
    # is written, and the first analysis is not carried over (criterion 15).
    job2, link2 = uuid.uuid4(), uuid.uuid4()
    await _copy("jobs", "id", w.job, id=job2)
    await _copy("job_vhint_settings", "job_id", w.job, id=uuid.uuid4(), job_id=job2)
    await _sql(
        "INSERT INTO job_candidate_links (id, tenant_id, job_id, candidate_id, profile_id, "
        "source, status) SELECT :l2, tenant_id, :n, candidate_id, profile_id, 'fresh', "
        "'applied' FROM job_candidate_links WHERE id = :l",
        l2=link2, n=job2, l=link,
    )

    async def _second(session, _job):
        return await generation.generate(session, link2)

    assert await fx.run_as(w, _second) is None
    rows = await _sql(
        "SELECT job_candidate_link_id, job_id FROM vhint_analyses WHERE job_candidate_link_id IN (:a, :b)",
        a=link, b=link2,
    )
    assert [(r[0], r[1]) for r in rows] == [(link, w.job)]
    async with http.api(w) as api:
        assert (await api.http.get(f"/api/v2/vhint/links/{link2}")).status_code == 404
