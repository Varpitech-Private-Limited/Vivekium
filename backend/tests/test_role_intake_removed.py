"""The retired Role Intake has no route and feeds no skills draft."""
from __future__ import annotations

import uuid

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.assessment_reports import router
from app.api.job_setup import router as job_setup_router


def test_retired_intake_routes_return_404() -> None:
    app = FastAPI()
    app.include_router(router, prefix="/api/v2/assessments")
    app.include_router(job_setup_router, prefix="/api/v2/assessments")
    job_id = uuid.uuid4()
    base = f"/api/v2/assessments/jobs/{job_id}"
    with TestClient(app) as client:
        assert client.get(f"{base}/swot").status_code == 404
        assert client.post(f"{base}/swot/respond", json={"answer": "old"}).status_code == 404


def test_the_skills_draft_never_reads_the_historic_intake() -> None:
    """`job_swot_intakes` survives as history and nothing on the live path
    reads it: neither Sutra nor the skills service names the table."""
    import inspect

    from app.services import skills
    from app.services.hiring import sutra

    for module in (skills, sutra):
        source = inspect.getsource(module)
        assert "job_swot_intakes" not in source, module.__name__
