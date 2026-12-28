"""Every V-HINT settings save is recorded with its person and the parts it named
(build document 2026-12-27, section 15: information not saved cannot be recovered)."""
from __future__ import annotations

import pytest
from sqlalchemy import text

from app.core.db import superadmin_scope
from app.models.enums import Role
from tests import job_setup_api_fixtures as http
from tests import skills_fixtures as fx


@pytest.fixture
async def world():
    w = await fx.seed()
    yield w
    await http.drop(w)


async def test_a_settings_save_writes_one_audit_row(world) -> None:
    async with http.api(world) as api:
        api.acting_as("client", Role.client)
        saved = await api.http.put(f"/api/v2/vhint/jobs/{world.job}/settings", json={"job_grade": "Junior"})
        assert saved.status_code == 200, saved.text
    async with fx.sessions()() as session:
        async with session.begin():
            async with superadmin_scope(session):
                rows = (await session.execute(text(
                    "SELECT actor_user_id, metadata_json FROM audit_log "
                    "WHERE action = 'job_settings_saved' AND target_id = :j"), {"j": str(world.job)})).all()
    assert [(row.actor_user_id, row.metadata_json) for row in rows] == [(world.client, {"fields": ["job_grade"]})]
