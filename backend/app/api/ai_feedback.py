"""Company users' feedback on the AI's V-HINT Analysis (owner 2026-12-16, W-41).

`POST /api/v2/vhint/links/{link_id}/feedback` records a verdict in words on the
latest Analysis of one application, optionally on one section, with an
optional note. Gated by `give_ai_feedback` and answered 404 across tenants and
departments, exactly as the Analysis itself is.

`GET /api/v1/admin/ai-feedback` is the developers' read and export, through the
owner console's audited bypass scope. It carries the Analysis's model and
prompt provenance so a verdict can be traced to what wrote the text.
"""
from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends, Query, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.assessment_reports import _application_in_tenant
from app.api.deps import CurrentUser, get_superadmin_db, get_tenant_db, require_capability
from app.api.vhint import NOT_READY, _latest
from app.models.vhint import AIFeedback, VHintAnalysis
from app.services import capabilities as caps
from app.services.vhint import spec

router = APIRouter()
admin_router = APIRouter()

#: The three verdicts, stored as written.
Verdict = Literal["Accurate", "Partly accurate", "Not accurate"]

#: The parts of the Analysis a verdict may name; none means the whole Analysis.
SECTIONS: tuple[str, ...] = ("overall", *spec.PARAMETER_KEYS, "facts", "join_stay")

NOTE_LIMIT = 2000


class FeedbackIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    verdict: Verdict
    section: Literal[SECTIONS] | None = None  # type: ignore[valid-type]
    note: str | None = Field(default=None, max_length=NOTE_LIMIT)


class FeedbackOut(BaseModel):
    verdict: str
    section: str | None
    message: str


class FeedbackRow(BaseModel):
    id: uuid.UUID
    tenant_id: uuid.UUID
    job_candidate_link_id: uuid.UUID
    analysis_id: uuid.UUID
    section: str | None
    verdict: str
    note: str | None
    created_at: datetime
    model_id: str | None
    prompt_version: str | None
    source_report_id: uuid.UUID | None


@router.post(
    "/links/{link_id}/feedback",
    response_model=FeedbackOut,
    status_code=status.HTTP_201_CREATED,
)
async def give_feedback(
    link_id: uuid.UUID,
    body: FeedbackIn,
    user: CurrentUser = Depends(require_capability(caps.GIVE_AI_FEEDBACK)),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> FeedbackOut:
    link = await _application_in_tenant(session, user, link_id, not_found=NOT_READY)
    analysis = await _latest(session, link)
    note = (body.note or "").strip() or None
    session.add(
        AIFeedback(
            tenant_id=link.tenant_id,
            job_candidate_link_id=link.id,
            analysis_id=analysis.id,
            section=body.section,
            verdict=body.verdict,
            note=note,
            given_by=user.user_id,
        )
    )
    await session.flush()
    return FeedbackOut(
        verdict=body.verdict,
        section=body.section,
        message="Thank you. Your feedback was sent to the Vivekium team.",
    )


@admin_router.get("/ai-feedback", response_model=list[FeedbackRow])
async def export_feedback(
    tenant_id: uuid.UUID | None = Query(default=None),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=500, ge=1, le=5000),
    session: AsyncSession = Depends(get_superadmin_db, scope="function"),
) -> list[FeedbackRow]:
    stmt = (
        select(AIFeedback, VHintAnalysis)
        .join(VHintAnalysis, VHintAnalysis.id == AIFeedback.analysis_id)
        .order_by(AIFeedback.created_at.desc(), AIFeedback.id)
        .offset(skip)
        .limit(limit)
    )
    if tenant_id is not None:
        stmt = stmt.where(AIFeedback.tenant_id == tenant_id)
    return [
        FeedbackRow(
            id=row.id,
            tenant_id=row.tenant_id,
            job_candidate_link_id=row.job_candidate_link_id,
            analysis_id=row.analysis_id,
            section=row.section,
            verdict=row.verdict,
            note=row.note,
            created_at=row.created_at,
            model_id=analysis.model_id,
            prompt_version=analysis.prompt_version,
            source_report_id=analysis.source_report_id,
        )
        for row, analysis in (await session.execute(stmt)).all()
    ]
