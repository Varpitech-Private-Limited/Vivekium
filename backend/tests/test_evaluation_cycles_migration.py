"""Migration 0166 on a database that already has matched and assessed people:
each keeps the contract they were judged against, nobody is stopped, and what
the migration copied from the code still says what the code says."""
from __future__ import annotations

import importlib.util
import pathlib
import types

from sqlalchemy import text

from app.core.db import superadmin_scope
from app.models.job_skill_snapshot import SNAPSHOT_SOURCES
from app.services import assessment_contract, evaluation_cycles
from app.services import capabilities as caps
from app.services.vhint import spec
from tests import evaluation_fixtures as ex
from tests import test_assessment_contract as contract_world

_PATH = pathlib.Path(__file__).parents[1] / "alembic/versions/0166_evaluation_cycles.py"


def _migration():
    found = importlib.util.spec_from_file_location("m0166", _PATH)
    assert found is not None and found.loader is not None
    module = importlib.util.module_from_spec(found)
    found.loader.exec_module(module)
    return module


def test_what_the_migration_copied_still_says_what_the_code_says() -> None:
    module = _migration()
    content = {"origin": "before_cycles", "contract": {"version": 2, "digest": "d"}, "é": [1, None]}
    assert module._digest(content) == evaluation_cycles.digest_of(content)
    # Migration 0175 added "publish": a job locks at publication (section 9).
    assert (*module.SOURCES_BEFORE, "cycle", "publish") == SNAPSHOT_SOURCES
    assert {**spec.LEGACY_JOB_GRADES, **module.OLD_LEVELS} == spec.LEGACY_JOB_GRADES
    assert all(
        old == new for old, new in spec.LEGACY_JOB_GRADES.items() if old not in module.OLD_LEVELS
    )
    assert module.ROLES == tuple(role.value for role in caps.CLIENT_ROLES)
    assert set(module.ON_BY_DEFAULT) == {
        role.value for role in caps.CLIENT_ROLES
        if caps.DEFAULT_PERMISSION_MATRIX[role][module.CAPABILITY]
    }


async def test_people_already_matched_or_assessed_get_the_cycle_they_were_judged_in() -> None:
    """One mid-assessment, one matched, one only applied. The backfill runs as
    it does in the deploy; then the candidate mid-assessment reads the same
    contract as before it."""
    module = _migration()
    engine, factory = await contract_world._factory()
    w = await contract_world._seed(factory, conversations=1)
    try:
        await contract_world._lock(factory, w, w.conversations[0])
        matched = await _applicant(factory, w, "scored")
        waiting = await _applicant(factory, w, "pending")
        before = await _contract(factory, w.conversations[0])
        async with factory() as session:
            async with superadmin_scope(session):
                connection = await session.connection()

                def run(sync) -> None:
                    module.op = types.SimpleNamespace(
                        get_bind=lambda: sync,
                        execute=lambda statement: sync.execute(text(statement)),
                    )
                    module._backfill()

                await connection.run_sync(run)
                await session.commit()
        after = await _contract(factory, w.conversations[0])
        async with factory() as session:
            async with superadmin_scope(session):
                cycle = await evaluation_cycles.for_application(session, w.links[0])
                also = await evaluation_cycles.for_application(session, matched)
                assert await evaluation_cycles.for_application(session, waiting) is None
                assert cycle is not None and also is not None
                assert (await evaluation_cycles.contract_of(session, cycle)).digest == before.digest
    finally:
        await contract_world._drop(factory, w)
        await engine.dispose()
    assert cycle.id == also.id and cycle.version == 1 and cycle.before_cycles
    assert cycle.settings is None, "this job's settings were never locked"
    assert cycle.digest == evaluation_cycles.digest_of(cycle.content)
    assert after.digest == before.digest


async def _applicant(factory, w, yukti_status: str):
    link = await ex.add_application(w)
    async with factory() as session:
        async with superadmin_scope(session):
            await session.execute(
                text(
                    "UPDATE job_candidate_links SET yukti_status = CAST(:s AS varchar), "
                    "yukti_pre_score = CASE WHEN CAST(:s AS varchar) = 'scored' THEN 60 END "
                    "WHERE id = :l"
                ),
                {"s": yukti_status, "l": link},
            )
            await session.commit()
    return link


async def _contract(factory, conversation) -> assessment_contract.AssessmentContract:
    async with factory() as session:
        async with superadmin_scope(session):
            return await assessment_contract.load_contract_for_conversation(session, conversation)
