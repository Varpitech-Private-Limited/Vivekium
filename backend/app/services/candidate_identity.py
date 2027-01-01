"""The one answer to "which candidate record is this signed-in person".

WHY THIS MODULE EXISTS
----------------------
Before it, FOUR resolvers answered the question and they disagreed. The portal
matched `user_id = uid OR email = users.email` with no ORDER BY and lazily
wrote `user_id` onto whatever row came back first; the BGV and conversation
routes ran the same OR in raw SQL ordered by `created_at` and never linked;
the assessment and proctoring routes matched `user_id` alone. So one person
could be two candidates depending on which screen asked, and the email half
matched an address Firebase had never verified: a password sign-up carrying
somebody else's address resolved to THEIR sourced record, which is an account
takeover shaped read.

THE RULES, AND WHERE EACH ONE IS ENFORCED
-----------------------------------------
* A request resolves its candidate by `candidates.user_id` and NOTHING else
  (`resolve_candidate_id`, `require_candidate`). There is no request-time email
  fallback anywhere, so what a request can read is decided by one indexed
  column that only this module writes for a signed-in person.
* Email matching happens at SIGN-IN only, and only on an address Firebase says
  is verified (`link_on_sign_in`). An unverified identity gets a record of its
  own and is linked to nothing: it proved nothing about the address, so
  treating the address as proof would hand it a stranger's history.
* One user, one candidate. Migration 0120 makes `candidates.user_id` UNIQUE
  where it is set, so the rule is the database's and a second linked row is a
  constraint violation rather than a question every reader has to answer.
* An upload that names an email reuses the CANONICAL record for it
  (`find_canonical_by_email`): the account holder's own row first, then the
  oldest, case-insensitively. Upload paths are recruiter actions, not sign-in,
  so they may match by email; what they match is never a signed-in read.
* One account for every job and every company (owner 2026-12-31). A company that
  cannot see a person's record uploads their resume onto a second one, so a
  company's applications on an UNLINKED record of the same address move to the
  account's record (`_take_over`): all companies' at a verified sign-in, one
  company's when the holder of its signed invitation opens it or applies.
  Candidate rows are never merged. Twenty-odd tables reference `candidates.id`
  (erasure's own enumeration), and a bulk merge on live data is erasure-grade
  risk for a problem a move of one company's rows solves.
* A record a company uploaded is that company's alone until a second company
  has an application on it; then it is the person's own (`open_to_company`).

Nothing here commits. The caller's transaction owns every write, so a sign-in
that fails after linking leaves no link behind.
"""
from __future__ import annotations

import logging
import uuid
from typing import TYPE_CHECKING, Any

from fastapi import HTTPException
from sqlalchemy import and_, func, or_, select, text, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from app.core.security import _ORG_ROLES
from app.models.candidate import Candidate, JobCandidateLink, Profile
from app.models.conversation import Conversation
from app.models.enums import PipelineStatus, UserStatus
from app.models.user import User
from app.services import engagement
from app.services.audit import audit

if TYPE_CHECKING:
    from app.services.firebase_auth import FirebaseIdentity

logger = logging.getLogger(__name__)

#: Audit actions this module writes. Plain strings, like every other action in
#: `audit_log`; named here so a test can look for exactly them.
ACTION_CANDIDATE_LINKED = "candidate_linked"
ACTION_LINK_REHOMED = "candidate_link_rehomed"
ACTION_APPLICATIONS_JOINED = "candidate_applications_joined"

#: What the system writes about a new application by itself, and the reviews
#: that are moved first. An application that holds a row of any other table
#: (somebody's remark, the candidate's own answer, a table added later) is
#: never removed (`_join_applications`).
_WRITTEN_BY_THE_SYSTEM = frozenset({
    "pipeline_status", "candidate_updates", "workflow_actions", "scoring_checkpoints",
    "evaluations", "evidence_items", "evidence_claims", "assessment_cost_records",
    "old_profile_reviews",
})

#: The sentence a signed-in person with no candidate record reads. Unchanged
#: from the portal resolver it replaces, so no screen's copy moves.
NO_CANDIDATE_DETAIL = (
    "No candidate record yet, you appear after an employer's first outreach"
)


#: One sentence for the sign-in refusal and the invitation refusal.
COMPANY_ACCOUNT_DETAIL = (
    "This email belongs to a company account, so it cannot be used as a candidate. "
    "Company team members sign in on the Client login page."
)


def is_company_seat(user: User) -> bool:
    """A company team account that is still open (sign-in's own question)."""
    return user.role.value in _ORG_ROLES and user.status != UserStatus.disabled


def normalise_email(email: str | None) -> str | None:
    """Trimmed and lower-cased; an empty or absent address is None.

    Email local parts are technically case-sensitive and no mail system this
    product talks to treats them that way. The comparison is case-insensitive
    everywhere in this module, and `ix_candidates_email_lower` is the index it
    reads through.
    """
    if email is None:
        return None
    cleaned = email.strip().lower()
    return cleaned or None


def proves_address(user: User, proof: dict[str, Any] | None) -> bool:
    """Whether this sign-in (`login_context.proof_of`) proves the account's own
    address: verified by Firebase, and the same address. An account is opened
    by its Firebase id as well, and that identity may carry another address."""
    address = normalise_email((proof or {}).get("email"))
    return (
        address is not None
        and bool((proof or {}).get("email_verified"))
        and address == normalise_email(user.email)
    )


async def company_account_email(
    session: AsyncSession, email: str | None, *, tenant_id: uuid.UUID
) -> bool:
    """Whether this address is a proven seat on `tenant_id`'s own team.

    ONLY the asking tenant's accounts count: an employer is never told, by a
    refusal or otherwise, what another tenant holds. Sign-in is where a person
    learns their own address is a company account.

    A seat counts when it is active and proven (a verified address or a bound
    identity), so an invitation nobody accepted blocks nothing. The answer
    reads only the asking tenant's own rows: whether a candidate account exists
    elsewhere never changes what an employer is told.
    """
    address = normalise_email(email)
    if address is None:
        return False
    seat = await session.execute(
        select(User.id)
        .where(
            User.tenant_id == tenant_id,
            func.lower(User.email) == address,
            User.role.in_(_ORG_ROLES),
            User.status == UserStatus.active,
            or_(User.email_verified_at.is_not(None), User.firebase_uid.is_not(None)),
            User.public_demo.is_(False),
        )
        .limit(1)
    )
    return seat.first() is not None


async def resolve_candidate_id(
    session: AsyncSession, user_id: uuid.UUID
) -> uuid.UUID | None:
    """The candidate id linked to this user, or None.

    Ordered even though `uq_candidates_user_id` allows one row, so the answer is
    deterministic on a database the migration has not reached yet.
    """
    return (
        await session.execute(
            select(Candidate.id)
            .where(Candidate.user_id == user_id)
            .order_by(Candidate.created_at, Candidate.id)
            .limit(1)
        )
    ).scalar_one_or_none()


async def require_candidate(
    session: AsyncSession,
    user_id: uuid.UUID,
    *,
    record_engagement: bool = True,
) -> Candidate:
    """The signed-in person's candidate row, or 404.

    THE CHOKEPOINT for every candidate-audience handler, which is why the
    engagement stamp (feature 8) lives here: one call covers signing in,
    reading the board, applying and editing the profile. Not a commit; the stamp
    lands with whatever the request does, or with nothing if it fails.

    Takes the user id rather than the request principal so this service imports
    nothing from `app.api`.
    """
    candidate = (
        await session.execute(
            select(Candidate)
            .where(Candidate.user_id == user_id)
            .order_by(Candidate.created_at, Candidate.id)
            .limit(1)
        )
    ).scalars().first()
    if candidate is None:
        raise HTTPException(status_code=404, detail=NO_CANDIDATE_DETAIL)
    if record_engagement:
        engagement.record_engagement(candidate)
    return candidate


async def find_canonical_by_email(
    session: AsyncSession, email: str | None
) -> Candidate | None:
    """The record an upload naming `email` should attach to, or None.

    Case-insensitive. A row a person has signed in to wins over an unlinked
    one, because that is the record they will actually see; among equals the
    OLDEST wins, so two uploads of the same address agree with each other.
    """
    address = normalise_email(email)
    if address is None:
        return None
    return (
        await session.execute(
            select(Candidate)
            .where(func.lower(Candidate.email) == address)
            .order_by(
                Candidate.user_id.is_(None), Candidate.created_at, Candidate.id
            )
            .limit(1)
        )
    ).scalars().first()


async def oldest_unlinked(
    session: AsyncSession, email: str | None, *, lock: bool = False
) -> Candidate | None:
    """The record a verified sign-in with this address claims, or None."""
    address = normalise_email(email)
    if address is None:
        return None
    query = (
        select(Candidate)
        .where(Candidate.user_id.is_(None), func.lower(Candidate.email) == address)
        .order_by(Candidate.created_at, Candidate.id)
        .limit(1)
    )
    return (
        await session.execute(query.with_for_update() if lock else query)
    ).scalars().first()


async def link_on_sign_in(
    session: AsyncSession, user: User, identity: "FirebaseIdentity"
) -> Candidate:
    """Make sure this candidate user has exactly one candidate record.

    1. A record already linked to the user is returned untouched. That makes
       the call idempotent, so it runs on EVERY candidate sign-in and also
       repairs an account whose record an administrator erased.
    2. Otherwise, and ONLY when the identity proves the account's own address
       (`proves_address`), the OLDEST unlinked record carrying that address
       (case-insensitive) is linked and the link is audited. That is the recruiter-sourced person
       signing in for the first time and finding their own history.
    3. Otherwise a fresh record is created. An unverified identity whose address
       matches a sourced record lands here too, deliberately: it is linked to
       nothing and can read nothing it did not create.
    4. A verified sign-in then takes what any company holds for the address on
       another unlinked record (`_attach_all`), so one account has every job.

    NO CONSENT IS WRITTEN HERE. A sign-in shows no consent wording, so a row
    written here would record an agreement that never happened; the Stage A
    items are stamped where they are shown (PUT /portal/me/profile-form).
    """
    proven = proves_address(
        user, {"email": identity.email, "email_verified": identity.email_verified}
    )
    existing = (
        await session.execute(
            select(Candidate)
            .where(Candidate.user_id == user.id)
            .order_by(Candidate.created_at, Candidate.id)
            .limit(1)
        )
    ).scalars().first()
    if existing is not None:
        if proven:
            await _attach_all(session, user, existing)
        return existing

    if proven:
        unlinked = await oldest_unlinked(session, user.email, lock=True)
        if unlinked is not None:
            unlinked.user_id = user.id
            await session.flush()
            await audit(
                session,
                tenant_id=None,
                actor_user_id=user.id,
                action=ACTION_CANDIDATE_LINKED,
                target_type="candidate",
                target_id=unlinked.id,
                metadata={"candidate_id": str(unlinked.id),
                          "provider": identity.provider},
            )
            logger.info(
                "candidate_identity.linked user=%s candidate=%s", user.id, unlinked.id
            )
            await _attach_all(session, user, unlinked)
            return unlinked

    created = Candidate(
        tenant_id=None,
        user_id=user.id,
        email=user.email,
        full_name=user.full_name,
    )
    session.add(created)
    await session.flush()
    return created


async def open_to_company(
    session: AsyncSession, record: Candidate, tenant_id: uuid.UUID
) -> None:
    """Let `tenant_id` see this account's record through its own application.

    The row policies show a record a company uploaded to that company alone, so
    an application another company holds on it would be missing from that
    company's own pages. From the second company on, the record belongs to the
    person: it carries the name the person gave, and a phone number only when it
    is the person's, so nothing one company typed is shown to another.
    """
    if record.tenant_id is None or record.tenant_id == tenant_id:
        return
    account = await session.get(User, record.user_id) if record.user_id else None
    if account is None:
        return
    record.tenant_id = None
    record.full_name = account.full_name
    if record.phone != account.phone:
        record.phone = None
    await session.flush()


async def move_company_rows(
    session: AsyncSession, *, tenant_id: uuid.UUID, source_id: uuid.UUID, target_id: uuid.UUID,
    links: tuple[Any, ...] = (), everything: bool = True,
) -> tuple[set[uuid.UUID], list[Any]]:
    """Move what ONE company holds on a person from one record to another: its
    applications (those matching `links`), the resumes they use, the mail and
    updates about them, and the search text cut from them, so an erasure of the
    target finds all of it. Returns the applications moved, and the resumes as
    (id, created_at).

    What names no application (message threads, other resumes, other mail) goes
    too when `everything` is asked and no application of this company stays
    behind. Otherwise it may be about somebody else, and only the threads about
    a moved job go.

    An application on a job the target is already on stays, and its resume with
    it. Nothing of another company is read or moved.
    """
    mine = (JobCandidateLink.tenant_id == tenant_id, JobCandidateLink.candidate_id == source_id)
    other = aliased(JobCandidateLink)
    moving = (
        await session.execute(
            select(JobCandidateLink.id, JobCandidateLink.job_id, JobCandidateLink.profile_id).where(
                *mine, *links,
                ~select(other.id)
                .where(other.job_id == JobCandidateLink.job_id, other.candidate_id == target_id)
                .correlate(JobCandidateLink)
                .exists(),
            )
        )
    ).all()
    if not moving:
        return set(), []
    moved = {row.id for row in moving}
    staying = (
        await session.execute(
            select(JobCandidateLink.profile_id).where(*mine, JobCandidateLink.id.not_in(moved))
        )
    ).scalars().all()
    rest = everything and not staying
    used = {row.profile_id for row in moving if row.profile_id} - set(staying)
    resumes = (
        await session.execute(
            select(Profile.id, Profile.created_at).where(
                Profile.candidate_id == source_id, Profile.source_tenant_id == tenant_id,
                *(() if rest else (Profile.id.in_(used),)),
            )
        )
    ).all()
    texts = [row.id for row in resumes]
    # Before the applications go, while they still let the company see the record.
    await session.execute(
        update(Candidate)
        .where(Candidate.id == source_id, Candidate.main_profile_id.in_(texts))
        .values(main_profile_id=None)
        .execution_options(synchronize_session="fetch")
    )
    await session.execute(
        update(JobCandidateLink)
        .where(JobCandidateLink.id.in_(moved))
        .values(candidate_id=target_id, assessment_email=None)
        .execution_options(synchronize_session="fetch")
    )
    await session.execute(
        update(Profile)
        .where(Profile.id.in_(texts))
        .values(candidate_id=target_id)
        .execution_options(synchronize_session="fetch")
    )
    await session.execute(
        update(Conversation)
        .where(
            Conversation.tenant_id == tenant_id, Conversation.candidate_id == source_id,
            *(() if rest else (Conversation.job_id.in_([row.job_id for row in moving]),)),
        )
        .values(candidate_id=target_id)
    )
    params = {
        "source": source_id, "target": target_id, "tenant": tenant_id, "rest": rest,
        "moved": list(moved), "texts": [*moved, *texts],
    }
    for table in ("email_log", "candidate_updates"):
        await session.execute(
            text(
                f"UPDATE {table} SET candidate_id = :target "
                "WHERE candidate_id = :source AND tenant_id = :tenant AND (job_candidate_link_id "
                " = ANY(:moved) OR (:rest AND job_candidate_link_id IS NULL))"
            ),
            params,
        )
    if rest:
        await session.execute(
            text(
                "UPDATE mailbox_messages SET candidate_id = :target "
                "WHERE candidate_id = :source AND tenant_id = :tenant"
            ),
            params,
        )
    await session.execute(
        text(
            "UPDATE context_chunks SET acl_candidate_id = :target "
            "WHERE acl_candidate_id = :source AND source_id = ANY(:texts)"
        ),
        params,
    )
    return moved, list(resumes)


async def _references(session: AsyncSession, table: str, *, cascading: bool = False) -> list[tuple[str, str]]:
    """Every (table, column) with a foreign key to `table`, or only those whose
    rows are deleted with it. Asked of the database itself, so a table added
    later is never forgotten."""
    rows = await session.execute(
        text(
            "SELECT k.conrelid::regclass::text, quote_ident(a.attname) FROM pg_constraint k "
            "JOIN pg_attribute a ON a.attrelid = k.conrelid AND a.attnum = k.conkey[1] "
            "WHERE k.confrelid = CAST(:parent AS regclass) AND k.contype = 'f' "
            "  AND (NOT CAST(:cascading AS boolean) OR k.confdeltype = 'c')"
        ),
        {"parent": table, "cascading": cascading},
    )
    return [(row[0], row[1]) for row in rows]


async def discard_emptied(session: AsyncSession, record_id: uuid.UUID) -> None:
    """Delete a record nobody signs in to once nothing of any company is on it.

    The caller holds the row locked and can see every company's rows: a bypass
    session, or the one company that owns an unlinked record (no other company
    can see it, so none can have put anything on it).
    """
    holders = await _references(session, "candidates")
    used = " OR ".join(
        f"EXISTS (SELECT 1 FROM {table} r WHERE r.{column} = c.id)" for table, column in holders
    )
    await session.execute(
        text(f"DELETE FROM candidates c WHERE c.id = :id AND c.user_id IS NULL AND NOT ({used})"),
        {"id": record_id},
    )


async def _take_over(
    session: AsyncSession, user: User, own: Candidate, source_id: uuid.UUID,
    tenant_id: uuid.UUID | None = None,
) -> None:
    """Move the applications companies (or one company) hold for this account's
    address from an unlinked record to the account's own. The caller has
    decided that the address is proven, or for which company it is.

    The record is locked and read again, so an address the hiring team corrects
    at the same moment is not followed here. Applications are locked before
    their record everywhere (`assessment_invitations.resend_invitation`).
    """
    held = [JobCandidateLink.candidate_id == source_id]
    if tenant_id is not None:
        held.append(JobCandidateLink.tenant_id == tenant_id)
    await session.execute(
        select(JobCandidateLink.id).where(*held).order_by(JobCandidateLink.id).with_for_update()
    )
    source = (
        await session.execute(
            select(Candidate)
            .where(Candidate.id == source_id, Candidate.user_id.is_(None), Candidate.id != own.id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
    ).scalars().first()
    address = normalise_email(user.email)
    if source is None or address is None:
        return
    # An application corrected before 2027-01-01 carries its own address.
    for_address = func.lower(func.coalesce(JobCandidateLink.assessment_email, source.email)) == address
    on_source = [JobCandidateLink.candidate_id == source.id, for_address]
    if tenant_id is not None:
        on_source.append(JobCandidateLink.tenant_id == tenant_id)
    companies = (
        await session.execute(
            select(JobCandidateLink.tenant_id).where(*on_source).distinct()
            .order_by(JobCandidateLink.tenant_id)
        )
    ).scalars().all()
    moved_any = False
    for company in companies:
        moved, _ = await move_company_rows(
            session, tenant_id=company, source_id=source.id, target_id=own.id, links=(for_address,)
        )
        if not moved:
            continue
        moved_any = True
        await open_to_company(session, own, company)
        for link_id in sorted(moved):
            await audit(
                session,
                tenant_id=company,
                actor_user_id=user.id,
                action=ACTION_LINK_REHOMED,
                target_type="job_candidate_link",
                target_id=link_id,
                metadata={"from": str(source.id), "to": str(own.id), "link": str(link_id)},
            )
    if moved_any:
        await discard_emptied(session, source.id)


async def _attach_all(session: AsyncSession, user: User, own: Candidate) -> None:
    """Every company's applications for this VERIFIED address, onto `own`."""
    address = normalise_email(user.email)
    if address is None:
        return
    others = (
        await session.execute(
            select(Candidate.id)
            .where(Candidate.user_id.is_(None), func.lower(Candidate.email) == address)
            .order_by(Candidate.id)
        )
    ).scalars().all()
    for source_id in others:
        await _take_over(session, user, own, source_id)
    # An application made before 2027-01-01 to a second company, which the
    # policies still hide from it.
    if own.tenant_id is not None:
        second = await session.scalar(
            select(JobCandidateLink.tenant_id)
            .where(JobCandidateLink.candidate_id == own.id, JobCandidateLink.tenant_id != own.tenant_id)
            .limit(1)
        )
        if second is not None:
            await open_to_company(session, own, second)


async def claim_invited_link(
    session: AsyncSession, user: User, link: JobCandidateLink
) -> JobCandidateLink | None:
    """The application this invitation opens for this account, or None.

    The caller has checked that the account's address is the one the signed
    invitation was mailed to. Holding that link is the proof of the address, so
    a password account Firebase has not verified opens its own interview too,
    and so does somebody who was already signed in when it arrived.

    The proof is for THAT company's mail, so only that company's applications
    move: the record may hold another company's, and a company that can read its
    own sent mail must not reach them through it. An application on a record
    somebody else has signed in to is never taken.

    When the account already has its own application on this job, the two are
    one person's: `_join_applications`, or else its own is the one that opens.
    """
    own_id = await resolve_candidate_id(session, user.id)
    if own_id is None or link.candidate_id == own_id:
        return link if own_id is not None else None
    own = await session.get(Candidate, own_id)
    if own is None:
        return None
    # Every application this may touch, before any record is locked: their own on
    # this job, and all that `_take_over` moves.
    held = (
        await session.execute(
            select(JobCandidateLink)
            .where(
                or_(
                    and_(JobCandidateLink.job_id == link.job_id, JobCandidateLink.candidate_id == own_id),
                    and_(
                        JobCandidateLink.tenant_id == link.tenant_id,
                        JobCandidateLink.candidate_id == link.candidate_id,
                    ),
                )
            )
            .order_by(JobCandidateLink.id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
    ).scalars().all()
    mine = next((row for row in held if row.candidate_id == own_id), None)
    if mine is not None and not await _join_applications(session, user, mine, link):
        return mine
    await _take_over(session, user, own, link.candidate_id, link.tenant_id)
    await session.refresh(link)
    if link.candidate_id == own_id:
        return link
    if mine is not None:
        # Their own application was removed for this one: undo it all.
        raise RuntimeError(f"application {link.id} did not move after the join")
    return None


async def _join_applications(
    session: AsyncSession, user: User, mine: JobCandidateLink, invited: JobCandidateLink
) -> bool:
    """One person, two applications on one job: keep the invited one, with the
    answers the person gave on their own, and remove the other.

    Only while the invitation still stands, on a record nobody signs in to, and
    their own has come no further than applying and holds nothing anybody wrote
    (an assessment, a remark, an answer about their records). The resume they
    applied with stays on their account.
    """
    if (
        invited.status != PipelineStatus.assessment_invited.value
        or invited.archived_at is not None
        or mine.status not in (PipelineStatus.sourced.value, PipelineStatus.applied.value)
    ):
        return False
    record = await session.get(Candidate, invited.candidate_id, with_for_update=True)
    if record is None or record.user_id is not None:
        return False
    written = [
        f"EXISTS (SELECT 1 FROM {table} r WHERE r.{column} = :mine)"
        for table, column in await _references(session, "job_candidate_links", cascading=True)
        if table not in _WRITTEN_BY_THE_SYSTEM
    ]
    if await session.scalar(text("SELECT " + " OR ".join(written)), {"mine": mine.id}):
        return False
    invited.validation_json = invited.validation_json or mine.validation_json
    # A review the company has paid for stays paid.
    await session.execute(
        text(
            "UPDATE old_profile_reviews r SET job_candidate_link_id = :invited "
            "WHERE r.job_candidate_link_id = :mine AND NOT EXISTS (SELECT 1 FROM old_profile_reviews o "
            " WHERE o.job_candidate_link_id = :invited AND o.reviewer_user_id = r.reviewer_user_id)"
        ),
        {"invited": invited.id, "mine": mine.id},
    )
    await audit(
        session,
        tenant_id=invited.tenant_id,
        actor_user_id=user.id,
        action=ACTION_APPLICATIONS_JOINED,
        target_type="job_candidate_link",
        target_id=invited.id,
        metadata={"removed": str(mine.id), "kept": str(invited.id)},
    )
    await session.delete(mine)
    await session.flush()
    return True


async def rehome_sourced_link(
    session: AsyncSession,
    *,
    applicant: Candidate,
    job_id: uuid.UUID,
    verified_email: bool,
) -> JobCandidateLink | None:
    """Move a recruiter-sourced link on this job onto the applying person.

    The conversion merge rule. A recruiter uploaded a resume (an UNLINKED
    record, `status = sourced`), and the same person later signed up under a
    record of their own and applied. Without this, the application lands as a
    second link beside the sourced one and the recruiter sees one person twice.

    Moves that company's applications (`_take_over`) and returns the one on this
    job when ALL of these hold, and otherwise returns None and touches nothing:

    * the applicant's address is verified (`verified_email`), because the
      address is the only thing connecting the two records;
    * the applicant has no link on the job yet, so the (job, candidate)
      uniqueness cannot collide;
    * the link is `sourced`, belongs to a DIFFERENT record that nobody has
      signed in to (`user_id IS NULL`), and that record carries the same
      address case-insensitively.

    The caller then runs the ordinary `sourced -> applied` transition on the
    returned link.
    """
    if not verified_email:
        return None
    address = normalise_email(applicant.email)
    if address is None:
        return None

    already = (
        await session.execute(
            select(JobCandidateLink.id).where(
                JobCandidateLink.job_id == job_id,
                JobCandidateLink.candidate_id == applicant.id,
            )
        )
    ).first()
    if already is not None:
        return None

    link = (
        await session.execute(
            select(JobCandidateLink)
            .join(Candidate, Candidate.id == JobCandidateLink.candidate_id)
            .where(
                JobCandidateLink.job_id == job_id,
                JobCandidateLink.status == PipelineStatus.sourced.value,
                Candidate.id != applicant.id,
                Candidate.user_id.is_(None),
                func.lower(Candidate.email) == address,
            )
            .order_by(JobCandidateLink.created_at, JobCandidateLink.id)
            .limit(1)
            .with_for_update(of=JobCandidateLink)
        )
    ).scalars().first()
    if link is None:
        return None

    account = await session.get(User, applicant.user_id)
    if account is None:
        return None
    await _take_over(session, account, applicant, link.candidate_id, link.tenant_id)
    await session.refresh(link)
    return link if link.candidate_id == applicant.id else None
