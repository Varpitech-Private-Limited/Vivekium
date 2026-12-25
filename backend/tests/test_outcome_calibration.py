"""Outcome calibration records (Humalligence F1), over real Postgres.

Each pipeline move is driven through `hiring_pipeline.apply_transition`, the one
chokepoint, and read back from another connection. The record carries the
prediction's WORDS as they stood at the move, never a number, and consent,
erasure and the job-closure purge each reach it.
"""
from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from typing import Any, Iterator

import pytest

from app.core.config import get_settings
from app.services import calibration, erasure, hiring_pipeline, report_access
from tests.dashboard_world import SKIP_REASON, schema_is_current
from tests.intelligence_world import Company, drop_companies, run

pytestmark = pytest.mark.skipif(not run(schema_is_current()), reason=SKIP_REASON)


@pytest.fixture
def co() -> Iterator[Company]:
    yield Company()
    drop_companies()


@pytest.fixture
def on(monkeypatch) -> None:
    monkeypatch.setattr(get_settings(), "calibration_outcome_records", True)


def _move(co: Company, link: uuid.UUID, *targets: str) -> None:
    for target in targets:
        co.scoped(lambda s, t=target: hiring_pipeline.apply_transition(
            s, link_id=link, tenant_id=co.id, target=t, actor_user_id=co.owner.user_id))


def _graded(co: Company, job: uuid.UUID, link: uuid.UUID) -> None:
    """A Yukti reading and a V-HINT Analysis, as their writers store them."""
    co.sql(
        "UPDATE job_candidate_links SET yukti_status = 'scored', yukti_pre_score = 88, "
        "yukti_scored_at = now(), yukti_provenance_json = CAST(:p AS jsonb) WHERE id = :l",
        l=link, p=json.dumps({"model_id": "gpt-6-luna", "prompt_version": "yukti@3",
                              "weights_version": "S-21"}),
    )
    co.analysis(job, link, "Highly Matching", join="Likely", stay="Unlikely")


def _rows(co: Company, link: uuid.UUID) -> list[dict[str, Any]]:
    return co.sql(
        "SELECT outcome, signal_kind, predicted_grade, prediction_snapshot, recorded_by "
        "FROM calibration_records WHERE job_candidate_link_id = :l AND source = 'outcome' "
        "ORDER BY created_at, outcome", l=link,
    )


def _numbers(value: Any) -> list[Any]:
    if isinstance(value, bool):
        return []
    if isinstance(value, (int, float)):
        return [value]
    if isinstance(value, dict):
        return [n for v in value.values() for n in _numbers(v)]
    if isinstance(value, list):
        return [n for v in value for n in _numbers(v)]
    return []


def test_nothing_is_written_while_the_setting_is_off(co: Company) -> None:
    job = co.job()
    link = co.application(job)
    _graded(co, job, link)
    _move(co, link, "shortlisted", "rejected")
    assert _rows(co, link) == []


def test_each_move_records_its_kind_and_the_frozen_words(co: Company, on: None) -> None:
    job = co.job()
    link = co.application(job)
    _graded(co, job, link)
    _move(co, link, "shortlisted", "interview_scheduled", "interview_completed",
          "offer_extended", "joined")
    rows = {row["outcome"]: row for row in _rows(co, link)}
    assert set(rows) == {"shortlisted", "interviewed", "offered", "hired"}
    assert rows["shortlisted"]["signal_kind"] == calibration.SIGNAL_RECRUITER_DECISION
    assert rows["offered"]["signal_kind"] == calibration.SIGNAL_RECRUITER_DECISION
    assert rows["interviewed"]["signal_kind"] == calibration.SIGNAL_OBSERVED_EVENT
    assert rows["hired"]["signal_kind"] == calibration.SIGNAL_OBSERVED_EVENT
    snapshot = rows["shortlisted"]["prediction_snapshot"]
    assert rows["shortlisted"]["predicted_grade"] == "Highly Matching"
    assert rows["shortlisted"]["recorded_by"] == co.owner.user_id
    assert snapshot["analysis"]["overall"] == "Highly Matching"
    assert (snapshot["analysis"]["joining"], snapshot["analysis"]["stay"]) == ("Likely", "Unlikely")
    assert snapshot["analysis"]["settings_version"] == "1"
    assert snapshot["resume_check"]["grade"] is not None
    assert snapshot["resume_check"]["model_id"] == "gpt-6-luna"
    assert snapshot["resume_check"]["prompt_version"] == "yukti@3"
    # No number is copied: the Yukti score 88 became its word and stayed behind.
    for row in rows.values():
        assert _numbers(row["prediction_snapshot"]) == []


def test_a_rejection_is_a_recruiter_decision(co: Company, on: None) -> None:
    job = co.job()
    link = co.application(job)
    _move(co, link, "rejected")
    [row] = _rows(co, link)
    assert (row["outcome"], row["signal_kind"]) == ("rejected", calibration.SIGNAL_RECRUITER_DECISION)
    # Rejected before anything graded them: the record says so, it invents nothing.
    assert row["predicted_grade"] is None
    assert row["prediction_snapshot"]["analysis"] is None


def test_the_first_decision_is_kept_and_later_reports_do_not_rewrite_it(co: Company, on: None) -> None:
    job = co.job()
    link = co.application(job)
    _graded(co, job, link)
    _move(co, link, "shortlisted")
    # A newer analysis lands; recording the same outcome again changes nothing.
    co.sql(
        "INSERT INTO vhint_analyses (id, tenant_id, job_id, job_candidate_link_id, settings_version, "
        "overall_phrase, recommendation, content_json) VALUES (gen_random_uuid(), :t, :j, :l, 2, "
        "'Not Matching', 'Do not proceed', '{}'::jsonb)", j=job, l=link,
    )
    again = co.scoped(lambda s: calibration.record_outcome_signal(
        s, tenant_id=co.id, job_id=job, link_id=link, status="shortlisted",
        at=datetime.now(timezone.utc), actor_user_id=None))
    assert again is None
    [row] = _rows(co, link)
    assert row["prediction_snapshot"]["analysis"]["overall"] == "Highly Matching"


def test_no_record_without_the_consent_to_read_the_result(co: Company, on: None) -> None:
    job = co.job()
    candidate = co.candidate()
    link = co.application(job, candidate_id=candidate)
    _graded(co, job, link)
    co.sql(
        "INSERT INTO assessment_consents (id, tenant_id, candidate_id, job_candidate_link_id, "
        "assessment_mode, consent_status, consented_at, consent_version, privacy_policy_version, "
        "terms_version, report_download, report_download_version) VALUES (gen_random_uuid(), :t, :c, :l, "
        "'conversational', 'granted', now(), 'v1', 'v1', 'v1', :d, :v)",
        c=candidate, l=link, d=report_access.DECLINED, v=report_access.VIEWING_VERSION,
    )
    _move(co, link, "shortlisted")
    assert _rows(co, link) == []


def test_erasing_the_candidate_erases_their_outcome_records(co: Company, on: None) -> None:
    job = co.job()
    candidate = co.candidate()
    link = co.application(job, candidate_id=candidate)
    _move(co, link, "shortlisted")
    assert len(_rows(co, link)) == 1
    co.bypass(lambda s: erasure.cascade_erasure(s, candidate))
    assert co.one(
        "SELECT count(*) FROM calibration_records WHERE job_id = :j AND source = 'outcome'", j=job
    ) == 0


def test_the_job_closure_purge_de_identifies_and_keeps_the_words(co: Company, on: None) -> None:
    job = co.job()
    link = co.application(job)
    _graded(co, job, link)
    _move(co, link, "shortlisted")
    co.bypass(lambda s: erasure.job_closure_erasure(s, job_id=job))
    rows = co.sql(
        "SELECT job_candidate_link_id, evaluation_id, evaluation_ref, prediction_snapshot "
        "FROM calibration_records WHERE job_id = :j AND source = 'outcome'", j=job,
    )
    assert len(rows) == 1
    assert rows[0]["job_candidate_link_id"] is None and rows[0]["evaluation_ref"] is None
    # The purge deletes the evaluations; the id must not outlive them (review M5).
    assert rows[0]["evaluation_id"] is None
    assert rows[0]["prediction_snapshot"]["analysis"]["overall"] == "Highly Matching"


def test_the_snapshot_holds_words_only() -> None:
    """Pure: the score is read and turned into a word; versions become text."""
    snapshot = calibration.prediction_snapshot(
        {"yukti_status": "scored", "yukti_pre_score": 91.5,
         "yukti_provenance_json": {"model_id": "m", "prompt_version": "p", "weights_version": 7},
         "overall_phrase": "Matching", "recommendation": "Proceed", "report_version": "4.0",
         "settings_version": 3, "join_word": "Likely", "stay_word": None, "confidence": "high"},
        at=datetime(2026, 12, 26, tzinfo=timezone.utc),
    )
    assert _numbers(snapshot) == []
    assert snapshot["resume_check"]["weights_version"] == "7"
    assert snapshot["analysis"]["settings_version"] == "3"
