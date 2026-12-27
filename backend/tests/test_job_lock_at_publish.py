"""A job LOCKS when it is published (build document section 9).

It replaced the lock at the first genuine application (CONTRACT v10,
`docs/history/job-lock-at-first-application.md`). Through the real publish
route and the real grant engine (`job_setup_api_fixtures`), every stored fact
read back from a SECOND connection:

* publication writes the snapshot (`source='publish'`) in its own transaction,
  audited as the publishing person, and a publication that rolls back leaves
  no snapshot;
* from then on the JD, the title, the band, the grade and the skills answer
  409 with the frozen sentence, and the setup reports the lock;
* an application freezes nothing new (no apply-path writer exists), and the
  publish route is the ONE caller of the freeze;
* the snapshot outlives an application it names, and nothing rewrites it;
* the migration's vocabulary is the model's.

MUTATION CHECKS, recorded: removing the `freeze_at_publish` call from
`api/jobs.publish_job` fails
`test_publishing_locks_the_job_in_its_own_transaction` and the one-caller
sweep.
"""
from __future__ import annotations

import ast
import importlib.util
import pathlib
import uuid
from datetime import datetime, timezone

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from app.api import jobs as jobs_api
from app.core.db import superadmin_scope
from app.models.job_skill_snapshot import SNAPSHOT_SOURCES
from app.scripts import backfill_publish_locks
from app.services import assessment_contract
from tests import job_setup_api_fixtures as http
from tests import skills_fixtures as fx

BACKEND = pathlib.Path(__file__).resolve().parents[1]
MIGRATION = BACKEND / "alembic" / "versions" / "0175_job_validity.py"
SAVED_SKILLS = [
    ("must_have", "Kafka stream processing", True, "sutra", None, "Ran a Kafka pipeline."),
    ("behavioural", "Production incident ownership", True, "sutra", None, "Led an incident."),
]


@pytest.fixture
async def world():
    worlds: list[fx.World] = []

    async def _make(**kwargs) -> fx.World:
        kwargs.setdefault("skills", SAVED_SKILLS)
        kwargs.setdefault("saved", True)
        kwargs.setdefault("lifecycle_state", "FINALIZED")
        w = await fx.seed(**kwargs)
        worlds.append(w)
        await http.confirm_agreed_results(w)
        return w

    yield _make
    for w in worlds:
        await http.drop(w)


async def _snapshots(job_id) -> list[dict]:
    return await http.read(
        "SELECT id, version, source, locked_by_link_id, locked_by_conversation_id, digest, "
        "skills_json, grade FROM job_skill_snapshots WHERE job_id = :j ORDER BY version",
        j=job_id,
    )


async def _publish(w: fx.World):
    async with http.api(w) as api:
        return await api.http.post(f"{http.JOBS}/{w.job}/publish")


# ── The lock happens with the publication ────────────────────────────────────


async def test_publishing_locks_the_job_in_its_own_transaction(world) -> None:
    w = await world()
    assert await _snapshots(w.job) == [], "a draft is not locked"
    response = await _publish(w)
    assert response.status_code == 200, response.text
    (snapshot,) = await _snapshots(w.job)
    assert (snapshot["version"], snapshot["source"]) == (1, "publish")
    assert snapshot["locked_by_link_id"] is None and snapshot["locked_by_conversation_id"] is None
    assert {item["name"] for item in snapshot["skills_json"]} == {s[1] for s in SAVED_SKILLS}
    (audit,) = await http.read(
        "SELECT actor_user_id, actor_role, metadata_json FROM audit_log "
        "WHERE job_id = :j AND action = :a",
        j=w.job, a=assessment_contract.AUDIT_SKILLS_LOCKED,
    )
    assert audit["actor_user_id"] == w.client and audit["actor_role"] == "client"
    assert audit["metadata_json"]["source"] == "publish"

    frozen = await fx.frozen_sentence(w)
    async with http.api(w) as api:
        jd = await api.http.patch(f"{http.JOBS}/{w.job}/jd", json={"jd_markdown": fx.JD_MARKDOWN + " More."})
        title = await api.http.patch(f"{http.JOBS}/{w.job}", json={"title": "Another title"})
        setup = (await api.http.get(http.SETUP.format(job=w.job))).json()
    assert (jd.status_code, jd.json()["detail"]) == (409, frozen)
    assert (title.status_code, title.json()["detail"]) == (409, frozen)
    assert setup["frozen"] is True and setup["frozen_reason"] == frozen
    (event,) = await http.read(
        "SELECT kind, actor_user_id FROM job_lifecycle_events WHERE job_id = :j", j=w.job
    )
    assert event == {"kind": "published", "actor_user_id": w.client}


async def test_a_publication_that_rolls_back_leaves_no_snapshot(world, monkeypatch) -> None:
    w = await world()

    def _boom(job):  # noqa: ANN001
        raise RuntimeError("fails after the freeze was written")

    monkeypatch.setattr(jobs_api, "jd_markdown_for", _boom)
    with pytest.raises(RuntimeError):
        await _publish(w)
    assert await _snapshots(w.job) == []


async def test_a_job_saved_with_no_skills_is_not_published(world) -> None:
    """Saved and then emptied is not a contract anybody can be assessed
    against, so publishing it would lock "nothing"."""
    w = await world(skills=[])
    response = await _publish(w)
    assert response.status_code == 409, response.text
    assert response.json()["detail"] == assessment_contract.CONTRACT_NOT_READY
    assert await _snapshots(w.job) == []


async def test_a_job_published_before_the_lock_moved_is_locked_and_backfilled(world) -> None:
    """A job published under the old rule carries no snapshot. Its edits are
    refused from its publication (belt and braces), and the backfill writes
    its snapshot through the product's own writer, once."""
    w = await world()
    await http.sql(
        w,
        "UPDATE jobs SET ratified_at = now() - interval '3 days', status = 'ratified', "
        "lifecycle_state = 'PUBLISHED' WHERE id = :j",
        j=w.job,
    )
    assert await _snapshots(w.job) == []
    async with http.api(w) as api:
        jd = await api.http.patch(f"{http.JOBS}/{w.job}/jd", json={"jd_markdown": fx.JD_MARKDOWN + " More."})
        skill = await api.http.post(http.SKILLS.format(job=w.job), json={"bucket": "must_have", "name": "Go"})
        setup = (await api.http.get(http.SETUP.format(job=w.job))).json()
    assert jd.status_code == 409, jd.text
    assert jd.json()["detail"].startswith("This job was published and locked on ")
    assert skill.status_code == 409, skill.text
    assert setup["frozen"] is True

    dry, lines = await backfill_publish_locks.run(apply=False, only=[w.job], factory=fx.sessions())
    assert (dry, lines[0]) == (0, "1 published job(s) carry no contract snapshot")
    assert await _snapshots(w.job) == [], "a dry run writes nothing"
    status, _lines = await backfill_publish_locks.run(apply=True, only=[w.job], factory=fx.sessions())
    assert status == 0
    (snapshot,) = await _snapshots(w.job)
    assert snapshot["source"] == "publish"
    again, lines = await backfill_publish_locks.run(apply=True, only=[w.job], factory=fx.sessions())
    assert (again, lines) == (0, ["0 published job(s) carry no contract snapshot"])
    assert len(await _snapshots(w.job)) == 1


def test_the_publish_route_is_the_one_caller_of_the_freeze() -> None:
    """A structural pin beside the behaviour: a second caller would make
    something that is not a publication lock the job, and the retired
    application freeze must not come back."""
    callers: list[str] = []
    for path in sorted((BACKEND / "app").rglob("*.py")):
        source = path.read_text(encoding="utf-8")
        assert "freeze_at_application" not in source, path
        for node in ast.walk(ast.parse(source)):
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            for inner in ast.walk(node):
                if isinstance(inner, ast.Call) and "freeze_at_publish" in (
                    getattr(inner.func, "attr", None), getattr(inner.func, "id", None)
                ):
                    callers.append(f"{path.relative_to(BACKEND).as_posix()}::{node.name}")
    # The backfill locks jobs published before the lock moved to publication.
    assert sorted(set(callers)) == [
        "app/api/jobs.py::publish_job", "app/scripts/backfill_publish_locks.py::run"
    ], callers
    assert not hasattr(assessment_contract, "freeze_at_application")


# ── The snapshot outlives an application it names; nothing rewrites it ─────


async def _snapshot_naming_an_application(w: fx.World) -> uuid.UUID:
    """A snapshot the retired application freeze wrote, as old rows still are."""
    candidate, link = uuid.uuid4(), uuid.uuid4()
    await http.sql(
        w,
        "INSERT INTO candidates (id, full_name, email, consent_databank) "
        "VALUES (:c, 'Lock Applicant', :e, false)",
        c=candidate, e=f"{candidate.hex[:12]}@lock.test",
    )
    await http.sql(
        w,
        "INSERT INTO job_candidate_links (id, tenant_id, job_id, candidate_id, source, status) "
        "VALUES (:l, :t, :j, :c, 'fresh', 'applied')",
        l=link, t=w.tenant, j=w.job, c=candidate,
    )
    await http.sql(
        w,
        "INSERT INTO job_skill_snapshots (id, tenant_id, job_id, version, skills_json, grade, "
        "digest, source, locked_by_link_id, locked_at) VALUES (:i, :t, :j, 1, '[]'::jsonb, "
        "'managerial', :d, 'application', :l, now())",
        i=uuid.uuid4(), t=w.tenant, j=w.job, d="b" * 64, l=link,
    )
    return link


async def test_erasing_the_application_keeps_the_snapshot(world) -> None:
    w = await world()
    link = await _snapshot_naming_an_application(w)
    (before,) = await _snapshots(w.job)
    await http.sql(w, "DELETE FROM job_candidate_links WHERE id = :l", l=link)
    (after,) = await _snapshots(w.job)
    assert after["locked_by_link_id"] is None
    assert {k: v for k, v in after.items() if k != "locked_by_link_id"} == {
        k: v for k, v in before.items() if k != "locked_by_link_id"
    }


@pytest.mark.parametrize(
    "statement",
    [
        "UPDATE job_skill_snapshots SET locked_by_link_id = NULL WHERE job_id = :j",
        "UPDATE job_skill_snapshots SET role_summary = 'rewritten' WHERE job_id = :j",
    ],
    ids=["clear_the_link_directly", "rewrite_content"],
)
async def test_every_direct_update_of_a_snapshot_is_still_refused(world, statement) -> None:
    """Migration 0131 admits ONE update: the nested SET NULL of the link. A
    statement issued directly is refused twice: the application role holds no
    UPDATE, and the table's owner (which does) meets the trigger."""
    w = await world()
    await _snapshot_naming_an_application(w)
    with pytest.raises(DBAPIError) as as_the_app:
        async with fx.sessions()() as session:
            async with session.begin():
                async with superadmin_scope(session):
                    await session.execute(text(statement), {"j": w.job})
    assert "permission denied" in str(as_the_app.value)

    with pytest.raises(DBAPIError) as as_the_owner:
        async with fx.sessions()() as session:
            async with session.begin():
                await session.execute(text("SELECT set_config('app.bypass_rls', 'on', true)"))
                await session.execute(text(statement), {"j": w.job})
    assert "insert-only" in str(as_the_owner.value)
    (snapshot,) = await _snapshots(w.job)
    assert snapshot["locked_by_link_id"] is not None


def test_the_migration_vocabulary_is_the_models() -> None:
    spec = importlib.util.spec_from_file_location("migration_0175", MIGRATION)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert module.SOURCES_AFTER == SNAPSHOT_SOURCES
    assert module.revision == "0175_job_validity"
    assert module.down_revision == "0176_coverage_ledger"


# ── What a locked job reports ────────────────────────────────────────────────


def test_the_frozen_sentence_names_the_day_of_publication() -> None:
    frozen_at = datetime(2026, 12, 28, 10, 15, tzinfo=timezone.utc)
    assert assessment_contract.frozen_detail(frozen_at) == (
        "This job was published and locked on 28 Dec 2026, so no further changes are allowed."
    )
