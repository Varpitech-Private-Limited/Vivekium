"""The migration function (rebuild task 3.9): `alembic upgrade head` on the
production database, run by the release before `live` moves.

It is the only function that reads the master secret: the applications sign
in as the IAM user that migration 0139 creates. A failure raises, so the
release sees a function error and stops.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

import boto3
from sqlalchemy import URL

from app.core.config import get_settings

ALEMBIC_INI = Path(__file__).resolve().parents[3] / "alembic.ini"


def _master_url(secret_arn: str, endpoint: str, database: str) -> str:
    secret = json.loads(boto3.client("secretsmanager").get_secret_value(SecretId=secret_arn)["SecretString"])
    return URL.create(
        "postgresql+asyncpg",
        username=secret["username"],
        password=secret["password"],
        host=endpoint,
        port=5432,
        database=database,
        query={"ssl": "verify-full"},
    ).render_as_string(hide_password=False)


def lambda_handler(event, context):
    from alembic import command
    from alembic.config import Config
    from alembic.script import ScriptDirectory

    settings = get_settings()
    if not (settings.db_secret_arn and settings.db_endpoint and settings.db_name):
        raise RuntimeError("DB_SECRET_ARN, DB_ENDPOINT and DB_NAME are required")
    os.environ["DATABASE_URL"] = _master_url(settings.db_secret_arn, settings.db_endpoint, settings.db_name)
    get_settings.cache_clear()
    config = Config(str(ALEMBIC_INI))
    command.upgrade(config, "head")
    head = ScriptDirectory.from_config(config).get_current_head()
    print(json.dumps({"migrated_to": head}))
    return {"migrated_to": head}
