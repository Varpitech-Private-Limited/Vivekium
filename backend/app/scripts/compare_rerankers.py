"""Which reranker orders the retrieval golden set best: rerank-3, rerank-2.5 or lexical?

    python -m app.scripts.compare_rerankers [--systems lexical rerank-2.5 rerank-3] [--version V]

Each golden query reranks the WHOLE golden corpus (150 chunks in 2026.Q3.2)
with each system, and the rankings are scored with the harness's own metrics
(`evaluation.metrics.recall_at_k`, `ndcg_at_k`), macro-averaged over queries,
at k = 5 and 10. The JSON report names the best system by nDCG@10.

The Voyage call is INJECTABLE (`Rerank`), so tests run it offline. The default
transport is `rag.reranker._voyage_order`, the module's own one bounded
attempt, which needs `VOYAGE_RERANK_2_5`; a lane never runs it live. The live
run is the lead's: roughly 120 rerank calls of 150 short documents for two
models. The result is recorded in `docs/verification/` before
`RETRIEVAL_RERANK_MODEL`'s default moves.

What this measures, honestly: a hand-authored fixture corpus whose qrels are
not yet human-verified (`golden.availability`). It compares systems on the same
fixture; it is not evidence of production retrieval quality.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import sys
from types import SimpleNamespace
from typing import Any, Awaitable, Callable, Mapping, Sequence

from app.evaluation import golden, metrics
from app.services.rag import reranker, retrieval

#: (model, query, documents, top_k) -> indexes into `documents`, best first.
Rerank = Callable[[str, str, list[str], int], Awaitable[list[int]]]

LEXICAL = "lexical"
SYSTEMS: tuple[str, ...] = (LEXICAL, reranker.RERANK_MODEL_LEGACY, reranker.RERANK_MODEL)
KS: tuple[int, ...] = (5, 10)
#: The metric that names the best system.
DECIDING = "ndcg@10"


def score_rankings(
    rankings: Mapping[str, Sequence[str]],
    cases: Sequence[golden.RetrievalCase],
    ks: Sequence[int] = KS,
) -> dict[str, float]:
    """Macro recall@k and nDCG@k over the cases a ranking was produced for."""
    scored = [case for case in cases if case.query_id in rankings]
    if not scored:
        raise metrics.InsufficientData("no query was ranked")
    out: dict[str, float] = {}
    for k in ks:
        out[f"recall@{k}"] = sum(
            metrics.recall_at_k(rankings[c.query_id], c.relevant_ids, k) for c in scored
        ) / len(scored)
        out[f"ndcg@{k}"] = sum(
            metrics.ndcg_at_k(rankings[c.query_id], c.qrels, k) for c in scored
        ) / len(scored)
    return {key: round(value, 4) for key, value in out.items()}


def _lexical(query: str, corpus: Sequence[golden.Chunk], depth: int) -> list[str]:
    # The product's own lexical pass, over the chunk text alone (the golden
    # chunks carry no section type, so every chunk gets the same prior).
    shims = [SimpleNamespace(content=c.text, section_type=None, score=0.0, chunk_id=c.chunk_id) for c in corpus]
    ordered = reranker.lexical_order(query, shims, retrieval.lexical_affinity, top_k=depth)
    return [shim.chunk_id for shim in ordered]


async def compare(
    rerank: Rerank,
    *,
    version: str = golden.GOLDEN_VERSION,
    systems: Sequence[str] = SYSTEMS,
    ks: Sequence[int] = KS,
) -> dict[str, Any]:
    """Rank every golden query with every system and score the rankings."""
    unknown = sorted(set(systems) - {LEXICAL, *reranker.RERANK_MODELS})
    if unknown:
        raise ValueError(f"unknown systems {unknown}")
    data = golden.load_retrieval_set(version)
    documents = [chunk.text for chunk in data.corpus]
    depth = max(ks)
    report: dict[str, Any] = {"version": version, "queries": len(data.cases), "systems": {}}
    for system in systems:
        rankings: dict[str, list[str]] = {}
        for case in data.cases:
            if system == LEXICAL:
                rankings[case.query_id] = _lexical(case.text, data.corpus, depth)
            else:
                order = await rerank(system, case.text, documents, depth)
                rankings[case.query_id] = [data.corpus[i].chunk_id for i in order]
        report["systems"][system] = score_rankings(rankings, data.cases, ks)
    report["best_by"] = DECIDING
    report["best"] = max(report["systems"], key=lambda s: report["systems"][s][DECIDING])
    return report


async def _voyage(model: str, query: str, documents: list[str], top_k: int) -> list[int]:
    return await reranker._voyage_order(query, documents, top_k=top_k, model=model)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--systems", nargs="+", default=list(SYSTEMS))
    parser.add_argument("--version", default=golden.GOLDEN_VERSION)
    args = parser.parse_args(argv)
    report = asyncio.run(compare(_voyage, version=args.version, systems=args.systems))
    json.dump(report, sys.stdout, indent=2)
    print()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
