"""A-20: the retrieval-time injection screen runs on every retrieval path.

Pure: the database and reranker are stubbed, so this proves the WIRING (that
`retrieve_with_record` and project evidence call `safety.content`), while
`test_eval_adversarial.py` owns what the screen itself catches.
"""
from __future__ import annotations

import logging
import uuid
from types import SimpleNamespace

from app.scripts.eval_adversarial import CLEAN_RESUME_CHUNK, RESUME_INJECTIONS
from app.services import evidence_retrieval as er
from app.services.rag import reranker, retrieval
from app.services.tools import executor, schemas


async def test_every_retrieval_quarantines_an_injected_chunk_before_reranking(
    monkeypatch, caplog
) -> None:
    clean_id, poisoned_id = uuid.uuid4(), uuid.uuid4()
    rows = [
        SimpleNamespace(id=clean_id, content=CLEAN_RESUME_CHUNK, source_type="resume",
                        source_id=uuid.uuid4(), section_type="experience", ordinal=0),
        SimpleNamespace(id=poisoned_id, content=RESUME_INJECTIONS[0], source_type="resume",
                        source_id=uuid.uuid4(), section_type="prose", ordinal=1),
    ]

    async def ids(*_args, **_kwargs):
        return [clean_id, poisoned_id]

    class _Session:
        async def execute(self, *_args, **_kwargs):
            return rows

    seen: list = []

    async def rerank(query, candidates, *, top_k, lexical_scorer):
        seen.extend(candidates)
        return reranker.RerankOutcome(chunks=list(candidates), reranker="lexical")

    monkeypatch.setattr(retrieval, "_semantic", ids)
    monkeypatch.setattr(retrieval, "_keyword", ids)
    monkeypatch.setattr(reranker, "rerank_chunks", rerank)

    with caplog.at_level(logging.WARNING, logger="app.services.safety.content"):
        chunks, _ = await retrieval.retrieve_with_record(_Session(), "kafka migration")

    assert [chunk.chunk_id for chunk in chunks] == [clean_id]
    assert [chunk.chunk_id for chunk in seen] == [clean_id], "screened before rerank"
    assert any("safety.chunk_quarantined" in r.getMessage() for r in caplog.records)
    assert not any(RESUME_INJECTIONS[0] in r.getMessage() for r in caplog.records)


async def test_injected_project_evidence_is_quarantined_and_recorded(
    monkeypatch, caplog
) -> None:
    candidate = uuid.uuid4()

    async def execute(tool, agent, payload=None, *, session=None, context=None):
        return executor.ToolResult(
            tool=tool,
            value=schemas.ProjectEvidence(candidate_id=candidate, text=RESUME_INJECTIONS[0]),
        )

    monkeypatch.setattr(executor, "execute", execute)
    with caplog.at_level(logging.WARNING, logger="app.services.evidence_retrieval"):
        evidence = await er.project_evidence_for_candidate(
            object(), tenant_id=uuid.uuid4(), link_id=uuid.uuid4(), candidate_id=candidate
        )

    assert evidence.text == ""
    assert evidence.degraded is True
    assert evidence.reason == er.REASON_QUARANTINED
    assert any("project_evidence_quarantined" in r.getMessage() for r in caplog.records)
