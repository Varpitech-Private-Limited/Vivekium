"""R2: the embedding comparison, and the variant path it measures, offline.

The transport is a fake Voyage: a hashed bag of words per text, so cosine
similarity means word overlap and the golden queries retrieve sensibly. It
proves the request shapes (flat and contextualized endpoints, input types, the
asymmetric query model), the parse and its refusals, and the scoring. It does
NOT prove what either real model scores; that is the lead's live run.
"""
from __future__ import annotations

import hashlib
import math
import re
from types import SimpleNamespace

import pytest

from app.scripts import compare_embeddings as ce
from app.services import embedding_variants as ev
from app.services.embeddings import EMBEDDING_DIM, EmbeddingError


def _vector(text: str, words: int | None = None) -> list[float]:
    vec = [0.0] * EMBEDDING_DIM
    tokens = re.findall(r"[a-z0-9]+", text.casefold())[:words]
    for token in tokens:
        vec[int(hashlib.sha256(token.encode()).hexdigest(), 16) % EMBEDDING_DIM] += 1.0
    norm = math.sqrt(sum(v * v for v in vec)) or 1.0
    return [v / norm for v in vec]


class FakeVoyage:
    def __init__(self) -> None:
        self.requests: list[tuple[str, dict]] = []

    async def __call__(self, url, body):
        self.requests.append((url, body))
        # A weaker "model": reads only the first four words of a text.
        words = 4 if body["model"] == "voyage-4" else None
        if url == ev.VOYAGE_CONTEXTUAL_URL:
            return {"data": [
                {"index": d, "data": [{"index": c, "embedding": _vector(t, words)} for c, t in enumerate(group)]}
                for d, group in enumerate(body["inputs"])
            ]}
        rows = [{"index": i, "embedding": _vector(t, words)} for i, t in enumerate(body["input"])]
        return {"data": rows[::-1]}  # out of order on purpose: the parse sorts


VARIANTS = [
    ce.parse_variant("today=voyage-4,voyage-4"),
    ce.parse_variant("large_docs=voyage-4-large,voyage-4"),
    ce.parse_variant("context=voyage-context-4,voyage-context-4,contextualized"),
]


async def test_the_comparison_scores_every_variant_and_sends_the_right_requests() -> None:
    fake = FakeVoyage()
    report = await ce.compare(VARIANTS, transport=fake)
    assert set(report["variants"]) == {"today", "large_docs", "context"}
    for row in report["variants"].values():
        assert {"recall@5", "ndcg@5", "recall@10", "ndcg@10"} <= set(row)
    assert report["variants"]["context"]["ndcg@10"] > report["variants"]["today"]["ndcg@10"]
    assert report["best"] in {"large_docs", "context"}

    flat = [(url, body) for url, body in fake.requests if url != ev.VOYAGE_CONTEXTUAL_URL]
    large_docs = [b for _, b in flat if b["model"] == "voyage-4-large"]
    assert large_docs and all(b["input_type"] == "document" for b in large_docs)
    assert any(b["model"] == "voyage-4" and b["input_type"] == "query" for _, b in flat[2:]), (
        "asymmetric: voyage-4-large documents are queried with voyage-4"
    )
    contextual = [b for url, b in fake.requests if url == ev.VOYAGE_CONTEXTUAL_URL]
    assert {b["input_type"] for b in contextual} == {"document", "query"}
    assert all(b["output_dimension"] == EMBEDDING_DIM for _, b in fake.requests)


async def test_documents_keep_their_grouping_and_order() -> None:
    fake = FakeVoyage()
    variant = ev.Variant("voyage-4-large", "voyage-4")
    out = await ev.embed_documents([["a b", "c d"], ["e f"]], variant=variant, transport=fake)
    assert [len(group) for group in out] == [2, 1]
    assert out[1][0] == _vector("e f")
    ctx = ev.Variant("voyage-context-4", "voyage-context-4", contextualized=True)
    nested = await ev.embed_documents([["a b", "c d"], ["e f"]], variant=ctx, transport=fake)
    assert fake.requests[-1][1]["inputs"] == [["a b", "c d"], ["e f"]]
    assert nested[0][1] == _vector("c d")


@pytest.mark.parametrize(
    "payload",
    [
        {"data": [{"index": 0, "embedding": [0.0] * 3}]},
        {"data": [{"index": 1, "embedding": [0.0] * EMBEDDING_DIM}]},
        {"data": [{"embedding": [0.0] * EMBEDDING_DIM}]},
        {},
    ],
)
async def test_a_malformed_response_is_refused(payload) -> None:
    async def transport(url, body):
        return payload

    with pytest.raises(EmbeddingError):
        await ev.embed_queries(["q"], variant=ev.Variant("voyage-4", "voyage-4"), transport=transport)


def test_the_defaults_are_todays_embedding(monkeypatch) -> None:
    from app.core.config import Settings

    fields = Settings.model_fields
    assert fields["embedding_document_model"].default == "voyage-4"
    assert fields["embedding_query_model"].default == "voyage-4"
    assert fields["embedding_contextualized"].default is False
    monkeypatch.setattr(ev, "get_settings", lambda: SimpleNamespace(
        embedding_document_model="voyage-4", embedding_query_model="voyage-4", embedding_contextualized=False,
    ))
    assert ev.configured_variant() == ev.Variant("voyage-4", "voyage-4")


@pytest.mark.parametrize("text", ["nomodels", "x=voyage-4", "x=voyage-4,voyage-4,other", "x=bge-m3,voyage-4"])
def test_a_malformed_variant_is_refused(text) -> None:
    with pytest.raises(ValueError):
        ce.parse_variant(text)


def test_a_contextualized_variant_queries_with_its_own_model() -> None:
    with pytest.raises(ValueError):
        ev.Variant("voyage-context-4", "voyage-4", contextualized=True)
