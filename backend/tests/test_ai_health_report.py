"""The daily AI health report (Humalligence O2): counts from fixture trace rows
on real Postgres, and the `ai.health` breach lines."""
from __future__ import annotations

import datetime as dt
import uuid

from sqlalchemy import text

from app.core.db import superadmin_scope
from app.scripts import ai_health_report as health
from tests import skills_fixtures as fx


def test_rates_and_breaches_from_rows() -> None:
    traces = [
        {"task_type": "answer_evaluation", "outcome_class": "ok", "calls": 8, "retried": 1, "cost_usd": 0.08},
        {"task_type": "answer_evaluation", "outcome_class": "schema_violation", "calls": 1, "retried": 1, "cost_usd": 0.01},
        {"task_type": "yukti_matching", "outcome_class": "refusal", "calls": 1, "retried": 0, "cost_usd": 0.01},
    ]
    answers = [
        {"grade_word": "Matching", "needs_review": None, "spread": 0},
        {"grade_word": None, "needs_review": "span_removed", "spread": 1},
        {"grade_word": "Highly Matching", "needs_review": None, "spread": None},
        {"grade_word": "Matching", "needs_review": None, "spread": 0},
    ]
    report = health.build_report(traces, {"candidates": 2, "cost_usd": 0.10}, answers, 1)
    assert report["model_calls"] == 10
    assert report["schema_failure_rate"] == 0.1 and report["refusal_rate"] == 0.1
    assert report["validator_retry_rate"] == 0.2
    assert report["not_assessed_rate"] == 0.25
    assert report["grade_words"] == {"Highly Matching": 1, "Matching": 2, "Not assessed": 1}
    assert report["repeat_disagreement_rate"] == 0.3333  # 1 of the 3 answers carrying a spread
    assert report["cost_per_candidate_usd"] == 0.05
    assert report["cost_per_task"]["answer_evaluation"] == {"calls": 9, "cost_usd": 0.09, "per_call_usd": 0.01}
    lines = health.breaches(report, health.THRESHOLDS)
    assert "ai.health metric=schema_failure_rate value=0.1 threshold=0.02" in lines
    assert "ai.health metric=refusal_rate value=0.1 threshold=0.01" in lines
    assert not [line for line in lines if "truncation" in line]


def test_an_empty_window_is_unavailable_and_breaches_nothing() -> None:
    report = health.build_report([], {"candidates": 0, "cost_usd": 0}, [], 0)
    assert report["schema_failure_rate"] == "unavailable"
    assert report["cost_per_candidate_usd"] == "unavailable"
    assert health.breaches(report, health.THRESHOLDS) == []


async def test_the_report_reads_fixture_trace_rows_on_postgres() -> None:
    w = await fx.seed()
    link = uuid.uuid4()
    rows = [
        ("answer_evaluation", "ok", 0, 0.02, link),
        ("answer_evaluation", "ok", 1, 0.02, link),
        ("answer_evaluation", "truncated", 0, 0.01, None),
        ("yukti_matching", "refusal", 0, 0.01, uuid.uuid4()),
    ]
    async with fx.sessions()() as session:
        async with session.begin():
            async with superadmin_scope(session):
                for task, outcome, retries, cost, link_id in rows:
                    await session.execute(
                        text(
                            "INSERT INTO agent_execution_traces (request_id, tenant_id, agent_type, task_type, "
                            "status, link_id, outcome_class, retries, cost_usd, model_tier) VALUES "
                            "(:r, :t, 'model_call', :task, 'success', :link, :o, :retries, :cost, 'terra')"
                        ),
                        {"r": uuid.uuid4().hex, "t": w.tenant, "task": task, "link": link_id,
                         "o": outcome, "retries": retries, "cost": cost},
                    )
                # Not a model call: never counted.
                await session.execute(
                    text("INSERT INTO agent_execution_traces (request_id, tenant_id, agent_type, task_type, status) "
                         "VALUES ('x', :t, 'miti', 'answer_evaluation', 'success')"),
                    {"t": w.tenant},
                )
    since = dt.datetime.now(dt.timezone.utc) - dt.timedelta(hours=1)
    async with fx.sessions()() as session:
        async with session.begin():
            await session.execute(text("SET TRANSACTION READ ONLY"))
            async with superadmin_scope(session):
                report = await health.gather(session, since, w.tenant)
    assert report["model_calls"] == 4
    assert report["truncation_rate"] == 0.25 and report["refusal_rate"] == 0.25
    assert report["validator_retry_rate"] == 0.25
    assert report["cost_per_candidate_usd"] == 0.025  # 0.05 over two linked candidates
    assert report["not_assessed_rate"] == "unavailable"  # no interview answers for this tenant
    assert report["injection_messages"] == 0
    assert any(line.startswith("ai.health metric=truncation_rate") for line in health.breaches(report, health.THRESHOLDS))


async def test_the_spread_is_read_where_the_grader_stores_it() -> None:
    """`miti.items._grading` stores `ai_evaluation_json.grading.spread`."""
    async with fx.sessions()() as session:
        value = (await session.execute(text(
            f"SELECT {health.SPREAD_SQL} FROM (SELECT CAST(:j AS jsonb) AS ai_evaluation_json) AS t"
        ), {"j": '{"grade_word": "Matching", "grading": {"models": ["m"], "spread": 1}}'})).scalar_one()
    assert value == 1


def test_the_nightly_task_is_registered_and_scheduled() -> None:
    from app.workers.registry import Queue, resolve
    from app.workers.schedule import NIGHTLY_EXPRESSION, SCHEDULE

    spec = resolve("pickready.report_ai_health")
    assert spec.queue == Queue.DATA_DUTIES and spec.rls == "bypass" and spec.rls_reason
    (entry,) = [e for e in SCHEDULE if e.task == "pickready.report_ai_health"]
    assert entry.expression == NIGHTLY_EXPRESSION


async def test_the_nightly_task_logs_exactly_the_breach_lines(caplog) -> None:
    """The alarm reads `ai.health metric=` from the worker's log; the task is
    what writes it. Fixture rows make the truncation rate breach for sure."""
    import logging

    from app.workers import tasks
    from app.workers.runtime import worker_session

    w = await fx.seed()
    async with fx.sessions()() as session:
        async with session.begin():
            async with superadmin_scope(session):
                for _ in range(200):
                    await session.execute(
                        text("INSERT INTO agent_execution_traces (request_id, tenant_id, agent_type, task_type, "
                             "status, outcome_class) VALUES (:r, :t, 'model_call', 'answer_evaluation', 'success', 'truncated')"),
                        {"r": uuid.uuid4().hex, "t": w.tenant},
                    )
    with caplog.at_level(logging.INFO):
        result = await health.nightly(worker_session)
    lines = [r.getMessage() for r in caplog.records if r.getMessage().startswith("ai.health ")]
    assert result["status"] == "reported" and result["breaches"] == len(lines) >= 1
    assert any(line.startswith("ai.health metric=truncation_rate value=") for line in lines)
    assert any("platform_read script=ai_health_report" in r.getMessage() for r in caplog.records)
    assert callable(tasks.report_ai_health)
