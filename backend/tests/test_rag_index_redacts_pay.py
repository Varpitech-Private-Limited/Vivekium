"""AI-13: the index never stores or embeds a pay line.

`rag.index.index_document` redacts compensation once, at ingestion, before the
text is chunked, prefixed, embedded or written. Asserted on the TABLE and on
what the embedding model was handed, for a document split here and for chunks
the caller split (the assessment path).
"""
from __future__ import annotations

import pytest
from sqlalchemy import text

from app.services import embeddings
from app.services.embeddings import EMBEDDING_DIM
from app.services.rag import chunking
from tests import rag_world

PAY = "Current CTC: 73,19,000 per annum, expected 85 LPA"
NEEDLES = ("73,19,000", "7319000", "85 LPA")


@pytest.fixture(autouse=True)
def _no_prefix_calls(monkeypatch):
    rag_world.disable_prefixes(monkeypatch)


@pytest.fixture
async def world():
    engine, factory = await rag_world.factory_or_skip()
    fx = rag_world.World()
    await rag_world.seed(factory, fx)
    try:
        yield factory, fx
    finally:
        await rag_world.cleanup(factory, fx)
        await engine.dispose()


@pytest.mark.parametrize("pre_split", [False, True])
async def test_a_pay_line_is_neither_stored_nor_embedded(world, monkeypatch, pre_split) -> None:
    from app.core.db import superadmin_scope
    from app.services.rag import index

    factory, fx = world
    embedded: list[str] = []

    async def _embed(texts, *, input_type="document"):
        embedded.extend(texts)
        return [[0.002] * EMBEDDING_DIM for _ in texts]

    monkeypatch.setattr(embeddings, "is_semantic", lambda: True)
    monkeypatch.setattr(index, "embed", _embed)
    document = f"{rag_world.RESUME}\n{PAY}\nTuned slow SQL queries with query plans."
    chunks = (
        [
            chunking.Chunk(content=f"Q: pay? A: {PAY}", section_type="answer", ordinal=1,
                           source_type="resume"),
            chunking.Chunk(content="Q: SQL? A: I tuned slow SQL queries with query plans.",
                           section_type="answer", ordinal=2, source_type="resume"),
        ]
        if pre_split else None
    )
    async with factory() as s:
        async with s.begin():
            async with superadmin_scope(s):
                await index.index_document(
                    s, tenant_id=fx.tenant_id, source_type="resume",
                    source_id=fx.profile_id, document=document, chunks=chunks,
                )
    async with factory() as s:
        async with s.begin():
            async with superadmin_scope(s):
                stored = (await s.execute(
                    text("SELECT content FROM context_chunks WHERE source_id = :s"),
                    {"s": str(fx.profile_id)},
                )).scalars().all()
    assert stored and embedded
    for value in (*stored, *embedded):
        for needle in NEEDLES:
            assert needle not in value, value
    assert any("query plans" in value for value in stored), "the rest of the text is kept"
