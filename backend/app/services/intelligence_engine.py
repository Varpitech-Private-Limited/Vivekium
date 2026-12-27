"""Computes the metric dictionary with set-based SQL.

ONE JOB SCOPE. Every query starts from `sj`: the jobs this reader may see that
pass the global filters. A numerator and its denominator, a figure and its
records, always come from the same rows.

ONE STATEMENT. The overview asks for every relation's aggregates in a single
statement, so the number of queries does not grow with metrics, jobs or people.

`_visible_jobs` is the only place that says which jobs a reader may see.
"""
from __future__ import annotations

import re
import uuid
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.services import capabilities as caps
from app.services import intelligence_config, intelligence_requisitions, job_access, report_access
from app.services import intelligence_dictionary as dictionary
from app.services.hiring_pipeline import PIPELINE_ORDER, STAGE_LABELS
from app.services.intelligence_config import ACTION_TYPES, CHANNELS, Configuration
from app.services.intelligence_dictionary import METRICS, SECTIONS, Input, Metric
from app.services.rating import GRADES as MATCH_GRADES
from app.services.vhint import grades as vhint_grades
from app.services.vhint.spec import NOT_ASSESSED, PARAMETERS
from app.services.vhint.join_stay import NOT_ENOUGH

RECORDS_LIMIT = 100
SEGMENTS_LIMIT = 50

STATUS_DISPLAY: dict[str, str] = {
    dictionary.WAITING: "Waiting for first activity",
    dictionary.NEEDS_HR: "Needs HR input",
    dictionary.NEEDS_EXTERNAL: "Needs external data",
    dictionary.NOT_MEASURABLE: "Not measurable by design",
    dictionary.NOT_APPLICABLE: "N/A",
}


async def _visible_jobs(session: AsyncSession, user: Any, alias: str) -> tuple[str, dict[str, Any]]:
    """The SQL predicate for the jobs whose figures this reader may see."""
    access = await job_access.load(session, user)
    return access.scope(caps.VIEW_INTELLIGENCE_DASHBOARDS).sql(alias)


@dataclass(frozen=True)
class Filters:
    since: date | None = None
    until: date | None = None
    department_id: uuid.UUID | None = None
    location: str | None = None
    level: str | None = None
    role_family: str | None = None
    business_unit: str | None = None
    job_id: uuid.UUID | None = None

    def applied(self) -> dict[str, Any]:
        return dict(self.__dict__)


@dataclass
class Context:
    """One read: who asks, over what, by which conventions."""

    session: AsyncSession
    user: Any
    filters: Filters
    config: Configuration
    now: datetime
    job_where: str
    params: dict[str, Any] = field(default_factory=dict)

    @property
    def today(self) -> date:
        return self.config.conventions.day(self.now)

    def period_sql(self, column: str) -> str:
        """Both ends inclusive, in the reporting timezone."""
        if not column:
            return "TRUE"
        parts = []
        if self.filters.since is not None:
            parts.append(f"{column} >= :since")
        if self.filters.until is not None:
            parts.append(f"{column} <= :until")
        return " AND ".join(parts) or "TRUE"


async def context(
    session: AsyncSession, user: Any, filters: Filters, *, now: datetime | None = None
) -> Context:
    now = now or datetime.now(timezone.utc)
    config = await intelligence_config.load(session, user.tenant_id)
    visible, params = await _visible_jobs(session, user, "j")
    today = config.conventions.day(now)
    where = [f"j.tenant_id = :tid AND ({visible})"]
    params |= {"tid": str(user.tenant_id), "tz": config.conventions.timezone, "now": now, "today": today}
    columns = {
        "department_id": "j.department_id", "job_id": "j.id", "location": "v.work_location",
        "level": intelligence_requisitions.LEVEL_SQL, "role_family": "r.role_family",
        "business_unit": "r.business_unit",
    }
    for name, column in columns.items():
        value = getattr(filters, name)
        if value is not None:
            where.append(f"{column} = :f_{name}")
            params[f"f_{name}"] = str(value)
    if filters.since is not None:
        params["since"] = filters.since
    if filters.until is not None:
        params["until"] = filters.until
    rules = {i.values["prediction"]: i.values["positive_words"] for i in config.on("prediction_rule", today)}
    params |= {
        "join_words": rules.get("joining", []), "stay_words": rules.get("stay", []),
        "windows": config.windows(today),
        "requirement_fields": list(intelligence_requisitions.REQUIREMENT_FIELDS),
    }
    return Context(session, user, filters, config, now, " AND ".join(where), params)


# ── Time ─────────────────────────────────────────────────────────────────────


def _local(column: str) -> str:
    return f"({column} AT TIME ZONE :tz)"


def _on(column: str, name: str) -> str:
    return f"{_local(column)}::date AS {name}"


def _weekdays(day: str) -> str:
    """Mondays to Fridays from Monday 1970-01-05 up to and including `day`."""
    n = f"({day} - DATE '1970-01-05')"
    return f"(({n} / 7) * 5 + LEAST({n} % 7 + 1, 5))"


def _work_seconds(moment: str) -> str:
    local = _local(moment)
    day = f"{local}::date"
    return (
        f"({_weekdays(f'({day} - 1)')} * 86400 + CASE WHEN EXTRACT(ISODOW FROM {local}) < 6 "
        f"THEN EXTRACT(EPOCH FROM {local} - {day}) ELSE 0 END)"
    )


def duration_sql(unit: str, start: str, end: str, business: bool) -> str:
    """Days between two dates, or hours between two moments. On a business-day
    basis Saturdays and Sundays do not count; public holidays do."""
    if unit == "days":
        return f"({_weekdays(end)} - {_weekdays(start)})" if business else f"({end} - {start})"
    if business:
        return f"(({_work_seconds(end)} - {_work_seconds(start)}) / 3600.0)"
    return f"(EXTRACT(EPOCH FROM {end} - {start}) / 3600.0)"


# ── Relations ────────────────────────────────────────────────────────────────


#: A V-HINT grade stored by report version 4.0 (the Matching words), in the
#: V-HINT words used before and since (build document section 15: only AI Match
#: and Compensation use "Matching").
_GRADE_TODAY = dict(zip(MATCH_GRADES, vhint_grades.GRADES)) | {NOT_ASSESSED: vhint_grades.NOT_ENOUGH}


def _case(column: str, labels: dict[str, str], otherwise: str) -> str:
    whens = " ".join(f"WHEN '{key}' THEN '{label}'" for key, label in labels.items())
    return f"(CASE {column} {whens} ELSE {otherwise} END)"


CHANNEL_KEY_SQL = (
    "(CASE WHEN l.source_type = 'databank' THEN 'databank' WHEN l.source_type = 'sourced' THEN 'recruiter_sourced' "
    "WHEN l.application_source = 'external_link' THEN 'apply_link' ELSE 'careers_board' END)"
)
_ROLE_SQL = _case("a.owner_role", intelligence_requisitions.ROLE_LABELS, "a.owner_role")
_ACTION_SQL = _case("a.action_type", ACTION_TYPES | {"approval": "Approval"}, "a.action_type")
_STAGE_RANK = _case("{0}", {s: str(i) for i, s in enumerate(PIPELINE_ORDER)}, "'0'") + "::int"


def _sj(ctx: Context) -> str:
    r = intelligence_requisitions
    return (
        "sj AS MATERIALIZED (SELECT j.id AS job_id, j.title AS job_title, j.department, r.business_unit, "
        f"{r.LEVEL_SQL} AS level, v.work_location AS location, r.role_family, r.positions, "
        f"r.approved_at, {_on('r.approved_at', 'approved_on')}, r.approval_source, "
        "COALESCE(r.approval_required, false) AS approval_required, "
        f"COALESCE(r.submitted_completed, {r.MANDATORY_DONE_SQL}) AS fields_done, "
        f"COALESCE(r.submitted_total, {r.MANDATORY_TOTAL_SQL}) AS fields_total, "
        "CAST(:today AS date) AS today, j.ratified_at, "
        "(SELECT COALESCE(u.full_name, u.email) FROM job_assignments ja JOIN users u ON u.id = ja.user_id "
        " WHERE ja.job_id = j.id AND ja.active AND ja.assignment_role = 'recruiter' LIMIT 1) AS recruiter_name "
        f"{r.JOB_FROM} WHERE {ctx.job_where})"
    )


#: name -> (relations it reads, SQL). `x` rows always carry the job's own columns.
_RELATIONS: dict[str, tuple[tuple[str, ...], str]] = {
    "slots": ((), f"""
        SELECT sj.*, s.number, s.status, s.joined_on, s.reason, s.job_candidate_link_id AS link_id,
               {_on('s.ended_at', 'ended_on')}
        FROM position_slots s JOIN sj ON sj.job_id = s.job_id WHERE sj.approved_on IS NOT NULL"""),
    "reqs": ((), """
        SELECT sj.*, NULL::uuid AS link_id, COALESCE(o.open_slots, 0) AS open_slots,
               (b.facts ->> 'positions')::int AS original_positions,
               COALESCE((SELECT count(*) FROM jsonb_object_keys(b.facts) k
                         WHERE k = ANY(CAST(:requirement_fields AS text[]))), 0) AS baseline_fields,
               COALESCE((SELECT count(DISTINCT c.field) FROM requisition_changes c
                         WHERE c.job_id = sj.job_id AND c.change_type IN ('material', 'other')
                           AND c.field = ANY(CAST(:requirement_fields AS text[]))
                           AND jsonb_exists(b.facts, c.field)), 0) AS changed_fields,
               COALESCE(ch.priority_changes, 0) AS priority_changes,
               LEAST(sj.ratified_at, f.first_application_at) AS sourcing_at,
               COALESCE(ch.unexplained, 0) + COALESCE(e.recorded, 0)
                 + (CASE WHEN sj.approval_required AND NOT (sj.approval_source = 'approval_workflow'
                         AND sj.approved_at <= COALESCE(LEAST(sj.ratified_at, f.first_application_at), sj.approved_at))
                    THEN 1 ELSE 0 END) AS exceptions
        FROM sj
        LEFT JOIN requisition_baselines b ON b.job_id = sj.job_id AND b.version = 1
        LEFT JOIN (SELECT job_id, count(*) AS open_slots FROM position_slots
                   WHERE tenant_id = :tid AND status = 'open' GROUP BY job_id) o ON o.job_id = sj.job_id
        LEFT JOIN (SELECT job_id, count(*) FILTER (WHERE field = 'priority') AS priority_changes,
                          count(*) FILTER (WHERE change_type = 'material' AND reason IS NULL) AS unexplained
                   FROM requisition_changes WHERE tenant_id = :tid GROUP BY job_id) ch ON ch.job_id = sj.job_id
        LEFT JOIN (SELECT job_id, count(*) AS recorded FROM intelligence_exceptions
                   WHERE tenant_id = :tid GROUP BY job_id) e ON e.job_id = sj.job_id
        LEFT JOIN (SELECT job_id, min(created_at) AS first_application_at FROM job_candidate_links
                   WHERE tenant_id = :tid GROUP BY job_id) f ON f.job_id = sj.job_id
        WHERE sj.approved_on IS NOT NULL"""),
    "history": ((), """
        SELECT p.job_candidate_link_id AS link_id, p.at, p.id,
               CASE p.status WHEN 'offered' THEN 'offer_extended' ELSE p.status END AS status
        FROM pipeline_status p JOIN job_candidate_links l ON l.id = p.job_candidate_link_id
        JOIN sj ON sj.job_id = l.job_id"""),
    "apps": (("history",), f"""
        SELECT a.*, {_on('a.shortlisted_at', 'shortlisted_on')}, {_on('a.interviewed_at', 'interviewed_on')},
               {_on('a.decision_at', 'decision_on')}, {_on('a.first_review_at', 'first_review_on')},
               {_on('a.sent_at', 'sent_on')}, {_on('a.offer_approved_at', 'offer_approved_on')}
        FROM (
            SELECT sj.*, l.id AS link_id, l.created_at, {_on('l.created_at', 'created_on')},
                   {CHANNEL_KEY_SQL} AS channel, l.status,
                   COALESCE(h.applied_at, l.created_at) AS available_at, h.first_review_at,
                   h.shortlisted_at, h.interviewed_at, h.last_interviewed_at,
                   o.sent_at, o.accepted_on, o.declined_on, o.withdrawn_on, o.joined_on,
                   LEAST(sel.approved_at, o.sent_at, h.offered_at) AS selected_at,
                   CASE WHEN LEAST(sel.approved_at, h.offered_at, h.rejected_at) >= h.last_interviewed_at
                        THEN LEAST(sel.approved_at, h.offered_at, h.rejected_at) END AS decision_at,
                   ofr.requested_at AS offer_requested_at, ofr.approved_at AS offer_approved_at
            FROM job_candidate_links l
            JOIN sj ON sj.job_id = l.job_id
            LEFT JOIN (
                SELECT link_id,
                       min(at) FILTER (WHERE status = 'applied') AS applied_at,
                       bool_or(status = 'sourced') AS was_sourced,
                       min(at) FILTER (WHERE status NOT IN ('sourced', 'applied')) AS first_review_at,
                       min(at) FILTER (WHERE status = 'shortlisted') AS shortlisted_at,
                       min(at) FILTER (WHERE status = 'interview_completed') AS interviewed_at,
                       max(at) FILTER (WHERE status = 'interview_completed') AS last_interviewed_at,
                       min(at) FILTER (WHERE status = 'offer_extended') AS offered_at,
                       min(at) FILTER (WHERE status = 'rejected') AS rejected_at
                FROM history GROUP BY link_id
            ) h ON h.link_id = l.id
            LEFT JOIN application_offers o ON o.job_candidate_link_id = l.id
            LEFT JOIN approvals sel ON sel.link_id = l.id AND sel.workflow_type = 'hiring_decision'
            LEFT JOIN approvals ofr ON ofr.link_id = l.id AND ofr.workflow_type = 'offer'
            WHERE l.status <> 'sourced' AND NOT (COALESCE(h.was_sourced, false) AND h.applied_at IS NULL)
        ) a"""),
    "approvals": ((), """
        SELECT r.job_candidate_link_id AS link_id, r.workflow_type, min(r.requested_at) AS requested_at,
               CASE WHEN bool_and(r.status = 'approved') THEN max(r.decided_at) END AS approved_at
        FROM approval_requests r JOIN sj ON sj.job_id = r.job_id
        WHERE r.job_candidate_link_id IS NOT NULL AND r.status IN ('pending', 'approved') GROUP BY 1, 2"""),
    "stages": (("history", "apps"), f"""
        SELECT s.*, {_on('s.entered_at', 'entered_on')}, {_on('s.left_at', 'left_on')},
               COALESCE(s.next_status <> 'rejected'
                        AND {_STAGE_RANK.format('s.next_status')} > {_STAGE_RANK.format('s.stage')}, false) AS progressed,
               COALESCE(s.next_status = 'rejected', false) AS dropped
        FROM (
            SELECT apps.job_id, apps.job_title, apps.department, apps.business_unit, apps.level, apps.location,
                   apps.role_family, apps.link_id, apps.created_on, h.status AS stage, h.at AS entered_at,
                   lead(h.at) OVER w AS left_at, lead(h.status) OVER w AS next_status
            FROM apps JOIN (
                SELECT link_id, at, id, status FROM history WHERE status NOT IN ('hold', 'sourced')
                UNION ALL
                SELECT link_id, created_at, link_id, 'applied' FROM apps
                WHERE NOT EXISTS (SELECT 1 FROM history h1 WHERE h1.link_id = apps.link_id AND h1.status = 'applied')
            ) h ON h.link_id = apps.link_id
            WINDOW w AS (PARTITION BY h.link_id ORDER BY h.at, {_STAGE_RANK.format('h.status')}, h.id)
        ) s WHERE s.stage NOT IN ('rejected', 'joined')"""),
    "actions": ((), f"""
        SELECT a.*, sj.job_title, sj.department, sj.business_unit, sj.level, sj.location, sj.role_family,
               {_on('a.due_at', 'due_on')}, {_on('a.ended_at', 'ended_on')}, {_on('a.started_at', 'started_on')},
               {_ACTION_SQL} AS action_label, {_ROLE_SQL} AS role_label,
               COALESCE(u.full_name, u.email, 'Not assigned') AS owner_name,
               COALESCE(a.started_at <= a.due_at AND a.due_at <= :now
                        AND (a.ended_at IS NULL OR a.ended_at > a.due_at OR a.outcome = 'completed'), false) AS answers_for,
               COALESCE(a.outcome = 'completed' AND a.ended_at <= a.due_at, false) AS on_time
        FROM (
            SELECT job_id, job_candidate_link_id AS link_id, action_type, owner_role, owner_user_id, started_at,
                   min(started_at) OVER (PARTITION BY chain_id) AS chain_started_at, due_at, ended_at, outcome
            FROM workflow_actions WHERE tenant_id = :tid
            UNION ALL
            SELECT job_id, job_candidate_link_id, 'approval', 'approver', approver_user_id, requested_at,
                   requested_at, due_at, decided_at,
                   CASE WHEN status IN ('approved', 'returned') THEN 'completed'
                        WHEN status = 'cancelled' THEN 'cancelled' END
            FROM approval_requests WHERE tenant_id = :tid
        ) a JOIN sj ON sj.job_id = a.job_id LEFT JOIN users u ON u.id = a.owner_user_id"""),
    "recruiters": (("reqs",), """
        SELECT reqs.*, ja.user_id FROM reqs
        LEFT JOIN job_assignments ja ON ja.job_id = reqs.job_id AND ja.active AND ja.assignment_role = 'recruiter'"""),
    "analyses": (("apps",), f"""
        SELECT DISTINCT ON (apps.link_id) apps.*, {_case("va.overall_phrase", _GRADE_TODAY, "va.overall_phrase")} AS phrase, va.content_json -> 'parameters' AS parameters,
               NULLIF(NULLIF(COALESCE(va.content_json #>> '{{joining,likelihood}}',
                               va.content_json #>> '{{joining,grade}}',
                               va.content_json #>> '{{join_stay,join,grade}}'), '{NOT_ASSESSED}'),
                        '{NOT_ENOUGH}') AS join_word,
               NULLIF(NULLIF(COALESCE(va.content_json #>> '{{stay,likelihood}}',
                               va.content_json #>> '{{stay,grade}}',
                               va.content_json #>> '{{join_stay,stay,grade}}'), '{NOT_ASSESSED}'),
                        '{NOT_ENOUGH}') AS stay_word
        FROM vhint_analyses va JOIN apps ON apps.link_id = va.job_candidate_link_id
        JOIN job_candidate_links l ON l.id = va.job_candidate_link_id
        {report_access.CONSENT_JOIN.format(link="l")}
        WHERE {report_access.MAY_READ_SQL}
        ORDER BY apps.link_id, va.settings_version DESC, va.created_at DESC"""),
    "parameters": (("analyses",), f"""
        SELECT analyses.*, p.label || ': ' || {_case("g.grade", _GRADE_TODAY, "g.grade")} AS word
        FROM analyses CROSS JOIN (VALUES {", ".join(f"({i}, '{k}', '{label}')" for i, (k, label) in enumerate(PARAMETERS))}) AS p(position, key, label)
        -- A report since version 4.0 lists its parameters in order; an earlier one names them A to D.
        CROSS JOIN LATERAL (SELECT CASE jsonb_typeof(analyses.parameters)
                                   WHEN 'array' THEN analyses.parameters -> p.position ->> 'grade'
                                   ELSE analyses.parameters -> p.key ->> 'grade' END AS grade) g
        WHERE g.grade IS NOT NULL"""),
    "joiners": (("apps",), """
        SELECT apps.*, w.days AS window_days, w.n = 1 AS is_first_window, seen.exited_on,
               apps.joined_on + w.days <= apps.today AS matured,
               COALESCE(seen.exited_on <= apps.joined_on + w.days, false) AS left_early,
               COALESCE(seen.exited_on IS NOT NULL OR seen.observed_on >= apps.joined_on + w.days, false) AS verified
        FROM apps CROSS JOIN unnest(CAST(:windows AS int[])) WITH ORDINALITY AS w(days, n)
        LEFT JOIN LATERAL (SELECT p.exited_on, p.observed_on FROM post_joining_outcomes p
                           WHERE p.job_candidate_link_id = apps.link_id
                           ORDER BY p.created_at DESC, p.id LIMIT 1) seen ON true
        WHERE apps.joined_on IS NOT NULL"""),
    "predictions": (("analyses", "joiners"), """
        SELECT a.*, CASE WHEN a.join_word IS NULL THEN NULL WHEN a.joined_on IS NOT NULL THEN true
                         WHEN a.declined_on IS NOT NULL THEN false END AS join_outcome,
               CASE WHEN a.stay_word IS NOT NULL AND j.matured AND j.verified THEN NOT j.left_early END AS stay_outcome
        FROM analyses a LEFT JOIN joiners j ON j.link_id = a.link_id AND j.is_first_window"""),
}

_JOB_SEGMENTS: dict[str, tuple[str, str]] = {
    "department": ("Department", "COALESCE(x.department, 'No department')"),
    "business_unit": ("Business unit", "COALESCE(x.business_unit, 'No business unit')"),
    "location": ("Location", "COALESCE(x.location, 'No location')"),
    "level": ("Job level", "COALESCE(x.level, 'No level')"),
    "role_family": ("Role family", "COALESCE(x.role_family, 'No role family')"),
    "job": ("Requisition", "x.job_title"),
}
_CHANNEL_SEGMENT = ("Source channel", _case("x.channel", CHANNELS, "x.channel"))
_RECRUITER = ("Recruiter", "COALESCE(x.recruiter_name, 'Not assigned')")
_EXTRA_SEGMENTS: dict[str, dict[str, tuple[str, str]]] = {
    "slots": {"status": ("Position status", "initcap(x.status) || COALESCE(': ' || x.reason, '')")},
    "apps": {"channel": _CHANNEL_SEGMENT, "stakeholder": _RECRUITER},
    "recruiters": {"stakeholder": _RECRUITER},
    "stages": {"stage": ("Stage", _case("x.stage", STAGE_LABELS, "x.stage"))},
    "actions": {
        "stakeholder": ("Stakeholder", "x.owner_name || ' (' || x.role_label || ')'"),
        "role": ("Stakeholder role", "x.role_label"),
        "action": ("Action", "x.action_label"),
    },
    "joiners": {"window": ("Window", "'Within ' || x.window_days || ' days'")},
}


def segments_of(metric: Metric) -> dict[str, tuple[str, str]]:
    return _EXTRA_SEGMENTS.get(metric.relation, {}) | _JOB_SEGMENTS


def _with(ctx: Context, relations: set[str]) -> str:
    """The WITH clause for these relations and everything they read, in order."""
    needed: list[str] = []

    def _add(name: str) -> None:
        reads = _RELATIONS[name][0] + (("approvals",) if name == "apps" else ())
        for other in reads:
            _add(other)
        if name not in needed:
            needed.append(name)

    for name in sorted(relations):
        _add(name)
    return "WITH " + ", ".join([_sj(ctx), *(f"{name} AS ({_RELATIONS[name][1]})" for name in needed)])


# ── One metric's expressions ─────────────────────────────────────────────────


def _value_sql(ctx: Context, metric: Metric) -> str:
    if metric.start:
        return duration_sql(metric.unit, metric.start, metric.end, ctx.config.conventions.business)
    return metric.num


def _base(ctx: Context, metric: Metric, *, windowed: bool = True) -> str:
    where = metric.where
    if metric.id == "early_attrition_rate" and not windowed:
        where = "x.matured"
    return f"({where}) AND ({ctx.period_sql(metric.period)})"


def _aggregates(ctx: Context, metric: Metric, *, by_segment: str | None = None) -> str:
    """One JSON object of the metric's aggregates over alias x."""
    base = _base(ctx, metric, windowed=by_segment != "window")
    parts = {
        "rel": "count(*)",
        "rows": f"count(*) FILTER (WHERE {base})",
        "missing": f"count(*) FILTER (WHERE {base} AND {metric.missing})",
    }
    value = _value_sql(ctx, metric)
    if metric.shape == "count":
        parts["value"] = f"count(*) FILTER (WHERE {base}{f' AND {metric.num}' if metric.num else ''})"
    elif metric.shape == "sum":
        parts["value"] = f"sum({value}) FILTER (WHERE {base})"
    elif metric.shape == "ratio":
        parts["num"] = f"sum({metric.num}) FILTER (WHERE {base})"
        parts["den"] = f"sum({metric.den}) FILTER (WHERE {base})"
    elif metric.shape == "duration":
        ended = f"{base} AND {metric.start} IS NOT NULL AND {metric.end} IS NOT NULL"
        valid = f"{ended} AND {metric.end} >= {metric.start}"
        parts["n"] = f"count(*) FILTER (WHERE {valid})"
        parts["average"] = f"avg({value}) FILTER (WHERE {valid})"
        parts["median"] = f"percentile_cont(0.5) WITHIN GROUP (ORDER BY ({value})::float8) FILTER (WHERE {valid})"
        parts["impossible"] = f"count(*) FILTER (WHERE {ended} AND {metric.end} < {metric.start})"
    return "jsonb_build_object(" + ", ".join(f"'{key}', {sql}" for key, sql in parts.items()) + ")"


def _words_sql(ctx: Context, metric: Metric) -> str:
    return (
        f"(SELECT jsonb_build_object('rel', (SELECT count(*) FROM {metric.relation}), "
        "'words', COALESCE(jsonb_object_agg(w.word, w.n), '{}'::jsonb), "
        f"'links', (SELECT count(DISTINCT x.link_id) FROM {metric.relation} x WHERE {_base(ctx, metric)})) "
        f"FROM (SELECT {metric.num} AS word, count(*) AS n FROM {metric.relation} x "
        f"WHERE {_base(ctx, metric)} GROUP BY 1) w)"
    )


_BIND = re.compile(r"(?<!:):([a-z_]+)")


async def _run(ctx: Context, sql: str) -> Any:
    """Execute with the parameters this statement names."""
    names = set(_BIND.findall(sql))
    return await ctx.session.execute(text(sql), {k: v for k, v in ctx.params.items() if k in names})


async def aggregate(ctx: Context, metrics: list[Metric]) -> dict[str, dict[str, Any]]:
    """Every metric's aggregates in ONE statement."""
    relational = [m for m in metrics if m.relation]
    if not relational:
        return {}
    columns = []
    for relation in sorted({m.relation for m in relational}):
        own = [m for m in relational if m.relation == relation and m.shape != "words"]
        if own:
            body = ", ".join(f"'{m.id}', {_aggregates(ctx, m)}" for m in own)
            columns.append(f"(SELECT jsonb_build_object({body}) FROM {relation} x)")
        columns += [
            f"jsonb_build_object('{m.id}', {_words_sql(ctx, m)})"
            for m in relational if m.relation == relation and m.shape == "words"
        ]
    row = (await _run(ctx, f"{_with(ctx, {m.relation for m in relational})} SELECT {', '.join(columns)}")).one()
    merged: dict[str, dict[str, Any]] = {}
    for part in row:
        merged |= part
    return merged


# ── From aggregates to a card ────────────────────────────────────────────────


def _trim(value: float) -> str:
    return f"{value:,.1f}".removesuffix(".0")


def display(unit: str, value: Any, currency: str) -> str:
    if unit == "percent":
        return f"{value:.1f}%"
    if unit == "money":
        return intelligence_config.money(value, currency)
    if unit in ("days", "hours"):
        shown = _trim(value)
        return f"{shown} {unit[:-1] if shown == '1' else unit}"
    return _trim(value) if unit == "count" else str(value)


@dataclass
class Result:
    """A computed figure and its honest status."""

    status: str
    value: Any = None
    average: float | None = None
    median: float | None = None
    numerator: float | None = None
    denominator: float | None = None
    sample_size: int = 0
    reason: str | None = None
    missing: list[str] = field(default_factory=list)
    text: str | None = None


def _round(value: Any) -> float | int | None:
    if value is None:
        return None
    number = round(float(value), 2)
    return int(number) if number.is_integer() else number


def missing_kinds(ctx: Context, metric: Metric) -> list[intelligence_config.Kind]:
    """The configuration this metric cannot do without and HR has not stated."""
    out = []
    for need in metric.needs:
        kind, _, scope = need.partition(":")
        items = ctx.config.on(kind, ctx.today)
        if not any(not scope or item.values.get("prediction") == scope for item in items):
            out.append(intelligence_config.KINDS[kind])
    return out


def judge(ctx: Context, metric: Metric, row: dict[str, Any]) -> Result:
    """The value with its status. Never a zero for missing data."""
    unstated = missing_kinds(ctx, metric)
    needed = [kind.label for kind in unstated]
    if metric.shape == "words":
        return _judge_words(metric, row)
    rows, missing = int(row["rows"]), int(row["missing"])
    result = Result(dictionary.AVAILABLE, sample_size=rows)
    if metric.shape == "ratio":
        den = float(row["den"] or 0)
        if den > 0:
            result.numerator, result.denominator = _round(row["num"]), _round(den)
            result.value = round(float(row["num"]) / den * 100, 1)
        # Every row lacks the input, or the rule that reads them is unstated:
        # the figure would rest on nothing.
        if (missing and missing >= rows) or (needed and metric.relation != "actions"):
            result.value = None
    elif metric.shape == "duration":
        result.sample_size = int(row["n"])
        result.average, result.median = _round(row["average"]), _round(row["median"])
        result.value = result.median
        if row["impossible"]:
            result.reason = (
                f"{row['impossible']} left out as a data exception: the end is before the start."
            )
    elif rows > 0:
        result.value = _round(row["value"])
    if result.value is not None:
        lacking = needed + ([metric.missing_label] if missing else [])
        if lacking:
            result.status, result.missing = dictionary.PARTIAL, lacking
            result.reason = f"Missing for {missing} of {rows}." if missing else "Some deadlines are not configured."
        return result
    result.numerator = result.denominator = result.average = result.median = None
    if needed or missing:
        result.status = dictionary.NEEDS_HR
        result.missing = needed + ([metric.missing_label] if missing else [])
        result.reason = (
            f"{unstated[0].missing_reason} Open Intelligence, Configuration." if needed
            else f"{metric.missing_label} is missing for {missing} of {rows}."
        )
    elif int(row["rel"]) == 0:
        result.status, result.reason = dictionary.WAITING, "No activity has been recorded for this yet."
    else:
        zero_denominator = metric.shape == "ratio" and rows > 0
        result.status = dictionary.NOT_APPLICABLE if zero_denominator else metric.empty
        result.reason = result.reason or metric.empty_reason
    return result


def _judge_words(metric: Metric, row: dict[str, Any]) -> Result:
    words: dict[str, int] = row["words"]
    if not words:
        return Result(dictionary.WAITING, reason=metric.empty_reason)
    links = int(row["links"])
    if metric.id == "vhint_parameter_result":
        return Result(dictionary.AVAILABLE, sample_size=links, value=f"{links} analysed", text=f"{links} analysed")
    top = max(words, key=lambda word: (words[word], -vhint_grades.ALL_GRADES.index(word)))
    return Result(
        dictionary.AVAILABLE, value=top, sample_size=links, numerator=words[top], denominator=links,
        text=f"{top} ({words[top]} of {links})",
    )


def card(ctx: Context, metric: Metric, result: Result) -> dict[str, Any]:
    shown = result.status in (dictionary.AVAILABLE, dictionary.PARTIAL)
    return {
        "id": metric.id,
        "title": metric.title,
        "unit": metric.unit,
        "status": result.status,
        "value": result.value if shown else None,
        "display": (
            result.text or display(metric.unit, result.value, ctx.config.conventions.currency)
            if shown else STATUS_DISPLAY[result.status]
        ),
        "average": result.average,
        "median": result.median,
        "numerator": result.numerator,
        "denominator": result.denominator,
        "sample_size": result.sample_size,
        "status_reason": result.reason,
        "missing_inputs": result.missing,
        "period": {"since": ctx.filters.since, "until": ctx.filters.until},
        "last_updated": ctx.now,
        "section": metric.section,
    }


def _fixed(metric: Metric) -> Result:
    return Result(
        metric.status, reason=metric.reason,
        missing=[i.label for i in metric.inputs] if metric.status == dictionary.NEEDS_EXTERNAL else [],
    )


async def results(ctx: Context, metrics: list[Metric]) -> dict[str, Result]:
    from app.services import intelligence_cost  # noqa: PLC0415 -- it reads this module

    rows = await aggregate(ctx, metrics)
    out = {m.id: judge(ctx, m, rows[m.id]) for m in metrics if m.relation}
    out |= {m.id: _fixed(m) for m in metrics if m.shape == "fixed"}
    if any(m.shape == "cost" for m in metrics):
        ledger = await intelligence_cost.ledger(ctx)
        out |= {m.id: intelligence_cost.judge(ledger, m.id) for m in metrics if m.shape == "cost"}
    return out


def conventions_out(config: Configuration) -> dict[str, Any]:
    return dict(config.conventions.__dict__)


async def overview(session: AsyncSession, user: Any, filters: Filters, *, now: datetime | None = None) -> dict[str, Any]:
    ctx = await context(session, user, filters, now=now)
    metrics = list(METRICS.values())
    computed = await results(ctx, metrics)
    return {
        "sections": [
            {
                "key": s.key, "number": s.number, "title": s.title, "question": s.question,
                "metrics": [card(ctx, m, computed[m.id]) for m in metrics if m.section == s.key],
            }
            for s in SECTIONS
        ],
        "filters_applied": filters.applied(),
        "conventions": conventions_out(ctx.config),
        "computed_at": ctx.now,
    }


# ── The detail panel ─────────────────────────────────────────────────────────


async def _segments(ctx: Context, metric: Metric, by: str) -> list[dict[str, Any]]:
    expression = segments_of(metric)[by][1]
    group = f"{expression}, x.job_id" if by == "job" else expression
    aggregates = _aggregates(ctx, metric, by_segment=by)
    rows = (
        await _run(
            ctx,
            f"{_with(ctx, {metric.relation})} SELECT {expression} AS label, {aggregates} AS part "
            f"FROM {metric.relation} x WHERE {_base(ctx, metric, windowed=by != 'window')} "
            f"GROUP BY {group} ORDER BY count(*) DESC, 1 LIMIT {SEGMENTS_LIMIT}",
        )
    ).mappings().all()
    out = []
    for row in rows:
        if metric.shape == "count" and metric.num and not row["part"]["value"]:
            continue
        result = judge(ctx, metric, row["part"])
        shown = card(ctx, metric, result)
        out.append({"label": row["label"]} | {
            k: shown[k] for k in ("value", "display", "numerator", "denominator", "sample_size")
        })
    return out


async def _delivery(ctx: Context, metric: Metric) -> list[dict[str, Any]]:
    """Recruiter delivery side by side, for the same applications. No rating."""
    steps = {
        "Assigned requisitions": "count(DISTINCT x.job_id)",
        "Profiles reviewed": "count(x.first_review_at)",
        "Shortlisted applications": "count(x.shortlisted_at)",
        "Interviewed applications": "count(x.interviewed_at)",
        "Offers sent": "count(x.sent_at)",
        "Joiners": "count(x.joined_on)",
    }
    rows = (
        await _run(
            ctx,
            f"{_with(ctx, {'apps'})} SELECT {_RECRUITER[1]} AS who, count(*) AS n, "
            f"{', '.join(f'{sql} AS s{i}' for i, sql in enumerate(steps.values()))} "
            f"FROM apps x WHERE {_base(ctx, metric)} GROUP BY 1 ORDER BY 1 LIMIT {SEGMENTS_LIMIT}",
        )
    ).mappings().all()
    return [
        {"label": f"{row['who']}: {name}", "value": row[f"s{i}"], "display": _trim(row[f"s{i}"]),
         "numerator": None, "denominator": None, "sample_size": row["n"]}
        for row in rows for i, name in enumerate(steps)
    ]


async def _records(ctx: Context, metric: Metric) -> tuple[list[dict[str, Any]], int]:
    """The rows behind the figure, newest first."""
    access = await job_access.load(ctx.session, ctx.user)
    # A name beside a grade is a reading of the report, not of the profile.
    graded = metric.relation in ("analyses", "parameters", "predictions")
    named, named_params = access.scope(
        caps.VIEW_CANDIDATE_REPORTS if graded else caps.VIEW_REVIEW_SCREEN
    ).sql("named", "named")
    ctx.params |= named_params
    where = _base(ctx, metric)
    if metric.shape == "duration":
        where += f" AND {metric.start} IS NOT NULL AND {metric.end} IS NOT NULL"
    elif metric.shape == "count" and metric.num:
        where += f" AND {metric.num}"
    elif metric.shape == "ratio":
        where += f" AND {metric.den} > 0"
    value = _value_sql(ctx, metric) if metric.shape in ("ratio", "duration", "sum") else ""
    relation = metric.relation
    label = {
        "slots": "'Position ' || x.number", "reqs": "x.job_title", "recruiters": "x.recruiter_name",
        "actions": "x.action_label || ': ' || x.owner_name || ' (' || x.role_label || ')'",
    }.get(
        relation,
        f"CASE WHEN EXISTS (SELECT 1 FROM jobs named WHERE named.id = x.job_id AND {named}) "
        "THEN COALESCE(c.full_name, 'Application') ELSE 'Application' END",
    )
    state = {
        "slots": "initcap(x.status) || COALESCE(', ' || x.reason, '')",
        "stages": _case("x.stage", STAGE_LABELS, "x.stage"),
        "analyses": "x.phrase", "parameters": "x.word",
        "actions": "CASE WHEN x.ended_at IS NULL THEN 'Pending' ELSE initcap(x.outcome) END",
    }.get(relation, "NULL::text")
    due = "x.due_at" if relation == "actions" else "NULL::timestamptz"
    ended = "x.ended_at" if relation == "actions" else "NULL::timestamptz"
    at = metric.period or ("x.started_at" if relation == "actions" else "x.approved_on")
    ratio = metric.shape == "ratio"
    rows = (
        await _run(
            ctx,
            f"{_with(ctx, {relation})} SELECT x.job_id, x.job_title, {label} AS label, {state} AS state, "
            f"({value or 'NULL'})::float8 AS value, ({metric.den if ratio else 'NULL'})::float8 AS den, "
            f"{due} AS due_at, {ended} AS ended_at, {at} AS at, count(*) OVER () AS total "
            f"FROM {relation} x LEFT JOIN job_candidate_links l ON l.id = x.link_id "
            f"LEFT JOIN candidates c ON c.id = l.candidate_id "
            f"WHERE {where} ORDER BY {at} DESC NULLS LAST, x.job_id, 3, 4 LIMIT {RECORDS_LIMIT}",
        )
    ).mappings().all()
    return (
        [
            {"job_id": row["job_id"], "job_title": row["job_title"], "label": row["label"],
             "detail": _record_detail(ctx, metric, row), "at": row["at"]}
            for row in rows
        ],
        int(rows[0]["total"]) if rows else 0,
    )


def _record_detail(ctx: Context, metric: Metric, row: Any) -> str:
    parts = [row["state"]] if row["state"] else []
    if row["value"] is not None:
        if metric.shape == "ratio" and metric.den == "1":
            parts.append(metric.words[0] if row["value"] else metric.words[1])
        elif metric.shape == "ratio":
            parts.append(f"{_trim(row['value'])} of {_trim(row['den'])}")
        elif metric.start:
            impossible = metric.shape == "duration" and row["value"] < 0
            parts.append(
                "Left out: the end is before the start" if impossible else display(metric.unit, row["value"], "")
            )
        elif metric.shape == "sum":
            parts.append(f"{row['value']:+g}" if metric.id == "demand_change" else _trim(row["value"]))
    zone = ctx.config.conventions
    if row["due_at"] is not None:
        parts.append(f"due {zone.day(row['due_at']).isoformat()}")
    if row["ended_at"] is not None:
        parts.append(f"ended {zone.day(row['ended_at']).isoformat()}")
    return ", ".join(parts)


def _target(ctx: Context, metric: Metric) -> dict[str, Any] | None:
    for item in ctx.config.on("metric_target", ctx.today):
        if item.values["metric_id"] == metric.id:
            return {"value": item.values["value"], "source": item.values["source"],
                    "effective_from": item.effective_from}
    if metric.id == "time_to_fill":
        for item in ctx.config.on("time_target", ctx.today):
            if item.values.get("level") in (None, ctx.filters.level) and item.values.get("role_family") in (
                None, ctx.filters.role_family
            ):
                return {"value": item.values["days"], "source": "Time to fill targets",
                        "effective_from": item.effective_from}
    return None


def _present(ctx: Context, metric: Metric, item: Input, result: Result) -> bool:
    if item.kind is not None:
        return bool(ctx.config.on(item.kind, ctx.today))
    if item.label in result.missing:
        return False
    return result.status not in (dictionary.WAITING, dictionary.NEEDS_EXTERNAL, dictionary.NOT_MEASURABLE)


def _conventions_rules(ctx: Context, metric: Metric) -> list[str]:
    conventions = ctx.config.conventions
    rules = []
    if metric.unit in ("days", "hours"):
        rules.append(
            "Counts business days, Monday to Friday; public holidays are counted."
            if conventions.business else "Counts calendar days."
        )
    if metric.unit == "money" or metric.shape == "cost":
        rules.append(
            f"Amounts are in {conventions.currency}, "
            f"{'including' if conventions.tax_basis == 'inclusive' else 'excluding'} recoverable tax."
        )
    if metric.shape == "ratio" or metric.shape == "cost":
        rules.append("With nothing to divide by, the measure does not apply; it is never shown as zero.")
    rules.append(f"Dates follow the {conventions.timezone} timezone. Only jobs you may see are counted.")
    return rules


async def detail(
    session: AsyncSession, user: Any, metric_id: str, filters: Filters, *, segment_by: str | None = None,
    now: datetime | None = None,
) -> dict[str, Any]:
    """One metric with its definition, evidence, breakdown and records."""
    from app.services import intelligence_cost  # noqa: PLC0415 -- it reads this module

    metric = METRICS[metric_id]
    ctx = await context(session, user, filters, now=now)
    segments: list[dict[str, Any]] = []
    records: list[dict[str, Any]] = []
    options: dict[str, str] = {}
    total = 0
    by = segment_by or metric.segment
    if metric.shape == "cost":
        ledger = await intelligence_cost.ledger(ctx)
        result = intelligence_cost.judge(ledger, metric.id)
        segments = intelligence_cost.segments(ledger, metric.id)
        records, total = intelligence_cost.records(ledger, metric.id)
        by = metric.segment
    elif metric.relation:
        rows = await aggregate(ctx, [metric])
        result = judge(ctx, metric, rows[metric.id])
        if metric.shape == "words":
            count = sum(rows[metric.id]["words"].values())
            segments = [
                {"label": word, "value": n, "display": str(n), "numerator": n, "denominator": result.sample_size,
                 "sample_size": result.sample_size}
                for word, n in sorted(rows[metric.id]["words"].items(), key=lambda pair: (-pair[1], pair[0]))
            ] if count else []
            by = "word"
        elif metric.id == "recruiter_delivery" and by == "stakeholder":
            segments = await _delivery(ctx, metric)
        else:
            options = {key: label for key, (label, _) in segments_of(metric).items()}
            by = by if by in options else metric.segment
            segments = await _segments(ctx, metric, by)
        records, total = await _records(ctx, metric)
    else:
        result = _fixed(metric)
    return card(ctx, metric, result) | {
        "definition": metric.definition,
        "purpose": metric.purpose,
        "formula": metric.formula,
        "required_inputs": [
            {"label": i.label, "source": i.source, "entered_by": i.entered_by,
             "present": _present(ctx, metric, i, result)}
            for i in metric.inputs
        ],
        "calculation_rules": [*metric.rules, *_conventions_rules(ctx, metric)],
        "evidence": {"numerator": result.numerator, "denominator": result.denominator,
                     "sample_size": result.sample_size},
        "segments": segments,
        "segment_by": by,
        "segment_options": [{"value": key, "label": label} for key, label in options.items()],
        "records": records,
        "records_total": total,
        "target": _target(ctx, metric),
        "calculation_version": dictionary.CALCULATION_VERSION,
        "conventions": conventions_out(ctx.config),
        "filters_applied": filters.applied(),
    }


async def filter_choices(session: AsyncSession, user: Any) -> dict[str, list[dict[str, str]]]:
    """What each filter can be set to, from the jobs this reader may see."""
    ctx = await context(session, user, Filters())
    rows = (
        await _run(
            ctx,
            f"SELECT j.id AS job_id, j.title AS job_title, j.department_id, j.department, "
            f"{intelligence_requisitions.LEVEL_SQL} AS level, "
            f"v.work_location, r.role_family, r.business_unit {intelligence_requisitions.JOB_FROM} "
            f"WHERE {ctx.job_where} ORDER BY lower(j.title), j.id",
        )
    ).mappings().all()

    def _choices(value: str, label: str) -> list[dict[str, str]]:
        found = {str(row[value]): row[label] for row in rows if row[value] is not None and row[label] is not None}
        return [{"value": k, "label": v} for k, v in sorted(found.items(), key=lambda pair: pair[1].lower())]

    return {
        "departments": _choices("department_id", "department"),
        "locations": _choices("work_location", "work_location"),
        "levels": _choices("level", "level"),
        "role_families": _choices("role_family", "role_family"),
        "business_units": _choices("business_unit", "business_unit"),
        "jobs": _choices("job_id", "job_title"),
    }
