"""The hiring pipeline (spec §3.3 / §4, extended by workflow Gate 5).

    sourced                    (recruiter uploaded a resume to the databank)
      -> applied
      -> assessment_invited      (recruiter selects candidates)
      -> assessment_in_progress  (candidate opens the assessment)
      -> assessment_completed    (candidate finishes; PPI report generated)
      -> shortlisted | rejected  (recruiter reads the report)
      -> interview_scheduled -> interview_completed
      -> offer_extended -> joined

WHY TRANSITIONS ARE VALIDATED
-----------------------------
Each stage carries a promise. `assessment_completed` means a report exists;
`shortlisted` means a person read one. Letting an application jump from
`applied` straight to `offer_extended` would produce a candidate holding an
offer with no assessment behind it, and — because emails fire on transition —
would send them copy that references an assessment they never took. The legal
map below is what stops that.

`rejected` and `hold` are reachable from anywhere before a terminal state: a
recruiter can always stop a process, at any point, for reasons the system does
not model.

SOURCED IS NOT APPLIED, AND THAT DISTINCTION IS THE WHOLE POINT
----------------------------------------------------------------
A databank upload puts a resume the recruiter already had into a job. It does
NOT mean the person knows the role exists, wants it, or has answered a single
question about their notice period or their expected compensation. Writing that
row as `applied` -- which is what this product did until Gate 5 -- makes a
recruiter's own filing cabinet indistinguishable from an inbound application,
and every count, every funnel and every "applicants" figure downstream inherits
the lie.

So `sourced` is the first stage. Its forward edges are `applied` (the person
applies in the portal) and `assessment_invited` (the company sends the one
assessment email, build document 2026-12-27 section 10). `shortlisted` is not
one of them: a sourced candidate cannot be decided on, because nobody is
decided on without a finished V-HINT Analysis (`decision_refusal`).

TWO WRITES, ONE TRUTH
---------------------
`pipeline_status` is the append-only history and remains authoritative;
`job_candidate_links.status` is a denormalised mirror so the candidate table
can sort and filter without a correlated subquery per row. `apply_transition`
writes both in one transaction — they cannot drift because nothing else writes
either one.

A THIRD WRITE: THE CANDIDATE'S FEED
-------------------------------------
`candidate_updates` is written here too, for the same reason the mirror is: a
stage change is the event, and recording it anywhere other than where the
change happens means one of the six callers will eventually forget. The feed
row is a plain INSERT of fixed copy with no external dependency, so it belongs
beside the other two writes.

The EMAIL is still not sent here, and that distinction is the point of the
paragraph above: an email needs drafting, a provider, recruiter review and a
dispatch, and every one of those is a reason for the transition to fail
over something that is not the transition. A feed row has none of them. It is
also the surface that exists BECAUSE the email may not arrive, so making it
depend on the same machinery would defeat it.
"""
from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import date, datetime, timezone
from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.services import bgv_workflow

SOURCED = "sourced"
APPLIED = "applied"
ASSESSMENT_INVITED = "assessment_invited"
ASSESSMENT_IN_PROGRESS = "assessment_in_progress"
ASSESSMENT_COMPLETED = "assessment_completed"
SHORTLISTED = "shortlisted"
REJECTED = "rejected"
INTERVIEW_SCHEDULED = "interview_scheduled"
INTERVIEW_COMPLETED = "interview_completed"
OFFER_EXTENDED = "offer_extended"
JOINED = "joined"
HOLD = "hold"

#: Legacy synonym retained so historic rows stay readable. Normalised on read.
OFFERED = "offered"

#: The stages that ARE a selection. Both, because `offered` is a legacy synonym
#: that historic rows still carry and a gate that knew only the canonical name
#: would be a gate with a documented way around it.
OFFER_STAGES: frozenset[str] = frozenset({OFFER_EXTENDED, OFFERED})

#: Display order — the pipeline view groups candidates by this sequence.
PIPELINE_ORDER: tuple[str, ...] = (
    SOURCED,
    APPLIED,
    ASSESSMENT_INVITED,
    ASSESSMENT_IN_PROGRESS,
    ASSESSMENT_COMPLETED,
    SHORTLISTED,
    INTERVIEW_SCHEDULED,
    INTERVIEW_COMPLETED,
    OFFER_EXTENDED,
    JOINED,
    HOLD,
    REJECTED,
)

ALL_STATUSES: frozenset[str] = frozenset(PIPELINE_ORDER) | {OFFERED}

#: Nothing moves out of these.
TERMINAL: frozenset[str] = frozenset({REJECTED, JOINED})

#: Reachable from any non-terminal stage — a recruiter can always stop or
#: pause a process for reasons this model does not capture.
ALWAYS_AVAILABLE: frozenset[str] = frozenset({REJECTED, HOLD})

#: The forward path. `hold` returns to the stage it paused, so it is handled
#: separately rather than given outward edges here.
_FORWARD: dict[str, frozenset[str]] = {
    # Applying, or the assessment email (build document 2026-12-27, section
    # 10: Send assessments goes to every candidate not yet invited, best AI
    # Match first, databank candidates included). `shortlisted` stays
    # unreachable from here: nobody is decided on without a V-HINT Analysis.
    SOURCED: frozenset({APPLIED, ASSESSMENT_INVITED}),
    APPLIED: frozenset({ASSESSMENT_INVITED, SHORTLISTED}),
    ASSESSMENT_INVITED: frozenset({ASSESSMENT_IN_PROGRESS, ASSESSMENT_COMPLETED}),
    ASSESSMENT_IN_PROGRESS: frozenset({ASSESSMENT_COMPLETED}),
    ASSESSMENT_COMPLETED: frozenset({SHORTLISTED}),
    SHORTLISTED: frozenset({INTERVIEW_SCHEDULED, OFFER_EXTENDED}),
    INTERVIEW_SCHEDULED: frozenset({INTERVIEW_COMPLETED}),
    INTERVIEW_COMPLETED: frozenset({OFFER_EXTENDED, INTERVIEW_SCHEDULED}),
    OFFER_EXTENDED: frozenset({JOINED}),
    JOINED: frozenset(),
    REJECTED: frozenset(),
    # A candidate on hold can be shortlisted later (section 10's Action).
    HOLD: frozenset({SHORTLISTED}),
}
# `applied -> shortlisted` is deliberately legal: the spec's own permission
# matrix keeps `shortlist_reject_hold` available on an application that was
# never assessed, and a recruiter who recognises a candidate from a referral
# should not be forced through an assessment to move them forward.
#
# There is deliberately NO `interview_scheduled -> interview_scheduled` edge.
# Multiple rounds ARE supported, but booking round two does not change the
# status — it is already `interview_scheduled`. Each round creates its own
# `interviews` row, and api/pipeline.schedule_interview guards its transition
# with `can_transition`, so the no-op is skipped rather than raising. Modelling
# it as a self-loop would put a duplicate row in the status history for a stage
# the application never actually re-entered.

#: Human-readable stage, shown to the candidate beside the machine value.
STAGE_LABELS: dict[str, str] = {
    SOURCED: "Sourced, not yet applied",
    APPLIED: "Application received",
    ASSESSMENT_INVITED: "Assessment invitation sent",
    ASSESSMENT_IN_PROGRESS: "Assessment in progress",
    ASSESSMENT_COMPLETED: "Assessment complete, under review",
    SHORTLISTED: "Shortlisted",
    REJECTED: "Not proceeding",
    INTERVIEW_SCHEDULED: "Interview scheduled",
    INTERVIEW_COMPLETED: "Interview complete",
    OFFER_EXTENDED: "Offer extended",
    OFFERED: "Offer extended",
    JOINED: "Joined",
    HOLD: "On hold",
}

#: Which lifecycle email a transition sends, if any. `assessment_in_progress`
#: is a backend event the candidate caused themselves — mailing them about it
#: would be noise (spec §4.1 marks it "none, backend event only").
TRANSITION_EMAIL: dict[str, str | None] = {
    # Nothing is sent on ENTERING sourced. A resume landing in a recruiter's
    # databank is not an event the candidate caused or should be mailed about;
    # the invitation is a separate, deliberate act with its own route and its
    # own email type.
    SOURCED: None,
    APPLIED: "application_confirmation",
    ASSESSMENT_INVITED: "assessment_invitation",
    # The candidate caused this one themselves by opening the assessment.
    ASSESSMENT_IN_PROGRESS: None,
    ASSESSMENT_COMPLETED: "assessment_complete",
    SHORTLISTED: "shortlist",
    REJECTED: "rejected",
    HOLD: "hold",
    INTERVIEW_SCHEDULED: "interview_scheduled",
    INTERVIEW_COMPLETED: "interview_completed",
    OFFER_EXTENDED: "offer_extended",
    JOINED: "joined",
}


def transition_capability(target: str | None) -> str:
    """What moving a candidate to `target` takes. Shortlisting, holding and
    rejecting are the decision on a profile; every other move is the pipeline's."""
    from app.services import capabilities as caps  # noqa: PLC0415

    if normalize(target) in {SHORTLISTED, HOLD, REJECTED}:
        return caps.DECIDE_PROFILE
    return caps.UPDATE_PIPELINE_STATUS


class InvalidTransition(ValueError):
    """Raised when a status change would break the pipeline's promises."""


def normalize(status: str | None) -> str:
    """Collapse the legacy `offered` synonym; unknown/None reads as applied."""
    if not status:
        return APPLIED
    if status == OFFERED:
        return OFFER_EXTENDED
    return status


def allowed_transitions(current: str | None) -> frozenset[str]:
    """Every status reachable from `current`.

    Pure; unit-tested directly. A terminal status returns an empty set — the
    UI reads this to decide which action buttons to render at all, so a wrong
    answer here shows a button that then 409s.
    """
    now = normalize(current)
    if now in TERMINAL:
        return frozenset()
    forward = _FORWARD.get(now, frozenset())
    return frozenset(forward | ALWAYS_AVAILABLE) - {now}


def can_transition(current: str | None, target: str) -> bool:
    return target in allowed_transitions(current)


# ── Manual transitions: what the "Move to" dropdown may offer ────────────────
#
# ASSUMPTION (2026-07-28, claude.md §8). The client asked for "Shortlisted" to
# be removed from the Decision dropdown on the job detail page. `shortlisted`
# is NOT a cosmetic stage: it is the only route into `interview_scheduled` and
# `offer_extended`, it is written by api/candidates.decide_profile, it has a
# lifecycle email of its own, and historic applications sit in it. Deleting it
# from the FSM would strand every one of those and break the forward path.
#
# So the stage STAYS in the FSM and stays reachable by the system, and only its
# OFFER as a manual target is withdrawn. Scheduling an interview still moves an
# application through it (api/pipeline.schedule_interview guards with
# can_transition), and `assert_transition` still accepts it, so nothing that
# already works stops working. What changes is exactly what the client asked
# for: the recruiter is no longer shown it as a thing to pick.
#
# The API now returns the allowed manual set (GET /pipeline/applications/{id}
# /transitions and every candidate row), so this rule lives in one place and
# the UI never hardcodes a stage list of its own.
#
# `assessment_in_progress` is withdrawn too (Vivekium release, stage 2
# integration, from PLAN-p3 WP1). It promises that the candidate has OPENED
# the assessment, and it has a system writer that keeps that promise: the
# start routes move the application when the session begins. A hand move to
# it claimed a started session that did not exist. `api/pipeline.change_status`
# refuses it as a target, not only the dropdown. `assessment_completed` went
# the same way in Phase 5 (WP5-D): it promises that a V-HINT Analysis exists, and
# the report's one writer (`assessment_pipeline.persistence.
# mark_assessment_completed`) moves the application in the same transaction
# as the insert. A hand move claimed a report that did not exist.
#
# `shortlisted` is offered again (build document 2026-12-27, section 10):
# Shortlist is the first of the three decisions on the Candidates list.
MANUAL_TRANSITION_EXCLUDED: frozenset[str] = frozenset(
    {ASSESSMENT_IN_PROGRESS, ASSESSMENT_COMPLETED}
)

#: Targets `api/pipeline.change_status` refuses outright, because a system
#: writer owns them and a hand move would claim an event that did not happen.
SYSTEM_ONLY_TARGETS: frozenset[str] = frozenset(
    {ASSESSMENT_IN_PROGRESS, ASSESSMENT_COMPLETED}
)

#: The sentence a refused hand move to a system-only target answers with.
SYSTEM_ONLY_REFUSAL = (
    "An application moves to Assessment in progress when the candidate opens "
    "the assessment, and to Assessment completed when its V-HINT Analysis is "
    "written. Neither can be set by hand."
)


def manual_transitions(current: str | None) -> frozenset[str]:
    """The subset of `allowed_transitions` a recruiter may choose by hand."""
    return allowed_transitions(current) - MANUAL_TRANSITION_EXCLUDED


def transition_options(current: str | None) -> list[dict[str, str]]:
    """The "Move to" dropdown: allowed manual targets with human labels.

    Ordered by PIPELINE_ORDER so the list reads forward through the funnel and
    does not reshuffle itself between two applications.
    """
    available = manual_transitions(current)
    return [
        {"status": stage, "label": STAGE_LABELS.get(stage, stage)}
        for stage in PIPELINE_ORDER
        if stage in available
    ]


def assert_transition(current: str | None, target: str) -> str:
    """Validate a transition, returning the normalised target."""
    if target not in ALL_STATUSES:
        raise InvalidTransition(
            f"unknown status {target!r}; expected one of {sorted(PIPELINE_ORDER)}"
        )
    target = normalize(target)
    current_normalised = normalize(current)
    if target == current_normalised:
        raise InvalidTransition(f"application is already {target!r}")
    if not can_transition(current, target):
        if current_normalised in TERMINAL:
            raise InvalidTransition(
                f"this application is {current_normalised!r} and cannot be reopened"
            )
        raise InvalidTransition(
            f"cannot move an application from {current_normalised!r} to {target!r}; "
            f"available: {sorted(allowed_transitions(current))}"
        )
    return target


# ── Decisions on the Candidates list (build document 2026-12-27, section 10) ─
#
# Shortlist, Hold and Not shortlisted are taken on a candidate with a finished
# V-HINT Analysis, and on nobody else: an unfinished candidate cannot be acted
# on. After Shortlist the same control offers Interview, Offer and Joined.
# Not shortlisted needs one reason, saved on the history row with the date and
# the person (`pipeline_status.reason`, the text for Other in `remarks`). The
# reason is the company's: no email, feed row or candidate screen reads it.

#: The three decisions, each needing a finished V-HINT Analysis.
DECISION_TARGETS: frozenset[str] = frozenset({SHORTLISTED, HOLD, REJECTED})

#: The decision words the company reads, by stage.
DECISION_LABELS: dict[str, str] = {
    SHORTLISTED: "Shortlisted",
    HOLD: "On hold",
    REJECTED: "Not shortlisted",
    INTERVIEW_SCHEDULED: "Interview",
    INTERVIEW_COMPLETED: "Interview done",
    OFFER_EXTENDED: "Offer",
    OFFERED: "Offer",
    JOINED: "Joined",
}

#: What each move is called on the Action control, in this order.
DECISION_ACTIONS: dict[str, str] = {
    SHORTLISTED: "Shortlist",
    INTERVIEW_SCHEDULED: "Interview",
    INTERVIEW_COMPLETED: "Interview done",
    OFFER_EXTENDED: "Offer",
    JOINED: "Joined",
    HOLD: "Hold",
    REJECTED: "Not shortlisted",
}

REASON_OTHER = "other"

#: Not shortlisted: one reason, from this list (owner copy, section 10).
NOT_SHORTLISTED_REASONS: dict[str, str] = {
    "must_have_not_proven": "Must-have not proven",
    "overall_not_suitable": "Overall grade not suitable for this job",
    "compensation_not_matching": "Compensation not matching",
    "joining_date_not_suitable": "Joining date not suitable",
    "another_candidate_selected": "Another candidate selected",
    "candidate_withdrew": "Candidate withdrew",
    REASON_OTHER: "Other",
}

UNFINISHED_REFUSAL = (
    "This candidate has no finished V-HINT Analysis yet, so no decision can be "
    "recorded."
)
REASON_REFUSAL = "Choose one reason for Not shortlisted."
OTHER_REFUSAL = "Write the reason in the box for Other."


def decision_options(current: str | None) -> list[dict[str, str]]:
    """The moves the Action control offers from `current`, with their words."""
    available = manual_transitions(current)
    return [
        {"status": stage, "label": label}
        for stage, label in DECISION_ACTIONS.items()
        if stage in available
    ]


def not_shortlisted_reason(reason: str | None, other: str | None) -> tuple[str, str | None]:
    """The (code, remarks) a Not shortlisted decision is saved with.

    Raises InvalidTransition with the sentence to show when the reason is
    missing, unknown, or Other without its text."""
    if reason not in NOT_SHORTLISTED_REASONS:
        raise InvalidTransition(REASON_REFUSAL)
    text_other = (other or "").strip()
    if reason == REASON_OTHER:
        if not text_other:
            raise InvalidTransition(OTHER_REFUSAL)
        return reason, text_other[:500]
    return reason, None


async def decision_refusal(session: AsyncSession, link_id: uuid.UUID, target: str) -> str | None:
    """Why `target` cannot be decided on this application, or None.

    Only the three decisions are checked; the moves after Shortlist are
    reachable only from a decided application anyway."""
    if normalize(target) not in DECISION_TARGETS:
        return None
    from app.services.vhint import reading  # noqa: PLC0415 -- reading imports the report stack

    if link_id in (await reading.standing(session, [link_id])).opens:
        return None
    return UNFINISHED_REFUSAL


@dataclass
class TransitionResult:
    link_id: uuid.UUID
    previous: str
    status: str
    stage_label: str
    email_type: str | None
    changed_at: datetime


async def apply_transition(
    session: AsyncSession,
    *,
    link_id: uuid.UUID,
    tenant_id: uuid.UUID,
    target: str,
    actor_user_id: uuid.UUID | None = None,
    remarks: str | None = None,
    reason: str | None = None,
    now: datetime | None = None,
    effective_on: date | None = None,
) -> TransitionResult:
    """Move one application to `target`, writing history and mirror together.

    Raises InvalidTransition for an illegal move, and LookupError if the link
    does not belong to this tenant — checked explicitly as defense in depth
    even though RLS is the real boundary (claude.md rule 1).

    `effective_on` is the day a joiner actually started, when a person states it;
    the move itself is always stamped `now`. `reason` is a Not shortlisted
    reason code (`not_shortlisted_reason`), saved on the history row.

    This does NOT send the email. It returns the type to send, and the caller
    (which owns drafting, recruiter review and the dispatch) decides —
    keeping this service free of I/O beyond its own two writes.
    """
    now = now or datetime.now(timezone.utc)
    row = (
        await session.execute(
            text(
                "SELECT l.id, l.tenant_id, l.status, l.job_id, l.candidate_id, "
                "j.correlation_id "
                "FROM job_candidate_links l "
                "LEFT JOIN jobs j ON j.id = l.job_id "
                # The row lock makes two moves on one application take turns:
                # the second reads the first's committed status, so a terminal
                # state cannot be overwritten by a stale read.
                "WHERE l.id = :lid FOR UPDATE OF l"
            ),
            {"lid": str(link_id)},
        )
    ).mappings().first()
    if row is None or str(row["tenant_id"]) != str(tenant_id):
        raise LookupError("Application not found")

    previous = normalize(row["status"])
    status = assert_transition(previous, target)

    # ── THE BACKGROUND-VERIFICATION GATE ─────────────────────────────────────
    #
    # Here, and not in a route, for the reason the Updates feed row is written
    # here: this function has six callers and a rule enforced at one of them is
    # a rule the other five do not have. A recruiter can reach an offer from
    # the pipeline board, the dashboard, the job page and the portal, and every
    # one of those paths arrives at this line.
    #
    # BEFORE ANY WRITE. A refusal that had already moved the status would have
    # blocked the email while recording the promotion, which is the worst of
    # both: the candidate reads as offered and never hears from anyone.
    #
    # Only the offer stages. Rejection is deliberately NOT gated: refusing to
    # let a recruiter reject somebody until their previous employers have
    # replied would hold a candidacy open for a decision that has been made,
    # and BGV exists to check a hire, not to prolong one.
    if status in OFFER_STAGES:
        blocked = await bgv_workflow.offer_blocked(
            session,
            tenant_id=tenant_id,
            candidate_id=uuid.UUID(str(row["candidate_id"])),
            link_id=link_id,
        )
        if blocked is not None:
            raise bgv_workflow.BGVIncomplete(
                blocked,
                await bgv_workflow.candidate_status(
                    session,
                    tenant_id=tenant_id,
                    candidate_id=uuid.UUID(str(row["candidate_id"])),
                    link_id=link_id,
                ),
            )
        # The company may also ask for an approved hiring decision first.
        from app.services import hiring_approvals  # noqa: PLC0415 -- reaches rbac

        refusal = await hiring_approvals.offer_refusal(
            session, tenant_id=tenant_id, job_id=row["job_id"], link_id=link_id
        )
        if refusal is not None:
            raise InvalidTransition(refusal)
    from app.services import intelligence_events  # noqa: PLC0415 -- it calls this module

    if status == JOINED:
        contradiction = await intelligence_events.join_blocked(session, link_id)
        if contradiction is not None:
            raise InvalidTransition(contradiction)
    label = STAGE_LABELS.get(status, status.replace("_", " ").title())

    await session.execute(
        text(
            "UPDATE job_candidate_links "
            "SET status = :status, status_updated_at = :at, current_stage = :label "
            "WHERE id = :lid"
        ),
        {"status": status, "at": now, "label": label, "lid": str(link_id)},
    )
    # The append-only history. Written second so a failure leaves the mirror
    # ahead rather than the history ahead — a missing history row is
    # recoverable from the mirror, the reverse is not.
    await session.execute(
        text(
            "INSERT INTO pipeline_status "
            "(id, tenant_id, job_candidate_link_id, status, remarks, reason, set_by, at) "
            "VALUES (gen_random_uuid(), :tid, :lid, :status, :remarks, :reason, :actor, :at)"
        ),
        {
            "tid": str(tenant_id), "lid": str(link_id), "status": status,
            "remarks": remarks, "reason": reason,
            "actor": str(actor_user_id) if actor_user_id else None,
            "at": now,
        },
    )
    await _record_candidate_update(session, link_id=link_id, status=status)
    # The intelligence layer's facts for this stage: the offer, the position
    # filled, the interview completed and the next required action.
    await intelligence_events.on_transition(
        session, tenant_id=tenant_id, job_id=row["job_id"], link_id=link_id, status=status,
        at=now, actor_user_id=actor_user_id, effective_on=effective_on,
    )
    # ── THE SECOND SHORTLIST TRIGGER ─────────────────────────────────────────
    #
    # The specification's event map, wiring 2: "Shortlisting fires two parallel
    # triggers: assessment start AND the BGV email. Neither waits for the
    # other." Here for the same reason the gate above and the feed row are
    # here: six callers reach this function, and a trigger wired into one route
    # is a trigger the other five do not have.
    #
    # AFTER the writes, never before. A verification opened against a stage
    # change that then failed would email a previous employer about a shortlist
    # that did not happen.
    #
    # `on_shortlist` NEVER RAISES and runs each employer inside its own
    # savepoint, so a BGV failure cannot fail the move and cannot poison this
    # transaction; a fresher falls out of its first branch and nothing is sent.
    if status == SHORTLISTED:
        from app.services import bgv_autostart  # noqa: PLC0415 -- cyclic at module scope

        await bgv_autostart.on_shortlist(
            session,
            tenant_id=tenant_id,
            candidate_id=uuid.UUID(str(row["candidate_id"])),
            link_id=link_id,
            job_id=uuid.UUID(str(row["job_id"])) if row["job_id"] else None,
            actor_user_id=actor_user_id,
            now=now,
        )
    # A FOURTH write, and the same chokepoint argument as the feed row above:
    # a stage that IS a section 5.1 lifecycle milestone (interview completed,
    # offer extended, joined) emits its telemetry event here so none of the
    # six callers can forget. `emit` never raises into this transaction
    # (2026-09-05 Talent Intelligence spec, section 5.1).
    from app.services import telemetry_events  # noqa: PLC0415 -- keep import-light

    milestone = telemetry_events.STAGE_MILESTONE_EVENTS.get(status)
    if milestone is not None:
        await telemetry_events.emit(
            session,
            tenant_id=tenant_id,
            event_code=milestone,
            job_id=uuid.UUID(str(row["job_id"])) if row["job_id"] else None,
            candidate_id=(
                uuid.UUID(str(row["candidate_id"])) if row["candidate_id"] else None
            ),
            job_candidate_link_id=link_id,
            actor_user_id=actor_user_id,
            correlation_id=row["correlation_id"],
            payload={"stage": status, "from_status": previous},
            occurred_at=now,
        )
    return TransitionResult(
        link_id=link_id,
        previous=previous,
        status=status,
        stage_label=label,
        email_type=TRANSITION_EMAIL.get(status),
        changed_at=now,
    )


async def start_sourced(
    session: AsyncSession,
    link: Any,
    *,
    actor_user_id: uuid.UUID | None = None,
    remarks: str | None = None,
    now: datetime | None = None,
) -> None:
    """Enter a link the recruitment team or AI Matching CREATED at `sourced`.

    The one way a non-applicant enters a job (audit Part 1 #5). Three callers
    make such a link: the databank bulk upload, the single recruiter upload and
    the matching run's databank discovery. Each used to set the mirror by hand
    or not at all, so a link the matcher minted read `applied` (the column
    default) and none of the three wrote the `pipeline_status` row the rest of
    this module treats as authoritative. Here, the same two writes
    `apply_transition` makes, for the one stage that is ENTERED rather than
    reached: there is no previous status, so there is no transition to assert.

    CREATION ONLY. `link` must be new in this session (transient or pending):
    a link that already exists has a stage, and moving it is a transition,
    which is `apply_transition`'s job and has its own rules. The caller's
    transaction commits both writes; nothing is committed here.

    No Updates feed row, deliberately: `sourced` is not an event the candidate
    caused (the 2026-09-04 rule), and `candidate_updates.for_stage` has no
    entry for it.
    """
    from sqlalchemy import inspect as sa_inspect  # noqa: PLC0415

    state = sa_inspect(link)
    if not (state.transient or state.pending):
        raise ValueError(
            f"link {getattr(link, 'id', None)} already exists: start_sourced "
            "only enters a link being created; move an existing one with "
            "apply_transition"
        )
    now = now or datetime.now(timezone.utc)
    link.status = SOURCED
    link.status_updated_at = now
    link.current_stage = STAGE_LABELS[SOURCED]
    session.add(link)
    await session.flush()
    await session.execute(
        text(
            "INSERT INTO pipeline_status "
            "(id, tenant_id, job_candidate_link_id, status, remarks, set_by, at) "
            "VALUES (gen_random_uuid(), :tid, :lid, :status, :remarks, :actor, :at)"
        ),
        {
            "tid": str(link.tenant_id),
            "lid": str(link.id),
            "status": SOURCED,
            "remarks": remarks,
            "actor": str(actor_user_id) if actor_user_id else None,
            "at": now,
        },
    )


async def _record_candidate_update(
    session: AsyncSession, *, link_id: uuid.UUID, status: str
) -> None:
    """Write this stage change into the candidate's Updates feed.

    Reads the names the copy needs in ONE query rather than asking the caller
    for them: a caller that has to supply the job title is a caller that can
    supply the wrong one, and two of the six pass through workers that hold
    neither the job nor the tenant.

    A stage with no feed entry (`sourced`) returns early. A link whose row has
    vanished under us returns early too rather than raising -- the status write
    above has already succeeded, and failing the transaction over the
    notification would undo a real change for a cosmetic reason.
    """
    from app.services import candidate_updates  # noqa: PLC0415 -- cyclic at module scope

    kind = candidate_updates.for_stage(status)
    if kind is None:
        return
    row = (
        await session.execute(
            text(
                "SELECT l.candidate_id, l.tenant_id, l.job_id, j.title, t.name "
                "FROM job_candidate_links l "
                "JOIN jobs j ON j.id = l.job_id "
                "LEFT JOIN tenants t ON t.id = l.tenant_id "
                "WHERE l.id = :lid"
            ),
            {"lid": str(link_id)},
        )
    ).first()
    if row is None:
        return
    candidate_id, tenant_id, job_id, job_title, company_name = row
    await candidate_updates.record(
        session,
        kind=kind,
        candidate_id=uuid.UUID(str(candidate_id)),
        tenant_id=uuid.UUID(str(tenant_id)) if tenant_id else None,
        job_id=uuid.UUID(str(job_id)) if job_id else None,
        link_id=link_id,
        job_title=job_title,
        company_name=company_name,
        emailed=TRANSITION_EMAIL.get(status) is not None,
    )


async def timelines(
    session: AsyncSession, link_ids: list[uuid.UUID]
) -> dict[str, list[dict[str, Any]]]:
    """Timelines for MANY applications in one query, keyed by link id as str.

    The batch counterpart of `timeline` below. The candidate's applications list
    renders a timeline per row, and calling the single-link version in a loop
    made that page cost one query per application on top of everything else it
    already fetched. Same SQL, same shape, one round trip.
    """
    if not link_ids:
        return {}
    rows = (
        await session.execute(
            text(
                "SELECT job_candidate_link_id, status, remarks, at "
                "FROM pipeline_status "
                "WHERE job_candidate_link_id = ANY(:lids) "
                "ORDER BY job_candidate_link_id, at, id"
            ),
            {"lids": [str(value) for value in link_ids]},
        )
    ).mappings().all()
    grouped: dict[str, list[dict[str, Any]]] = {str(value): [] for value in link_ids}
    for row in rows:
        status = normalize(row["status"])
        grouped[str(row["job_candidate_link_id"])].append(
            {"status": status, "label": STAGE_LABELS.get(status, status), "at": row["at"]}
        )
    return grouped


async def timeline(session: AsyncSession, link_id: uuid.UUID) -> list[dict[str, Any]]:
    """The candidate-visible status history, oldest first.

    Read from `pipeline_status` rather than the mirror so the candidate sees
    the whole journey, not just where they are now.
    """
    rows = (
        await session.execute(
            text(
                "SELECT status, remarks, at FROM pipeline_status "
                "WHERE job_candidate_link_id = :lid ORDER BY at, id"
            ),
            {"lid": str(link_id)},
        )
    ).mappings().all()
    return [
        {
            "status": normalize(row["status"]),
            "label": STAGE_LABELS.get(
                normalize(row["status"]), normalize(row["status"])
            ),
            # `remarks` can carry an internal note (a hold reason written for
            # colleagues), so it is NOT surfaced to the candidate here.
            "at": row["at"],
        }
        for row in rows
    ]


# ═══════════════════════════════════════════════════════════════════════════
# TWO "STAGE" CONCEPTS, TWO TYPES (spec-doc6 C11 / 8.2, RBAC 17)
# ═══════════════════════════════════════════════════════════════════════════
#
# A JOB moves through a lifecycle. A CANDIDATE'S APPLICATION moves through a
# pipeline. Both were called "stage" in conversation and neither had a type,
# and the failure that invites is not subtle: an application status written
# into a job column, or a job state offered in a candidate's "Move to"
# dropdown. RBAC 17 defines the first, the Dashboard Specification defines the
# second, and spec-doc6 C11 rules that they are different enums on different
# entities that never share a table.
#
# THE RECONCILIATION IS THREE-WAY, NOT TWO
# ----------------------------------------
# This module already had a validated ten-value pipeline, and it is the one
# production rows sit in. So there are three vocabularies:
#
#   1. RBAC 17's JOB lifecycle          6 states, on `jobs`
#   2. The Dashboard's CANDIDATE stages 6 coarse stages, presentation only
#   3. This module's PIPELINE_ORDER    10 stages + `offered`, on
#                                       `job_candidate_links.status` and
#                                       `pipeline_status`
#
# (2) and (3) describe the SAME entity at two resolutions, so (2) becomes a
# derived VIEW of (3) rather than a replacement: `DASHBOARD_STAGE` maps each
# stored status onto the coarse stage a dashboard column renders. Nothing is
# deleted. `shortlisted` in particular stays exactly where it is -- historic
# applications sit in it and it is still the only route into
# `interview_scheduled` (see MANUAL_TRANSITION_EXCLUDED above).
#
# (1) is a different entity entirely and gets its own type below.

from enum import Enum


class JobLifecycleState(str, Enum):
    """RBAC 17. The state of a JOB, on `jobs.lifecycle_state`.

    17 permits different internal names as long as the semantic states are
    preserved; the specification's own names are used verbatim, because a
    reader holding the specification should be able to grep for them.

    CLOSED_ARCHIVED collapses 17's "CLOSED / ARCHIVED", which the document
    draws as one terminal box. This product already archives a job with
    `jobs.archived_at` and closes one by the end of its 30-day posting window,
    so the two are recorded there and this is the single terminal state.

    SIX STATES, NOT EIGHT (Vivekium release). The two approval-chain states
    between DRAFT and FINALIZED are DELETED with the routes that wrote them:
    one of them had a single writer nobody called, the other had none at all.
    DRAFT goes to FINALIZED through Save Skills (`services/skills.save`), which
    is the record that the Hiring-Manager-controlled components exist.
    Migration 0119 tightens `ck_jobs_lifecycle_state` to exactly these values.
    """

    DRAFT = "DRAFT"
    FINALIZED = "FINALIZED"
    PUBLISHED = "PUBLISHED"
    CANDIDATE_APPLICATIONS = "CANDIDATE_APPLICATIONS"
    HIRING_PROCESS = "HIRING_PROCESS"
    CLOSED_ARCHIVED = "CLOSED_ARCHIVED"


#: 17's order, which is also the legal forward path.
JOB_LIFECYCLE_ORDER: tuple[JobLifecycleState, ...] = (
    JobLifecycleState.DRAFT,
    JobLifecycleState.FINALIZED,
    JobLifecycleState.PUBLISHED,
    JobLifecycleState.CANDIDATE_APPLICATIONS,
    JobLifecycleState.HIRING_PROCESS,
    JobLifecycleState.CLOSED_ARCHIVED,
)

#: States in which the role definition is still being drafted. RBAC 24***
#: limits the Recruiter's JD editing to exactly these, and 19 describes the
#: Hiring Manager working inside them. One state since the approval chain
#: went (Vivekium release); kept a SET so every reader stays unchanged.
DRAFTING_STATES: frozenset[str] = frozenset({JobLifecycleState.DRAFT.value})

#: FINALIZED and everything after it. 21 makes this the precondition for
#: publication and 22 makes it the point after which criteria stop being
#: silently mutable.
FINALIZED_OR_LATER: frozenset[str] = frozenset(
    {
        JobLifecycleState.FINALIZED.value,
        JobLifecycleState.PUBLISHED.value,
        JobLifecycleState.CANDIDATE_APPLICATIONS.value,
        JobLifecycleState.HIRING_PROCESS.value,
        JobLifecycleState.CLOSED_ARCHIVED.value,
    }
)

#: Forward edges. A lifecycle has no "always available" escape the way the
#: candidate pipeline does: a job is archived, which is CLOSED_ARCHIVED, and
#: that is reachable from anywhere.
_LIFECYCLE_FORWARD: dict[JobLifecycleState, frozenset[JobLifecycleState]] = {
    JobLifecycleState.DRAFT: frozenset({JobLifecycleState.FINALIZED}),
    JobLifecycleState.FINALIZED: frozenset({JobLifecycleState.PUBLISHED}),
    JobLifecycleState.PUBLISHED: frozenset({JobLifecycleState.CANDIDATE_APPLICATIONS}),
    JobLifecycleState.CANDIDATE_APPLICATIONS: frozenset(
        {JobLifecycleState.HIRING_PROCESS}
    ),
    JobLifecycleState.HIRING_PROCESS: frozenset({JobLifecycleState.CLOSED_ARCHIVED}),
    JobLifecycleState.CLOSED_ARCHIVED: frozenset(),
}


def lifecycle_allowed_transitions(
    current: JobLifecycleState | str | None,
) -> frozenset[JobLifecycleState]:
    """Every lifecycle state reachable from `current`.

    A job can be archived from any live state, which is how a client stops a
    requisition that is no longer needed. Nothing leaves CLOSED_ARCHIVED: 22
    requires a controlled revision mechanism rather than a reopen.
    """
    if current is None:
        state = JobLifecycleState.DRAFT
    else:
        state = (
            current
            if isinstance(current, JobLifecycleState)
            else JobLifecycleState(str(current))
        )
    if state is JobLifecycleState.CLOSED_ARCHIVED:
        return frozenset()
    return frozenset(
        _LIFECYCLE_FORWARD[state] | {JobLifecycleState.CLOSED_ARCHIVED}
    ) - {state}


class CandidatePipelineStage(str, Enum):
    """The Dashboard Specification's coarse candidate stage, column 8.

    A PRESENTATION type. The stored, authoritative value is still one of
    `PIPELINE_ORDER` on `job_candidate_links.status`, and this enum is
    derived from it by `dashboard_stage` below. Making it the stored value
    would throw away the distinction between "invited" and "in progress",
    which is the difference between chasing a candidate and waiting for one.
    """

    APPLIED = "Applied"
    SCREENING = "Screening"
    SHORTLISTED = "Shortlisted"
    INTERVIEW = "Interview"
    OFFER = "Offer"
    CLOSED = "Closed"


#: Stored pipeline status -> the dashboard stage that renders it. Every value
#: in ALL_STATUSES appears exactly once, asserted by
#: `tests/test_stage_enum_separation.py`, so a stage added to the FSM without
#: a dashboard home fails a test rather than rendering as blank.
DASHBOARD_STAGE: dict[str, CandidatePipelineStage] = {
    APPLIED: CandidatePipelineStage.APPLIED,
    ASSESSMENT_INVITED: CandidatePipelineStage.SCREENING,
    ASSESSMENT_IN_PROGRESS: CandidatePipelineStage.SCREENING,
    ASSESSMENT_COMPLETED: CandidatePipelineStage.SCREENING,
    SHORTLISTED: CandidatePipelineStage.SHORTLISTED,
    INTERVIEW_SCHEDULED: CandidatePipelineStage.INTERVIEW,
    INTERVIEW_COMPLETED: CandidatePipelineStage.INTERVIEW,
    OFFER_EXTENDED: CandidatePipelineStage.OFFER,
    OFFERED: CandidatePipelineStage.OFFER,
    JOINED: CandidatePipelineStage.CLOSED,
    REJECTED: CandidatePipelineStage.CLOSED,
    # `hold` is deliberately ABSENT, and forcing it into the enum was the
    # first attempt. It has no home: the Dashboard Specification treats hold
    # as an ACTION taken on a candidate rather than as a stage they occupy,
    # and the stored FSM agrees, because `hold` returns to whatever stage it
    # paused rather than carrying outward edges of its own (see _FORWARD).
    # Mapping it to Screening would claim the candidate had moved backwards;
    # mapping it to Closed would say the process had ended. `dashboard_stage`
    # returns None for it and the caller renders the pause as a modifier.
}

#: Statuses that are a MODIFIER on a stage rather than a stage. One entry,
#: named rather than left implicit, so the absence above reads as a decision.
#: Statuses with no coarse dashboard stage. `hold` is a pause on a stage rather
#: than a stage; `sourced` is BEFORE the funnel rather than at the start of it.
#:
#: Mapping `sourced` to Applied was the obvious first move and it undoes Gate 5
#: at the one surface that counts applicants: the Dashboard's funnel would then
#: report a recruiter's own filing cabinet as inbound applications, which is
#: exactly the confusion the stage exists to end. There is no fifth column to
#: put it in, and inventing one would be this file overruling the Dashboard
#: Specification, which is precedence rank 4 for that surface. None is the
#: honest answer: this person has not entered the funnel.
NO_DASHBOARD_STAGE: frozenset[str] = frozenset({HOLD, SOURCED})


def dashboard_stage(status: str | None) -> CandidatePipelineStage | None:
    """Coarse stage for a stored pipeline status.

    None for `hold`, which is a pause on a stage rather than a stage. Unknown
    reads as Applied: a dashboard that raised on one unexpected row is worse
    than one that shows that row at the start of the funnel.
    """
    normalised = normalize(status)
    if normalised in NO_DASHBOARD_STAGE:
        return None
    return DASHBOARD_STAGE.get(normalised, CandidatePipelineStage.APPLIED)


def is_on_hold(status: str | None) -> bool:
    """True only for a PAUSED application.

    `dashboard_stage` returns None for two different reasons -- paused, and not
    yet in the funnel -- and a caller reading `stage is None` as "on hold" would
    label a sourced candidate as paused at a stage they have never reached.
    That inference was correct while `hold` was the only member of
    NO_DASHBOARD_STAGE, which is precisely why it needs a named function now
    that it is not.
    """
    return normalize(status) == HOLD


def dashboard_stage_label(status: str | None) -> str:
    """What column 8 renders, for all three shapes of answer.

    One function so the two dashboard call sites cannot drift: they render the
    same column and had already written the same inference twice.
    """
    normalised = normalize(status)
    stage = dashboard_stage(normalised)
    if stage is not None:
        return stage.value
    if normalised == HOLD:
        return f"On hold, paused at {normalised.replace('_', ' ')}"
    # `sourced`, and anything else that is deliberately outside the funnel.
    return STAGE_LABELS.get(normalised, normalised.replace("_", " "))


#: The two vocabularies, for the separation test to compare. Kept as data so
#: the test asserts a property rather than restating a list somebody has to
#: keep in step by hand.
JOB_LIFECYCLE_VALUES: frozenset[str] = frozenset(
    state.value for state in JobLifecycleState
)
CANDIDATE_PIPELINE_VALUES: frozenset[str] = frozenset(ALL_STATUSES)


async def stage_counts(
    session: AsyncSession, job_ids: list[uuid.UUID]
) -> dict[uuid.UUID, dict[str, int]]:
    """People per pipeline stage, per job, every stage present at zero.

    ONE count for the job's pipeline strip and the company dashboard's stage
    table, so the two screens cannot disagree about how many people sit in a
    stage. Archived applications are not counted. The caller has already
    narrowed `job_ids` to the jobs it may see; the session's RLS is the
    tenant boundary underneath.
    """
    counts: dict[uuid.UUID, dict[str, int]] = {
        job_id: {stage: 0 for stage in PIPELINE_ORDER} for job_id in job_ids
    }
    if not job_ids:
        return counts
    rows = (
        await session.execute(
            text(
                "SELECT l.job_id, l.status::text AS status, count(*) AS n "
                "FROM job_candidate_links l "
                "WHERE l.job_id = ANY(:job_ids) AND l.archived_at IS NULL "
                "GROUP BY l.job_id, l.status"
            ),
            {"job_ids": list(job_ids)},
        )
    ).mappings().all()
    for row in rows:
        per_job = counts[row["job_id"]]
        stage = normalize(row["status"])
        per_job[stage] = per_job.get(stage, 0) + int(row["n"])
    return counts
