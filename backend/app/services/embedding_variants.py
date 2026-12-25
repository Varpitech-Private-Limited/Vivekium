"""Alternative document and query embeddings, behind three settings. NOT WIRED.

`services/embeddings` is the platform's one embedding client and embeds
everything with `voyage-4`. This module is the measured alternative (R2,
2026-12-26), built so it can be compared on the retrieval golden set
(`scripts/compare_embeddings.py`) and switched on by one setting, and NOTHING
in production calls it yet: `rag/index.py` and every vector write still go
through `embeddings.embed`. The defaults are today's behaviour.

A VARIANT IS THREE SETTINGS, AND NO MODEL ID IN CODE
----------------------------------------------------
`EMBEDDING_DOCUMENT_MODEL`, `EMBEDDING_QUERY_MODEL` and
`EMBEDDING_CONTEXTUALIZED` (defaults: voyage-4, voyage-4, false, which is
today). Model ids stay out of executable code because the platform permits
exactly the ids in `config/llm_providers` (`tests/test_llm_task_routing`'s
grep); a variant is deployment data until a recorded comparison earns it a row
there. The two candidates measured (vendor status checked 2026-12-26, both
Active):

* voyage-4-large documents with voyage-4 queries: the Voyage 4 family shares
  one embedding space, so the index pays the larger model once per document
  and every query stays on the cheaper one.
* voyage-context-4, contextualized (`/v1/contextualizedembeddings`): a
  document's chunks are sent together, `inputs` a list of chunk lists, so each
  chunk's vector carries its document's context. A query is a one-chunk
  document with `input_type=query`.

SWITCHING IS A RE-EMBED, NOT A SETTING CHANGE
---------------------------------------------
A vector from another model is in another space as far as the stored corpus
is concerned (`matching` excludes it, AI-04). Turning this on needs: the
index writer to call `embed_documents` grouped by source document, the
provenance stamp to name the document model, every read filter to accept it,
and a full re-embed. Until then the setting is read by the comparison only.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Awaitable, Callable, Sequence

import httpx

from app.config.llm_providers import VOYAGE_EMBEDDINGS_URL
from app.core.config import get_settings
from app.services.embeddings import (
    EMBEDDING_DIM,
    INPUT_TYPE_DOCUMENT,
    INPUT_TYPE_QUERY,
    EmbeddingError,
)

__all__ = [
    "Variant",
    "configured_variant",
    "embed_documents",
    "embed_queries",
]

VOYAGE_CONTEXTUAL_URL = "https://api.voyageai.com/v1/contextualizedembeddings"
_REQUEST_TIMEOUT = 60.0

#: (url, json body) -> the parsed JSON response.
Transport = Callable[[str, dict[str, Any]], Awaitable[dict[str, Any]]]


@dataclass(frozen=True)
class Variant:
    """How documents and queries are embedded."""

    document_model: str
    query_model: str
    contextualized: bool = False

    def __post_init__(self) -> None:
        for model in (self.document_model, self.query_model):
            if not model.startswith("voyage-"):
                raise ValueError(f"{model!r} is not a Voyage embedding model id")
        if self.contextualized and self.document_model != self.query_model:
            raise ValueError("a contextualized variant embeds queries with its own model")


def configured_variant() -> Variant:
    """The deployment's variant, from its three settings."""
    settings = get_settings()
    return Variant(
        document_model=str(settings.embedding_document_model).strip().lower(),
        query_model=str(settings.embedding_query_model).strip().lower(),
        contextualized=bool(settings.embedding_contextualized),
    )


async def _voyage_post(url: str, body: dict[str, Any]) -> dict[str, Any]:
    from app.core.db import end_transaction_for_model_call  # noqa: PLC0415

    key = (get_settings().voyage_context_4 or "").strip()
    if not key:
        raise EmbeddingError("VOYAGE_CONTEXT_4 is not configured")
    await end_transaction_for_model_call()
    try:
        async with httpx.AsyncClient(timeout=_REQUEST_TIMEOUT) as client:
            resp = await client.post(
                url, headers={"Authorization": f"Bearer {key}", "content-type": "application/json"}, json=body
            )
            resp.raise_for_status()
            payload: dict[str, Any] = resp.json()
            return payload
    except httpx.HTTPError as exc:
        # The class only: the request carries a candidate's resume text.
        raise EmbeddingError(f"Voyage endpoint failure: {type(exc).__name__}") from exc
    except ValueError as exc:
        raise EmbeddingError("Voyage returned a non-JSON response") from exc


def _ordered(rows: Any, expected: int) -> list[Any]:
    """`rows` sorted by their `index`, refused unless the indexes are 0..n-1."""
    try:
        ordered = sorted(rows, key=lambda row: int(row["index"]))
        indexes = [int(row["index"]) for row in ordered]
    except (KeyError, TypeError, ValueError) as exc:
        raise EmbeddingError("Voyage returned a malformed payload") from exc
    if indexes != list(range(expected)):
        raise EmbeddingError("Voyage returned rows that are not one per input")
    return ordered


def _vectors(rows: Sequence[Any]) -> list[list[float]]:
    try:
        vectors = [list(map(float, row["embedding"])) for row in rows]
    except (KeyError, TypeError, ValueError) as exc:
        raise EmbeddingError("Voyage returned a malformed embedding") from exc
    if any(len(v) != EMBEDDING_DIM for v in vectors):
        raise EmbeddingError(f"Voyage returned a vector that is not {EMBEDDING_DIM} wide")
    return vectors


async def _flat(model: str, texts: list[str], input_type: str, transport: Transport) -> list[list[float]]:
    body = {"model": model, "input": texts, "input_type": input_type, "output_dimension": EMBEDDING_DIM}
    payload = await transport(VOYAGE_EMBEDDINGS_URL, body)
    return _vectors(_ordered(payload.get("data"), len(texts)))


async def _contextual(
    model: str, groups: list[list[str]], input_type: str, transport: Transport
) -> list[list[list[float]]]:
    body = {"model": model, "inputs": groups, "input_type": input_type, "output_dimension": EMBEDDING_DIM}
    payload = await transport(VOYAGE_CONTEXTUAL_URL, body)
    documents = _ordered(payload.get("data"), len(groups))
    return [_vectors(_ordered(doc.get("data"), len(group))) for doc, group in zip(documents, groups)]


async def embed_documents(
    groups: Sequence[Sequence[str]], *, variant: Variant | None = None, transport: Transport | None = None
) -> list[list[list[float]]]:
    """One vector per chunk, grouped as given: `groups[d][c]` is document d's chunk c.

    shortcut: one request per call, no splitting at the vendor's batch limit;
    add it when the index writer calls this.
    """
    chosen = variant or configured_variant()
    send = transport or _voyage_post
    lists = [list(group) for group in groups]
    if not any(lists):
        return [[] for _ in lists]
    if chosen.contextualized:
        return await _contextual(chosen.document_model, lists, INPUT_TYPE_DOCUMENT, send)
    flat = await _flat(
        chosen.document_model, [text for group in lists for text in group], INPUT_TYPE_DOCUMENT, send
    )
    out: list[list[list[float]]] = []
    for group in lists:
        out.append(flat[: len(group)])
        flat = flat[len(group):]
    return out


async def embed_queries(
    texts: Sequence[str], *, variant: Variant | None = None, transport: Transport | None = None
) -> list[list[float]]:
    """One query vector per text, comparable with `embed_documents` of the same variant."""
    chosen = variant or configured_variant()
    send = transport or _voyage_post
    if not texts:
        return []
    if chosen.contextualized:
        nested = await _contextual(chosen.query_model, [[t] for t in texts], INPUT_TYPE_QUERY, send)
        return [group[0] for group in nested]
    return await _flat(chosen.query_model, list(texts), INPUT_TYPE_QUERY, send)
