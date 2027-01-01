"""One candidate, one account: what a new candidate account needs before it exists.

Owner change document of 2026-12-31, section 11: one email, one mobile number,
one account. Both sign-in exchanges (Firebase and the public demo) ask here
before they add a candidate `users` row. Nothing is written until every rule
passes, so a person who stops half way leaves no account behind.

Nobody proves the number (no SMS, no WhatsApp): it is only compared. The
answers name no address and never show the number on the resume.
"""
from __future__ import annotations

import uuid
from dataclasses import dataclass
from typing import Literal

from fastapi import HTTPException, Request
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.candidate import Candidate, JobCandidateLink
from app.models.enums import Role
from app.models.user import User
from app.schemas.auth import CandidateSignUpIn
from app.services import assessment_invitations, assessment_invite, candidate_identity, rate_limit
from app.services.phone_numbers import canonical_mobile

#: The owner's own words. Never with the address it belongs to.
ALREADY_HAVE_ACCOUNT_DETAIL = (
    "You already have a Vivekium account. Please log in with your first email."
)
INVITED_EMAIL_DETAIL = (
    "Please use the email address your invitation was sent to. No account was created."
)
INVITE_UNUSABLE_DETAIL = (
    "This invitation link no longer works. Open the link in the latest email "
    "from the hiring team, or ask them to send it again."
)
MOBILE_REQUIRED_DETAIL = "Enter your mobile number."

#: Numbers one identity, and one address, may try in an hour. An address is a
#: whole campus on a hiring day, where people come invited, so its limit is far
#: higher, and lower for those with no invitation and no proven email.
TRIES_PER_IDENTITY = 10
TRIES_PER_ADDRESS = 300
TRIES_PER_ADDRESS_UNPROVEN = 60
TRIES_WINDOW = 3600


@dataclass(frozen=True)
class SignUp:
    """The number the new account takes, or the question to ask first."""

    mobile: str | None = None
    step: Literal["mobile", "confirm_mobile"] | None = None


async def _count_try(identifier: str, limit: int) -> None:
    try:
        decision = await rate_limit.check(
            "candidate_mobile", identifier, limit=limit, window=TRIES_WINDOW, fail_closed=True
        )
    except rate_limit.LimiterUnavailable as exc:
        raise HTTPException(
            status_code=503, detail="This is briefly unavailable. Please try again in a moment."
        ) from exc
    if not decision.allowed:
        raise HTTPException(
            status_code=429,
            detail="Too many attempts. Please wait and try again later.",
            headers={"Retry-After": str(decision.retry_after)},
        )


async def claim_mobile(
    session: AsyncSession,
    value: str,
    *,
    public_demo: bool,
    who: str,
    user_id: uuid.UUID | None = None,
) -> str:
    """The number in its one form, free for this candidate until the commit.

    The lock makes two claims of one number take turns, so the second reads the
    first one's row; `uq_users_candidate_mobile` holds the rule whatever a
    writer forgets.
    """
    await _count_try(who, TRIES_PER_IDENTITY)
    try:
        number = canonical_mobile(value)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    await session.execute(
        text("SELECT pg_advisory_xact_lock(hashtext(:key))"),
        {"key": f"candidate-mobile:{number}"},
    )
    holder = (
        await session.execute(
            select(User.id).where(
                User.role == Role.candidate,
                User.candidate_mobile == number,
                User.public_demo.is_(public_demo),
            )
        )
    ).scalar_one_or_none()
    if holder is not None and holder != user_id:
        raise HTTPException(status_code=409, detail=ALREADY_HAVE_ACCOUNT_DETAIL)
    return number


async def _invited_record(session: AsyncSession, token: str, email: str) -> Candidate:
    """The invited application's record, for the address the link was sent to."""
    try:
        payload = assessment_invite.verify(token)
    except assessment_invite.InviteTokenError as exc:
        raise HTTPException(status_code=422, detail=INVITE_UNUSABLE_DETAIL) from exc
    if not assessment_invite.emails_match(payload["email"], email):
        raise HTTPException(status_code=422, detail=INVITED_EMAIL_DETAIL)
    link = await session.get(JobCandidateLink, uuid.UUID(payload["link_id"]))
    record = await session.get(Candidate, link.candidate_id) if link is not None else None
    # The hiring team corrected the address after this link was sent: the old
    # link makes no account.
    if link is None or record is None or await assessment_invitations.address_replaced(
        session, link, email
    ):
        raise HTTPException(status_code=422, detail=INVITE_UNUSABLE_DETAIL)
    return record


def _resume_mobile(record: Candidate | None) -> str | None:
    """The mobile on the resume, or None when it has none we can read."""
    if record is None or not record.phone:
        return None
    try:
        return canonical_mobile(record.phone)
    except ValueError:
        return None


async def check(
    session: AsyncSession,
    request: Request,
    form: CandidateSignUpIn,
    *,
    email: str,
    email_verified: bool,
    public_demo: bool,
    who: str,
) -> SignUp:
    """Every rule a new candidate account passes, in order. Writes nothing."""
    record = None
    if form.invite:
        record = await _invited_record(session, form.invite, email)
    elif email_verified:
        # The record this sign-in is about to claim (`link_on_sign_in`).
        record = await candidate_identity.oldest_unlinked(session, email)
    if not (form.mobile or "").strip():
        return SignUp(step="mobile")
    address = rate_limit.client_address(request)
    if form.invite or email_verified:
        await _count_try(f"ip:{address}", TRIES_PER_ADDRESS)
    else:
        await _count_try(f"ip-unproven:{address}", TRIES_PER_ADDRESS_UNPROVEN)
    number = await claim_mobile(session, form.mobile or "", public_demo=public_demo, who=who)
    on_resume = _resume_mobile(record)
    if on_resume is not None and on_resume != number and not form.mobile_confirmed:
        return SignUp(step="confirm_mobile")
    return SignUp(mobile=number)
