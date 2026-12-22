"""The facts an agent acts on, in the files it reads first, match the code.

A stale migration head or model id in `.claude/rules/` or the engineering rules
sends the next change off a wrong premise, and nothing else fails when it does.
"""
from __future__ import annotations

import pathlib
import re

import pytest
from alembic.config import Config
from alembic.script import ScriptDirectory

from app.config import llm_providers

ROOT = pathlib.Path(__file__).resolve().parents[2]


def _read(path: str) -> str:
    return (ROOT / path).read_text(encoding="utf-8")


def _head() -> str | None:
    config = Config()
    config.set_main_option("script_location", str(ROOT / "backend/alembic"))
    return ScriptDirectory.from_config(config).get_current_head()


@pytest.mark.parametrize("path", [".claude/rules/database.md", "docs/engineering/database.md"])
def test_the_named_migration_head_is_the_head(path: str) -> None:
    assert re.findall(r"[Hh]ead (?:is )?`(\d{4}_\w+)`", _read(path)) == [_head()]


@pytest.mark.parametrize("path", [".claude/rules/ai.md", "docs/engineering/ai-runtime.md"])
def test_the_named_models_are_the_models_the_code_calls(path: str) -> None:
    named = {
        name
        for line in _read(path).splitlines()
        for name in re.findall(r"`((?:gpt|voyage)-\d[\w.-]*)`", line.split("in older register rows")[0].replace("`gpt-6-terra`", ""))
    }
    assert named == {*llm_providers.ALLOWED_MODELS, llm_providers.EMBEDDING_MODEL}
