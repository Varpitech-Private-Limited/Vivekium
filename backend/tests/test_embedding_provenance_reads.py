"""AI-04: a vector is compared only with vectors of its own model and contract.

Every vector write stamps `<col>_model` and `<col>_contract_version` in the
statement that writes it (`embeddings.provenance_for`). These cases pin the
read side on real Postgres: a chunk, a job or an AI Reach role stamped with
another model or contract is another space, so the semantic reads exclude it
and log how many they excluded; AI Reach re-embeds it and stamps the new one.
All of that only while `EMBEDDING_PROVENANCE_FILTER` is on; off, every vector
is compared as before (each case runs both ways). The last part is a sweep: a
new vector write without provenance fails, whatever the setting.
"""
from __future__ import annotations

import ast
import logging
import pathlib
import re

import pytest
from sqlalchemy import text

from app.config.llm_providers import EMBEDDING_CONTRACT_VERSION, EMBEDDING_MODEL
from app.services import embeddings
from app.services.embeddings import EMBEDDING_DIM
from tests import rag_world

APP = pathlib.Path(__file__).resolve().parents[1] / "app"


async def _fake_embed(texts, *, input_type="document"):
    return [[0.002] * EMBEDDING_DIM for _ in texts]


async def _fake_query(text_value):
    return [0.002] * EMBEDDING_DIM


@pytest.fixture(autouse=True)
def _no_prefix_calls(monkeypatch):
    rag_world.disable_prefixes(monkeypatch)


@pytest.fixture(params=[True, False], ids=["filter_on", "filter_off"])
def filter_on(request, monkeypatch) -> bool:
    from app.services.rag import retrieval

    monkeypatch.setattr(embeddings, "provenance_filter_on", lambda: request.param)
    monkeypatch.setattr(retrieval, "provenance_filter_on", lambda: request.param)
    return request.param


@pytest.fixture
async def world(monkeypatch):
    from app.services.rag import index

    engine, factory = await rag_world.factory_or_skip()
    fx = rag_world.World()
    await rag_world.seed(factory, fx)
    monkeypatch.setattr(embeddings, "is_semantic", lambda: True)
    monkeypatch.setattr(index, "embed", _fake_embed)
    await rag_world.index_all(factory, fx)
    try:
        yield factory, fx
    finally:
        await rag_world.cleanup(factory, fx)
        await engine.dispose()


async def _run(factory, statement: str, params: dict) -> None:
    from app.core.db import superadmin_scope

    async with factory() as s:
        async with s.begin():
            async with superadmin_scope(s):
                await s.execute(text(statement), params)


async def test_retrieval_excludes_a_chunk_from_another_model_and_counts_it(
    world, monkeypatch, caplog, filter_on
) -> None:
    from app.core.db import tenant_scope
    from app.services.rag import retrieval

    factory, fx = world
    rows = await rag_world.chunk_rows(factory, fx.link_id)
    assert len(rows) >= 2 and all(r.embedding_model == EMBEDDING_MODEL for r in rows)
    retired = rows[0].id
    await _run(factory, "UPDATE context_chunks SET embedding_model = 'bge-m3' WHERE id = :id",
               {"id": str(retired)})
    monkeypatch.setattr(retrieval, "embed_query", _fake_query)
    where, params = retrieval._filters("assessment", [fx.link_id], None, None)
    caplog.set_level(logging.WARNING, logger=retrieval.logger.name)
    async with factory() as s:
        async with s.begin():
            async with tenant_scope(s, fx.tenant_id):
                found = await retrieval._semantic(s, "kafka cutover", where, params, 50)
    if not filter_on:
        assert set(found) == {r.id for r in rows}
        assert "stale_vectors_excluded" not in caplog.text
        return
    assert retired not in found
    assert set(found) == {r.id for r in rows} - {retired}
    assert "rag.retrieval.stale_vectors_excluded count=1" in caplog.text


async def test_job_relevance_drops_a_pair_from_two_spaces(world, monkeypatch, caplog, filter_on) -> None:
    from app.core.db import superadmin_scope
    from app.services import job_relevance

    factory, fx = world
    vector = "[" + ",".join(["0.002"] * EMBEDDING_DIM) + "]"
    stamp = {"m": EMBEDDING_MODEL, "c": EMBEDDING_CONTRACT_VERSION, "v": vector}
    await _run(factory, "UPDATE profiles SET embedding = CAST(:v AS vector), embedding_model = :m, "
               "embedding_contract_version = :c WHERE id = :id", {**stamp, "id": str(fx.profile_id)})
    await _run(factory, "UPDATE jobs SET embedding = CAST(:v AS vector), embedding_model = :m, "
               "embedding_contract_version = :c WHERE id = :id", {**stamp, "id": str(fx.job_id)})

    async def scores():
        async with factory() as s:
            async with s.begin():
                async with superadmin_scope(s):
                    return await job_relevance.semantic_scores(s, fx.profile_id, [fx.job_id])

    assert set(await scores()) == {fx.job_id}
    await _run(factory, "UPDATE jobs SET embedding_contract_version = 'v0-legacy' WHERE id = :id",
               {"id": str(fx.job_id)})
    caplog.set_level(logging.WARNING, logger=job_relevance.logger.name)
    if not filter_on:
        assert set(await scores()) == {fx.job_id}
        return
    assert await scores() == {}
    assert "job_relevance.stale_embeddings_excluded count=1" in caplog.text


async def test_ai_reach_re_embeds_and_stamps_a_role_from_another_model(
    world, monkeypatch, caplog, filter_on
) -> None:
    from app.core.db import superadmin_scope
    from app.services import bd_leads

    factory, fx = world
    vector = "[" + ",".join(["0.5"] * EMBEDDING_DIM) + "]"
    await _run(factory, "UPDATE jobs SET reach_embedding = CAST(:v AS vector), "
               "reach_embedding_model = 'bge-m3', reach_embedding_contract_version = 'v0' "
               "WHERE id = :id", {"v": vector, "id": str(fx.job_id)})

    async def passages(texts):
        return [[0.002] * EMBEDDING_DIM for _ in texts]

    async def query(text_value):
        return [0.002] * EMBEDDING_DIM

    monkeypatch.setattr(bd_leads, "embed_passages", passages)
    monkeypatch.setattr(bd_leads, "embed_query", query)
    caplog.set_level(logging.WARNING, logger=bd_leads.logger.name)
    async with factory() as s:
        async with s.begin():
            async with superadmin_scope(s):
                await bd_leads.similar_to_customers(
                    s, job_role="Staff Data Engineer", city="", industry="",
                    company=f"Rag {fx.tenant_id.hex[:6]}",
                )
    async with factory() as s:
        async with s.begin():
            async with superadmin_scope(s):
                row = (await s.execute(text(
                    "SELECT reach_embedding_model, reach_embedding_contract_version, "
                    "reach_embedding_generated_at FROM jobs WHERE id = :id"),
                    {"id": str(fx.job_id)})).one()
    if not filter_on:
        assert "reach_embedding_stale_excluded" not in caplog.text
        assert row.reach_embedding_model == "bge-m3", "off: the stored vector is used as it is"
        return
    assert "bd.reach_embedding_stale_excluded count=1" in caplog.text
    assert row.reach_embedding_model == EMBEDDING_MODEL
    assert row.reach_embedding_contract_version == EMBEDDING_CONTRACT_VERSION
    assert row.reach_embedding_generated_at is not None


# ── The sweep: no vector write without provenance ───────────────────────────

#: A vector column assigned in SQL: `embedding = CAST(...)`, `reach_embedding = :v`.
_SQL_WRITE = re.compile(r"(?<![\w.])(?:reach_)?embedding\s*=\s*(?!NULL\b)(?:CAST\b|:)", re.I)
_VECTOR_ATTRS = frozenset({"embedding", "reach_embedding"})


def unstamped_writes(source: str, rel: str) -> list[str]:
    """Each function that writes a vector and never mentions its provenance."""
    problems: list[str] = []
    tree = ast.parse(source)
    for fn in ast.walk(tree):
        if not isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        body = ast.get_source_segment(source, fn) or ""
        writes = False
        for node in ast.walk(fn):
            if isinstance(node, ast.Assign):
                for target in node.targets:
                    if (
                        isinstance(target, ast.Attribute) and target.attr in _VECTOR_ATTRS
                        and not (isinstance(node.value, ast.Constant) and node.value.value is None)
                    ):
                        writes = True
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                if _SQL_WRITE.search(node.value):
                    writes = True
        if writes and "provenance_for" not in body and "embedding_model" not in body:
            problems.append(f"{rel}::{fn.name}")
    return problems


def test_every_vector_write_in_app_stamps_its_provenance() -> None:
    found: list[str] = []
    checked = 0
    for path in sorted(APP.rglob("*.py")):
        source = path.read_text(encoding="utf-8")
        if "embedding" not in source:
            continue
        checked += 1
        found += unstamped_writes(source, path.relative_to(APP.parent).as_posix())
    assert checked >= 10, "the sweep no longer reads the modules that write vectors"
    assert found == [], f"vector writes without provenance_for: {found}"


def test_the_sweep_catches_an_unstamped_write() -> None:
    """Positive control: both spellings of a bare write are found."""
    bad = (
        "async def f(session, profile, v):\n"
        "    profile.embedding = v\n"
        "async def g(session, v):\n"
        "    await session.execute(text('UPDATE jobs SET reach_embedding = CAST(:v AS vector)'))\n"
        "def h(profile):\n"
        "    profile.embedding = None\n"
    )
    assert unstamped_writes(bad, "x.py") == ["x.py::f", "x.py::g"]
