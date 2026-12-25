"""`GET /jobs/public/{id}` is limited per address: 30 a minute, then 429."""
from __future__ import annotations

import time
import uuid
from types import SimpleNamespace

from fastapi.testclient import TestClient

from app.api.deps import get_public_db
from app.main import app
from app.services import rate_limit


def test_the_public_job_read_is_limited_per_address(monkeypatch) -> None:
    # One address of this test's own, so no other test shares its window.
    address = f"ip:test-{uuid.uuid4()}"
    monkeypatch.setattr(rate_limit, "client_identifier", lambda request: address)
    # Mid-window, so the 31 requests cannot straddle two windows.
    now = (int(time.time()) // 60) * 60 + 30
    monkeypatch.setattr(rate_limit, "time", SimpleNamespace(time=lambda: now))
    unknown = uuid.uuid4()

    class _NoJobs:
        async def get(self, model, key):
            return None

    async def _public_db():
        # No database: the job is unknown either way, and a pooled connection
        # opened on the client's loop would outlive it.
        yield _NoJobs()

    monkeypatch.setitem(app.dependency_overrides, get_public_db, _public_db)
    with TestClient(app) as http:
        answers = [http.get(f"/api/v1/jobs/public/{unknown}").status_code for _ in range(31)]
    assert answers[:30] == [404] * 30
    assert answers[30] == 429
