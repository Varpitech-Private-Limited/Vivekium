"""Candidate stagnation, the one health figure the alerts panel reads.

Every other measure lives in the Intelligence Dashboard's dictionary
(`services/intelligence_dictionary`). `value` is None when nothing is active:
an empty pipeline is nothing to report, not a health verdict.
"""
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy import text as sql_text
from sqlalchemy.ext.asyncio import AsyncSession

#: Candidate Stagnation Rate: Green < 10.0%, Amber 10.0-20.0%, Red > 20.0%.
CSR_GREEN_PCT = 10.0
CSR_AMBER_PCT = 20.0

#: Section 3.2's per-stage stagnation thresholds, mapped onto this codebase's
#: pipeline vocabulary: "Sourcing Screen = 3 days" covers the pre-decision
#: stages, "HM Review = 2 days" the stages awaiting a hiring decision,
#: "Interview Scheduling = 4 days" the interview stages, "Offer Decision =
#: 3 days" the offer stages. `hold` and anything unmapped fall back to the
#: 3-day sourcing default.
STAGE_STALE_THRESHOLD_DAYS: dict[str, int] = {
    "applied": 3,
    "assessment_invited": 3,
    "assessment_in_progress": 3,
    "assessment_completed": 2,
    "shortlisted": 2,
    "interview_scheduled": 4,
    "interview_completed": 4,
    "offer_extended": 3,
    "offered": 3,
    "hold": 3,
}
DEFAULT_STALE_THRESHOLD_DAYS = 3



def health(value: float, green: float, amber: float) -> str:
    """Apply one Part 2 section 3 threshold pair to a value.

    Direction is carried by the ordering: `green < amber` is a
    lower-is-better metric (latency, stagnation) where the green band is
    `value < green` and amber is inclusive of both boundaries, matching the
    directive's "Amber: 24.0 -- 48.0 hours" wording; `green > amber` is a
    higher-is-better metric (compliance, precision) where green is
    `value >= green` and amber is `value >= amber`.
    """
    if green < amber:
        if value < green:
            return "green"
        if value <= amber:
            return "amber"
        return "red"
    if value >= green:
        return "green"
    if value >= amber:
        return "amber"
    return "red"


def _metric(
    value: float | None, unit: str, green: float, amber: float, inputs: dict[str, Any]
) -> dict[str, Any]:
    return {
        "value": None if value is None else round(value, 2),
        "unit": unit,
        "status": None if value is None else health(value, green, amber),
        "inputs": inputs,
    }


async def candidate_stagnation_rate(
    session: AsyncSession,
    tenant_id: uuid.UUID | str,
    *,
    now: datetime | None = None,
    jobs: tuple[str, dict[str, Any]] = ("TRUE", {}),
) -> dict[str, Any]:
    """CSR_aging (Part 2 section 3.2).

    Formula: (active candidates inactive in current stage > thresh_days /
    total active pipeline) * 100. Stage entry time is the link's
    `status_updated_at` (the denormalised twin of the pipeline_status
    history), falling back to `created_at` for a link that never moved.
    No date window: stagnation is a NOW question by definition. `jobs` narrows
    it to a reader's jobs: a predicate over `jobs j`, and its parameters.
    """
    now = now or datetime.now(timezone.utc)
    total, stale = (
        await session.execute(
            sql_text(
                "SELECT count(*), count(*) FILTER (WHERE "
                "COALESCE(l.status_updated_at, l.created_at) "
                "< COALESCE(s.entered_before, CAST(:default_before AS timestamptz))) "
                "FROM job_candidate_links l "
                "LEFT JOIN unnest(CAST(:stages AS text[]), CAST(:befores AS timestamptz[])) "
                "AS s(stage, entered_before) ON s.stage = l.status "
                "WHERE l.tenant_id = :tid AND l.archived_at IS NULL "
                "AND l.status NOT IN ('rejected', 'joined') "
                f"AND l.job_id IN (SELECT j.id FROM jobs j WHERE {jobs[0]})"
            ),
            {
                **jobs[1],
                "tid": str(tenant_id),
                "stages": list(STAGE_STALE_THRESHOLD_DAYS),
                "befores": [now - timedelta(days=d) for d in STAGE_STALE_THRESHOLD_DAYS.values()],
                "default_before": now - timedelta(days=DEFAULT_STALE_THRESHOLD_DAYS),
            },
        )
    ).one()
    value = None if total == 0 else (stale / total) * 100.0
    return _metric(
        value,
        "%",
        CSR_GREEN_PCT,
        CSR_AMBER_PCT,
        {
            "stale_candidates": stale,
            "active_pipeline": total,
            "stage_thresholds_days": dict(STAGE_STALE_THRESHOLD_DAYS),
        },
    )
