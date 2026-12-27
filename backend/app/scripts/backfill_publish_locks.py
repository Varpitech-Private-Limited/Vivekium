"""Lock every job published before the lock moved to publication.

    python -m app.scripts.backfill_publish_locks            # dry run
    python -m app.scripts.backfill_publish_locks --apply [--job <uuid> ...]

DRY RUN IS THE DEFAULT. Without `--apply` nothing is written: the jobs that
would be locked are listed.

WHY THIS EXISTS
---------------
From 2026-12-28 a job locks when it is published (build document section 9,
`assessment_contract.freeze_at_publish`). A job published earlier and never
applied to under the old rule carries no contract snapshot. Its edits are
already refused (`assessment_contract.frozen_since` counts publication), and
the first candidate start would write the snapshot (`lock_contract`); this
writes it now, through the product's own writer, so every published job's
contract is fixed from today.

WHICH JOBS: published (`ratified_at`), not archived, skills saved, and no
snapshot except a matching run's `cycle` one. Idempotent: the writer returns
an existing snapshot untouched, and a job locked meanwhile is skipped.

ONE TRANSACTION PER JOB, each entering `superadmin_scope` afresh (the scope's
settings are transaction-local). The audit row names no person: nobody
pressed Publish now.

Exit status: 0 when every listed job was locked (or the dry run listed them);
1 when any job could not be locked, so a partial run is never read as clean.
"""
from __future__ import annotations

import argparse
import asyncio
import sys
import uuid

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.db import get_session_factory, superadmin_scope
from app.models.job import Job
from app.services import assessment_contract

#: `audit_log.actor_role` for a lock nobody pressed.
ACTOR_ROLE = "system"

_ELIGIBLE = """
    SELECT j.id FROM jobs j
     WHERE j.ratified_at IS NOT NULL
       AND j.archived_at IS NULL
       AND j.framework_approved_at IS NOT NULL
       AND j.assessment_context_json IS NOT NULL
       AND NOT EXISTS (SELECT 1 FROM job_skill_snapshots s
                        WHERE s.job_id = j.id AND s.source <> 'cycle')
       AND (CAST(:only AS uuid[]) IS NULL OR j.id = ANY(CAST(:only AS uuid[])))
     ORDER BY j.ratified_at, j.id
"""


async def eligible_jobs(
    session: AsyncSession, only: list[uuid.UUID] | None = None
) -> list[uuid.UUID]:
    rows = await session.execute(
        text(_ELIGIBLE), {"only": [str(job) for job in only] if only else None}
    )
    return [uuid.UUID(str(row)) for row in rows.scalars()]


async def run(
    *,
    apply: bool,
    only: list[uuid.UUID] | None = None,
    factory: async_sessionmaker[AsyncSession] | None = None,
) -> tuple[int, list[str]]:
    sessions = factory or get_session_factory()
    async with sessions() as session:
        async with superadmin_scope(session):
            jobs = await eligible_jobs(session, only)
    lines = [f"{len(jobs)} published job(s) carry no contract snapshot"]
    failed = 0
    for job_id in jobs:
        if not apply:
            lines.append(f"would lock {job_id}")
            continue
        async with sessions() as session:
            async with session.begin():
                async with superadmin_scope(session):
                    job = await session.get(Job, job_id)
                    if job is None:
                        continue
                    try:
                        contract = await assessment_contract.freeze_at_publish(
                            session, job, actor_user_id=None, actor_role=ACTOR_ROLE
                        )
                    except assessment_contract.ContractNotReady:
                        failed += 1
                        lines.append(f"not locked {job_id}: its saved skills are empty")
                        continue
                    lines.append(f"locked {job_id} at version {contract.version}")
    return (1 if failed else 0), lines


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--apply", action="store_true", help="write the snapshots")
    parser.add_argument("--job", action="append", type=uuid.UUID, help="only this job")
    args = parser.parse_args()
    status, lines = asyncio.run(run(apply=args.apply, only=args.job))
    for line in lines:
        print(line)
    return status


if __name__ == "__main__":
    sys.exit(main())
