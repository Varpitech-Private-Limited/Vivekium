"""Workers reach the database the way the API does: no bare `database_url`.

On the functions `database_url` is the localhost default, so a worker that
built its own engine from it failed every query (2026-12-11, password reset).
"""
from __future__ import annotations

import re
from pathlib import Path

from app.core import db
from app.core.config import get_settings

APP = Path(__file__).resolve().parents[1] / "app"


def test_new_engine_uses_the_iam_address(monkeypatch):
    settings = get_settings().model_copy(update={
        "db_iam_user": "vivekium_app",
        "db_endpoint": "db.example.internal",
        "db_name": "vivekium",
    })
    signed = []
    monkeypatch.setattr(db, "get_settings", lambda: settings)
    monkeypatch.setattr(db, "_sign_each_connection", lambda engine, s: signed.append(engine))

    engine = db.new_engine()

    assert engine.url.host == "db.example.internal"
    assert engine.url.username == "vivekium_app"
    assert signed == [engine]


def test_no_runtime_code_builds_an_engine_from_database_url():
    offenders = [
        path.relative_to(APP).as_posix()
        for path in APP.rglob("*.py")
        # scripts run by hand with an operator's URL; migrate signs in as master.
        if "scripts" not in path.parts and path.name != "migrate.py"
        and re.search(r"create_async_engine\(\s*get_settings\(\)\.database_url", path.read_text("utf-8"))
    ]
    assert offenders == []
