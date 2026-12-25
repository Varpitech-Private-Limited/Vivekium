"""Which embedding variant retrieves the golden set best?

    python -m app.scripts.compare_embeddings \
        --variant today=voyage-4,voyage-4 \
        --variant large_docs=voyage-4-large,voyage-4 \
        --variant context=voyage-context-4,voyage-context-4,contextualized

Each `--variant NAME=DOCUMENT_MODEL,QUERY_MODEL[,contextualized]` embeds the
retrieval golden corpus as documents and every golden query as a query
(`services/embedding_variants`), ranks the corpus by cosine similarity, and
scores the rankings with `compare_rerankers.score_rankings` (recall and nDCG at
5 and 10, macro over queries). The JSON report names the best by nDCG@10.

The model ids are ARGUMENTS, never code: the platform's code may name only the
ids in `config/llm_providers`. The transport is injectable, so tests run
offline; the live run is the lead's, and is recorded in `docs/verification/`
before any default moves. Moving one is a full re-embed (see the module).

A LIMIT OF THIS SET, STATED: the golden chunks are standalone passages with no
parent document, so each is sent to a contextualized model as a one-chunk
document. That measures the model, not the context it is for; a fair verdict
on contextualized embeddings needs a document-grouped set.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import math
import sys
from typing import Any, Sequence

from app.evaluation import golden
from app.scripts.compare_rerankers import DECIDING, KS, score_rankings
from app.services import embedding_variants
from app.services.embedding_variants import Transport, Variant


def parse_variant(text: str) -> tuple[str, Variant]:
    """`NAME=DOCUMENT_MODEL,QUERY_MODEL[,contextualized]` -> (name, variant)."""
    name, _, spec = text.partition("=")
    parts = [p.strip() for p in spec.split(",") if p.strip()]
    if not name or len(parts) not in (2, 3) or (len(parts) == 3 and parts[2] != "contextualized"):
        raise ValueError(f"{text!r} is not NAME=DOCUMENT_MODEL,QUERY_MODEL[,contextualized]")
    return name.strip(), Variant(parts[0], parts[1], contextualized=len(parts) == 3)


def _cosine(a: Sequence[float], b: Sequence[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    norm = math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b))
    return dot / norm if norm else 0.0


async def compare(
    variants: Sequence[tuple[str, Variant]],
    *,
    transport: Transport | None = None,
    version: str = golden.GOLDEN_VERSION,
) -> dict[str, Any]:
    """Embed, rank and score the golden set once per variant."""
    if not variants:
        raise ValueError("name at least one variant")
    data = golden.load_retrieval_set(version)
    report: dict[str, Any] = {"version": version, "queries": len(data.cases), "variants": {}}
    for name, variant in variants:
        documents = await embedding_variants.embed_documents(
            [[chunk.text] for chunk in data.corpus], variant=variant, transport=transport
        )
        queries = await embedding_variants.embed_queries(
            [case.text for case in data.cases], variant=variant, transport=transport
        )
        rankings: dict[str, list[str]] = {}
        for case, vector in zip(data.cases, queries):
            scored = sorted(
                range(len(data.corpus)), key=lambda i: (-_cosine(vector, documents[i][0]), i)
            )
            rankings[case.query_id] = [data.corpus[i].chunk_id for i in scored[: max(KS)]]
        report["variants"][name] = {
            "document_model": variant.document_model,
            "query_model": variant.query_model,
            "contextualized": variant.contextualized,
            **score_rankings(rankings, data.cases),
        }
    report["best_by"] = DECIDING
    report["best"] = max(report["variants"], key=lambda n: report["variants"][n][DECIDING])
    return report


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--variant", action="append", required=True, type=parse_variant)
    parser.add_argument("--version", default=golden.GOLDEN_VERSION)
    args = parser.parse_args(argv)
    report = asyncio.run(compare(args.variant, version=args.version))
    json.dump(report, sys.stdout, indent=2)
    print()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
