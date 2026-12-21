"""The alerts panel of the Intelligence Dashboard: current threshold breaches.

Derived on every read; nothing is stored, scheduled or delivered. The product
offers no Slack, Teams or SMS delivery (docs/DECISIONS.md F-15). Review latency
warns at 18 hours, alerts at 24 and escalates at 48; credits follow
`services/credits.BalanceSummary.warning_level`.
"""
from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy import text as sql_text
from sqlalchemy.ext.asyncio import AsyncSession

from app.services import capabilities as caps
from app.services import credits, job_access
from app.services import metrics as foundation

HM_NUDGE_HOURS = 18.0
HM_ALERT_HOURS = 24.0
HM_ESCALATION_HOURS = 48.0


async def compute_alerts(
    session: AsyncSession,
    user: Any,
    *,
    now: datetime | None = None,
) -> list[dict[str, Any]]:
    """Current threshold breaches on the jobs this reader may see, most severe
    first. The report balance is the company's, so it needs `view_billing`.

    Each entry: {id, severity ("red" | "amber"), title, detail, link_path}.
    `link_path` is relative, same rule as the candidate feed. An empty list
    means nothing is breaching, which the panel renders as exactly that.
    """
    now = now or datetime.now(timezone.utc)
    alerts: list[dict[str, Any]] = []
    access = await job_access.load(session, user)
    scope, scope_params = access.scope(caps.VIEW_INTELLIGENCE_DASHBOARDS).sql("j")

    # 1. HM review latency ladder (section 4: nudge at 18h, alert at 24h,
    #    escalation at 48h). A profile awaiting its first decision is a link
    #    still sitting at `applied`.
    row = (
        await session.execute(
            sql_text(
                "SELECT "
                "COUNT(*) FILTER (WHERE created_at <= :t18) AS over_nudge, "
                "COUNT(*) FILTER (WHERE created_at <= :t24) AS over_alert, "
                "COUNT(*) FILTER (WHERE created_at <= :t48) AS over_escalation "
                "FROM job_candidate_links "
                "WHERE tenant_id = :tid AND archived_at IS NULL "
                "AND status = 'applied' "
                f"AND job_id IN (SELECT j.id FROM jobs j WHERE {scope})"
            ),
            {
                **scope_params,
                "tid": str(user.tenant_id),
                "t18": now - timedelta(hours=HM_NUDGE_HOURS),
                "t24": now - timedelta(hours=HM_ALERT_HOURS),
                "t48": now - timedelta(hours=HM_ESCALATION_HOURS),
            },
        )
    ).mappings().one()
    over_escalation = int(row["over_escalation"] or 0)
    over_alert = int(row["over_alert"] or 0) - over_escalation
    over_nudge = int(row["over_nudge"] or 0) - over_alert - over_escalation
    if over_escalation:
        alerts.append(
            {
                "id": "hm-review-escalation",
                "severity": "red",
                "title": "Profile reviews past 48 hours",
                "detail": (
                    f"{over_escalation} submitted "
                    f"{'profile has' if over_escalation == 1 else 'profiles have'} "
                    "waited over 48 hours for a first decision. The "
                    "specification escalates these to the BU head."
                ),
                "link_path": "/org/candidates",
            }
        )
    if over_alert:
        alerts.append(
            {
                "id": "hm-review-alert",
                "severity": "red",
                "title": "Profile reviews past 24 hours",
                "detail": (
                    f"{over_alert} submitted "
                    f"{'profile has' if over_alert == 1 else 'profiles have'} "
                    "waited between 24 and 48 hours for a first decision, "
                    "outside the 24 hour SLA window."
                ),
                "link_path": "/org/candidates",
            }
        )
    if over_nudge:
        alerts.append(
            {
                "id": "hm-review-nudge",
                "severity": "amber",
                "title": "Profile reviews approaching the SLA",
                "detail": (
                    f"{over_nudge} submitted "
                    f"{'profile has' if over_nudge == 1 else 'profiles have'} "
                    "waited between 18 and 24 hours for a first decision."
                ),
                "link_path": "/org/candidates",
            }
        )

    # 2. Credit protection (section 5.2 agent 5), on the product's standing
    #    absolute thresholds rather than the spec's percentage wording; the
    #    invitation gate itself already blocks at zero, this panel says so
    #    where the operational metrics live.
    summary = (
        await credits.summarize(session, uuid.UUID(str(user.tenant_id)))
        if access.holds(caps.VIEW_BILLING)
        else None
    )
    if summary is not None and not summary.unlimited:
        if summary.exhausted and summary.granted_subunits > 0:
            alerts.append(
                {
                    "id": "credits-exhausted",
                    "severity": "red",
                    "title": "Reports used up",
                    "detail": (
                        "The report balance is at or below zero. New "
                        "assessment invitations are paused until a top up; "
                        "interviews, reviews and offers already in motion "
                        "continue."
                    ),
                    "link_path": "/org/billing",
                }
            )
        elif summary.warning_level >= 2:
            alerts.append(
                {
                    "id": "credits-critical",
                    "severity": "red",
                    "title": "Report balance critical",
                    "detail": (
                        "The report balance is at or below 10 reports. "
                        "Automated sourcing work will pause when it reaches "
                        "zero."
                    ),
                    "link_path": "/org/billing",
                }
            )
        elif summary.warning_level == 1:
            alerts.append(
                {
                    "id": "credits-low",
                    "severity": "amber",
                    "title": "Reports running low",
                    "detail": "The report balance is at or below 20 reports.",
                    "link_path": "/org/billing",
                }
            )

    # 3. Pipeline stagnation, from the same engine the dashboards read.
    stagnation = await foundation.candidate_stagnation_rate(
        session, user.tenant_id, now=now, jobs=(scope, scope_params)
    )
    if stagnation["status"] in ("amber", "red"):
        stale = stagnation["inputs"]["stale_candidates"]
        alerts.append(
            {
                "id": "pipeline-stagnation",
                "severity": stagnation["status"],
                "title": "Candidates stagnating in the pipeline",
                "detail": (
                    f"{stale} active "
                    f"{'candidate has' if stale == 1 else 'candidates have'} "
                    "been inactive in their current stage beyond its aging "
                    "threshold."
                ),
                "link_path": "/org/candidates",
            }
        )

    severity_rank = {"red": 0, "amber": 1}
    alerts.sort(key=lambda alert: severity_rank.get(alert["severity"], 2))
    return alerts
