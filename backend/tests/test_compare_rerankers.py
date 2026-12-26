"""R1: the reranker comparison runs offline against the retrieval golden set.

The Voyage transport is a fake: an oracle that ranks by the golden qrels
stands in for one model and a reversed oracle for the other, so the report
must find the oracle perfect, the reversed one worse, and name the oracle
best. What this does NOT prove is how either real model scores; that is the
lead's live run.
"""
from __future__ import annotations

import pytest

from app.evaluation import golden
from app.scripts import compare_rerankers as cr

DATA = golden.load_retrieval_set()
QRELS = {case.text: case.qrels for case in DATA.cases}
IDS = [chunk.chunk_id for chunk in DATA.corpus]


def _oracle(query: str, reverse: bool) -> list[int]:
    gains = QRELS[query]
    order = sorted(range(len(IDS)), key=lambda i: -gains.get(IDS[i], 0.0))
    return order[::-1] if reverse else order


async def test_the_comparison_scores_each_system_and_names_the_best() -> None:
    calls: list[tuple[str, int, int]] = []

    async def rerank(model, query, documents, top_k):
        calls.append((model, len(documents), top_k))
        return _oracle(query, reverse=model == "rerank-2.5")[:top_k]

    report = await cr.compare(rerank)
    assert report["queries"] == len(DATA.cases)
    assert report["systems"]["rerank-3"]["ndcg@10"] == 1.0
    assert report["systems"]["rerank-2.5"]["ndcg@10"] < report["systems"]["lexical"]["ndcg@10"]
    assert report["best"] == "rerank-3"
    assert {model for model, _, _ in calls} == {"rerank-2.5", "rerank-3"}, "lexical calls no vendor"
    assert all(n == len(IDS) and k == max(cr.KS) for _, n, k in calls)
    assert set(report["systems"]["lexical"]) == {"recall@5", "ndcg@5", "recall@10", "ndcg@10"}


async def test_an_unknown_system_is_refused() -> None:
    async def rerank(*args):
        raise AssertionError("never called")

    with pytest.raises(ValueError):
        await cr.compare(rerank, systems=["rerank-1"])


def test_scoring_needs_at_least_one_ranked_query() -> None:
    from app.evaluation.metrics import InsufficientData

    with pytest.raises(InsufficientData):
        cr.score_rankings({}, DATA.cases)
