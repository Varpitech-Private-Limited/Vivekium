"""The JD text cleaners finish in linear time on a long run of whitespace.

CodeQL py/polynomial-redos (115, 116, 117): `\\s+,`, the heading pattern's
`.+?\\s*#*\\s*$` and the code-fence pattern's `(.*?)\\s*```$` each retried the
whole run from every starting point, so a recruiter-edited or model-written
document with a long whitespace run took quadratic time. Each check below takes
seconds on the old patterns and milliseconds on the new ones.
"""
from __future__ import annotations

import time

import pytest

from app.services import jd_generation, llm_router

RUN = " " * 60_000
BUDGET_SECONDS = 2.0


def _elapsed(fn) -> float:
    start = time.perf_counter()
    fn()
    return time.perf_counter() - start


def test_strip_em_dashes_is_linear_on_a_long_whitespace_run():
    assert _elapsed(lambda: jd_generation.strip_em_dashes("a" + RUN + "b")) < BUDGET_SECONDS


def test_the_comma_cleanup_still_closes_up_space_before_a_comma():
    assert jd_generation.strip_em_dashes("one   , two") == "one, two"


def test_parse_jd_markdown_is_linear_on_a_long_heading_line():
    line = "## Role" + RUN + "x"
    assert _elapsed(lambda: jd_generation.parse_jd_markdown(line)) < BUDGET_SECONDS


def test_a_trailing_hash_run_is_still_dropped_from_a_heading():
    parsed = jd_generation.parse_jd_markdown("## Role ##\nBuilds things.\n")
    assert parsed["role"] == "Builds things."


@pytest.mark.asyncio
async def test_the_code_fence_strip_is_linear_and_still_unwraps(monkeypatch):
    body = "## Description\nd\n## Role\nr\n## Skills\n- Python\n"

    async def fenced(_role, _messages):
        return "```markdown\n" + body + "```"

    monkeypatch.setattr(llm_router, "chat_completion", fenced)
    out = await jd_generation.generate_jd_document({"title": "Engineer"})
    assert "```" not in out["jd_markdown"]

    async def unclosed(_role, _messages):
        return "```markdown\n" + body + RUN + "x"

    monkeypatch.setattr(llm_router, "chat_completion", unclosed)
    start = time.perf_counter()
    await jd_generation.generate_jd_document({"title": "Engineer"})
    assert time.perf_counter() - start < BUDGET_SECONDS
