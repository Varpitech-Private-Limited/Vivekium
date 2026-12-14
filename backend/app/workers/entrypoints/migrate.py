"""The migration function (rebuild task 3.9): `alembic upgrade head` on the
production database, run by the release before `live` moves.

It is the only function that reads the master secret: the applications sign
in as the IAM user that migration 0139 creates. After the upgrade it makes
sure the platform owner (`OWNER_EMAIL`, register I-35) exists as the one
`super_admin`: the sign-in never creates that account itself. A failure
raises, so the release sees a function error and stops.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

import asyncio

import boto3
from sqlalchemy import URL, func, select, text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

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


async def ensure_owner(url: str, email: str) -> bool:
    """Create the owner's super_admin row if it is missing. True if created."""
    from app.models.enums import Role, UserStatus
    from app.models.user import User

    engine = create_async_engine(url)
    try:
        async with async_sessionmaker(engine, expire_on_commit=False)() as session, session.begin():
            await session.execute(text("SELECT set_config('app.bypass_rls', 'on', true)"))
            found = await session.scalar(
                select(User.id).where(User.role == Role.super_admin, func.lower(User.email) == email.strip().lower())
            )
            if found is not None:
                return False
            session.add(
                User(email=email.strip().lower(), role=Role.super_admin, tenant_id=None,
                     full_name="Platform owner", status=UserStatus.active)
            )
            return True
    finally:
        await engine.dispose()


async def grant_billing_exemption(url: str, request: dict) -> dict:
    """The operator script, run from here because the production database is
    private and only this function is invoked by hand with AWS credentials."""
    from app.scripts.grant_internal_billing_exemption import run

    engine = create_async_engine(url)
    try:
        status, lines = await run(
            domain=request.get("domain", ""),
            admin_email=request.get("admin_email"),
            reason=request.get("reason"),
            apply=request.get("apply") is True,
            revoke=request.get("revoke") is True,
            factory=async_sessionmaker(engine, expire_on_commit=False),
        )
    finally:
        await engine.dispose()
    return {"status": status, "lines": lines}


def lambda_handler(event, context):
    from alembic import command
    from alembic.config import Config
    from alembic.script import ScriptDirectory

    settings = get_settings()
    if not (settings.db_secret_arn and settings.db_endpoint and settings.db_name):
        raise RuntimeError("DB_SECRET_ARN, DB_ENDPOINT and DB_NAME are required")
    os.environ["DATABASE_URL"] = _master_url(settings.db_secret_arn, settings.db_endpoint, settings.db_name)
    request = (event or {}).get("grant_internal_billing_exemption")
    if request is not None:
        result = asyncio.run(grant_billing_exemption(os.environ["DATABASE_URL"], request))
        print(json.dumps(result))
        return result
    get_settings.cache_clear()
    config = Config(str(ALEMBIC_INI))
    command.upgrade(config, "head")
    head = ScriptDirectory.from_config(config).get_current_head()
    owner_created = asyncio.run(ensure_owner(os.environ["DATABASE_URL"], settings.owner_email))
    result = {"migrated_to": head, "owner_created": owner_created}
    print(json.dumps(result))
    return result
