"""A read-only, cross-tenant session for the offline AI reports.

The health report, the calibration tables, the gap report and the weekly
review sheet read across tenants to aggregate. They run as an operator command,
never on a request path, and they write nothing: the transaction is declared
READ ONLY before anything else runs, so a stray write fails in Postgres rather
than in review. The cross-tenant reach is the audited `superadmin_scope` flag;
the audit note is the log line naming the script and why it read.
"""
from __future__ import annotations

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_session_factory, superadmin_scope

logger = logging.getLogger(__name__)


@asynccontextmanager
async def platform_read(script: str, why: str) -> AsyncIterator[AsyncSession]:
    async with get_session_factory()() as session:
        async with session.begin():
            await session.execute(text("SET TRANSACTION READ ONLY"))
            async with superadmin_scope(session):
                logger.info("platform_read script=%s why=%s", script, why)
                yield session
