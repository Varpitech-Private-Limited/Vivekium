"""Store the expected pay each already-parsed resume states.

    python -m app.scripts.backfill_resume_expected_pay            # dry run
    python -m app.scripts.backfill_resume_expected_pay --apply [--profile <uuid> ...]

Production has no shell: there the same loop runs as the worker task
`pickready.backfill_resume_expected_pay` (`workers/tasks_backfill.py`), sent
one message once after the release.

DRY RUN IS THE DEFAULT. Without `--apply` nothing is written: the count of
resumes that state an expected pay is printed.

WHY THIS EXISTS
---------------
From 2026-12-30 the parse reads the expected pay a resume states, by code
(`recruiter_columns.stated_expected_pay`), and stores it on the profile's
`parsed_fields_json` under `RESUME_EXPECTED_PAY_KEY`, so a candidate who never
filled a form no longer reads "Not stated". A resume parsed earlier has no such
key; this reads its stored text with the same function and writes the key.

WHICH PROFILES: text stored, parsed fields stored, and no key yet. A resume
that states no expected pay is left as it is, so a second run reads it again
and writes nothing (idempotent). No model is called. Batches of `BATCH`
profiles, one transaction each, each entering `superadmin_scope` afresh.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import sys
import uuid

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.db import get_session_factory, superadmin_scope
from app.services import recruiter_columns

BATCH = 200

_PAGE = """
    SELECT id, resume_text FROM profiles
     WHERE resume_text IS NOT NULL AND resume_text <> ''
       AND parsed_fields_json IS NOT NULL
       AND parsed_fields_json -> :key IS NULL
       AND (CAST(:after AS uuid) IS NULL OR id > CAST(:after AS uuid))
       AND (CAST(:only AS uuid[]) IS NULL OR id = ANY(CAST(:only AS uuid[])))
     ORDER BY id
     LIMIT :limit
"""

_WRITE = """
    UPDATE profiles
       SET parsed_fields_json = parsed_fields_json || CAST(:patch AS jsonb)
     WHERE id = :id AND parsed_fields_json -> :key IS NULL
"""


async def backfill(
    *,
    apply: bool,
    only: list[uuid.UUID] | None = None,
    factory: async_sessionmaker[AsyncSession] | None = None,
) -> tuple[int, int]:
    """(resumes read, resumes that state an expected pay). The one loop, for
    this script and the `pickready.backfill_resume_expected_pay` task."""
    sessions = factory or get_session_factory()
    key = recruiter_columns.RESUME_EXPECTED_PAY_KEY
    after: uuid.UUID | None = None
    read = stated = 0
    while True:
        async with sessions() as session:
            async with session.begin():
                async with superadmin_scope(session):
                    rows = (
                        await session.execute(
                            text(_PAGE),
                            {
                                "key": key,
                                "after": str(after) if after else None,
                                "only": [str(p) for p in only] if only else None,
                                "limit": BATCH,
                            },
                        )
                    ).all()
                    for profile_id, resume_text in rows:
                        found = recruiter_columns.stated_expected_pay(resume_text)
                        if found is None:
                            continue
                        stated += 1
                        if apply:
                            await session.execute(
                                text(_WRITE),
                                {"id": profile_id, "key": key, "patch": json.dumps({key: found})},
                            )
        if not rows:
            break
        read += len(rows)
        after = rows[-1][0]
    return read, stated


async def run(
    *,
    apply: bool,
    only: list[uuid.UUID] | None = None,
    factory: async_sessionmaker[AsyncSession] | None = None,
) -> tuple[int, list[str]]:
    read, stated = await backfill(apply=apply, only=only, factory=factory)
    verb = "stored for" if apply else "would be stored for"
    return 0, [f"{read} parsed resume(s) read; an expected pay {verb} {stated}"]


def main() -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--apply", action="store_true", help="write the expected pay")
    parser.add_argument("--profile", action="append", type=uuid.UUID, help="only this profile")
    args = parser.parse_args()
    status, lines = asyncio.run(run(apply=args.apply, only=args.profile))
    for line in lines:
        print(line)
    return status


if __name__ == "__main__":
    sys.exit(main())
