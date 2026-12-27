"""The Intelligence Dashboard API (docs/spec/INTELLIGENCE_DASHBOARD.md).

One dashboard, seven sections. Every read needs `view_intelligence_dashboards`
and counts only the jobs the caller may see (`intelligence_engine`). Writing
HR's inputs needs `manage_intelligence_configuration`; an offer event is a
pipeline decision and needs `decide_profile`. The tenant always comes from the
session.
"""
from __future__ import annotations

import datetime as dt
import uuid
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import (
    CurrentUser, get_current_user, get_tenant_db, require_capability, require_organisation_wide,
)
from app.api.jobs import (
    REQUISITION_REFUSAL, _get_visible_job, _may_edit_requisition, _save_requisition,
)
from app.api.pipeline import _link_or_404
from app.schemas.intelligence import (
    AlertsOut,
    ConfigurationIn,
    EndIn,
    ExpenseIn,
    MetricDetailOut,
    OfferEventIn,
    OutcomeIn,
    OverviewOut,
    ReasonIn,
)
from app.services import capabilities as caps
from app.services import dashboard as dashboard_service
from app.services import (
    email_outbox,
    hiring_pipeline,
    intelligence_alerts,
    intelligence_config,
    intelligence_cost,
    intelligence_engine,
    intelligence_events,
    intelligence_requisitions,
    job_access,
)
from app.services.audit import audit
from app.services.intelligence_dictionary import METRICS
from app.services.intelligence_requisitions import RequisitionIn

router = APIRouter()

view = require_capability(caps.VIEW_INTELLIGENCE_DASHBOARDS)
manage = require_organisation_wide(caps.MANAGE_INTELLIGENCE_CONFIGURATION)


async def filters(
    since: dt.date | None = Query(default=None),
    until: dt.date | None = Query(default=None),
    department_id: uuid.UUID | None = Query(default=None),
    location: str | None = Query(default=None, max_length=200),
    level: str | None = Query(default=None, max_length=40),
    role_family: str | None = Query(default=None, max_length=120),
    business_unit: str | None = Query(default=None, max_length=120),
    job_id: uuid.UUID | None = Query(default=None),
) -> intelligence_engine.Filters:
    if since is not None and until is not None and until < since:
        raise HTTPException(status_code=422, detail="The end of the period is before its start.")
    return intelligence_engine.Filters(
        since=since, until=until, department_id=department_id, location=location or None, level=level or None,
        role_family=role_family or None, business_unit=business_unit or None, job_id=job_id,
    )


async def _may_manage(session: AsyncSession, user: CurrentUser) -> bool:
    return (await job_access.load(session, user)).holds(caps.MANAGE_INTELLIGENCE_CONFIGURATION)


def _refuse(exc: ValueError) -> HTTPException:
    conflict = isinstance(
        exc, (intelligence_config.ConfigurationConflict, intelligence_requisitions.RequisitionConflict)
    )
    return HTTPException(status_code=409 if conflict else 422, detail=str(exc))


# ── Reading ──────────────────────────────────────────────────────────────────


@router.get("/overview", response_model=OverviewOut)
async def overview(
    chosen: intelligence_engine.Filters = Depends(filters),
    user: CurrentUser = Depends(view),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> dict[str, Any]:
    """The seven sections, every measure with its status."""
    return await intelligence_engine.overview(session, user, chosen)


@router.get("/metrics/{metric_id}", response_model=MetricDetailOut)
async def metric(
    metric_id: str,
    segment_by: str | None = Query(default=None, max_length=40),
    word: str | None = Query(default=None, max_length=300),
    chosen: intelligence_engine.Filters = Depends(filters),
    user: CurrentUser = Depends(view),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> dict[str, Any]:
    """One measure: what it means, how it is made and the records behind it.
    `word` keeps the records of one word of a words measure (a bound value)."""
    if metric_id not in METRICS:
        raise HTTPException(status_code=404, detail="Unknown measure")
    return await intelligence_engine.detail(session, user, metric_id, chosen, segment_by=segment_by, word=word)


@router.get("/filters")
async def filter_choices(
    user: CurrentUser = Depends(view), session: AsyncSession = Depends(get_tenant_db, scope="function")
) -> dict[str, Any]:
    return await intelligence_engine.filter_choices(session, user)


@router.get("/alerts", response_model=AlertsOut)
async def alerts(
    user: CurrentUser = Depends(require_organisation_wide(caps.VIEW_INTELLIGENCE_DASHBOARDS)),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> AlertsOut:
    """Current threshold breaches, most severe first; empty means healthy."""
    computed_at = dt.datetime.now(dt.timezone.utc)
    rows = await intelligence_alerts.compute_alerts(session, user, now=computed_at)
    return AlertsOut(alerts=rows, computed_at=computed_at)


# ── Central HR Configuration ─────────────────────────────────────────────────


async def _configuration(session: AsyncSession, user: CurrentUser) -> dict[str, Any]:
    can_edit = await _may_manage(session, user)
    config = await intelligence_config.load(session, user.tenant_id)
    return {
        "kinds": intelligence_config.describe(config, can_edit=can_edit),
        "conventions": intelligence_engine.conventions_out(config),
        "currency": config.conventions.currency,
        "can_edit": can_edit,
    }


@router.get("/configuration")
async def get_configuration(
    user: CurrentUser = Depends(view), session: AsyncSession = Depends(get_tenant_db, scope="function")
) -> dict[str, Any]:
    return await _configuration(session, user)


@router.post("/configuration", status_code=status.HTTP_201_CREATED)
async def add_configuration(
    body: ConfigurationIn,
    user: CurrentUser = Depends(manage),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> dict[str, Any]:
    try:
        item_id = await intelligence_config.add(
            session, tenant_id=user.tenant_id, user_id=user.user_id, kind=body.kind, values=body.values,
            effective_from=body.effective_from, effective_to=body.effective_to,
        )
    except intelligence_config.ConfigurationRefused as exc:
        raise _refuse(exc) from None
    await audit(
        session, tenant_id=user.tenant_id, actor_user_id=user.user_id, action="intelligence_configuration_added",
        target_type="hr_configuration_item", target_id=item_id,
        metadata={"kind": body.kind, "effective_from": body.effective_from.isoformat()},
    )
    return await _configuration(session, user)


@router.post("/configuration/{item_id}/end")
async def end_configuration(
    item_id: uuid.UUID,
    body: EndIn,
    user: CurrentUser = Depends(manage),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> dict[str, Any]:
    try:
        await intelligence_config.end(
            session, tenant_id=user.tenant_id, item_id=item_id, effective_to=body.effective_to
        )
    except LookupError:
        raise HTTPException(status_code=404, detail="Configuration entry not found") from None
    except intelligence_config.ConfigurationRefused as exc:
        raise _refuse(exc) from None
    await audit(
        session, tenant_id=user.tenant_id, actor_user_id=user.user_id, action="intelligence_configuration_ended",
        target_type="hr_configuration_item", target_id=item_id,
        metadata={"effective_to": body.effective_to.isoformat()},
    )
    return await _configuration(session, user)


# ── Expenses ─────────────────────────────────────────────────────────────────


@router.get("/expenses")
async def get_expenses(
    user: CurrentUser = Depends(view), session: AsyncSession = Depends(get_tenant_db, scope="function")
) -> dict[str, Any]:
    return await intelligence_cost.listing(session, user, can_edit=await _may_manage(session, user))


@router.post("/expenses", status_code=status.HTTP_201_CREATED)
async def add_expense(
    body: ExpenseIn,
    user: CurrentUser = Depends(manage),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> dict[str, Any]:
    if body.job_id is not None:
        await _get_visible_job(session, user, body.job_id)
    try:
        expense_id = await intelligence_cost.record(
            session, tenant_id=user.tenant_id, user_id=user.user_id, **body.model_dump()
        )
    except intelligence_config.ConfigurationRefused as exc:
        raise _refuse(exc) from None
    await audit(
        session, tenant_id=user.tenant_id, actor_user_id=user.user_id, action="recruitment_expense_recorded",
        target_type="recruitment_expense", target_id=expense_id,
        metadata={"kind": body.kind, "category": body.category, "amount": body.amount},
    )
    return await intelligence_cost.listing(session, user, can_edit=True)


@router.post("/expenses/{expense_id}/void")
async def void_expense(
    expense_id: uuid.UUID,
    body: ReasonIn,
    user: CurrentUser = Depends(manage),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> dict[str, Any]:
    if not await intelligence_cost.void(
        session, tenant_id=user.tenant_id, expense_id=expense_id, reason=body.reason, user_id=user.user_id
    ):
        raise HTTPException(status_code=404, detail="Expense not found")
    await audit(
        session, tenant_id=user.tenant_id, actor_user_id=user.user_id, action="recruitment_expense_voided",
        target_type="recruitment_expense", target_id=expense_id, metadata={"reason": body.reason},
    )
    return await intelligence_cost.listing(session, user, can_edit=True)


# ── A job's requisition ──────────────────────────────────────────────────────


@router.get("/requisition-options")
async def requisition_options(
    user: CurrentUser = Depends(get_current_user), session: AsyncSession = Depends(get_tenant_db, scope="function")
) -> dict[str, Any]:
    """The names the Create Job form offers. For whoever may write a job; no amounts."""
    access = await job_access.load(session, user)
    if access.holds(caps.CREATE_JOB) or access.holds(caps.EDIT_JOB_DESCRIPTION):
        return intelligence_requisitions.options(await intelligence_config.load(session, user.tenant_id))
    raise HTTPException(status_code=403, detail=f"Not permitted: {caps.CREATE_JOB}")


async def _requisition(session: AsyncSession, user: CurrentUser, job_id: uuid.UUID) -> dict[str, Any]:
    can_edit = await _may_edit_requisition(session, user, job_id)
    access = await job_access.load(session, user)
    show_cost = can_edit or access.allows(caps.VIEW_INTELLIGENCE_DASHBOARDS, job_id)
    return await intelligence_requisitions.read(session, job_id, can_edit=can_edit, show_cost=show_cost)


@router.get("/jobs/{job_id}/requisition")
async def get_requisition(
    job_id: uuid.UUID,
    user: CurrentUser = Depends(require_capability(caps.VIEW_COMPANY_JOBS)),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> dict[str, Any]:
    await _get_visible_job(session, user, job_id)
    return await _requisition(session, user, job_id)


@router.put("/jobs/{job_id}/requisition")
async def put_requisition(
    job_id: uuid.UUID,
    body: RequisitionIn,
    user: CurrentUser = Depends(require_capability(caps.VIEW_COMPANY_JOBS)),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> dict[str, Any]:
    job = await _get_visible_job(session, user, job_id)
    if not await _may_edit_requisition(session, user, job_id):
        raise HTTPException(status_code=403, detail=REQUISITION_REFUSAL)
    await _save_requisition(session, job, user, body)
    await audit(
        session, tenant_id=user.tenant_id, actor_user_id=user.user_id, action="job_requisition_saved",
        target_type="job", target_id=job_id, metadata={"fields": sorted(body.model_fields_set)},
    )
    return await _requisition(session, user, job_id)


@router.post("/jobs/{job_id}/slots/{slot_id}/{act}")
async def end_position(
    job_id: uuid.UUID,
    slot_id: uuid.UUID,
    act: Literal["cancel", "close"],
    body: ReasonIn,
    user: CurrentUser = Depends(manage),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> dict[str, Any]:
    """Cancel a position nobody needs any more, or close it unfilled, with the reason."""
    await _get_visible_job(session, user, job_id)
    ended = {"cancel": "cancelled", "close": "closed"}[act]
    try:
        await intelligence_requisitions.end_slot(
            session, job_id=job_id, slot_id=slot_id, status=ended, reason=body.reason, actor_user_id=user.user_id
        )
    except LookupError:
        raise HTTPException(status_code=404, detail="Position not found") from None
    except intelligence_requisitions.RequisitionRefused as exc:
        raise _refuse(exc) from None
    await audit(
        session, tenant_id=user.tenant_id, actor_user_id=user.user_id, action=f"position_{ended}",
        target_type="job", target_id=job_id, metadata={"slot_id": str(slot_id), "reason": body.reason},
    )
    return await _requisition(session, user, job_id)


# ── Offers and outcomes ──────────────────────────────────────────────────────


@router.post("/applications/{link_id}/offer")
async def record_offer_event(
    link_id: uuid.UUID,
    body: OfferEventIn,
    user: CurrentUser = Depends(require_capability(caps.DECIDE_PROFILE)),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> dict[str, Any]:
    """The candidate accepted, declined or joined, or the company withdrew the offer."""
    await _link_or_404(session, user, link_id)
    if body.event == "joined":
        # The same move as "Move to Joined", so the same permission.
        await job_access.require_route(
            session, user, hiring_pipeline.transition_capability(hiring_pipeline.JOINED), {"link_id": link_id}
        )
        # And the same integrity hold as every other route that moves a stage.
        held = await dashboard_service.integrity_hold(session, link_id)
        if held is not None:
            raise HTTPException(status_code=403, detail=held)
    try:
        moved = await intelligence_events.record_offer_event(
            session, tenant_id=user.tenant_id, link_id=link_id, event=body.event, on=body.on, reason=body.reason,
            actor_user_id=user.user_id,
        )
    except intelligence_events.OfferRefused as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from None
    except hiring_pipeline.InvalidTransition as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from None
    if moved is not None and moved.email_type:
        # The same welcome the pipeline board sends for this move.
        await email_outbox.queue_transition_email(
            session, link_id=link_id, email_type=moved.email_type, sent_by=user.user_id
        )
    await audit(
        session, tenant_id=user.tenant_id, actor_user_id=user.user_id, action=f"offer_{body.event}",
        target_type="job_candidate_link", target_id=link_id,
        metadata={"on": body.on.isoformat(), "reason": body.reason},
    )
    return await intelligence_events.offer(session, link_id)


@router.post("/applications/{link_id}/outcome", status_code=status.HTTP_201_CREATED)
async def record_outcome(
    link_id: uuid.UUID,
    body: OutcomeIn,
    user: CurrentUser = Depends(manage),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> dict[str, Any]:
    """Whether a joiner has left. No exit date confirms they are still employed today."""
    await _link_or_404(session, user, link_id)
    try:
        await intelligence_events.record_outcome(
            session, tenant_id=user.tenant_id, link_id=link_id, exited_on=body.exited_on, source=body.source,
            note=body.note, actor_user_id=user.user_id,
        )
    except intelligence_events.OfferRefused as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from None
    await audit(
        session, tenant_id=user.tenant_id, actor_user_id=user.user_id, action="post_joining_outcome_recorded",
        target_type="job_candidate_link", target_id=link_id,
        metadata={"exited_on": body.exited_on.isoformat() if body.exited_on else None, "source": body.source},
    )
    return await intelligence_events.offer(session, link_id)
