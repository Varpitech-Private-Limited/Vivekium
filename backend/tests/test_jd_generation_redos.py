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


# The three cleaners are now plain string code (CodeQL 138, 139, 140 still read
# the linear regexes as quadratic). The reference below is the ORIGINAL regex
# code, so the rewrite is held to the same output on random input.

import random
import re

_OLD_DASHES = re.compile("[\u2014\u2013\u2015]")


def _old_strip(text: str) -> str:
    cleaned = _OLD_DASHES.sub(",", text)
    cleaned = re.sub(r"\s+,", ",", cleaned)
    cleaned = re.sub(r",{2,}", ",", cleaned)
    return re.sub(r",(?=\S)", ", ", cleaned)


def _old_heading(line: str):
    m = re.match(r"^\s{0,3}#{1,4}\s+(.+?)\s*#*\s*$", line)
    return m.group(1).strip().lower().rstrip(":") if m else None


def _old_fence(document: str) -> str:
    m = re.match(r"^```(?:markdown|md)?\s*(.*?)\s*```$", document.strip(), re.DOTALL)
    return m.group(1) if m else document


def _alphabet_text(rng: random.Random, alphabet: list[str]) -> str:
    return "".join(rng.choice(alphabet) for _ in range(rng.randint(0, 14)))


def test_the_rewritten_cleaners_match_the_original_regexes():
    rng = random.Random(7)
    commas = ["a", " ", " ", ",", ",", "\n", "\u2014", "b"]
    heads = ["#", "#", " ", " ", "a", "B", ":", "\t"]
    fences = ["`", "`", "`", "md", "markdown", " ", "\n", "a"]
    for _ in range(4000):
        text = _alphabet_text(rng, commas)
        if text:
            assert jd_generation.strip_em_dashes(text) == _old_strip(text), repr(text)
    for _ in range(4000):
        line = _alphabet_text(rng, heads)
        found = jd_generation._heading_text(line)
        if found is None:
            got = None
        else:
            found = found.strip()
            got = (found.rstrip("#").strip() or found[:1]).lower().rstrip(":")
        assert got == _old_heading(line), repr(line)
    for _ in range(4000):
        doc = _alphabet_text(rng, fences)
        assert jd_generation._unfence(doc).strip() == _old_fence(doc).strip(), repr(doc)


@pytest.mark.parametrize("unit", [" ", "  ", "```a"])
def test_the_alert_inputs_finish_fast(unit):
    text = unit * 30_000
    assert _elapsed(lambda: jd_generation.strip_em_dashes(text + ",")) < BUDGET_SECONDS
    assert _elapsed(lambda: jd_generation.strip_em_dashes("," + text + "x")) < BUDGET_SECONDS
    assert _elapsed(lambda: jd_generation.parse_jd_markdown("## " + text + "x")) < BUDGET_SECONDS
    assert _elapsed(lambda: jd_generation._unfence("```" + text + "x")) < BUDGET_SECONDS


def test_the_json_fence_strip_is_linear_and_still_unwraps():
    assert jd_generation._loads_lenient('```json\n{"a": 1}\n```') == {"a": 1}
    assert jd_generation._loads_lenient('```\n{"a": 2}```') == {"a": 2}
    assert (
        _elapsed(lambda: _swallow(jd_generation._loads_lenient, "```json" + RUN + "x"))
        < BUDGET_SECONDS
    )


def _swallow(fn, *args):
    try:
        fn(*args)
    except ValueError:
        pass


def test_a_one_megabyte_line_is_capped_and_parses_in_bounded_time(caplog):
    """SVC-01 leftover: a single line has a ceiling, and passing it is logged
    as a degradation rather than parsed in full."""
    line = "a" * 1_000_000
    document = "## Description\n" + line + "\n## Skills\n- Python\n"
    with caplog.at_level("WARNING", logger="app.services.jd_generation"):
        start = time.perf_counter()
        parsed = jd_generation.parse_jd_markdown(document)
        assert time.perf_counter() - start < BUDGET_SECONDS
    assert parsed["description"] == "a" * jd_generation.MAX_JD_LINE_CHARS
    assert parsed["skills"] == ["Python"]
    assert "jd_generation.parse_line_capped" in caplog.text


def test_a_normal_line_is_untouched_by_the_cap():
    line = "b" * jd_generation.MAX_JD_LINE_CHARS
    assert jd_generation.parse_jd_markdown("## Role\n" + line)["role"] == line
