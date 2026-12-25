"""The content-aware probe (setting CONTENT_AWARE_PROBE; lane L4, approved by
the developer 2026-12-26, changing the 2026-12-24 word-count rule only here).

Needs CRITERION_RUBRICS on as well: only a criteria rubric has probes.
An on-topic main answer of `followup.FOLLOW_UP_WORDS` words or more that
leaves one of its rubric's criteria out gets the one extra turn, asked with
that criterion's probe question (written with the rubric and checked by
`style.defects` before it was stored). Every other row of the follow-up table
is unchanged, and there is still at most one extra turn per question.

Code decides. The criteria grader (`miti.items` CRITERIA_PROMPT) marks the
answer once, bounded by `PROBE_SECONDS`; a quote that is not in the answer is
not believed (`items.parse_marks`); the first criterion left `not_shown`, in
rubric order, is the one asked about. A call that fails or runs out of time
asks nothing and is recorded (`interview.probe_degraded`); the interview moves
on as before. Runs with no transaction open (phase one of an answer).
"""
from __future__ import annotations

import asyncio
import logging
from typing import Any, Mapping

from app.services import llm_router

logger = logging.getLogger(__name__)

__all__ = ["PROBE_SECONDS", "missing"]

#: The most the probe decision may add to one answer, in seconds.
PROBE_SECONDS = 8.0


async def missing(question: str, rubric: Mapping[str, Any] | None, text: str) -> str | None:
    """The probe question for the first criterion this answer leaves out, or
    None: no criteria, nothing missing, or the decision could not be had in
    time (recorded)."""
    from app.prompts import fragments, registry
    from app.services.miti import items

    criteria = [c for c in (rubric or {}).get("criteria") or [] if isinstance(c, Mapping)
                and str(c.get("shows") or "").strip() and str(c.get("probe") or "").strip()][: len(items.CRITERION_IDS)]
    if not criteria or not text.strip():
        return None
    ids = items.CRITERION_IDS[: len(criteria)]
    system = registry.render(items.CRITERIA_PROMPT, candidate_text_is_data=fragments.CANDIDATE_TEXT_IS_DATA)
    payload = {"question": question, items.RUBRIC_KEY: {"criteria": dict(zip(ids, (str(c["shows"]) for c in criteria)))},
               "answer": text}
    messages = [{"role": "system", "content": system},
                {"role": "user", "content": fragments.as_json(payload)}]
    try:
        raw = await asyncio.wait_for(
            llm_router.invoke_llm(
                items.EVALUATION_TASK, messages, response_format_json=True,
                timeout=PROBE_SECONDS, total_budget=PROBE_SECONDS, schema=items.SCHEMA_FOR_MODE[items.MODE_CRITERIA],
            ),
            PROBE_SECONDS,
        )
    except (TimeoutError, llm_router.LLMUnavailableError) as exc:
        logger.warning("interview.probe_degraded reason=%s", type(exc).__name__)
        return None
    marked = items.parse_marks(raw, ids, [text])
    if marked is None:
        logger.warning("interview.probe_degraded reason=unusable_marks")
        return None
    left = next((at for at, key in enumerate(ids) if marked.marks[key] == "not_shown"), None)
    return None if left is None else str(criteria[left]["probe"])
