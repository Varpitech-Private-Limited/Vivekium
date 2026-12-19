"""What a company may START while its credit pool reads what it reads.

Owner spec (2026-09-29), sections 2.10 and 25. The first successful credit
purchase activates a company, and from then on ACCESS IS NOT CREDIT: a
company at zero still signs in, reads its jobs, candidates and reports,
manages its team and buys more credits. What an empty (or short) pool stops
is new work that will cost credits, and only at the moment that work is
committed. Work already underway follows the existing hold and release logic
(`pickready.run_functional_assessment` holds a finished assessment's report
until a top-up, and `pickready.release_held_assessments` releases it).

ONE QUESTION, ONE ANSWER
------------------------
`restriction_reason(session, tenant_id, action)` answers every gate, and it
answers with the SENTENCE the caller shows or None. Callers never re-derive a
refusal from a balance, so a refusal cannot be worded two ways for one
situation, and the balance arithmetic stays in `services/credits`
(`has_positive_balance`, `can_start_assessment`), which this wraps and never
repeats. Reads are never gated, so there is no read action here at all:
a route that reads does not ask.

THE ACTIONS
-----------
* `create_job`: starting a new job (and drafting its JD). Refused at zero.
* `send_assessment`: inviting `count` candidates, one question for the whole
  batch at the job's role rate. Refused when the pool does not hold the full
  cost, with the shortfall named.
* `start_assessment`: the candidate's own first START, asked again because
  two batches that each fit the balance are not jointly covered by it. The
  sentence is the CANDIDATE's and deliberately names no balance, credit or
  billing state of the employer.
* `billable_ai_work`: any other AI run that will be charged, such as scoring
  a finished assessment into its report. Refused at zero; the worker HOLDS
  rather than fails, and the release sweep picks it up after a top-up.

A demonstration tenant or an internal company (register C-12) is never refused
(`credits.is_billing_exempt`, inside the wrapped functions); its usage is still
ledgered.
"""
from __future__ import annotations

import uuid
from decimal import Decimal

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.billing import EVENT_COMPLETED, ROLE_STEM, consumption_subunits
from app.services import credits

ACTION_CREATE_JOB = "create_job"
ACTION_SEND_ASSESSMENT = "send_assessment"
ACTION_START_ASSESSMENT = "start_assessment"
ACTION_BILLABLE_AI_WORK = "billable_ai_work"

ACTIONS: frozenset[str] = frozenset(
    {
        ACTION_CREATE_JOB,
        ACTION_SEND_ASSESSMENT,
        ACTION_START_ASSESSMENT,
        ACTION_BILLABLE_AI_WORK,
    }
)

#: The refusal at job creation and JD generation (spec §11).
CREATE_JOB_DETAIL = (
    "Your reports are used up, so new jobs cannot be created. "
    "Buy a plan to continue creating jobs and "
    "assessing candidates."
)

#: The refusal a CANDIDATE reads at the first start. It names no balance and
#: no billing state: that is the employer's business, and the candidate can
#: do nothing about it but try later or ask the hiring team.
START_ASSESSMENT_DETAIL = (
    "This assessment cannot be started right now. Please try again later, and "
    "contact the hiring team if this continues."
)

#: The refusal for any other charged AI run.
BILLABLE_AI_WORK_DETAIL = (
    "Your reports are used up, so new AI work that uses reports cannot "
    "start. Buy a plan to continue. Work already in progress is kept "
    "and resumes after a top-up."
)


def shortfall_detail(
    *, count: int, role_classification: str | None, required: Decimal, balance: Decimal
) -> str:
    """The one sentence a short invitation batch is refused with: how many,
    at what rate, the balance and the gap, and that nobody was invited.
    `required` includes what open invitations and running assessments
    already hold (W-47), so the sentence says so."""
    role_word = "STEM" if role_classification == ROLE_STEM else "Non-STEM"
    per_report = credits.credits_from_subunits(
        consumption_subunits(EVENT_COMPLETED, role_classification)
    )
    short = credits.display_amount(required - balance)
    unit = "report" if per_report == 1 else "reports"
    people = "1 candidate" if count == 1 else f"{count} candidates"
    return (
        f"Not enough reports. Inviting {people} to this {role_word} role "
        f"needs {per_report} {unit} per V-HINT Analysis, and open invitations and "
        "assessments already under way hold reports too: "
        f"{required} reports in all. Current balance: {balance} reports, "
        f"{short} short. Not enough reports for another invitation. Nobody was "
        "invited. Top up, or invite fewer candidates."
    )


async def restriction_reason(
    session: AsyncSession,
    tenant_id: uuid.UUID,
    action: str,
    *,
    role_classification: str | None = None,
    count: int = 1,
    starting_conversation_id: uuid.UUID | None = None,
) -> str | None:
    """None when `action` may proceed now; otherwise the sentence to show.

    `role_classification` and `count` matter to the two assessment actions
    only: each completed assessment consumes one credit, and an invitation
    batch is asked about as a whole. Open invitations and running
    assessments are reserved against the pool first (W-47); a START passes
    `starting_conversation_id` so its own open row is not counted twice.
    An unknown action RAISES: a typo here would otherwise read as "allowed".
    """
    if action not in ACTIONS:
        raise ValueError(f"unknown entitlement action: {action!r}")

    if action in (ACTION_CREATE_JOB, ACTION_BILLABLE_AI_WORK):
        if await credits.has_positive_balance(session, tenant_id):
            return None
        return (
            CREATE_JOB_DETAIL if action == ACTION_CREATE_JOB else BILLABLE_AI_WORK_DETAIL
        )

    allowed, required, balance = await credits.can_start_assessment(
        session,
        tenant_id,
        role_classification=role_classification,
        count=count,
        starting_conversation_id=starting_conversation_id,
    )
    if allowed:
        return None
    if action == ACTION_START_ASSESSMENT:
        return START_ASSESSMENT_DETAIL
    return shortfall_detail(
        count=count,
        role_classification=role_classification,
        required=required,
        balance=balance,
    )
