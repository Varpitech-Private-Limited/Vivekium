"""What a candidate's projects add to matching, grading and the report (C9).

The rule under test is as much what they must not do: a person gains nothing
for merely having projects, loses nothing for having none, and is never lifted
by work the public history gives to somebody else.
"""
from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from types import SimpleNamespace

import pytest
from sqlalchemy import select, text

from app.core.db import superadmin_scope
from app.models.project import CandidateProject
from app.services import llm_router
from app.services.projects import contribution, evidence, parsers
from app.services.projects.skills import project_evidence_for_skills, supporting_units
from app.services.yukti import config, projects as yukti_projects
from app.services.yukti.grounding import GroundedJudgement, GroundedSkill
from tests import skills_fixtures as fx
from tests.project_fixtures import SAMPLES
from tests.test_project_evidence import small_limits
from tests.test_yukti_run_matching_db import KAFKA_QUOTE, Router, _drop, _link_row, _seed

KAFKA_FILES = {
    "requirements.txt": b"confluent-kafka==2.3\n",
    "src/replay.py": b"from confluent_kafka import Consumer\ndef replay_topic():\n    return 1\n",
}


def project_from(files: dict[str, bytes], *, finding: str = contribution.NO_HISTORY, **over):
    artifacts = [parsers.parse_file(p, d, small_limits()) for p, d in files.items()]
    units, _ = evidence.build_units(artifacts, small_limits())
    values = dict(
        id=uuid.uuid4(), name="Replay tool", description="A tool.", submission_kind="files",
        status="processed", processed_at=datetime.now(timezone.utc),
        evidence_units_json=[u.as_json() for u in units],
        evidence_json=evidence.build_evidence_record(
            project_name="Replay tool", candidate_description="A tool.", artifacts=artifacts,
            units=units, submission_kind="files", source={}, limitations=[],
        ),
        contribution_json={"finding": finding, "statement": "A ZIP carries no history.", "is_copy": False},
        ai_interpretation_json=None,
    )
    values.update(over)
    return CandidateProject(**values)


@pytest.mark.parametrize(
    ("skill", "files", "found"),
    [
        ("Kafka stream processing", KAFKA_FILES, True),
        ("REST API design", {"a.py": b"@app.get('/orders')\ndef orders(): pass\n"}, True),
        ("Cash flow modelling", {"m.xlsx": SAMPLES["model.xlsx"]}, True),
        ("Dissolution testing", {"r.docx": SAMPLES["report.docx"]}, True),
        ("Gear design", {"g.step": SAMPLES["gearbox.step"]}, True),
        ("Site safety", {"p.odt": SAMPLES["notes.odt"]}, True),
        ("Stakeholder management", KAFKA_FILES, False),
        ("Project management", KAFKA_FILES, False),
        ("Kubernetes", KAFKA_FILES, False),
    ],
)
def test_a_skill_is_found_only_where_the_files_show_it(skill, files, found) -> None:
    assert bool(supporting_units(project_from(files), skill)) is found


def test_a_cited_capability_carries_its_evidence_and_no_other() -> None:
    project = project_from(
        KAFKA_FILES,
        ai_interpretation_json={"capabilities": [{"capability": "Event replay", "evidence": ["E2"]}]},
    )
    units = supporting_units(project, "Event replay")
    assert [u.as_json() for u in units] == [project.evidence_units_json[1]]


@pytest.mark.parametrize(
    ("verdict", "finding", "is_copy", "after"),
    [
        (config.VERDICT_NONE, contribution.SOLE_AUTHOR, False, config.VERDICT_SOME),
        (config.VERDICT_NONE, contribution.NO_HISTORY, False, config.VERDICT_SOME),
        (config.VERDICT_NONE, contribution.NOT_NAMED, False, config.VERDICT_NONE),
        (config.VERDICT_NONE, contribution.SOLE_AUTHOR, True, config.VERDICT_NONE),
        (config.VERDICT_SOME, contribution.SOLE_AUTHOR, False, config.VERDICT_SOME),
        (config.VERDICT_STRONG, contribution.SOLE_AUTHOR, False, config.VERDICT_STRONG),
    ],
)
def test_a_project_lifts_a_missing_skill_to_some_and_nothing_else(
    verdict, finding, is_copy, after
) -> None:
    skill = SimpleNamespace(id=uuid.uuid4(), name="Kafka stream processing")
    project = project_from(KAFKA_FILES, finding=finding)
    project.contribution_json = {**project.contribution_json, "is_copy": is_copy}
    support = yukti_projects.support_for([project], [skill])

    judgement = GroundedJudgement(
        skills=(GroundedSkill(skill, verdict, None),),
        experience=None, role_fit=None, needs=(), negative_skills=(skill,),
    )
    result = yukti_projects.apply(judgement, support)
    assert result.skills[0].verdict == after
    assert (skill in result.negative_skills) is (after == verdict)
    assert yukti_projects.apply(judgement, {}) is judgement


class SilentResume(Router):
    """A reader that finds nothing in any resume."""

    async def __call__(self, task_type, messages, *args, **kwargs):
        reply = json.loads(await super().__call__(task_type, messages, *args, **kwargs))
        for result in reply["results"]:
            for skill in result["skills"]:
                skill.update(verdict="none", quote="")
        return json.dumps(reply)


async def _score(ids, monkeypatch, router) -> dict:
    from app.services import matching

    monkeypatch.setattr(llm_router, "chat_completion", router)
    async with fx.sessions()() as session:
        async with superadmin_scope(session):
            await matching.score_profile(session, ids["linked_profile"])
    return await _link_row(ids["link"])


async def _add(ids, project: CandidateProject) -> uuid.UUID:
    project.candidate_id = ids["candidate"]
    project_id = project.id
    async with fx.sessions()() as session:
        async with session.begin():
            async with superadmin_scope(session):
                session.add(project)
    return project_id


@pytest.fixture
async def applied():
    ids = await _seed()
    try:
        yield ids
    finally:
        await _drop(ids)


async def test_matching_reads_the_projects_and_keeps_them_apart(applied, monkeypatch) -> None:
    before = await _score(applied, monkeypatch, SilentResume())
    assert "project_evidence" not in json.dumps(before["evidence_tags_json"])

    await _add(applied, project_from(KAFKA_FILES))
    router = SilentResume()
    after = await _score(applied, monkeypatch, router)
    assert "Replay tool" not in "".join(router.raw), "the reader of the resume sees the resume"
    tags = {t["skill_id"]: t for t in after["evidence_tags_json"] if t.get("skill_id")}
    kafka = tags[str(applied["world"].skills["Kafka stream processing"])]
    assert kafka["strength"] == config.VERDICT_SOME and not kafka.get("quote")
    assert kafka["project_evidence"][0]["project"] == "Replay tool"
    assert str(applied["world"].skills["Ownership"]) not in tags
    assert after["yukti_pre_score"] > before["yukti_pre_score"]


async def test_projects_that_show_no_skill_change_nothing(applied, monkeypatch) -> None:
    before = await _score(applied, monkeypatch, Router())
    await _add(applied, project_from({"g.step": SAMPLES["gearbox.step"]}))
    after = await _score(applied, monkeypatch, Router())
    assert after["yukti_pre_score"] == before["yukti_pre_score"]
    assert after["evidence_tags_json"] == before["evidence_tags_json"]
    assert KAFKA_QUOTE in json.dumps(after["evidence_tags_json"])


async def test_grading_and_the_report_get_one_list(applied) -> None:
    async with fx.sessions()() as session:
        async with superadmin_scope(session):
            assert await project_evidence_for_skills(session, applied["link"]) == []
    await _add(applied, project_from(KAFKA_FILES))
    await _add(applied, project_from(KAFKA_FILES, name="Unread", status="processing"))
    async with fx.sessions()() as session:
        async with superadmin_scope(session):
            rows = await project_evidence_for_skills(session, applied["link"])
            assert await project_evidence_for_skills(session, uuid.uuid4()) == []
    assert rows
    for row in rows:
        assert set(row) == {"skill", "project", "statement", "path", "contribution"}
        assert row["skill"] == "Kafka stream processing" and row["project"] == "Replay tool"
        assert row["contribution"] == "A ZIP carries no history."
    assert any("src/replay.py" in r["path"] or "requirements.txt" in r["path"] for r in rows)


async def test_a_read_project_asks_for_one_new_reading_of_each_application(applied) -> None:
    from app.models.background_job import BackgroundJob
    from app.services.projects import lifecycle

    async def ask() -> int:
        async with fx.sessions()() as session:
            async with superadmin_scope(session):
                asked = await lifecycle.refresh_matching(session, applied["candidate"])
                await session.commit()
                return asked

    try:
        assert await ask() == 1
        await ask()  # still waiting: not a second job
        async with fx.sessions()() as session:
            async with superadmin_scope(session):
                jobs = (await session.execute(
                    select(BackgroundJob).where(
                        BackgroundJob.dedupe_key == f"yukti_score_profile:{applied['linked_profile']}"
                    )
                )).scalars().all()
        assert len(jobs) == 1
    finally:
        async with fx.sessions()() as session:
            async with session.begin():
                async with superadmin_scope(session):
                    await session.execute(
                        text("DELETE FROM background_jobs WHERE resource_id = :p"),
                        {"p": str(applied["linked_profile"])},
                    )
