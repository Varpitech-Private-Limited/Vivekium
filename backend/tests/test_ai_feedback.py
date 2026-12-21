"""Company users' feedback on the AI's V-HINT Analysis (owner 2026-12-16, W-41).

The route, its capability as seeded by migration 0150, the words-only shape,
the tenant boundary (a cross-tenant link is 404, a row is invisible to another
tenant under RLS), the insert-only grant and the developers' export.
"""
from __future__ import annotations

import uuid

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from app.api import ai_feedback
from app.core.db import superadmin_scope, tenant_scope
from app.models.enums import Role
from app.services import capabilities as caps
from tests import job_setup_api_fixtures as http
from tests import skills_fixtures as fx


@pytest.fixture
async def worlds():
    made = [await fx.seed(extra_users=[("interview_manager", "interview_manager")]), await fx.seed()]
    yield made
    for w in made:
        await http.drop(w)


async def _analysis(w: fx.World) -> uuid.UUID:
    candidate, profile, link = (uuid.uuid4() for _ in range(3))
    async with fx.sessions()() as session:
        async with session.begin():
            async with superadmin_scope(session):
                for statement in (
                    "INSERT INTO candidates (id, tenant_id, email, full_name) "
                    "VALUES (:c, :t, :e, 'Asha Rao')",
                    "INSERT INTO profiles (id, candidate_id, resume_text) VALUES (:p, :c, 'Python.')",
                    "INSERT INTO job_candidate_links (id, tenant_id, job_id, candidate_id, "
                    "profile_id, source, status) VALUES (:l, :t, :j, :c, :p, 'fresh', 'applied')",
                    "INSERT INTO vhint_analyses (id, tenant_id, job_id, job_candidate_link_id, "
                    "settings_version, overall_phrase, recommendation, content_json, model_id, "
                    "prompt_version) VALUES (:a, :t, :j, :l, 1, 'Matching', 'Proceed', "
                    "'{}'::jsonb, 'gpt-6.1-terra', 'vhint_outcomes@1+abcdef12')",
                ):
                    await session.execute(
                        text(statement),
                        {"c": candidate, "t": w.tenant, "e": f"{candidate.hex}@fb.invalid",
                         "p": profile, "l": link, "j": w.job, "a": uuid.uuid4()},
                    )
    return link


async def _count(tenant: uuid.UUID) -> int:
    async with fx.sessions()() as session:
        async with session.begin():
            async with tenant_scope(session, tenant):
                return (await session.execute(text("SELECT count(*) FROM ai_feedback"))).scalar_one()


def test_every_role_that_reads_the_analysis_may_give_feedback_but_a_leader() -> None:
    """The leaders who write their own Leadership Intelligence write nothing
    else (W-54)."""
    for role, grants in caps.DEFAULT_PERMISSION_MATRIX.items():
        if role is Role.bd:
            continue
        reads = grants[caps.VIEW_CANDIDATE_REPORTS] and not grants[
            caps.AUTHOR_LEADERSHIP_INTELLIGENCE
        ]
        assert bool(grants.get(caps.GIVE_AI_FEEDBACK)) is bool(reads), role
    assert caps.GIVE_AI_FEEDBACK in caps.ALL_CAPABILITIES


async def test_feedback_is_words_stays_in_its_tenant_and_reaches_the_developers(worlds) -> None:
    home, other = worlds
    link = await _analysis(home)
    url = f"/api/v2/vhint/links/{link}/feedback"

    async with http.api(home) as api:
        given = await api.http.post(
            url, json={"verdict": "Partly accurate", "section": "B", "note": " Missed the Kafka work. "}
        )
        assert given.status_code == 201, given.text
        body = given.json()
        assert body["verdict"] == "Partly accurate" and body["section"] == "B"
        assert not any(isinstance(value, (int, float)) for value in body.values())

        # The narrowest reader of the Analysis may say whether it was right.
        await http.assign(home, "interview_manager", "interview_manager")
        api.acting_as("interview_manager", Role.interview_manager)
        whole = await api.http.post(url, json={"verdict": "Accurate"})
        assert whole.status_code == 201, whole.text

        api.acting_as("client", Role.client)
        for bad in ({"verdict": "7/10"}, {"verdict": "Accurate", "section": "Z"},
                    {"verdict": "Accurate", "note": "x" * 2001}, {"verdict": "Accurate", "score": 3}):
            assert (await api.http.post(url, json=bad)).status_code == 422, bad
        missing = await api.http.post(f"/api/v2/vhint/links/{uuid.uuid4()}/feedback",
                                      json={"verdict": "Accurate"})
        assert missing.status_code == 404

    # Another company's user is told the application does not exist.
    async with http.api(other) as api:
        crossed = await api.http.post(url, json={"verdict": "Not accurate"})
        assert crossed.status_code == 404, crossed.text

    assert await _count(home.tenant) == 2
    assert await _count(other.tenant) == 0

    # A verdict once given is never edited by the application role.
    async with fx.sessions()() as session:
        with pytest.raises(DBAPIError):
            async with session.begin():
                async with tenant_scope(session, home.tenant):
                    await session.execute(text("UPDATE ai_feedback SET verdict = 'Accurate'"))

    async with fx.sessions()() as session:
        async with session.begin():
            async with superadmin_scope(session):
                rows = await ai_feedback.export_feedback(
                    tenant_id=home.tenant, skip=0, limit=10, session=session
                )
    assert {(row.verdict, row.section, row.note) for row in rows} == {
        ("Partly accurate", "B", "Missed the Kafka work."),
        ("Accurate", None, None),
    }
    assert {row.prompt_version for row in rows} == {"vhint_outcomes@1+abcdef12"}
