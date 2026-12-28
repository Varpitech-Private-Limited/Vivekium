"""One run at a time, across processes. The lock this codebase did not have.

A tree-wide search for `pg_advisory_lock`, `FOR UPDATE` and `with_for_update`
returned nothing before this module: every concurrency guarantee in the product
rested either on a UNIQUE constraint refusing the second write, or on nothing.

WHY AN IN-PROCESS GUARD CANNOT COVER THIS
-----------------------------------------
Every dispatch is its own queue message and its own worker instance, so two
dispatches for one application are two processes that share nothing but the
database.

WHAT A UNIQUE CONSTRAINT ALREADY BUYS, AND WHAT IT DOES NOT
-------------------------------------------------------------
`uq_functional_report_link` means two concurrent scoring runs cannot produce two
reports: the second INSERT is refused. That is a real protection and this module
does not replace it. Three things survive it, and they are the reason this
exists:

  1. BOTH RUNS SPEND THE WHOLE CHAIN. Miti's five evaluators and Siddhi's
     synthesis are model calls measured in minutes. The constraint fires at
     COMMIT, after every one of them has been paid for.
  2. THE LOSER RAISES, and `max_attempts=2` then runs the entire chain a second
     time. One duplicate dispatch costs up to three full scoring runs.
  3. THE RETRY OVERWRITES A REPORT SOMEBODY MAY BE READING. On the retry the
     row now exists, so the writer takes the UPDATE branch and rewrites a
     report that was already delivered. `claude.md` states reports are
     immutable (insert-only in the database since migration 0130); an
     in-place rewrite driven by a race is that rule failing silently.

WHY `try` AND NEVER A WAIT
---------------------------
`pg_try_advisory_xact_lock` returns immediately. A waiting lock would hold a
connection for the minutes the other run takes, against a `db.t4g.micro` whose
connection budget is already the tightest resource in this deployment, and it
would do it to eventually perform work that had just been performed. The right
answer for the second caller is to RETURN, because the first caller is doing
exactly the work it came to do.

WHY THE TRANSACTION-SCOPED VARIANT
------------------------------------
`pg_try_advisory_xact_lock` releases on COMMIT or ROLLBACK, with no `finally` to
forget and no leak when a container is killed mid-run. The session-scoped
variant needs an explicit unlock, and a task that dies between lock and unlock
leaves the application unscorable until the connection is reaped.

It must never be held across a model call: the cluster ends a session idle in
a transaction for 60 s. SCORING, VHINT, MATCHING and YUKTI_LINK guard runs that call
models, so they are taken as LEASES (`lease`, `try_lease`, REL-D12, at the end
of this module); the xact lock remains for guards around database work only.

THE KEY COMES FROM STABLE LOGICAL INPUTS
------------------------------------------
`claude.md`: "An idempotency key comes from stable logical inputs, never a
timestamp and never a per-attempt UUID." The same rule applies here for the same
reason: a key that varied per attempt would let a retry take a lock the original
still holds, which is a lock that never excludes anything.

The namespace is part of the hash so two unrelated features cannot collide on
one 64-bit space by both keying on the same application id.
"""
from __future__ import annotations

import hashlib
import logging
import uuid
from contextlib import asynccontextmanager
from typing import AsyncIterator

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger(__name__)

#: Namespaces. Named constants rather than free strings at the call site: these
#: are hashed into the key, so a typo does not fail loudly, it silently takes a
#: DIFFERENT lock and excludes nobody.
SCORING = "functional_assessment.scoring"
#: One change to a company's staff ranks or owner seat at a time, per TENANT:
#: two concurrent edits could otherwise each pass the rank checks.
STAFF_HIERARCHY = "staff.hierarchy"

#: Changing one job's team, or opening an approval on it: one at a time per job
#: (`services/job_team`, `services/hiring_approvals`).
JOB_TEAM = "job_team.writes"
#: One matching run per JOB. Same reasoning as SCORING one level up: five UI
#: and pipeline call sites dispatch `pickready.run_matching`, each message gets
#: its own worker instance, and two staff members clicking "Run AI matching"
#: in the same minute used to buy two full runs of the model chain writing
#: the same rows. The subject is the job id.
MATCHING = "matching.run"
#: One writer of a job's skills contract at a time: every skills edit, the
#: save, and the lock at the first candidate start. The subject is the job id.
#: Unlike the two above this one WAITS (`advisory_xact_lock`), because the
#: second caller is not duplicating the first one's work: it is a different
#: write that must observe the first one's result, above all a skills edit
#: arriving while a candidate's start is locking the contract.
SKILLS = "job_skills.contract"
#: One question generation per APPLICATION at a time (a lease, REL-D12): a
#: start past the redispatch window or a retry must not pay for the same set
#: twice. The subject is the `job_candidate_links.id`.
QUESTIONS = "assessment_questions.generate"
#: One claim on the question bank per CANDIDATE at a time: two of their
#: applications prepared together must not take the same question. WAITS, held
#: until the claim commits. The subject is the `candidates.id`.
QUESTION_BANK = "question_bank.claim"
#: One V-HINT Analysis per APPLICATION and settings version at a time (a lease).
#: Not SCORING: scoring dispatches V-HINT while it still holds that one. The
#: subject is `<job_candidate_links.id>:<settings version>`.
VHINT = "vhint.generate"
#: One Yukti reading of a LINK at a time. The subject is the
#: `job_candidate_links.id`. Two writers reach the same link independently: a
#: job's matching run (`pickready.run_matching`, which holds MATCHING for the
#: job) and the rescore a finished resume parse dispatches for every link that
#: profile is on. MATCHING cannot exclude the second, because it is keyed on
#: the job and the parse knows only the profile. Like SCORING this one is TRY,
#: never wait: the holder is already reading this resume against this job, and
#: a second reading would pay for the same model call to write the same row.
YUKTI_LINK = "yukti.link"
#: One credit question per COMPANY at a time (W-47): an invitation batch or a
#: first start asks whether the pool covers the open work plus its own, then
#: writes its row. WAITS, held until the caller's commit, so the second of two
#: racing requests counts the first one's row. The subject is the tenant id.
CREDIT_GATE = "credits.gate"
#: One purchase of a one-time plan (Trial) per COMPANY at a time. WAITS, so the
#: second of two racing checkouts reads the first one's settled row and is
#: refused. The subject is the tenant id.
ONE_TIME_PLAN = "billing.one_time_plan"
#: One Trial decision per COMPANY IDENTITY at a time, across accounts. WAITS.
#: The subjects are the normalised verified identifiers (`domain:...`,
#: `gstin:...`), taken in sorted order after `ONE_TIME_PLAN`, so two accounts
#: of one company checking out or settling at once are answered in turn.
TRIAL_IDENTITY = "billing.trial_identity"
#: One Cal.com booking event at a time: a move names two uids, so two events
#: for one booking may share no row. WAITS. The subject is constant.
DEMO_BOOKINGS = "demo_bookings.events"
#: One change to a COMPANY's HR configuration at a time, so two saves cannot
#: both supersede the same entry. WAITS. The subject is the tenant id.
HR_CONFIGURATION = "intelligence.hr_configuration"

#: One new project per CANDIDATE at a time, so two adds at once cannot both be
#: counted under the limit. WAITS, held until the caller's commit; the reading
#: is dispatched after it. The subject is the `candidates.id`.
PROJECT_INTAKE = "projects.intake"

#: One deletion of a stored object several rows may name (`erasure`). WAITS,
#: held until the caller's commit, so of two people leaving at once the second
#: sees the first one's rows gone. The subject is the object key.
STORED_OBJECT = "stored_object.delete"

#: Postgres advisory lock keys are signed 64-bit. BLAKE2b rather than Python's
#: `hash()`, which is salted per process by default: two containers would
#: compute different keys for the same application and neither would ever see
#: the other's lock. That failure is invisible in every single-process test.
_DIGEST_BYTES = 8
_SIGNED_64_OFFSET = 1 << 63


def advisory_key(namespace: str, subject: str | uuid.UUID) -> int:
    """The stable signed 64-bit key for (namespace, subject).

    Deterministic across processes, releases and Python versions, which is the
    entire requirement: a lock key that is not reproducible on another host is
    not a lock.
    """
    digest = hashlib.blake2b(
        f"{namespace}:{subject}".encode(), digest_size=_DIGEST_BYTES
    ).digest()
    return int.from_bytes(digest, "big", signed=False) - _SIGNED_64_OFFSET


async def try_advisory_lock(
    session: AsyncSession, namespace: str, subject: str | uuid.UUID
) -> bool:
    """Take the lock if it is free. True when THIS caller now holds it.

    False means another transaction holds it, which for every caller in this
    product means another run is already doing the work.

    The lock is bound to the transaction `session` is currently in and is
    released by its COMMIT or ROLLBACK. A caller that commits mid-task releases
    it early, which is why the one caller that exists commits once, at the end.
    """
    key = advisory_key(namespace, subject)
    return bool(
        (
            await session.execute(
                text("SELECT pg_try_advisory_xact_lock(:key)"), {"key": key}
            )
        ).scalar()
    )


async def advisory_xact_lock(
    session: AsyncSession, namespace: str, subject: str | uuid.UUID
) -> None:
    """Take the lock, WAITING for it if another transaction holds it.

    The blocking sibling of `try_advisory_lock`, for writers that must
    serialise rather than deduplicate (see `SKILLS`). Same key, same
    transaction scope: released by COMMIT or ROLLBACK, nothing to forget.

    NEVER HOLD IT ACROSS A MODEL CALL. The wait is bounded by the holder's
    transaction, and a holder waiting on a provider would make every other
    writer of that job wait on the provider too. Callers do their model work
    first and take this lock only around the writes.
    """
    key = advisory_key(namespace, subject)
    await session.execute(text("SELECT pg_advisory_xact_lock(:key)"), {"key": key})


@asynccontextmanager
async def single_run(
    session: AsyncSession, namespace: str, subject: str | uuid.UUID
) -> AsyncIterator[bool]:
    """`async with single_run(...) as acquired:` -- and CHECK `acquired`.

    Yields the boolean rather than raising or skipping the body, deliberately.
    A context manager that silently skipped its body would make "the work ran"
    and "the work was already running" indistinguishable at the call site, and
    this platform's rule is that a degradation is RECORDED, never silent. The
    caller decides what to log and what to return.
    """
    acquired = await try_advisory_lock(session, namespace, subject)
    if not acquired:
        logger.info(
            "locks.not_acquired namespace=%s subject=%s another run holds it",
            namespace,
            subject,
        )
    yield acquired


# -- Run leases (REL-D12) ------------------------------------------------------
#
# WHY A LEASE AND NOT THE XACT LOCK for a run that calls a model. The xact lock
# lives as long as one open transaction, so a run holding it held a transaction
# across every model call. The cluster ends a session idle in a transaction
# for 60 s (`idle_in_transaction_session_timeout`), and report synthesis may
# take 120 s: the session was killed, the lock went with it, the run failed and
# its retry paid for the chain again. A lease is held OUTSIDE the database, in
# the short-lived store, so the run can commit and release its transaction
# before every model call (`core.db.commit_before_model_calls`) and still
# exclude a second run for its whole length.
#
# Same rules as the xact lock: TRY, never wait; the key comes from stable
# logical inputs (the same namespace and subject); the holder releases it in a
# `finally`. A worker killed mid-run cannot release, so the lease expires after
# the longest worker timeout (900 s, `infra/modules/functions`), when that
# worker is certainly gone, unless the caller's own run ends sooner and says so.

LEASE_TTL_SECONDS = 900


def _lease_key(namespace: str, subject: str | uuid.UUID) -> str:
    return f"lease:{namespace}:{subject}"


async def try_lease(
    namespace: str, subject: str | uuid.UUID, *, seconds: int = LEASE_TTL_SECONDS
) -> str | None:
    """The holder token when THIS caller now holds the lease, None when another
    run does. A store outage raises `KvUnavailable`: the run fails and retries
    rather than running unguarded."""
    from app.core import kv  # noqa: PLC0415

    token = uuid.uuid4().hex
    if await kv.set_if_absent(_lease_key(namespace, subject), token, seconds):
        return token
    logger.info("locks.lease_held namespace=%s subject=%s another run holds it", namespace, subject)
    return None


async def release_lease(namespace: str, subject: str | uuid.UUID, token: str) -> None:
    """Release a lease this caller holds. Compare-and-set, so a lease that
    expired and was taken by another run is never released from under it.
    Never raises: a lease left behind expires on its own."""
    from app.core import kv  # noqa: PLC0415

    try:
        await kv.delete_if(_lease_key(namespace, subject), token)
    except kv.KvUnavailable:
        logger.warning(
            "locks.lease_release_failed namespace=%s subject=%s it expires on its own",
            namespace, subject,
        )


@asynccontextmanager
async def lease(
    namespace: str, subject: str | uuid.UUID, *, seconds: int = LEASE_TTL_SECONDS
) -> AsyncIterator[bool]:
    """`async with lease(...) as acquired:` and CHECK `acquired`, for the reason
    `single_run` gives. Released on exit, whatever the body did."""
    token = await try_lease(namespace, subject, seconds=seconds)
    try:
        yield token is not None
    finally:
        if token is not None:
            await release_lease(namespace, subject, token)
