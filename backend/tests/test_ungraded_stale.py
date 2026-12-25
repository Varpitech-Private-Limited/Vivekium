"""X-02: a completed assessment with no report after 30 minutes is counted."""
from __future__ import annotations

import pathlib

from app.workers import tasks_jobs
from tests import conversation_world as cw
from tests import paper_world as pw
from tests.test_miti_paper import candidate  # noqa: F401 -- the signed-in candidate fixture

REPO = pathlib.Path(__file__).resolve().parents[2]


async def test_only_a_completed_assessment_older_than_the_bound_is_counted(candidate) -> None:  # noqa: F811
    factory = cw.sessions()

    async def count() -> int:
        async with factory() as s:
            async with s.begin():
                async with cw.superadmin_scope(s):
                    return await tasks_jobs.count_ungraded_stale(s)

    async def completed(age: str) -> None:
        async with factory() as s:
            async with s.begin():
                async with cw.superadmin_scope(s):
                    await s.execute(
                        cw.text(
                            "UPDATE assessment_conversations SET status = 'completed', "
                            f"completed_at = now() - interval '{age}' WHERE id = :c"
                        ),
                        {"c": world.conversation},
                    )

    before = await count()
    world = await pw.seed(factory, candidate_id=candidate.candidate_id, questions=[pw.Q("must_have")])
    try:
        for age, expected in (("5 minutes", 0), ("31 minutes", 1), ("8 days", 0)):
            await completed(age)
            assert await count() - before == expected, age
    finally:
        await cw.cleanup(factory, world)


def test_the_alarm_filters_the_line_the_sweep_logs() -> None:
    alarm = (REPO / "infra/modules/observability/assessment.tf").read_text(encoding="utf-8")
    code = pathlib.Path(tasks_jobs.__file__).read_text(encoding="utf-8")
    assert "assessment.ungraded_stale" in alarm
    assert 'logger.warning("assessment.ungraded_stale count=%d"' in code
