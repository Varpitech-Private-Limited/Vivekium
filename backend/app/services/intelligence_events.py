"""What the hiring workflow did, captured where it happens.

The existing single writers call this module: `hiring_pipeline.apply_transition`,
the application itself, the team review, the V-HINT decision and the job's
publication, closing and archiving. Nothing here is a second path: it records
offers, positions filled, interviews completed, and the next required action
with the person who owned it at the time.

`workflow_actions` keeps one row per owner of an action. Reassignment ends a row
and opens the next one with the same `chain_id` and the same due time, so an
action is always attributable to whoever held it when it was due.
"""
from __future__ import annotations

import uuid
from collections.abc import Sequence
from datetime import date, datetime, timezone
from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.services import intelligence_config as hr_config
from app.services import intelligence_requisitions as requisitions

#: The next required action once an application enters a stage, and whose it is.
#: The other stages wait for the candidate, or for nobody.
STAGE_ACTIONS: dict[str, tuple[str, str]] = {
    "applied": ("profile_review", "recruiter"),
    "assessment_completed": ("assessment_review", "hiring_manager"),
    "shortlisted": ("interview_scheduling", "recruiter"),
    "interview_completed": ("selection_decision", "hiring_manager"),
}
FEEDBACK = "interview_feedback"
#: Who holds an action when nobody is assigned in the role it belongs to.
_FALLBACK: dict[str, tuple[str, ...]] = {
    "recruiter": ("recruiter", "coordinator", "hr_manager", "head_hr", "hiring_manager"),
    "hiring_manager": ("hiring_manager", "head_hr", "hr_manager", "recruiter"),
    "interview_manager": ("interview_manager", "hiring_manager", "recruiter"),
}

DECLINED_CANNOT_JOIN = (
    "This offer is recorded as declined or withdrawn. Record that it was accepted before "
    "moving the candidate to Joined."
)


class OfferRefused(ValueError):
    """An offer event that contradicts what is recorded."""


def _id(value: Any) -> str | None:
    return str(value) if value is not None else None


# ── Workflow actions ─────────────────────────────────────────────────────────


async def _owner(session: AsyncSession, job_id: uuid.UUID, role: str) -> tuple[str, uuid.UUID | None]:
    """(role, person) for an action: the assigned holder, else the next in line."""
    chain = _FALLBACK[role]
    row = (
        await session.execute(
            text(
                "SELECT assignment_role, user_id FROM job_assignments "
                "WHERE job_id = :jid AND active AND assignment_role = ANY(CAST(:roles AS text[])) "
                "ORDER BY array_position(CAST(:roles AS text[]), assignment_role::text), assigned_at, id LIMIT 1"
            ),
            {"jid": str(job_id), "roles": list(chain)},
        )
    ).first()
    return (row[0], row[1]) if row is not None else (role, None)


async def _open(
    session: AsyncSession, *, tenant_id: uuid.UUID, job_id: uuid.UUID,
    waiting: Sequence[tuple[uuid.UUID, tuple[str, str]]], at: datetime,
    interview_id: uuid.UUID | None = None, interviewer_id: uuid.UUID | None = None,
) -> None:
    """Open one action per (application, (action type, role)) of one job. The
    deadlines and the owners are read once, however many applications wait."""
    config = await hr_config.load(session, tenant_id)
    slas = config.on("action_sla", config.conventions.day(at))
    opening: dict[tuple[str, str], tuple[str, str | None, datetime | None]] = {}
    for action_type, role in dict.fromkeys(action for _, action in waiting):
        sla = next((i for i in slas if i.values["action_type"] == action_type), None)
        owner_role, owner = (
            ("interview_manager", interviewer_id) if interviewer_id is not None
            else await _owner(session, job_id, role)
        )
        due = None if sla is None else config.conventions.due(at, sla.values["hours"])
        opening[action_type, role] = (owner_role, _id(owner), due)
    await session.execute(
        text(
            "INSERT INTO workflow_actions (tenant_id, job_id, job_candidate_link_id, chain_id, action_type, "
            "owner_role, owner_user_id, interview_id, started_at, due_at) "
            "SELECT CAST(:tid AS uuid), CAST(:jid AS uuid), w.link_id, gen_random_uuid(), w.action_type, "
            "w.owner_role, w.owner, CAST(:iid AS uuid), CAST(:at AS timestamptz), w.due "
            "FROM unnest(CAST(:links AS uuid[]), CAST(:types AS text[]), CAST(:roles AS text[]), "
            "CAST(:owners AS uuid[]), CAST(:dues AS timestamptz[])) "
            "AS w(link_id, action_type, owner_role, owner, due) ON CONFLICT DO NOTHING"
        ),
        {
            "tid": str(tenant_id), "jid": str(job_id), "iid": _id(interview_id), "at": at,
            "links": [str(link_id) for link_id, _ in waiting],
            "types": [action_type for _, (action_type, _role) in waiting],
            "roles": [opening[action][0] for _, action in waiting],
            "owners": [opening[action][1] for _, action in waiting],
            "dues": [opening[action][2] for _, action in waiting],
        },
    )


async def _finish(
    session: AsyncSession, *, link_id: uuid.UUID, outcome: str, at: datetime,
    actor_user_id: uuid.UUID | None, types: list[str],
) -> None:
    await session.execute(
        text(
            "UPDATE workflow_actions SET ended_at = GREATEST(:at, started_at), outcome = :outcome, ended_by = :uid "
            "WHERE job_candidate_link_id = :lid AND ended_at IS NULL AND action_type = ANY(:types)"
        ),
        {"at": at, "outcome": outcome, "uid": _id(actor_user_id), "lid": str(link_id), "types": types},
    )


_STAGE_TYPES = [action for action, _ in STAGE_ACTIONS.values()]


async def on_assignment_changed(session: AsyncSession, job_id: uuid.UUID) -> None:
    """The job's team changed. Every pending action whose owner is no longer the
    right one ends as reassigned and opens again for the new owner, with its
    original due time. Call it after the `job_assignments` write."""
    now = datetime.now(timezone.utc)
    rows = (
        await session.execute(
            text(
                "SELECT a.id, a.action_type, a.owner_user_id, i.interviewer_id FROM workflow_actions a "
                "LEFT JOIN interviews i ON i.id = a.interview_id "
                "WHERE a.job_id = :jid AND a.ended_at IS NULL FOR UPDATE OF a"
            ),
            {"jid": str(job_id)},
        )
    ).mappings().all()
    owners = {role: await _owner(session, job_id, role) for role in _FALLBACK} if rows else {}
    base_role = {action: role for action, role in STAGE_ACTIONS.values()} | {FEEDBACK: "interview_manager"}
    # (the action, the role and the person it goes to)
    moved: list[tuple[str, str, str | None]] = []
    for row in rows:
        if row["interviewer_id"] is not None:
            continue  # the panel member booked for this interview still owes the feedback
        role, owner = owners[base_role[row["action_type"]]]
        if owner != row["owner_user_id"]:
            moved.append((str(row["id"]), role, _id(owner)))
    if not moved:
        return
    ids = [action_id for action_id, _, _ in moved]
    # All of them end before any opens again: one open action per kind is a unique index.
    await session.execute(
        text(
            "UPDATE workflow_actions SET ended_at = GREATEST(:now, started_at), outcome = 'reassigned' "
            "WHERE id = ANY(CAST(:ids AS uuid[]))"
        ),
        {"now": now, "ids": ids},
    )
    await session.execute(
        text(
            "INSERT INTO workflow_actions (tenant_id, job_id, job_candidate_link_id, chain_id, action_type, "
            "owner_role, owner_user_id, interview_id, started_at, due_at) "
            "SELECT a.tenant_id, a.job_id, a.job_candidate_link_id, a.chain_id, a.action_type, m.role, m.owner, "
            "a.interview_id, a.ended_at, a.due_at FROM workflow_actions a "
            "JOIN unnest(CAST(:ids AS uuid[]), CAST(:roles AS text[]), CAST(:owners AS uuid[])) "
            "AS m(id, role, owner) ON m.id = a.id"
        ),
        {"ids": ids, "roles": [role for _, role, _ in moved], "owners": [owner for _, _, owner in moved]},
    )


async def set_missing_deadlines(session: AsyncSession, tenant_id: uuid.UUID) -> None:
    """HR stated an action deadline: pending actions that had none get one, counted
    from now and never from before the deadline existed."""
    config = await hr_config.load(session, tenant_id)
    hours = {
        i.values["action_type"]: i.values["hours"] for i in config.on("action_sla", config.conventions.today())
    }
    rows = (
        await session.execute(
            text(
                "SELECT id, action_type FROM workflow_actions "
                "WHERE tenant_id = :tid AND ended_at IS NULL AND due_at IS NULL AND action_type = ANY(:types)"
            ),
            {"tid": str(tenant_id), "types": list(hours)},
        )
    ).mappings().all()
    now = datetime.now(timezone.utc)
    updates = [
        {"id": str(row["id"]), "due": config.conventions.due(now, hours[row["action_type"]])}
        for row in rows
    ]
    if updates:
        await session.execute(text("UPDATE workflow_actions SET due_at = :due WHERE id = :id"), updates)


# ── Applications ─────────────────────────────────────────────────────────────


async def on_application(
    session: AsyncSession, *, tenant_id: uuid.UUID, job_id: uuid.UUID, link_id: uuid.UUID, at: datetime
) -> None:
    """A new application waits for its first review."""
    await _open(
        session, tenant_id=tenant_id, job_id=job_id, waiting=[(link_id, STAGE_ACTIONS["applied"])], at=at
    )


async def join_blocked(session: AsyncSession, link_id: uuid.UUID) -> str | None:
    """Why this application may not move to Joined, or None."""
    ended = (
        await session.execute(
            text(
                "SELECT 1 FROM application_offers WHERE job_candidate_link_id = :lid "
                "AND num_nonnulls(declined_on, withdrawn_on) > 0"
            ),
            {"lid": str(link_id)},
        )
    ).first()
    return DECLINED_CANNOT_JOIN if ended is not None else None


async def on_transition(
    session: AsyncSession, *, tenant_id: uuid.UUID, job_id: uuid.UUID, link_id: uuid.UUID,
    status: str, at: datetime, actor_user_id: uuid.UUID | None, effective_on: date | None = None,
) -> None:
    """The application entered `status`. Called by `apply_transition` after its own writes."""
    if status == "joined":
        # The order `on_job_stopped` takes, so a join and a closing never deadlock.
        await requisitions.lock(session, job_id)
    # A pause, and another interview round, end the waiting without a decision.
    decided = status != "hold"
    ending = [t for t in _STAGE_TYPES if not (status == "interview_scheduled" and t == "selection_decision")]
    await _finish(
        session, link_id=link_id, outcome="completed" if decided else "cancelled", at=at,
        actor_user_id=actor_user_id, types=ending,
    )
    if status == "interview_scheduled":
        await _finish(
            session, link_id=link_id, outcome="cancelled", at=at, actor_user_id=actor_user_id,
            types=["selection_decision"],
        )
    if status in ("rejected", "hold"):
        await _finish(
            session, link_id=link_id, outcome="cancelled", at=at, actor_user_id=actor_user_id, types=[FEEDBACK]
        )
    if status in STAGE_ACTIONS:
        await _open(
            session, tenant_id=tenant_id, job_id=job_id, waiting=[(link_id, STAGE_ACTIONS[status])], at=at
        )
    if status == "interview_completed":
        await _complete_interview(session, tenant_id=tenant_id, job_id=job_id, link_id=link_id, at=at)
    elif status == "offer_extended":
        await session.execute(
            text(
                "INSERT INTO application_offers (tenant_id, job_id, job_candidate_link_id, sent_at, updated_by) "
                "VALUES (:tid, :jid, :lid, :at, :uid) ON CONFLICT (job_candidate_link_id) DO NOTHING"
            ),
            {"tid": str(tenant_id), "jid": str(job_id), "lid": str(link_id), "at": at, "uid": _id(actor_user_id)},
        )
    elif status == "joined":
        joined_on = effective_on or (await hr_config.load(session, tenant_id)).conventions.day(at)
        await session.execute(
            text(
                "INSERT INTO application_offers (tenant_id, job_id, job_candidate_link_id, joined_on, updated_by) "
                "VALUES (:tid, :jid, :lid, :day, :uid) ON CONFLICT (job_candidate_link_id) DO UPDATE "
                "SET joined_on = EXCLUDED.joined_on, updated_by = EXCLUDED.updated_by, updated_at = now()"
            ),
            {"tid": str(tenant_id), "jid": str(job_id), "lid": str(link_id), "day": joined_on,
             "uid": _id(actor_user_id)},
        )
        await requisitions.fill_slot(session, job_id=job_id, link_id=link_id)
    # The move, measured against the prediction that stood when it was made.
    from app.services import calibration  # noqa: PLC0415 -- keep this module import-light

    await calibration.record_outcome_signal(
        session, tenant_id=tenant_id, job_id=job_id, link_id=link_id, status=status, at=at,
        actor_user_id=actor_user_id,
    )


async def _complete_interview(
    session: AsyncSession, *, tenant_id: uuid.UUID, job_id: uuid.UUID, link_id: uuid.UUID, at: datetime
) -> None:
    """The earliest booked round is the one that took place; its feedback is now due."""
    interview = (
        await session.execute(
            text(
                "UPDATE interviews SET status = 'completed', completed_at = :at WHERE id = ("
                "SELECT id FROM interviews WHERE job_candidate_link_id = :lid AND status = 'scheduled' "
                "ORDER BY stage_number NULLS LAST, scheduled_at, id LIMIT 1) RETURNING id, interviewer_id"
            ),
            {"at": at, "lid": str(link_id)},
        )
    ).first()
    await _open(
        session, tenant_id=tenant_id, job_id=job_id, waiting=[(link_id, (FEEDBACK, "interview_manager"))], at=at,
        interview_id=interview[0] if interview else None, interviewer_id=interview[1] if interview else None,
    )


async def on_feedback(session: AsyncSession, *, link_id: uuid.UUID, user_id: uuid.UUID) -> None:
    """A team member saved their review: the feedback they owed, or that nobody
    was assigned to, is submitted."""
    await session.execute(
        text(
            "UPDATE workflow_actions SET ended_at = GREATEST(now(), started_at), outcome = 'completed', ended_by = :uid "
            "WHERE job_candidate_link_id = :lid AND ended_at IS NULL AND action_type = :type "
            "AND (owner_user_id IS NULL OR owner_user_id = :uid)"
        ),
        {"uid": str(user_id), "lid": str(link_id), "type": FEEDBACK},
    )


async def on_assessment_decision(session: AsyncSession, *, link_id: uuid.UUID, user_id: uuid.UUID) -> None:
    """The hiring manager recorded a decision on the V-HINT Analysis."""
    await _finish(
        session, link_id=link_id, outcome="completed", at=datetime.now(timezone.utc), actor_user_id=user_id,
        types=["assessment_review"],
    )


async def on_application_archived(session: AsyncSession, link_id: uuid.UUID, *, user_id: uuid.UUID) -> None:
    await _finish(
        session, link_id=link_id, outcome="cancelled", at=datetime.now(timezone.utc), actor_user_id=user_id,
        types=[*_STAGE_TYPES, FEEDBACK],
    )


async def on_restored(
    session: AsyncSession, *, job_id: uuid.UUID, link_id: uuid.UUID | None = None
) -> None:
    """An application, or a whole job, came back: what it waits for starts again now."""
    rows = (
        await session.execute(
            text(
                "SELECT id, tenant_id, status FROM job_candidate_links WHERE job_id = :jid AND archived_at IS NULL "
                "AND status = ANY(:stages) AND (CAST(:lid AS uuid) IS NULL OR id = CAST(:lid AS uuid))"
            ),
            {"jid": str(job_id), "stages": list(STAGE_ACTIONS), "lid": _id(link_id)},
        )
    ).mappings().all()
    if rows:
        await _open(
            session, tenant_id=rows[0]["tenant_id"], job_id=job_id,
            waiting=[(row["id"], STAGE_ACTIONS[row["status"]]) for row in rows], at=datetime.now(timezone.utc),
        )


async def on_job_stopped(
    session: AsyncSession, job_id: uuid.UUID, cause: str, *, actor_user_id: uuid.UUID | None = None
) -> None:
    """The job closed or was archived: open positions close, and nobody is waited for."""
    await requisitions.stop(session, job_id, cause, actor_user_id=actor_user_id)
    await session.execute(
        text(
            "UPDATE workflow_actions SET ended_at = GREATEST(now(), started_at), outcome = 'cancelled', "
            "ended_by = :uid WHERE job_id = :jid AND ended_at IS NULL"
        ),
        {"jid": str(job_id), "uid": _id(actor_user_id)},
    )


# ── Offers and outcomes a person records ─────────────────────────────────────


async def record_offer_event(
    session: AsyncSession, *, tenant_id: uuid.UUID, link_id: uuid.UUID, event: str, on: date,
    reason: str | None, actor_user_id: uuid.UUID,
) -> Any:
    """Accepted, declined, withdrawn or joined. Joined is the pipeline's own move,
    dated with the day the person started; its result is returned."""
    from app.services import hiring_pipeline  # noqa: PLC0415 -- it calls this module

    config = await hr_config.load(session, tenant_id)
    if on > config.conventions.today():
        raise OfferRefused("The date cannot be in the future.")
    offer = (
        await session.execute(
            text("SELECT * FROM application_offers WHERE job_candidate_link_id = :lid FOR UPDATE"),
            {"lid": str(link_id)},
        )
    ).mappings().first()
    if offer is None or offer["sent_at"] is None:
        raise OfferRefused("No offer has been sent for this application.")
    if offer["joined_on"] is not None:
        raise OfferRefused("This candidate has already joined.")
    if on < config.conventions.day(offer["sent_at"]):
        raise OfferRefused("The date is before the offer was sent.")
    if event == "joined":
        return await hiring_pipeline.apply_transition(
            session, link_id=link_id, tenant_id=tenant_id, target=hiring_pipeline.JOINED,
            actor_user_id=actor_user_id, remarks=reason, effective_on=on,
        )
    # A person may accept after declining, and may withdraw after accepting: the
    # last ending is the one in force, and the audit log keeps every step.
    columns = {
        "accepted": "accepted_on = :on, declined_on = NULL, withdrawn_on = NULL",
        "declined": "declined_on = :on, withdrawn_on = NULL",
        "withdrawn": "withdrawn_on = :on, declined_on = NULL",
    }[event]
    await session.execute(
        text(
            f"UPDATE application_offers SET {columns}, reason = :reason, updated_by = :uid, updated_at = now() "
            "WHERE id = :id"
        ),
        {"on": on, "reason": reason, "uid": str(actor_user_id), "id": str(offer["id"])},
    )
    return None


async def offer(session: AsyncSession, link_id: uuid.UUID) -> dict[str, Any]:
    """What is recorded about one application's offer and what followed."""
    row = (
        await session.execute(
            text(
                "SELECT o.sent_at, o.accepted_on, o.declined_on, o.withdrawn_on, o.joined_on, o.reason, "
                "p.exited_on, p.observed_on FROM application_offers o "
                "LEFT JOIN LATERAL (SELECT exited_on, observed_on FROM post_joining_outcomes "
                "WHERE job_candidate_link_id = o.job_candidate_link_id ORDER BY created_at DESC, id LIMIT 1) p ON true "
                "WHERE o.job_candidate_link_id = :lid"
            ),
            {"lid": str(link_id)},
        )
    ).mappings().one()
    return {"link_id": link_id, **row}


async def record_outcome(
    session: AsyncSession, *, tenant_id: uuid.UUID, link_id: uuid.UUID, exited_on: date | None, source: str,
    note: str | None, actor_user_id: uuid.UUID,
) -> None:
    """Whether a joiner has left. No exit date means HR confirms they are still employed today."""
    today = (await hr_config.load(session, tenant_id)).conventions.today()
    offer = (
        await session.execute(
            text("SELECT job_id, joined_on FROM application_offers WHERE job_candidate_link_id = :lid"),
            {"lid": str(link_id)},
        )
    ).mappings().first()
    if offer is None or offer["joined_on"] is None:
        raise OfferRefused("This candidate has not joined.")
    if exited_on is not None and not offer["joined_on"] <= exited_on <= today:
        raise OfferRefused("The exit date must be between the joining date and today.")
    await session.execute(
        text(
            "INSERT INTO post_joining_outcomes "
            "(tenant_id, job_id, job_candidate_link_id, exited_on, observed_on, source, note, recorded_by) "
            "VALUES (:tid, :jid, :lid, :exited, :today, :source, :note, :uid)"
        ),
        {"tid": str(tenant_id), "jid": str(offer["job_id"]), "lid": str(link_id), "exited": exited_on,
         "today": today, "source": source, "note": note, "uid": str(actor_user_id)},
    )
