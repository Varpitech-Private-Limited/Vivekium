"""Importing the app does not load the slow SDKs.

`voyageai`, LangGraph and reportlab each cost seconds at import, and a Lambda
pays that on every cold start. They are imported inside the functions that use
them, so a request that never reranks, routes a model call or renders a PDF
never loads them.
"""
from __future__ import annotations

import pathlib
import subprocess
import sys

BACKEND = pathlib.Path(__file__).resolve().parents[1]
SLOW = ("voyageai", "langgraph", "reportlab")


def test_importing_the_app_loads_none_of_the_slow_sdks() -> None:
    probe = (
        "import sys, app.main\n"
        f"print(','.join(m for m in {SLOW!r} if m in sys.modules))\n"
    )
    result = subprocess.run(
        [sys.executable, "-c", probe], cwd=BACKEND, capture_output=True, text=True, timeout=300
    )
    assert result.returncode == 0, result.stderr[-2000:]
    assert result.stdout.strip() == "", f"loaded at import: {result.stdout.strip()}"


def test_the_positive_control_sees_an_sdk_once_it_is_used() -> None:
    probe = (
        "import sys, app.main\n"
        "from app.services import llm_router\n"
        "llm_router._graph()\n"
        "print('langgraph' in sys.modules)\n"
    )
    result = subprocess.run(
        [sys.executable, "-c", probe], cwd=BACKEND, capture_output=True, text=True, timeout=300
    )
    assert result.returncode == 0, result.stderr[-2000:]
    assert result.stdout.strip() == "True"
