"""Requisition facts, position slots, the approved baseline and what changed since.

One `job_requisitions` row per job holds only what no other table does: the
department, level, location, pay and skills stay where they are written and are
read from there. A slot is one approved position; slots exist from approval on.
Every writer here locks the requisition row first, so two joins or two edits on
one job take turns.
"""
from __future__ import annotations

import json
import uuid
from datetime import date
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.services import intelligence_config as hr_config
from app.services.vhint.spec import LEGACY_JOB_GRADES

SLOT_JOB_CLOSED = "job_closed"
SLOT_JOB_ARCHIVED = "job_archived"
_STOPPED_REASON = {SLOT_JOB_CLOSED: "The job was closed", SLOT_JOB_ARCHIVED: "The job was archived"}

MATERIAL = "material"
WORDING = "wording"
OTHER = "other"

#: field -> (label, what changing it after approval is).
FACTS: dict[str, tuple[str, str]] = {
    "title": ("Job title", WORDING),
    "job_description": ("Job description", WORDING),
    "business_unit": ("Business unit", OTHER),
    "department": ("Department", OTHER),
    "role_family": ("Role family", OTHER),
    "level": ("Job level", MATERIAL),
    "location": ("Job location", MATERIAL),
    "positions": ("Approved positions", MATERIAL),
    "priority": ("Hiring priority", OTHER),
    "demand_type": ("New position or replacement", OTHER),
    "target_joining_date": ("Target joining date", OTHER),
    "target_days_to_fill": ("Target days to fill", OTHER),
    "must_have_skills": ("Must-have skills", MATERIAL),
    "experience": ("Experience range", MATERIAL),
    "compensation": ("Compensation range", MATERIAL),
}
#: The requirement fields the scope change rate counts, when the baseline has them.
REQUIREMENT_FIELDS: tuple[str, ...] = tuple(
    key for key in FACTS if key not in ("job_description", "target_joining_date")
)

LEVEL_SQL = (
    "(CASE WHEN v.grade_names_legacy THEN CASE v.job_grade "
    + " ".join(f"WHEN '{old}' THEN '{new}'" for old, new in LEGACY_JOB_GRADES.items())
    + " END ELSE v.job_grade END)"
)
#: Every fact as display-ready text, over jobs j, job_requisitions r, job_vhint_settings v.
_FACTS_SQL = f"""
    jsonb_strip_nulls(jsonb_build_object(
        'title', j.title,
        'department', j.department,
        'level', {LEVEL_SQL},
        'location', v.work_location,
        'experience', nullif(concat_ws(' to ', j.experience_min_years, j.experience_max_years), ''),
        'compensation', nullif(concat_ws(' to ', v.pay_min_inr, v.pay_max_inr), ''),
        'must_have_skills', (SELECT string_agg(c.name, ', ' ORDER BY lower(c.name), c.id)
                             FROM job_competencies c
                             WHERE c.job_id = j.id AND c.is_active AND c.category = 'must_have'),
        'job_description', md5(j.jd_markdown),
        'business_unit', r.business_unit,
        'role_family', r.role_family,
        'positions', r.positions::text,
        'priority', r.priority,
        'demand_type', CASE r.demand_type WHEN 'new' THEN 'New position' WHEN 'replacement' THEN 'Replacement' END,
        'target_joining_date', r.target_joining_date::text,
        'target_days_to_fill', r.target_days_to_fill::text
    ))
"""


def _assigned(role: str) -> str:
    return (
        "EXISTS (SELECT 1 FROM job_assignments ja WHERE ja.job_id = j.id AND ja.active "
        f"AND ja.assignment_role = '{role}')"
    )


#: The mandatory Job Creation fields: label, when it applies, when it is present.
MANDATORY: tuple[tuple[str, str, str], ...] = (
    ("Job title", "TRUE", "j.title <> ''"),
    ("Business unit", "TRUE", "r.business_unit IS NOT NULL"),
    ("Department", "TRUE", "j.department IS NOT NULL"),
    ("Job location", "TRUE", "v.work_location IS NOT NULL"),
    ("Role family", "TRUE", "r.role_family IS NOT NULL"),
    ("Job level", "TRUE", "v.job_grade IS NOT NULL"),
    ("Approved positions", "TRUE", "r.positions IS NOT NULL"),
    ("Hiring priority", "TRUE", "r.priority IS NOT NULL"),
    ("Target days to fill", "TRUE", "r.target_days_to_fill IS NOT NULL"),
    ("New position or replacement", "TRUE", "r.demand_type IS NOT NULL"),
    ("Replacement reference", "r.demand_type = 'replacement'", "r.replacement_reference IS NOT NULL"),
    ("Agency fee terms", "r.agency_involved", "r.agency_fee_terms IS NOT NULL"),
    ("Hiring Manager", "TRUE", _assigned("hiring_manager")),
    ("Recruiter", "TRUE", _assigned("recruiter")),
    (
        "Approving authority", "r.approval_required",
        "EXISTS (SELECT 1 FROM approval_requests ar WHERE ar.job_id = j.id AND ar.workflow_type = 'requisition')",
    ),
)
MANDATORY_TOTAL_SQL = " + ".join(f"(CASE WHEN {when} THEN 1 ELSE 0 END)" for _, when, _ in MANDATORY)
MANDATORY_DONE_SQL = " + ".join(
    f"(CASE WHEN ({when}) AND ({present}) THEN 1 ELSE 0 END)" for _, when, present in MANDATORY
)
_MISSING_SQL = "array_remove(ARRAY[" + ", ".join(
    f"CASE WHEN ({when}) AND NOT COALESCE(({present}), false) THEN '{label}' END"
    for label, when, present in MANDATORY
) + "], NULL)"
JOB_FROM = (
    "FROM jobs j LEFT JOIN job_requisitions r ON r.job_id = j.id "
    "LEFT JOIN job_vhint_settings v ON v.job_id = j.id"
)


class RequisitionRefused(ValueError):
    """A value the rules refuse; the message is written for the person."""


class RequisitionConflict(RequisitionRefused):
    """Refused because of the state the requisition is in."""


class RequisitionIn(BaseModel):
    """The job-specific facts HR states at Job Creation. Every field is optional:
    a missing one lowers requirement completeness and never blocks a draft."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    business_unit: str | None = Field(default=None, max_length=120)
    role_family: str | None = Field(default=None, max_length=120)
    positions: int | None = Field(default=None, ge=1, le=10000)
    priority: str | None = Field(default=None, max_length=40)
    #: Only for a job published before approvals were recorded.
    approval_date: date | None = None
    target_joining_date: date | None = None
    target_days_to_fill: int | None = Field(default=None, ge=1, le=3650)
    demand_type: Literal["new", "replacement"] | None = None
    replacement_reference: str | None = Field(default=None, max_length=255)
    planned_channels: list[str] = Field(default_factory=list, max_length=10)
    agency_involved: bool | None = None
    agency_fee_terms: str | None = Field(default=None, max_length=1000)
    advertising_allocation: float | None = Field(default=None, ge=0, le=999999999999)
    assessment_cost: float | None = Field(default=None, ge=0, le=999999999999)
    bgv_cost: float | None = Field(default=None, ge=0, le=999999999999)
    referral_incentive: float | None = Field(default=None, ge=0, le=999999999999)
    other_expense_amount: float | None = Field(default=None, ge=0, le=999999999999)
    other_expense_note: str | None = Field(default=None, max_length=1000)
    #: Why an approved requirement changed.
    change_reason: str | None = Field(default=None, max_length=1000)

    @field_validator("*", mode="after")
    @classmethod
    def _blank_is_missing(cls, value: Any) -> Any:
        if isinstance(value, str):
            return value.replace(hr_config.EM_DASH, "-") or None
        return value

    @field_validator("planned_channels")
    @classmethod
    def _known_channels(cls, value: list[str]) -> list[str]:
        if any(item not in hr_config.CHANNELS for item in value):
            raise ValueError("Choose planned channels from the list.")
        return [key for key in hr_config.CHANNELS if key in value]


_STORED = tuple(name for name in RequisitionIn.model_fields if name != "change_reason")


async def lock(session: AsyncSession, job_id: uuid.UUID) -> Any:
    """The job's requisition row, created when missing, locked until commit."""
    await session.execute(
        text(
            "INSERT INTO job_requisitions (tenant_id, job_id) "
            "SELECT tenant_id, id FROM jobs WHERE id = :jid ON CONFLICT (job_id) DO NOTHING"
        ),
        {"jid": str(job_id)},
    )
    return (
        await session.execute(
            text("SELECT * FROM job_requisitions WHERE job_id = :jid FOR UPDATE"), {"jid": str(job_id)}
        )
    ).mappings().one()


async def is_approved(session: AsyncSession, job_id: uuid.UUID) -> bool:
    return (
        await session.execute(
            text("SELECT 1 FROM job_requisitions WHERE job_id = :jid AND approved_at IS NOT NULL"),
            {"jid": str(job_id)},
        )
    ).first() is not None


async def stated(session: AsyncSession, job_id: uuid.UUID) -> dict[str, Any] | None:
    """The facts as HR stated them, or None when none were."""
    row = (
        await session.execute(
            text(f"SELECT {', '.join(_STORED)} FROM job_requisitions WHERE job_id = :jid"), {"jid": str(job_id)}
        )
    ).mappings().first()
    return None if row is None else _plain(row)


def _plain(row: Any) -> dict[str, Any]:
    return {
        name: float(row[name]) if name in _MONEY and row[name] is not None else row[name] for name in _STORED
    } | {"planned_channels": row["planned_channels"] or []}


async def _update(session: AsyncSession, job_id: uuid.UUID, **columns: Any) -> None:
    """Column names come from this module, never from a request."""
    assignments = ", ".join(
        f"{name} = CAST(:{name} AS jsonb)" if name in ("planned_channels", "recorded_facts") else f"{name} = :{name}"
        for name in columns
    )
    await session.execute(
        text(f"UPDATE job_requisitions SET {assignments}, updated_at = now() WHERE job_id = :jid"),
        {
            **{k: json.dumps(v) if k in ("planned_channels", "recorded_facts") else v for k, v in columns.items()},
            "jid": str(job_id),
        },
    )


async def _facts(session: AsyncSession, job_id: uuid.UUID) -> dict[str, str]:
    facts: dict[str, str] = (
        await session.execute(text(f"SELECT {_FACTS_SQL} {JOB_FROM} WHERE j.id = :jid"), {"jid": str(job_id)})
    ).scalar_one()
    return facts


async def current_facts(session: AsyncSession, job_id: uuid.UUID) -> dict[str, str]:
    """Every fact as display-ready text, as the job states it now."""
    return await _facts(session, job_id)


async def _apply_default_target(session: AsyncSession, job_id: uuid.UUID, config: hr_config.Configuration) -> None:
    """Target days left empty take HR's default for the level and role family."""
    row = (
        await session.execute(
            text(f"SELECT {LEVEL_SQL} AS level, r.role_family, r.target_days_to_fill {JOB_FROM} WHERE j.id = :jid"),
            {"jid": str(job_id)},
        )
    ).mappings().one()
    if row["target_days_to_fill"] is None:
        days = config.target_days(row["level"], row["role_family"], config.conventions.today())
        if days is not None:
            await _update(session, job_id, target_days_to_fill=days)


# ── Approval ─────────────────────────────────────────────────────────────────


async def approve(session: AsyncSession, job_id: uuid.UUID, *, actor_user_id: uuid.UUID | None) -> bool:
    """Record the approved requisition once: the moment, the baseline, the slots.

    Called when the last approval step is approved and when a job is published.
    Approved at the last approved `requisition` step, else at publication. False
    when there is nothing to record yet, or it is recorded already.
    """
    row = await lock(session, job_id)
    if row["approved_at"] is not None:
        return False
    moment = (
        await session.execute(
            text(
                "SELECT j.ratified_at, "
                "COALESCE((SELECT p.requisition_approval_required FROM tenant_access_policies p "
                "          WHERE p.tenant_id = j.tenant_id), false) AS policy_requires, "
                "(SELECT count(*) FROM approval_requests a WHERE a.job_id = j.id "
                " AND a.workflow_type = 'requisition') AS steps, "
                "(SELECT CASE WHEN bool_or(a.status = 'pending') THEN NULL "
                "   WHEN (array_agg(a.status ORDER BY a.decided_at DESC, a.sequence DESC))[1] = 'approved' "
                "   THEN max(a.decided_at) FILTER (WHERE a.status = 'approved') END "
                " FROM approval_requests a WHERE a.job_id = j.id AND a.workflow_type = 'requisition' "
                " AND a.status <> 'cancelled') AS workflow_at "
                "FROM jobs j WHERE j.id = :jid"
            ),
            {"jid": str(job_id)},
        )
    ).mappings().one()
    approved_at = moment["workflow_at"] or moment["ratified_at"]
    if approved_at is None:
        return False
    source = "approval_workflow" if moment["workflow_at"] is not None else "publication"
    config = await hr_config.load(session, row["tenant_id"])
    await _apply_default_target(session, job_id, config)
    await _update(
        session, job_id, approved_at=approved_at, approval_source=source,
        approval_required=bool(moment["policy_requires"] or moment["steps"]),
    )
    counts = (
        await session.execute(
            text(f"SELECT {MANDATORY_DONE_SQL} AS done, {MANDATORY_TOTAL_SQL} AS total {JOB_FROM} WHERE j.id = :jid"),
            {"jid": str(job_id)},
        )
    ).mappings().one()
    facts = await _facts(session, job_id)
    await _update(
        session, job_id, submitted_completed=counts["done"], submitted_total=counts["total"], recorded_facts=facts
    )
    await session.execute(
        text(
            "INSERT INTO requisition_baselines (tenant_id, job_id, approved_at, approval_source, facts, recorded_by) "
            "VALUES (:tid, :jid, :at, :source, CAST(:facts AS jsonb), :uid)"
        ),
        {"tid": str(row["tenant_id"]), "jid": str(job_id), "at": approved_at, "source": source,
         "facts": json.dumps(facts), "uid": str(actor_user_id) if actor_user_id else None},
    )
    # A published job has at least one position, whether or not HR stated how many.
    await _sync_slots(session, row["tenant_id"], job_id, row["positions"] or 1, None, actor_user_id)
    return True


# ── Slots ────────────────────────────────────────────────────────────────────


async def _sync_slots(
    session: AsyncSession, tenant_id: uuid.UUID, job_id: uuid.UUID, wanted: int,
    reason: str | None, actor_user_id: uuid.UUID | None,
) -> None:
    """Make the slots that are not cancelled number `wanted`. A decrease cancels
    open slots, newest first, and never a filled or closed one."""
    slots = (
        await session.execute(
            text("SELECT id, number, status FROM position_slots WHERE job_id = :jid ORDER BY number"),
            {"jid": str(job_id)},
        )
    ).mappings().all()
    live = [slot for slot in slots if slot["status"] != "cancelled"]
    if wanted > len(live):
        await session.execute(
            text(
                "INSERT INTO position_slots (tenant_id, job_id, number) "
                "SELECT CAST(:tid AS uuid), CAST(:jid AS uuid), n FROM generate_series(CAST(:first AS int), CAST(:last AS int)) AS n"
            ),
            {"tid": str(tenant_id), "jid": str(job_id),
             "first": len(slots) + 1, "last": len(slots) + wanted - len(live)},
        )
        await _fill_waiting(session, job_id)
    elif wanted < len(live):
        surplus = [slot["id"] for slot in reversed(live) if slot["status"] == "open"][: len(live) - wanted]
        if len(surplus) < len(live) - wanted:
            raise RequisitionConflict(
                f"{len(live) - sum(s['status'] == 'open' for s in live)} positions are already filled or closed, "
                "so the count cannot go below that."
            )
        await _end_slots(session, surplus, "cancelled", "hr", reason or "", actor_user_id)


async def _end_slots(
    session: AsyncSession, slot_ids: list[uuid.UUID], status: str, cause: str, reason: str,
    actor_user_id: uuid.UUID | None,
) -> None:
    await session.execute(
        text(
            "UPDATE position_slots SET status = :status, ended_at = now(), ended_cause = :cause, "
            "reason = :reason, ended_by = :uid WHERE id = ANY(:ids)"
        ),
        {"status": status, "cause": cause, "reason": reason,
         "uid": str(actor_user_id) if actor_user_id else None, "ids": slot_ids},
    )


async def _fill_waiting(session: AsyncSession, job_id: uuid.UUID) -> None:
    """People who joined with no open position take the ones just added, first joined first."""
    await session.execute(
        text(
            "WITH open_slots AS (SELECT id, row_number() OVER (ORDER BY number) AS n FROM position_slots "
            "    WHERE job_id = :jid AND status = 'open'), "
            "waiting AS (SELECT o.job_candidate_link_id, o.joined_on, "
            "    row_number() OVER (ORDER BY o.joined_on, o.id) AS n FROM application_offers o "
            "    WHERE o.job_id = :jid AND o.joined_on IS NOT NULL AND NOT EXISTS "
            "    (SELECT 1 FROM position_slots s WHERE s.job_candidate_link_id = o.job_candidate_link_id)) "
            "UPDATE position_slots s SET status = 'filled', job_candidate_link_id = w.job_candidate_link_id, "
            "joined_on = w.joined_on FROM open_slots x JOIN waiting w ON w.n = x.n WHERE s.id = x.id"
        ),
        {"jid": str(job_id)},
    )


async def fill_slot(session: AsyncSession, *, job_id: uuid.UUID, link_id: uuid.UUID) -> None:
    """A person joined: exactly one open slot becomes theirs. With none open, the
    join stands, no position is over-filled, and the exception is recorded."""
    row = await lock(session, job_id)
    if row["approved_at"] is None:
        # A job the previous release published during a rollout, before its slots existed.
        await approve(session, job_id, actor_user_id=None)
    await _fill_waiting(session, job_id)
    placed = (
        await session.execute(
            text("SELECT 1 FROM position_slots WHERE job_candidate_link_id = :lid"), {"lid": str(link_id)}
        )
    ).first()
    if placed is None:
        await session.execute(
            text(
                "INSERT INTO intelligence_exceptions (tenant_id, job_id, job_candidate_link_id, kind, detail) "
                "VALUES (:tid, :jid, :lid, 'joined_without_open_position', "
                "'A person joined when no approved position was open')"
            ),
            {"tid": str(row["tenant_id"]), "jid": str(job_id), "lid": str(link_id)},
        )


async def stop(
    session: AsyncSession, job_id: uuid.UUID, cause: str, *, actor_user_id: uuid.UUID | None = None
) -> None:
    """The job closed or was archived: its open positions are formally closed, unfilled."""
    await lock(session, job_id)
    ids = (
        await session.execute(
            text("SELECT id FROM position_slots WHERE job_id = :jid AND status = 'open'"), {"jid": str(job_id)}
        )
    ).scalars().all()
    await _end_slots(session, list(ids), "closed", cause, _STOPPED_REASON[cause], actor_user_id)


async def reopen(
    session: AsyncSession, job_id: uuid.UUID, *, actor_user_id: uuid.UUID, reason: str,
    cause: str = SLOT_JOB_ARCHIVED,
) -> None:
    """The job was restored, or its close removed within its 30 days. The
    positions `cause` ended open again; the original approval date stands; the
    reopening is its own event."""
    row = await lock(session, job_id)
    if row["approved_at"] is None:
        return
    await session.execute(
        text(
            "UPDATE position_slots SET status = 'open', ended_at = NULL, ended_cause = NULL, reason = NULL, "
            "ended_by = NULL WHERE job_id = :jid AND ended_cause = :cause"
        ),
        {"jid": str(job_id), "cause": cause},
    )
    await _insert_change(
        session, row["tenant_id"], job_id, "status", "reopened", None, None, reason, actor_user_id
    )


async def end_slot(
    session: AsyncSession, *, job_id: uuid.UUID, slot_id: uuid.UUID, status: str, reason: str,
    actor_user_id: uuid.UUID,
) -> None:
    """HR cancels a position (it is no longer approved) or closes it unfilled."""
    row = await lock(session, job_id)
    slot = (
        await session.execute(
            text("SELECT status FROM position_slots WHERE id = :sid AND job_id = :jid"),
            {"sid": str(slot_id), "jid": str(job_id)},
        )
    ).first()
    if slot is None:
        raise LookupError("Position not found")
    if slot[0] != "open":
        raise RequisitionConflict(f"This position is already {slot[0]}.")
    await _end_slots(session, [slot_id], status, "hr", reason, actor_user_id)
    if status == "cancelled" and row["positions"] is not None:
        await _update(session, job_id, positions=row["positions"] - 1, updated_by=str(actor_user_id))
        await record_changes(session, job_id, actor_user_id=actor_user_id, reason=reason)


# ── Changes after approval ───────────────────────────────────────────────────


async def _insert_change(
    session: AsyncSession, tenant_id: uuid.UUID, job_id: uuid.UUID, name: str, change_type: str,
    old: str | None, new: str | None, reason: str | None, actor_user_id: uuid.UUID | None,
) -> None:
    await session.execute(
        text(
            "INSERT INTO requisition_changes "
            "(tenant_id, job_id, field, change_type, old_value, new_value, reason, changed_by) "
            "VALUES (:tid, :jid, :field, :type, :old, :new, :reason, :uid)"
        ),
        {"tid": str(tenant_id), "jid": str(job_id), "field": name, "type": change_type, "old": old, "new": new,
         "reason": reason, "uid": str(actor_user_id) if actor_user_id else None},
    )


async def record_changes(
    session: AsyncSession, job_id: uuid.UUID, *, actor_user_id: uuid.UUID | None, reason: str | None = None
) -> None:
    """Compare the job with what was last recorded and write one row per changed
    fact. Call it after any write to a job's requirement; before approval it does
    nothing. Filling in a fact that was blank completes the record and is not a change."""
    row = await lock(session, job_id)
    if row["approved_at"] is None:
        return
    now = await _facts(session, job_id)
    before = row["recorded_facts"] or {}
    if now == before:
        return
    for name, (_, change_type) in FACTS.items():
        if before.get(name) is not None and before[name] != now.get(name):
            await _insert_change(
                session, row["tenant_id"], job_id, name, change_type, before[name], now.get(name), reason,
                actor_user_id,
            )
    await _update(session, job_id, recorded_facts=now)


async def save(
    session: AsyncSession, job_id: uuid.UUID, body: RequisitionIn, *, actor_user_id: uuid.UUID
) -> None:
    """Write the facts the body SENT. After approval the slots follow the count and
    every change is recorded with its reason."""
    row = await lock(session, job_id)
    config = await hr_config.load(session, row["tenant_id"])
    sent = {name: getattr(body, name) for name in _STORED if name in body.model_fields_set}
    today = config.conventions.today()
    priority = sent.get("priority")
    if priority is not None and priority != row["priority"] and priority not in config.priorities(today):
        raise RequisitionRefused(f"Choose a priority: {', '.join(config.priorities(today))}.")
    approved = row["approved_at"] is not None
    if "positions" in sent and approved and sent["positions"] != row["positions"]:
        await _change_positions(session, row, sent["positions"], body.change_reason, actor_user_id)
    typed = sent.get("approval_date")
    if typed is not None and typed != row["approval_date"]:
        if not row["legacy"]:
            raise RequisitionRefused("The approval date is recorded when the requisition is approved.")
        published = (
            await session.execute(text("SELECT ratified_at FROM jobs WHERE id = :jid"), {"jid": str(job_id)})
        ).scalar_one()
        if typed > config.conventions.day(published):
            raise RequisitionRefused("The approval date cannot be after the job was published.")
        sent |= {"approved_at": config.conventions.noon(typed), "approval_source": "hr_entered"}
    if sent:
        await _update(session, job_id, **sent, updated_by=str(actor_user_id))
    await _apply_default_target(session, job_id, config)
    await record_changes(session, job_id, actor_user_id=actor_user_id, reason=body.change_reason)


async def _change_positions(
    session: AsyncSession, row: Any, wanted: int | None, reason: str | None, actor_user_id: uuid.UUID
) -> None:
    if wanted is None:
        raise RequisitionRefused("An approved requisition keeps a number of positions. Cancel positions instead.")
    # Stating a count nobody had recorded completes the record; changing one needs a reason.
    if row["positions"] is not None and not reason:
        raise RequisitionRefused("Say why the number of approved positions changed.")
    closed = (
        await session.execute(
            text("SELECT closed_at IS NOT NULL OR archived_at IS NOT NULL FROM jobs WHERE id = :jid"),
            {"jid": str(row["job_id"])},
        )
    ).scalar_one()
    if closed:
        raise RequisitionConflict("This job is closed, so its positions cannot change.")
    await _sync_slots(
        session, row["tenant_id"], row["job_id"], wanted,
        reason or "The approved count was recorded", actor_user_id,
    )


# ── Reading ──────────────────────────────────────────────────────────────────


def options(config: hr_config.Configuration) -> dict[str, Any]:
    """The names a requisition form offers."""
    return {
        "priorities": config.priorities(config.conventions.today()),
        "channels": [{"value": key, "label": label} for key, label in hr_config.CHANNELS.items()],
    }


async def read(
    session: AsyncSession, job_id: uuid.UUID, *, can_edit: bool, show_cost: bool
) -> dict[str, Any]:
    """The requisition panel: facts, completeness, positions, owners and changes.
    Amounts and agency terms are for people who see recruitment cost; pay in the
    change history is for people who may edit."""
    job = (
        await session.execute(
            text(
                f"SELECT j.tenant_id, j.title, j.department, {LEVEL_SQL} AS level, v.work_location, "
                f"{MANDATORY_DONE_SQL} AS done, {MANDATORY_TOTAL_SQL} AS total, {_MISSING_SQL} AS missing, "
                "r.approved_at, r.approval_source, r.approval_required, r.legacy, "
                + ", ".join(f"r.{name}" for name in _STORED)
                + f" {JOB_FROM} WHERE j.id = :jid"
            ),
            {"jid": str(job_id)},
        )
    ).mappings().one()
    config = await hr_config.load(session, job["tenant_id"])
    slots = (
        await session.execute(
            text(
                "SELECT id, number, status, reason, joined_on, COALESCE(ended_at, created_at) AS changed_at "
                "FROM position_slots WHERE job_id = :jid ORDER BY number"
            ),
            {"jid": str(job_id)},
        )
    ).mappings().all()
    changes = (
        await session.execute(
            text(
                "SELECT c.field, c.change_type, c.old_value, c.new_value, c.reason, c.changed_at, "
                "COALESCE(u.full_name, u.email) AS changed_by_name "
                "FROM requisition_changes c LEFT JOIN users u ON u.id = c.changed_by "
                "WHERE c.job_id = :jid ORDER BY c.changed_at DESC, c.id LIMIT 100"
            ),
            {"jid": str(job_id)},
        )
    ).mappings().all()
    owners = (
        await session.execute(
            text(
                "SELECT ja.assignment_role, COALESCE(u.full_name, u.email) AS name "
                "FROM job_assignments ja JOIN users u ON u.id = ja.user_id "
                "WHERE ja.job_id = :jid AND ja.active ORDER BY ja.assigned_at, ja.id"
            ),
            {"jid": str(job_id)},
        )
    ).mappings().all()

    def _shown(change: Any, value: str | None) -> str | None:
        if change["field"] == "job_description" and value is not None:
            return "Edited"
        if change["field"] == "compensation" and not can_edit:
            return None
        return value

    return {
        "job_id": job_id,
        "job_title": job["title"],
        "department": job["department"],
        "level": job["level"],
        "location": job["work_location"],
        "requisition": _plain(job) | (
            {} if show_cost else dict.fromkeys((*_MONEY, "agency_fee_terms", "other_expense_note"))
        ),
        "approved_at": job["approved_at"],
        "approval_source": job["approval_source"],
        "approval_required": bool(job["approval_required"]),
        "can_enter_approval_date": bool(job["legacy"]),
        "owners": [
            {"role": o["assignment_role"], "label": role_label(o["assignment_role"]), "name": o["name"]}
            for o in owners
        ],
        "completeness": {"completed": job["done"], "total": job["total"], "missing": job["missing"]},
        "slots": [dict(slot) for slot in slots],
        "changes": [
            {
                "field": c["field"],
                "field_label": "Job reopened" if c["change_type"] == "reopened" else FACTS[c["field"]][0],
                "change_type": c["change_type"],
                "material": c["change_type"] == MATERIAL,
                "from": _shown(c, c["old_value"]),
                "to": _shown(c, c["new_value"]),
                "reason": c["reason"],
                "changed_by_name": c["changed_by_name"],
                "changed_at": c["changed_at"],
            }
            for c in changes
        ],
        **options(config),
        "currency": config.conventions.currency,
        "can_edit": can_edit,
    }


_MONEY = frozenset({
    "advertising_allocation", "assessment_cost", "bgv_cost", "referral_incentive", "other_expense_amount",
})

ROLE_LABELS: dict[str, str] = {
    "recruiter": "Recruiter",
    "coordinator": "Coordinator",
    "hiring_manager": "Hiring Manager",
    "interview_manager": "Interviewer or Panel Member",
    "hr_manager": "HR or TA Head",
    "head_hr": "HR or TA Head",
    "chro": "HR or TA Head",
    "cxo": "Business or Functional Head",
    "ceo": "Business or Functional Head",
    "md": "Business or Functional Head",
    "bgv_officer": "BGV Officer",
    "approver": "Approving Authority",
}


def role_label(role: str) -> str:
    return ROLE_LABELS.get(role, role.replace("_", " ").title())
