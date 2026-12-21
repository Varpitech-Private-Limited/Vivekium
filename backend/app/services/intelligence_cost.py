"""Recruitment cost: what was spent, shared once, and compared with the budget.

Two sources, both HR's: Central HR Configuration (team cost, portals, shared
advertising, charges) and recorded expenses. A shared amount is one pool, split
by its one method across EVERY job of the company; the reader's filters choose
which shares are shown, never how the pool is split. Candidate pay (CTC) is not
read here at all.
"""
from __future__ import annotations

import calendar
import uuid
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Any, Callable

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.services import intelligence_config as hr_config
from app.services import intelligence_dictionary as dictionary
from app.services import intelligence_engine as engine
from app.services import intelligence_requisitions
from app.services.intelligence_config import CHANNELS, ConfigurationRefused, Item

KINDS: dict[str, str] = {
    "planned": "Planned", "approved": "Approved budget", "committed": "Committed", "actual": "Actual",
}
CATEGORIES: dict[str, str] = {
    "agency_fee": "Agency fee",
    "job_portal": "Job portal for this job",
    "advertising": "Advertising for this job",
    "assessment": "Assessments",
    "bgv": "Background verification",
    "referral": "Referral payout",
    "other": "Other recruitment expense",
}
INTERNAL = "Recruitment team"
#: A channel an expense pays for when HR names none.
_CATEGORY_CHANNEL = {"agency_fee": "agency", "referral": "referral"}
_USAGE_CATEGORY = {"assessment": "assessment_charge", "bgv": "bgv_charge"}
NO_CHANNEL = "Not tied to a channel"


@dataclass
class JobCost:
    job_id: uuid.UUID
    title: str
    department: str
    selected: bool
    active: bool
    joiners: int = 0
    applications: int = 0
    recruiter_days: float = 0.0
    usage: dict[str, int] = field(default_factory=dict)
    channel_applications: dict[str, int] = field(default_factory=dict)
    channel_joiners: dict[str, int] = field(default_factory=dict)
    agency_joiners: int = 0
    agency_fees: float = 0.0
    planned: float = 0.0
    #: category -> amount, and channel (or None) -> amount: the same money twice over.
    spent: dict[str, float] = field(default_factory=lambda: defaultdict(float))
    by_channel: dict[str | None, float] = field(default_factory=lambda: defaultdict(float))
    series: dict[str, float] = field(default_factory=lambda: defaultdict(float))

    def add(self, category: str, amount: float, channel: str | None) -> None:
        self.spent[category] += amount
        self.by_channel[channel] += amount

    @property
    def internal(self) -> float:
        return self.spent.get(INTERNAL, 0.0)

    @property
    def total(self) -> float:
        return sum(self.spent.values())


@dataclass
class Ledger:
    ctx: engine.Context
    jobs: list[JobCost]
    internal_missing: list[str]
    external_missing: list[str]
    has_internal: bool
    has_external: bool
    unallocated: float
    unlinked_agency_fees: int
    vacancy: list[dict[str, Any]]

    @property
    def selected(self) -> list[JobCost]:
        return [job for job in self.jobs if job.selected]


def _overlap(start: date, end: date | None, low: date | None, high: date) -> tuple[date, date] | None:
    first = max(start, low) if low else start
    last = min(end, high) if end else high
    return (first, last) if first <= last else None


def months(first: date, last: date) -> float:
    """How many months a span is, part of a month counted by its days."""
    total, day = 0.0, first
    while day <= last:
        length = calendar.monthrange(day.year, day.month)[1]
        month_end = day.replace(day=length)
        total += ((min(last, month_end) - day).days + 1) / length
        day = month_end + timedelta(days=1)
    return total


def _team_pools(
    config: hr_config.Configuration, low: date | None, high: date
) -> tuple[float, list[str], bool]:
    """(amount spent on recruitment, what is missing, whether anything is stated)."""
    amount, missing, stated = 0.0, [], False
    allocations = config.of("recruitment_time_allocation")
    for cost in config.of("recruitment_team_cost"):
        span = _overlap(cost.effective_from, cost.effective_to, low, high)
        if span is None:
            continue
        stated = True
        monthly = float(cost.values["amount"]) / (12 if cost.values["basis"] == "annual" else 1)
        covered = 0
        for share in allocations:
            part = _overlap(share.effective_from, share.effective_to, *span) if share.scope_key == cost.scope_key else None
            if part is not None:
                covered += (part[1] - part[0]).days + 1
                amount += monthly * months(*part) * float(share.values["percent"]) / 100
        if covered < (span[1] - span[0]).days + 1:
            missing.append(f"Recruitment time for {cost.values['team']}")
    if not stated:
        missing.append("Recruitment team cost")
    return amount, missing, stated


def _shared_items(config: hr_config.Configuration, low: date | None, high: date) -> list[tuple[str, float, Item]]:
    """Portals and campaigns, by the days of their own period inside this one."""
    out = []
    for kind, category in (("job_portal_subscription", "job_portal"), ("common_advertising", "advertising")):
        for item in config.of(kind):
            span = _overlap(item.effective_from, item.effective_to, low, high)
            if span is not None and item.effective_to is not None:
                share = ((span[1] - span[0]).days + 1) / ((item.effective_to - item.effective_from).days + 1)
                out.append((category, float(item.values["amount"]) * share, item))
    return out


_WEIGHTS: dict[str, Callable[[JobCost], float]] = {
    "actual_usage": lambda job: job.applications,
    "recruiter_time": lambda job: job.recruiter_days,
    "requisition_count": lambda job: 1 if job.active else 0,
    "joiner_count": lambda job: job.joiners,
}


def _share(jobs: list[JobCost], category: str, amount: float, method: str, channel: str | None) -> float:
    """Split one pool once. Returns what could not be split because nobody used it."""
    weights = [float(_WEIGHTS[method](job)) for job in jobs]
    whole = sum(weights)
    if whole <= 0:
        return amount
    for job, weight in zip(jobs, weights):
        if weight:
            job.add(category, amount * weight / whole, channel)
    return 0.0


async def ledger(ctx: engine.Context) -> Ledger:
    """Every job's cost for the period, in four queries whatever the size."""
    since = ctx.filters.since
    until = min(ctx.filters.until, ctx.today) if ctx.filters.until else ctx.today
    ctx.params |= {"cost_from": since, "cost_to": until}
    planned = " + ".join(
        f"COALESCE(r.{name}, 0)" for name in
        ("advertising_allocation", "assessment_cost", "bgv_cost", "referral_incentive", "other_expense_amount")
    )
    in_period = "(CAST(:cost_from AS date) IS NULL OR {0} >= :cost_from) AND {0} <= CAST(:cost_to AS date)"
    approved_on = "(r.approved_at AT TIME ZONE :tz)::date"
    rows = (
        await engine._run(ctx, f"""
            SELECT j.id, j.title, {approved_on} AS approved_on, COALESCE(j.department, 'No department') AS department, ({ctx.job_where}) IS TRUE AS selected,
                   COALESCE({approved_on} <= CAST(:cost_to AS date) AND (CAST(:cost_from AS date) IS NULL
                     OR COALESCE(j.closed_at, j.archived_at) IS NULL
                     OR (COALESCE(j.closed_at, j.archived_at) AT TIME ZONE :tz)::date >= :cost_from), false) AS active,
                   CASE WHEN {in_period.format(approved_on)} THEN {planned} ELSE 0 END AS planned,
                   COALESCE((SELECT sum(GREATEST(0, EXTRACT(EPOCH FROM
                         LEAST(COALESCE(ja.revoked_at AT TIME ZONE :tz, CAST(:cost_to AS date) + 1), CAST(:cost_to AS date) + 1)
                         - GREATEST(ja.assigned_at AT TIME ZONE :tz, COALESCE(CAST(:cost_from AS date), '-infinity'::date))) / 86400))
                      FROM job_assignments ja WHERE ja.job_id = j.id AND ja.assignment_role = 'recruiter'
                        AND ja.assigned_at AT TIME ZONE :tz < CAST(:cost_to AS date) + 1), 0) AS recruiter_days
            {intelligence_requisitions.JOB_FROM} WHERE j.tenant_id = :tid ORDER BY j.title, j.id""")
    ).mappings().all()
    jobs = {
        row["id"]: JobCost(
            row["id"], row["title"], row["department"], row["selected"], row["active"],
            recruiter_days=float(row["recruiter_days"]), planned=float(row["planned"]),
        )
        for row in rows
    }
    # Applications and joiners by channel. A fee or payout that names the
    # application says how that person really came.
    applications = (
        await engine._run(ctx, f"""
            SELECT a.job_id, a.channel, count(*) FILTER (WHERE a.received) AS received,
                   count(*) FILTER (WHERE a.joined) AS joined, count(*) FILTER (WHERE a.joined AND a.agency IS NOT NULL) AS agency_joined,
                   COALESCE(sum(a.agency) FILTER (WHERE a.joined), 0) AS agency_fees
            FROM (SELECT l.job_id, f.agency, CASE WHEN f.agency IS NOT NULL THEN 'agency' WHEN f.referral THEN 'referral'
                             ELSE {engine.CHANNEL_KEY_SQL} END AS channel,
                         l.status <> 'sourced' AND {in_period.format("(l.created_at AT TIME ZONE :tz)::date")} AS received,
                         COALESCE({in_period.format('o.joined_on')}, false) AS joined
                  FROM job_candidate_links l
                  LEFT JOIN application_offers o ON o.job_candidate_link_id = l.id
                  LEFT JOIN (SELECT job_candidate_link_id, sum(amount) FILTER (WHERE category = 'agency_fee') AS agency,
                                    bool_or(category = 'referral') AS referral
                             FROM recruitment_expenses WHERE tenant_id = :tid AND kind = 'actual' AND voided_at IS NULL
                               AND job_candidate_link_id IS NOT NULL GROUP BY 1) f ON f.job_candidate_link_id = l.id
                  WHERE l.tenant_id = :tid) a
            WHERE a.received OR a.joined GROUP BY 1, 2""")
    ).mappings().all()
    for row in applications:
        job = jobs[row["job_id"]]
        job.applications += row["received"]
        job.joiners += row["joined"]
        job.channel_applications[row["channel"]] = row["received"]
        job.channel_joiners[row["channel"]] = row["joined"]
        job.agency_joiners += row["agency_joined"]
        job.agency_fees += float(row["agency_fees"])
    expenses = (
        await engine._run(ctx, f"""
            SELECT job_id, kind, category, channel, allocation_method, job_candidate_link_id IS NOT NULL AS linked,
                   sum(amount) AS amount, count(*) AS n
            FROM recruitment_expenses WHERE tenant_id = :tid AND voided_at IS NULL AND {in_period.format('spent_on')}
            GROUP BY 1, 2, 3, 4, 5, 6""")
    ).mappings().all()
    usage = (
        await engine._run(ctx, f"""
            SELECT u.job_id, u.category, u.day, count(*) AS n FROM (
                SELECT ac.job_id, 'assessment' AS category, (ac.completed_at AT TIME ZONE :tz)::date AS day
                FROM assessment_conversations ac WHERE ac.tenant_id = :tid AND ac.completed_at IS NOT NULL
                UNION ALL
                SELECT l.job_id, 'bgv', (b.first_sent_at AT TIME ZONE :tz)::date
                FROM bgv_verifications b JOIN job_candidate_links l ON l.id = b.initiated_from_link_id
                WHERE b.tenant_id = :tid AND b.first_sent_at IS NOT NULL
            ) u WHERE {in_period.format('u.day')} GROUP BY 1, 2, 3""")
    ).mappings().all()
    vacancy = (
        await engine._run(ctx, f"""
            {engine._with(ctx, {'slots'})} SELECT x.level, x.department, x.job_id, x.job_title,
                sum(COALESCE(x.joined_on, x.ended_on, x.today) - x.approved_on) AS days
            FROM slots x
            WHERE {ctx.period_sql('x.approved_on')} AND COALESCE(x.joined_on, x.ended_on, x.today) >= x.approved_on
            GROUP BY 1, 2, 3, 4""")
    ).mappings().all()

    everyone = list(jobs.values())
    unallocated, external = 0.0, False
    recorded: set[tuple[uuid.UUID, str]] = set()
    unlinked = 0
    for row in expenses:
        amount = float(row["amount"])
        if row["kind"] != "actual":
            jobs[row["job_id"]].series[row["kind"]] += amount
            continue
        external = True
        channel = row["channel"] or _CATEGORY_CHANNEL.get(row["category"])
        if row["job_id"] is None:
            unallocated += _share(everyone, row["category"], amount, row["allocation_method"], channel)
            continue
        job = jobs[row["job_id"]]
        job.add(row["category"], amount, channel)
        recorded.add((row["job_id"], row["category"]))
        if row["category"] == "agency_fee" and not row["linked"] and job.selected:
            unlinked += row["n"]
    external_missing: dict[str, None] = {}
    for row in usage:
        if (row["job_id"], row["category"]) in recorded:
            continue
        kind = _USAGE_CATEGORY[row["category"]]
        charge = ctx.config.one(kind, row["day"])
        if charge is None:
            if jobs[row["job_id"]].selected:
                external_missing[hr_config.KINDS[kind].label] = None
            continue
        external = True
        each = float(charge.values["amount"]) / float(charge.values.get("units", 1))
        jobs[row["job_id"]].add(row["category"], each * row["n"], None)
    # With no start chosen, shared cost counts from the first approved requisition:
    # what was spent before there was one to hire for belongs to none of them.
    # shortcut: a pool is split over the whole period, not month by month; split
    # by month if two short periods must add up to the long one exactly.
    pool_from = since or min((row["approved_on"] for row in rows if row["approved_on"]), default=until)
    for category, amount, item in _shared_items(ctx.config, pool_from, until):
        external = True
        unallocated += _share(everyone, category, amount, item.values["allocation_method"], item.values.get("channel"))
    team, internal_missing, stated = _team_pools(ctx.config, pool_from, until)
    method = ctx.config.one("shared_cost_allocation", until)
    internal = stated and method is not None and team > 0
    if method is None:
        internal_missing.append(hr_config.KINDS["shared_cost_allocation"].label)
    elif team:
        unallocated += _share(everyone, INTERNAL, team, method.values["allocation_method"], None)
    if not external and not external_missing:
        external_missing["Recruitment expenses"] = None
    return Ledger(
        ctx, everyone, internal_missing, list(external_missing), internal, external, unallocated, unlinked,
        [dict(row) for row in vacancy],
    )


# ── Results ──────────────────────────────────────────────────────────────────


def _of(ledger: Ledger, value: float, sample: int, missing: list[str], *, num: Any = None, den: Any = None,
        reason: str | None = None) -> engine.Result:
    notes = [reason] if reason else []
    if missing:
        notes.append("Not every cost is known yet.")
    if ledger.unallocated > 0.005:
        shown = hr_config.money(ledger.unallocated, ledger.ctx.config.conventions.currency)
        notes.append(f"{shown} of shared cost could not be divided, because nothing in the period used it.")
    partial = bool(missing) or ledger.unallocated > 0.005
    return engine.Result(
        dictionary.PARTIAL if partial else dictionary.AVAILABLE, value=round(value, 2), sample_size=sample,
        numerator=None if num is None else round(num, 2), denominator=den, missing=missing,
        reason=" ".join(notes) or None,
    )


def _needs(missing: list[str], where: str = "Open Intelligence, Configuration.") -> engine.Result:
    return engine.Result(
        dictionary.NEEDS_HR, missing=missing, reason=f"Missing: {', '.join(missing)}. {where}"
    )


def _nobody_joined(reason: str = "Nobody joined in this selection, so there is no cost per hire.") -> engine.Result:
    return engine.Result(dictionary.NOT_APPLICABLE, reason=reason)


def _channels(ledger: Ledger) -> dict[str, tuple[float, int]]:
    """channel -> (cost, joiners). Cost tied to no channel follows the applications each brought."""
    cost: dict[str, float] = defaultdict(float)
    joined: dict[str, int] = defaultdict(int)
    brought: dict[str, int] = defaultdict(int)
    loose = 0.0
    for job in ledger.selected:
        for channel, amount in job.by_channel.items():
            if channel is None:
                loose += amount
            else:
                cost[channel] += amount
        for channel, n in job.channel_joiners.items():
            joined[channel] += n
        for channel, n in job.channel_applications.items():
            brought[channel] += n
    whole = sum(brought.values())
    for channel, n in brought.items():
        if whole and n:
            cost[channel] += loose * n / whole
    if loose and not whole:
        cost[NO_CHANNEL] += loose
    return {channel: (cost.get(channel, 0.0), joined.get(channel, 0)) for channel in cost.keys() | joined.keys()}


def judge(ledger: Ledger, metric_id: str) -> engine.Result:
    jobs = ledger.selected
    missing = [*ledger.internal_missing, *ledger.external_missing]
    known = ledger.has_internal or ledger.has_external
    joiners = sum(job.joiners for job in jobs)
    if metric_id == "internal_recruitment_cost":
        if not ledger.has_internal:
            return _needs(ledger.internal_missing or ["Recruitment time"])
        return _of(ledger, sum(j.internal for j in jobs), len(jobs), ledger.internal_missing)
    if metric_id == "external_recruitment_cost":
        if not ledger.has_external:
            return _needs(ledger.external_missing)
        return _of(ledger, sum(j.total - j.internal for j in jobs), len(jobs), ledger.external_missing)
    if metric_id == "cost_of_vacancy":
        return _vacancy(ledger)
    if metric_id == "agency_cost_per_hire":
        hired, fees = sum(j.agency_joiners for j in jobs), sum(j.agency_fees for j in jobs)
        lacking = [f"Application named on {ledger.unlinked_agency_fees} agency fee(s)"] if ledger.unlinked_agency_fees else []
        if hired:
            return _of(ledger, fees / hired, hired, lacking, num=fees, den=hired)
        return _needs(lacking, "Record each agency fee against the person it hired.") if lacking and joiners else (
            _nobody_joined("Nobody in this selection was hired through an agency.")
        )
    if metric_id in ("cost_per_hire", "department_cost_per_hire", "sourcing_channel_cost_per_hire") and not joiners:
        return _nobody_joined()
    if not known:
        return _needs(missing)
    if metric_id in ("cost_per_hire", "department_cost_per_hire"):
        cost = sum(j.total for j in jobs if j.joiners)
        return _of(ledger, cost / joiners, joiners, missing, num=cost, den=joiners)
    if metric_id in ("budget_variance", "budget_utilisation"):
        funded = [j for j in jobs if j.series.get("approved")]
        if not funded:
            return _needs(["Approved recruitment budget"], "Add it under Expenses as an approved budget.")
        budget, actual = sum(j.series["approved"] for j in funded), sum(j.total for j in funded)
        bare = sum(1 for j in jobs if j.active and not j.series.get("approved"))
        reason = f"{bare} requisition(s) with no approved budget are left out." if bare else None
        value = actual - budget if metric_id == "budget_variance" else actual / budget * 100
        return _of(ledger, value, len(funded), missing, num=actual, den=round(budget, 2), reason=reason)
    total = sum(j.total for j in jobs)
    if metric_id == "sourcing_channel_cost_per_hire":
        return _of(ledger, total / joiners, joiners, missing, num=total, den=joiners)
    return _of(ledger, total, len(jobs), missing)


def _vacancy_rate(ledger: Ledger, level: str | None) -> float | None:
    stated = {item.values.get("level"): item.values for item in ledger.ctx.config.on("vacancy_assumption", ledger.ctx.today)}
    values = stated.get(level) or stated.get(None)
    return None if values is None else float(values["daily_contribution_loss"]) + float(values.get("daily_cover_cost", 0))


def _vacancy(ledger: Ledger) -> engine.Result:
    label = hr_config.KINDS["vacancy_assumption"].label
    if not ledger.ctx.config.on("vacancy_assumption", ledger.ctx.today):
        return _needs([label])
    if not ledger.vacancy:
        return engine.Result(dictionary.WAITING, reason="No requisition has been approved yet.")
    priced = [(row, _vacancy_rate(ledger, row["level"])) for row in ledger.vacancy]
    value = sum(float(row["days"]) * rate for row, rate in priced if rate is not None)
    without = sum(1 for _, rate in priced if rate is None)
    if without == len(priced):
        return _needs([label])
    return engine.Result(
        dictionary.PARTIAL if without else dictionary.AVAILABLE, value=round(value, 2), sample_size=len(priced),
        missing=[label] if without else [],
        reason=f"{without} requisition(s) have no approved loss for their job level." if without else None,
    )


def _segment(ledger: Ledger, label: str, value: float | None, sample: int, *, unit: str = "money",
             num: float | None = None, den: float | None = None) -> dict[str, Any]:
    return {
        "label": label,
        "value": None if value is None else round(value, 2),
        "display": "N/A" if value is None else engine.display(unit, value, ledger.ctx.config.conventions.currency),
        "numerator": None if num is None else round(num, 2),
        "denominator": den,
        "sample_size": sample,
    }


def _measure(metric_id: str, job: JobCost) -> float:
    if metric_id == "internal_recruitment_cost":
        return job.internal
    if metric_id == "external_recruitment_cost":
        return job.total - job.internal
    return job.total


def segments(ledger: Ledger, metric_id: str) -> list[dict[str, Any]]:
    result = judge(ledger, metric_id)
    if result.value is None:
        return []
    jobs = ledger.selected
    if metric_id == "cost_of_vacancy":
        by_department: dict[str, list[float]] = defaultdict(list)
        for row in ledger.vacancy:
            rate = _vacancy_rate(ledger, row["level"])
            if rate is not None:
                by_department[row["department"] or "No department"].append(float(row["days"]) * rate)
        return [_segment(ledger, name, sum(v), len(v)) for name, v in sorted(by_department.items())]
    if metric_id == "external_recruitment_cost":
        spent: dict[str, float] = defaultdict(float)
        for job in jobs:
            for category, amount in job.spent.items():
                if category != INTERNAL:
                    spent[CATEGORIES[category]] += amount
        return [_segment(ledger, name, amount, len(jobs)) for name, amount in sorted(spent.items())]
    if metric_id in ("sourcing_channel_cost", "sourcing_channel_cost_per_hire"):
        per_hire = metric_id.endswith("per_hire")
        return [
            _segment(
                ledger, CHANNELS.get(channel, channel), (cost / n if n else None) if per_hire else cost, n,
                num=cost if per_hire else None, den=n if per_hire else None,
            )
            for channel, (cost, n) in sorted(_channels(ledger).items(), key=lambda pair: -pair[1][0])
        ]
    if metric_id == "budget_variance":
        funded = [j for j in jobs if j.series.get("approved")]
        return [
            _segment(ledger, "Planned", sum(j.planned + j.series.get("planned", 0) for j in funded), len(funded)),
            _segment(ledger, KINDS["approved"], sum(j.series["approved"] for j in funded), len(funded)),
            _segment(ledger, KINDS["committed"], sum(j.series.get("committed", 0) for j in funded), len(funded)),
            _segment(ledger, KINDS["actual"], sum(j.total for j in funded), len(funded)),
        ]
    if metric_id == "budget_utilisation":
        return [
            _segment(ledger, j.title, j.total / j.series["approved"] * 100, 1, unit="percent", num=j.total,
                     den=round(j.series["approved"], 2))
            for j in jobs if j.series.get("approved")
        ][: engine.SEGMENTS_LIMIT]
    out = []
    for name in sorted({job.department for job in jobs}):
        own = [job for job in jobs if job.department == name]
        joined = sum(job.joiners for job in own)
        if metric_id == "agency_cost_per_hire":
            hired, fees = sum(j.agency_joiners for j in own), sum(j.agency_fees for j in own)
            out.append(_segment(ledger, name, fees / hired if hired else None, hired, num=fees, den=hired))
        elif metric_id in ("cost_per_hire", "department_cost_per_hire"):
            cost = sum(job.total for job in own if job.joiners)
            out.append(_segment(ledger, name, cost / joined if joined else None, joined, num=cost, den=joined))
        else:
            out.append(_segment(ledger, name, sum(_measure(metric_id, j) for j in own), len(own)))
    return out


def records(ledger: Ledger, metric_id: str) -> tuple[list[dict[str, Any]], int]:
    """One line per requisition that carries cost."""
    if judge(ledger, metric_id).value is None:
        return [], 0
    currency = ledger.ctx.config.conventions.currency
    rows = []
    if metric_id == "cost_of_vacancy":
        for row in ledger.vacancy:
            rate = _vacancy_rate(ledger, row["level"])
            if rate is not None:
                rows.append((row["job_id"], row["job_title"], float(row["days"]) * rate,
                             f"{row['days']} vacancy days"))
    else:
        for job in ledger.selected:
            amount = job.agency_fees if metric_id == "agency_cost_per_hire" else _measure(metric_id, job)
            counted = job.joiners if metric_id in ("cost_per_hire", "department_cost_per_hire") else True
            if amount and counted:
                rows.append((job.job_id, job.title, amount, f"{job.joiners} joined"))
    rows.sort(key=lambda row: -row[2])
    return (
        [
            {"job_id": job_id, "job_title": title, "label": title,
             "detail": f"{hr_config.money(amount, currency)}, {note}", "at": None}
            for job_id, title, amount, note in rows[: engine.RECORDS_LIMIT]
        ],
        len(rows),
    )


# ── Recording expenses ───────────────────────────────────────────────────────

FIELDS: tuple[hr_config.Field, ...] = (
    hr_config.Field("kind", "This is", "select", options=tuple(KINDS.items()),
                    hint="Planned, approved, committed and actual amounts are never added together."),
    hr_config.Field("category", "Category", "select", options=tuple(CATEGORIES.items())),
    hr_config.Field("amount", "Amount", "money", hint="Never include candidate pay (CTC)."),
    hr_config.Field("spent_on", "Date", "date"),
    hr_config.Field("job_id", "Job", "select", required=False, options=(),
                    hint="Leave empty only for another recruitment expense shared by several jobs."),
    hr_config.Field("link_id", "Person hired", "select", required=False, options=(),
                    hint="Who an agency fee or referral payout is for."),
    hr_config.Field("channel", "Sourcing channel", "select", required=False, options=tuple(CHANNELS.items())),
    hr_config.Field("allocation_method", "How is it shared between jobs?", "select", required=False,
                    options=tuple(hr_config.ALLOCATION_METHODS.items()), hint="Only when no job is chosen."),
    hr_config.Field("vendor", "Paid to", required=False),
    hr_config.Field("description", "Description", "textarea", required=False),
    hr_config.Field("evidence_reference", "Invoice or reference", required=False),
)


async def record(
    session: AsyncSession, *, tenant_id: uuid.UUID, user_id: uuid.UUID, kind: str, category: str, amount: float,
    spent_on: date, job_id: uuid.UUID | None, link_id: uuid.UUID | None, channel: str | None,
    allocation_method: str | None, vendor: str | None, description: str | None, evidence_reference: str | None,
) -> uuid.UUID:
    """One recruitment expense. The caller has checked that the job is visible."""
    config = await hr_config.load(session, tenant_id)
    if job_id is None:
        if kind != "actual" or category != "other":
            raise ConfigurationRefused(
                "Choose the job. Portals, shared advertising and package prices belong in Configuration."
            )
        if allocation_method is None:
            raise ConfigurationRefused("Choose how this shared expense is divided between jobs.")
    elif allocation_method is not None:
        raise ConfigurationRefused("An expense for one job is not divided between jobs.")
    if kind == "actual" and evidence_reference is None:
        raise ConfigurationRefused("Give the invoice or reference that shows this was spent.")
    if kind == "actual" and spent_on > config.conventions.today():
        raise ConfigurationRefused("An actual expense cannot be dated in the future.")
    if link_id is not None:
        owner = (
            await session.execute(
                text("SELECT job_id FROM job_candidate_links WHERE id = :lid AND tenant_id = :tid"),
                {"lid": str(link_id), "tid": str(tenant_id)},
            )
        ).scalar_one_or_none()
        if owner is None or owner != job_id:
            raise ConfigurationRefused("That application is not on the chosen job.")
    expense_id = uuid.uuid4()
    await session.execute(
        text(
            "INSERT INTO recruitment_expenses (id, tenant_id, kind, category, amount, currency, tax_basis, spent_on, "
            "job_id, job_candidate_link_id, channel, allocation_method, vendor, description, evidence_reference, "
            "created_by) VALUES (:id, :tid, :kind, :category, :amount, :currency, :tax, :day, :jid, :lid, :channel, "
            ":method, :vendor, :description, :evidence, :uid)"
        ),
        {
            "id": str(expense_id), "tid": str(tenant_id), "kind": kind, "category": category, "amount": amount,
            "currency": config.conventions.currency, "tax": config.conventions.tax_basis, "day": spent_on,
            "jid": str(job_id) if job_id else None, "lid": str(link_id) if link_id else None, "channel": channel,
            "method": allocation_method, "vendor": vendor, "description": description,
            "evidence": evidence_reference, "uid": str(user_id),
        },
    )
    return expense_id


async def void(
    session: AsyncSession, *, tenant_id: uuid.UUID, expense_id: uuid.UUID, reason: str, user_id: uuid.UUID
) -> bool:
    """Withdraw an expense; the row and the reason stay. False when it is not there to void."""
    done = await session.execute(
        text(
            "UPDATE recruitment_expenses SET voided_at = now(), voided_by = :uid, void_reason = :reason "
            "WHERE id = :id AND tenant_id = :tid AND voided_at IS NULL RETURNING 1"
        ),
        {"uid": str(user_id), "reason": reason, "id": str(expense_id), "tid": str(tenant_id)},
    )
    return done.first() is not None


async def _hired(ctx: engine.Context) -> list[dict[str, str]]:
    """People with an accepted offer or a joining, on the jobs this reader may see."""
    rows = (
        await engine._run(
            ctx,
            "SELECT o.job_candidate_link_id AS id, COALESCE(c.full_name, 'Candidate') AS name, j.title "
            f"{intelligence_requisitions.JOB_FROM} JOIN application_offers o ON o.job_id = j.id "
            "JOIN job_candidate_links l ON l.id = o.job_candidate_link_id "
            "LEFT JOIN candidates c ON c.id = l.candidate_id "
            f"WHERE {ctx.job_where} AND (o.accepted_on IS NOT NULL OR o.joined_on IS NOT NULL) "
            "ORDER BY o.joined_on DESC NULLS FIRST, 2, 1 LIMIT 500",
        )
    ).mappings().all()
    return [{"value": str(row["id"]), "label": f"{row['name']}, {row['title']}"} for row in rows]


async def listing(session: AsyncSession, user: Any, *, can_edit: bool) -> dict[str, Any]:
    """Expenses on the jobs this reader may see; shared ones only for an editor."""
    ctx = await engine.context(session, user, engine.Filters())
    rows = (
        await engine._run(
            ctx,
            "SELECT e.id, e.kind, e.category, e.amount, e.currency, e.spent_on, e.job_id, j.title AS job_title, "
            "e.job_candidate_link_id AS link_id, e.channel, e.allocation_method, e.vendor, e.description, "
            "e.evidence_reference, e.created_at, e.voided_at, e.void_reason, "
            "COALESCE(u.full_name, u.email) AS created_by_name "
            "FROM recruitment_expenses e LEFT JOIN users u ON u.id = e.created_by "
            "LEFT JOIN jobs j ON j.id = e.job_id LEFT JOIN job_requisitions r ON r.job_id = j.id "
            "LEFT JOIN job_vhint_settings v ON v.job_id = j.id "
            f"WHERE e.tenant_id = :tid AND (({ctx.job_where}) OR (e.job_id IS NULL AND {'TRUE' if can_edit else 'FALSE'})) "
            "ORDER BY e.spent_on DESC, e.created_at DESC, e.id LIMIT 500",
        )
    ).mappings().all()
    fields = {f.key: f.out() for f in FIELDS} if can_edit else {}
    if can_edit:
        fields["job_id"]["options"] = (await engine.filter_choices(session, user))["jobs"]
        fields["link_id"]["options"] = await _hired(ctx)
    return {
        "fields": list(fields.values()),
        "items": [
            dict(row) | {
                "amount": float(row["amount"]),
                "kind_label": KINDS[row["kind"]],
                "category_label": CATEGORIES[row["category"]],
                "amount_display": hr_config.money(row["amount"], row["currency"]),
            }
            for row in rows
        ],
        "currency": ctx.config.conventions.currency,
        "can_edit": can_edit,
    }
