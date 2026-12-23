"""The demo reads a project in the browser by the tables of the product's own
readers. They are generated, so a change here that is not carried there fails.
"""
from __future__ import annotations

import importlib.util
import json
import pathlib

import pytest

REPO = pathlib.Path(__file__).resolve().parents[2]
SCRIPT = REPO / "frontend" / "scripts" / "gen-demo-project-tables.py"

pytestmark = pytest.mark.skipif(not SCRIPT.exists(), reason="the backend image holds no frontend")


def _generator():
    spec = importlib.util.spec_from_file_location("gen_demo_project_tables", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _saved(name: str) -> dict:
    return json.loads((REPO / "frontend" / "lib" / "demo-backend" / name).read_text(encoding="utf-8"))


def test_the_demo_holds_the_tables_of_the_readers() -> None:
    assert json.loads(json.dumps(_generator().tables())) == _saved("project-tables.json")


def test_the_golden_files_hold_what_the_readers_find() -> None:
    made = json.loads(json.dumps(_generator().golden()))
    saved = _saved("project-reading.golden.json")
    # An office file holds the time it was made, so its bytes differ each time.
    assert made.pop("files").keys() == saved.pop("files").keys()
    assert made == saved
