"""A request's writes are committed before its response starts.

FastAPI 0.118 moved the exit of a `yield` dependency to AFTER the response, so
from the 2026-12-15 lock until 2026-12-22 a client read 200 before its write was
committed: a refetch could miss it, a failed commit was a success nobody could
take back, and a Lambda could freeze in between. `scope="function"` ends the
dependency before the response. Forgetting it on one route brings the defect
back there, and gives that request two sessions, so the whole tree is checked.
"""
from __future__ import annotations

import inspect
import uuid
from collections.abc import AsyncIterator, Iterator
from typing import get_args, get_type_hints

import httpx
import pytest
import sqlalchemy as sa
from fastapi.dependencies.models import Dependant
from fastapi.routing import APIRoute
from sqlalchemy import event
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Session

from app.core.db import get_engine, superadmin_scope
from app.core.security import audience_for_role, create_access_token
from app.main import app
from harness import world as worlds
from tests.route_tree import mounted_routes

POLICY = "/api/v1/companies/me/access/policy"
BODY = {
    "requisition_approval_required": True,
    "framework_approval_required": False,
    "decision_approval_required": False,
    "requester_may_approve": False,
}


def _tree(dependant: Dependant) -> Iterator[Dependant]:
    for child in dependant.dependencies:
        yield child
        yield from _tree(child)


def _yields_a_session(call: object) -> bool:
    return inspect.isasyncgenfunction(call) and get_args(get_type_hints(call).get("return")) == (AsyncSession,)


def test_every_session_dependency_ends_before_the_response() -> None:
    checked, late = 0, []
    for path, route, _ in mounted_routes(app.routes):
        if not isinstance(route, APIRoute):
            continue
        for dependant in _tree(route.dependant):
            if _yields_a_session(dependant.call):
                checked += 1
                if dependant.computed_scope != "function":
                    late.append(f"{path}: {dependant.call.__name__}")
    assert checked > 300, "the sweep no longer finds the session dependencies"
    assert late == []


async def _put_policy(tenant: uuid.UUID, owner: uuid.UUID) -> tuple[int, list[int]]:
    """The status of one real write, and the rows a second connection could read
    at the instant the response started."""
    sessions = worlds.session_factory()
    seen: list[int] = []

    async def spied(scope, receive, send):  # noqa: ANN001, ANN202
        async def watch(message):  # noqa: ANN001, ANN202
            if message["type"] == "http.response.start":
                async with sessions() as session, session.begin():
                    async with superadmin_scope(session):
                        seen.append(
                            (
                                await session.execute(
                                    sa.text("SELECT count(*) FROM tenant_access_policies WHERE tenant_id = :t"),
                                    {"t": str(tenant)},
                                )
                            ).scalar_one()
                        )
            await send(message)

        await app(scope, receive, watch)

    token = create_access_token(owner, "client", tenant, audience=audience_for_role("client"))
    transport = httpx.ASGITransport(app=spied, raise_app_exceptions=False)
    async with httpx.AsyncClient(transport=transport, base_url="http://localhost") as client:
        response = await client.put(POLICY, json=BODY, headers={"Authorization": f"Bearer {token}"})
    return response.status_code, seen


@pytest.fixture
async def company() -> AsyncIterator[tuple[uuid.UUID, uuid.UUID]]:
    sessions = worlds.session_factory()
    built = await worlds.build("funded_tenant", {}, sessions=sessions)
    yield built.id("tenant"), built.id("staff")
    await worlds.teardown(built, sessions=sessions)
    await get_engine().dispose()


async def test_a_write_is_committed_when_its_response_starts(company: tuple[uuid.UUID, uuid.UUID]) -> None:
    assert await _put_policy(*company) == (200, [1])


async def test_a_commit_that_fails_is_never_answered_as_a_success(company: tuple[uuid.UUID, uuid.UUID]) -> None:
    def _refuse(session: Session) -> None:
        # The event also fires for a savepoint; only the request's own commit fails.
        if not session.in_nested_transaction():
            raise RuntimeError("the database went away at commit")

    event.listen(Session, "before_commit", _refuse)
    try:
        status, seen = await _put_policy(*company)
    finally:
        event.remove(Session, "before_commit", _refuse)
    assert status == 500
    assert seen == [0]
