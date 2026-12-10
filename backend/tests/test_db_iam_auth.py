"""Task 3.3: the functions sign in to the database with an IAM token, one per
connection, and no password exists anywhere; task 3.9: the migration function
alone builds a URL from the master secret."""

from __future__ import annotations

import json
from types import SimpleNamespace

import pytest
from sqlalchemy.ext.asyncio import create_async_engine

from app.core import db
from app.workers.entrypoints import migrate


def _settings(**overrides):
    base = dict(
        database_url="postgresql+asyncpg://local:local@localhost:5432/local",
        db_iam_user="vivekium_app",
        db_endpoint="vivekium.cluster-x.ap-south-1.rds.amazonaws.com",
        db_name="vivekium",
    )
    base.update(overrides)
    return SimpleNamespace(**base)


def test_without_an_iam_user_the_configured_url_is_used():
    settings = _settings(db_iam_user="")
    assert db._database_url(settings) == settings.database_url


def test_the_iam_address_carries_no_password_and_requires_tls():
    url = db._database_url(_settings())
    assert url == (
        "postgresql+asyncpg://vivekium_app@vivekium.cluster-x.ap-south-1.rds.amazonaws.com:5432/vivekium?ssl=verify-full"
    )


def test_the_rds_trust_bundle_ships_in_the_image_and_terraform_points_at_it():
    root = __import__("pathlib").Path(__file__).resolve().parents[2]
    bundle = root / "backend" / "certs" / "rds-global-bundle.pem"
    assert bundle.read_text(encoding="ascii").count("BEGIN CERTIFICATE") > 10
    assert 'PGSSLROOTCERT           = "/app/certs/rds-global-bundle.pem"' in (
        root / "infra" / "modules" / "functions" / "main.tf"
    ).read_text(encoding="utf-8")


def test_an_iam_user_without_an_endpoint_refuses_to_start():
    with pytest.raises(RuntimeError, match="DB_ENDPOINT"):
        db._database_url(_settings(db_endpoint=""))


def test_each_new_connection_gets_a_fresh_token(monkeypatch):
    calls = []

    class FakeRds:
        def generate_db_auth_token(self, **kwargs):
            calls.append(kwargs)
            return f"token-{len(calls)}"

    monkeypatch.setattr("boto3.client", lambda service: FakeRds())
    settings = _settings()
    engine = create_async_engine(db._database_url(settings))
    db._sign_each_connection(engine, settings)
    first, second = {}, {}
    engine.sync_engine.dialect.dispatch.do_connect(engine.sync_engine.dialect, None, [], first)
    engine.sync_engine.dialect.dispatch.do_connect(engine.sync_engine.dialect, None, [], second)
    assert (first["password"], second["password"]) == ("token-1", "token-2")
    assert calls[0] == {"DBHostname": settings.db_endpoint, "Port": 5432, "DBUsername": "vivekium_app"}


def test_the_migration_url_comes_from_the_master_secret(monkeypatch):
    class FakeSecrets:
        def get_secret_value(self, SecretId):
            assert SecretId == "arn:secret"
            return {"SecretString": json.dumps({"username": "vivekium_admin", "password": "p@ss/word"})}

    monkeypatch.setattr("boto3.client", lambda service: FakeSecrets())
    url = migrate._master_url("arn:secret", "host.example", "vivekium")
    assert url.startswith("postgresql+asyncpg://vivekium_admin:p%40ss%2Fword@host.example:5432/vivekium")
    assert url.endswith("?ssl=verify-full")


def test_the_migration_function_refuses_without_its_settings(monkeypatch):
    monkeypatch.setattr(migrate, "get_settings", lambda: _settings(db_secret_arn=""))
    with pytest.raises(RuntimeError, match="DB_SECRET_ARN"):
        migrate.lambda_handler({}, None)
