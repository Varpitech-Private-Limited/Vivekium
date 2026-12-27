"""What a company may START while its credit balance reads what it reads.

Owner spec (2026-09-29), sections 2.10 and 25, as amended by the final build
document (2026-12-27, section 11). ACCESS IS NOT CREDIT: a company at zero
still signs in, reads its jobs, candidates and reports, manages its team and
buys more credits. Credits are used only when a V-HINT report is ready, so
nothing that involves a candidate is refused for want of them: sending an
assessment and starting one are never gated, and a finished assessment's
report waits for credits (`credits.waits_for_credits`) instead.

ONE QUESTION, ONE ANSWER
------------------------
`restriction_reason(session, tenant_id, action)` answers every gate, and it
answers with the SENTENCE the caller shows or None. Callers never re-derive a
refusal from a balance, so a refusal cannot be worded two ways for one
situation. Reads are never gated, so there is no read action here at all.

THE ACTIONS
-----------
* `create_job`: starting a new job (and drafting its JD). Refused at zero.
* `billable_ai_work`: the coarse filter of the release sweep and other AI
  work that leads to a charged report. Refused at zero; the worker HOLDS
  rather than fails, and the release sweep picks it up after a top-up.

A demonstration tenant or an internal company (register C-12) is never refused
(`credits.is_billing_exempt`, inside the wrapped functions); its usage is still
ledgered.
"""
from __future__ import annotations

import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.services import credits

ACTION_CREATE_JOB = "create_job"
ACTION_BILLABLE_AI_WORK = "billable_ai_work"

ACTIONS: frozenset[str] = frozenset({ACTION_CREATE_JOB, ACTION_BILLABLE_AI_WORK})

#: The refusal at job creation and JD generation (spec §11).
CREATE_JOB_DETAIL = (
    "Your credits are used up, so new jobs cannot be created. "
    "Buy a plan to continue creating jobs."
)

#: The refusal for other AI work that leads to a charged report.
BILLABLE_AI_WORK_DETAIL = (
    "Your credits are used up, so new AI work that uses credits cannot "
    "start. Buy a plan to continue. Work already in progress is kept "
    "and resumes after credits are added."
)


async def restriction_reason(
    session: AsyncSession, tenant_id: uuid.UUID, action: str
) -> str | None:
    """None when `action` may proceed now; otherwise the sentence to show.
    An unknown action RAISES: a typo here would otherwise read as "allowed"."""
    if action not in ACTIONS:
        raise ValueError(f"unknown entitlement action: {action!r}")
    if await credits.has_positive_balance(session, tenant_id):
        return None
    return CREATE_JOB_DETAIL if action == ACTION_CREATE_JOB else BILLABLE_AI_WORK_DETAIL
