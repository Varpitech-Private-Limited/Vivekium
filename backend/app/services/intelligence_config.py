"""Central HR Configuration for the Intelligence Dashboard (docs/spec/INTELLIGENCE_DASHBOARD.md).

One row per fact HR states once and reuses: `hr_configuration_items`. The kinds
and their fields are the data below, which both validates a save and draws the
form. An item is superseded by a later one of the same kind and scope and never
edited; the database refuses an edit.
"""
from __future__ import annotations

import json
import uuid
from dataclasses import dataclass, field, replace
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal, InvalidOperation
from typing import Any
from zoneinfo import ZoneInfo, available_timezones

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.services import locks
from app.services.rating import PARAMETER_GRADES
from app.services.vhint.spec import JOB_GRADES

EM_DASH = chr(8212)

ALLOCATION_METHODS: dict[str, str] = {
    "actual_usage": "Actual usage",
    "recruiter_time": "Recruiter time",
    "requisition_count": "Requisition count",
    "joiner_count": "Joiner count",
}
CHANNELS: dict[str, str] = {
    "careers_board": "Vivekium job board",
    "apply_link": "Public application link",
    "databank": "Databank match",
    "recruiter_sourced": "Added by the recruitment team",
    "agency": "Agency",
    "referral": "Employee referral",
}
ACTION_TYPES: dict[str, str] = {
    "profile_review": "Profile review",
    "assessment_review": "V-HINT Analysis review",
    "interview_scheduling": "Interview scheduling",
    "interview_feedback": "Interview feedback",
    "selection_decision": "Selection decision",
}
DEFAULT_PRIORITIES = ("Critical", "High", "Medium", "Low")


class ConfigurationRefused(ValueError):
    """A save the rules refuse; the message is written for the person."""


class ConfigurationConflict(ConfigurationRefused):
    """Refused because of what is already stored."""


@dataclass(frozen=True)
class Field:
    key: str
    label: str
    type: str = "text"  # text textarea number money percent date select multi_select boolean
    required: bool = True
    options: tuple[tuple[str, str], ...] | None = None
    hint: str | None = None
    show_if: tuple[str, str] | None = None

    def out(self) -> dict[str, Any]:
        return {
            "key": self.key,
            "label": self.label,
            "type": self.type,
            "required": self.required,
            "options": None if self.options is None else [
                {"value": value, "label": label} for value, label in self.options
            ],
            "hint": self.hint,
            "show_if": None if self.show_if is None else {
                "field": self.show_if[0], "equals": self.show_if[1]
            },
        }


@dataclass(frozen=True)
class Kind:
    kind: str
    label: str
    description: str
    fields: tuple[Field, ...]
    #: Metric ids that need this kind.
    unlocks: tuple[str, ...]
    #: The fields that say WHICH one of the kind an item is.
    scope: tuple[str, ...] = ()
    #: The amount covers exactly this period, so it must have an end.
    period_required: bool = False
    missing_reason: str = ""

    @property
    def is_money(self) -> bool:
        return any(f.type == "money" for f in self.fields)


def _same(values: tuple[str, ...]) -> tuple[tuple[str, str], ...]:
    return tuple((value, value) for value in values)


_METHOD = Field(
    "allocation_method", "How is it shared between jobs?", "select",
    options=tuple(ALLOCATION_METHODS.items()),
    hint="One method for this cost. It is applied once, so nothing is counted twice.",
)
_CHANNEL = Field(
    "channel", "Sourcing channel it pays for", "select", required=False, options=tuple(CHANNELS.items())
)
_LEVEL = Field(
    "level", "Job level", "select", required=False, options=_same(JOB_GRADES),
    hint="Leave empty to use it for every level.",
)
COST_METRICS = (
    "total_recruitment_cost", "cost_per_hire", "department_cost_per_hire", "budget_variance",
    "budget_utilisation", "sourcing_channel_cost", "sourcing_channel_cost_per_hire",
)


def _charge(kind: str, label: str, what: str, each: str, units: str) -> Kind:
    return Kind(
        kind, label, f"What one {what} costs.",
        (
            Field("basis", "Charged", "select", options=(("each", each), ("package", "As a package"))),
            Field("amount", "Amount", "money"),
            Field("units", units, "number", show_if=("basis", "package")),
        ),
        ("external_recruitment_cost", *COST_METRICS),
        missing_reason=f"Add what one {what} costs.",
    )


KINDS: dict[str, Kind] = {
    item.kind: item
    for item in (
        Kind(
            "reporting_conventions", "Reporting conventions",
            "The currency, year, days, tax and timezone every figure uses.",
            (
                Field("currency", "Currency", hint="Three letters, for example INR."),
                Field("financial_year_start", "Financial year starts in month", "number",
                      hint="1 for January, 4 for April."),
                Field("day_basis", "Count time in", "select",
                      options=(("calendar", "Calendar days"),
                               ("business", "Business days, Monday to Friday"))),
                Field("tax_basis", "Amounts are entered", "select",
                      options=(("exclusive", "Excluding recoverable tax"),
                               ("inclusive", "Including recoverable tax"))),
                Field("timezone", "Reporting timezone", hint="For example Asia/Kolkata."),
            ),
            (), missing_reason="Standard conventions are in use until you confirm yours.",
        ),
        Kind(
            "recruitment_team_cost", "Recruitment team cost",
            "What each recruitment team or role costs the company to employ.",
            (
                Field("team", "Team or role"),
                Field("amount", "Employment cost", "money"),
                Field("basis", "This amount is", "select",
                      options=(("monthly", "Per month"), ("annual", "Per year"))),
            ),
            ("internal_recruitment_cost", *COST_METRICS), scope=("team",),
            missing_reason="Add the employment cost of each recruitment team.",
        ),
        Kind(
            "recruitment_time_allocation", "Recruitment time",
            "The share of each team's working time spent on recruitment.",
            (
                Field("team", "Team or role", hint="The same name as in Recruitment team cost."),
                Field("percent", "Time spent on recruitment", "percent"),
            ),
            ("internal_recruitment_cost", *COST_METRICS), scope=("team",),
            missing_reason="Add the share of time each team spends on recruitment.",
        ),
        Kind(
            "shared_cost_allocation", "How recruitment team cost is shared",
            "The one method that divides the recruitment team's cost between jobs.",
            (_METHOD,), ("internal_recruitment_cost", *COST_METRICS),
            missing_reason="Choose how recruitment team cost is shared between jobs.",
        ),
        Kind(
            "job_portal_subscription", "Job portal subscriptions",
            "Each paid job portal, for the period it covers.",
            (Field("name", "Portal"), Field("amount", "Subscription amount", "money"), _METHOD, _CHANNEL),
            ("external_recruitment_cost", *COST_METRICS), scope=("name",), period_required=True,
            missing_reason="Add your job portal subscriptions, if you have any.",
        ),
        Kind(
            "common_advertising", "Common advertising",
            "Advertising that serves more than one job, for the period it covers.",
            (Field("name", "Campaign"), Field("amount", "Amount", "money"), _METHOD, _CHANNEL),
            ("external_recruitment_cost", *COST_METRICS), scope=("name",), period_required=True,
            missing_reason="Add shared advertising spend, if you have any.",
        ),
        _charge("assessment_charge", "Assessment charges", "completed assessment",
                "Per assessment", "Assessments in the package"),
        _charge("bgv_charge", "Background verification charges", "background verification",
                "Per check", "Checks in the package"),
        Kind(
            "referral_policy", "Referral policy", "What a successful referral pays, and when.",
            (
                Field("payout_basis", "Payout is", "select",
                      options=(("fixed", "A fixed amount"), ("percent", "A percentage of salary"))),
                Field("amount", "Payout amount", "money", show_if=("payout_basis", "fixed")),
                Field("percent", "Percentage", "percent", show_if=("payout_basis", "percent")),
                Field("trigger", "Who is eligible, and when it is paid", "textarea"),
            ),
            (), missing_reason="Record your referral policy. Actual payouts are entered as expenses.",
        ),
        Kind(
            "agency_fee_rule", "Agency fee rules", "How each agency charges.",
            (
                Field("agency", "Agency"),
                Field("fee_basis", "Fee is", "select",
                      options=(("percent", "A percentage of salary"), ("fixed", "A fixed fee"))),
                Field("percent", "Percentage", "percent", show_if=("fee_basis", "percent")),
                Field("amount", "Fixed fee", "money", show_if=("fee_basis", "fixed")),
                Field("salary_basis", "Which salary the percentage applies to",
                      show_if=("fee_basis", "percent")),
                Field("tax_treatment", "Tax treatment"),
                Field("payment_trigger", "When it is paid"),
            ),
            (), scope=("agency",),
            missing_reason="Record your agency terms. Actual fees are entered as expenses.",
        ),
        Kind(
            "time_target", "Time to fill targets", "The default days to fill, by level or role family.",
            (_LEVEL, Field("role_family", "Role family", required=False),
             Field("days", "Days to fill", "number")),
            ("time_to_fill",), scope=("level", "role_family"),
            missing_reason="Add the days you expect a position to take to fill.",
        ),
        Kind(
            "action_sla", "Action deadlines", "How long each hiring action may take before it is overdue.",
            (Field("action_type", "Action", "select", options=tuple(ACTION_TYPES.items())),
             Field("hours", "Hours allowed", "number")),
            ("sla_compliance", "stakeholder_sla_compliance", "overdue_actions"), scope=("action_type",),
            missing_reason="Add how long each action may take.",
        ),
        Kind(
            "outcome_window", "Early attrition windows",
            "How many days after joining count as early attrition.",
            (Field("days", "Days, separated by commas", hint="For example 90, 180."),),
            ("early_attrition_rate", "stay_prediction_accuracy"),
            missing_reason="Add the early attrition windows, for example 90 and 180 days.",
        ),
        Kind(
            "prediction_rule", "Prediction words",
            "Which V-HINT words mean the candidate was expected to join or to stay.",
            (
                Field("prediction", "Prediction", "select",
                      options=(("joining", "Likely to join"), ("stay", "Likely to stay"))),
                Field("positive_words", "Words that mean yes", "multi_select",
                      options=_same(PARAMETER_GRADES)),
            ),
            ("joining_prediction_accuracy", "stay_prediction_accuracy"), scope=("prediction",),
            missing_reason="Say which words count as a positive prediction.",
        ),
        Kind(
            "priority_values", "Hiring priorities", "The priorities a job can have, highest first.",
            (Field("names", "Priorities, separated by commas"),),
            (), missing_reason="Critical, High, Medium and Low are used until you set your own.",
        ),
        Kind(
            "vacancy_assumption", "Cost of a vacancy",
            "The approved contribution lost for each day a position stays empty. Never revenue per employee.",
            (
                _LEVEL,
                Field("daily_contribution_loss", "Contribution lost per day", "money"),
                Field("daily_cover_cost", "Temporary cover per day", "money", required=False),
                Field("source", "Who approved it, and how it was worked out", "textarea"),
            ),
            ("cost_of_vacancy",), scope=("level",),
            missing_reason="Add an approved daily contribution loss.",
        ),
        Kind(
            "metric_target", "Targets", "A target for one measure, with where it came from.",
            (Field("metric_id", "Measure", "select", options=()),
             Field("value", "Target", "number"),
             Field("source", "Source of the target")),
            (), scope=("metric_id",), missing_reason="Targets are optional.",
        ),
    )
}


# ── Validation ───────────────────────────────────────────────────────────────


def _number(label: str, value: Any, *, whole: bool = False) -> float | int:
    try:
        number = Decimal("NaN") if isinstance(value, bool) else Decimal(str(value))
    except InvalidOperation:
        number = Decimal("NaN")
    if not number.is_finite():
        raise ConfigurationRefused(f"{label} must be a number.")
    if number < 0 or number > Decimal("999999999999"):
        raise ConfigurationRefused(f"{label} must be zero or more.")
    if number == number.to_integral_value():
        return int(number)
    if whole:
        raise ConfigurationRefused(f"{label} must be a whole number.")
    return float(round(number, 2))


def _text(label: str, value: Any) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ConfigurationRefused(f"{label} is missing.")
    cleaned = " ".join(value.split()).replace(EM_DASH, "-")
    if len(cleaned) > 1000:
        raise ConfigurationRefused(f"{label} is too long.")
    return cleaned


def _clean_field(item: Field, value: Any) -> Any:
    if item.type in ("number", "money", "percent"):
        number = _number(item.label, value, whole=item.type == "number" and item.key != "value")
        if item.type == "percent" and number > 100:
            raise ConfigurationRefused(f"{item.label} cannot be above 100 percent.")
        return number
    choices = [choice for choice, _ in item.options or ()]
    if item.type == "select":
        if value not in choices:
            raise ConfigurationRefused(f"{item.label}: choose one of the listed values.")
        return value
    if item.type == "multi_select":
        if not isinstance(value, list) or not value or any(v not in choices for v in value):
            raise ConfigurationRefused(f"{item.label}: choose at least one of the listed values.")
        return [choice for choice in choices if choice in value]
    return _text(item.label, value)


def _csv(value: str) -> list[str]:
    return list(dict.fromkeys(part.strip() for part in value.split(",") if part.strip()))


def fields_of(kind: Kind) -> tuple[Field, ...]:
    """The fields, with the list of measures filled in."""
    if kind.kind != "metric_target":
        return kind.fields
    from app.services.intelligence_dictionary import METRICS  # noqa: PLC0415 -- it imports this module

    options = tuple((m.id, m.title) for m in METRICS.values() if m.measurable)
    return tuple(replace(f, options=options) if f.key == "metric_id" else f for f in kind.fields)


def clean_values(kind: Kind, values: dict[str, Any], currency: str) -> dict[str, Any]:
    fields = fields_of(kind)
    extra = set(values) - {f.key for f in fields} - ({"currency"} if kind.is_money else set())
    if extra:
        raise ConfigurationRefused(f"Unknown field: {', '.join(sorted(extra))}.")
    cleaned: dict[str, Any] = {}
    for item in fields:
        if item.show_if is not None and values.get(item.show_if[0]) != item.show_if[1]:
            continue
        value = values.get(item.key)
        if value is None or value == "" or value == []:
            if item.required:
                raise ConfigurationRefused(f"{item.label} is missing.")
            continue
        cleaned[item.key] = _clean_field(item, value)
    if kind.is_money:
        if values.get("currency") not in (None, "", currency):
            raise ConfigurationRefused(f"Amounts are kept in {currency}, your reporting currency.")
        cleaned["currency"] = currency
    if kind.kind == "reporting_conventions":
        cleaned["currency"] = cleaned["currency"].upper()
        if len(cleaned["currency"]) != 3 or not cleaned["currency"].isalpha():
            raise ConfigurationRefused("Currency is three letters, for example INR.")
        if not 1 <= cleaned["financial_year_start"] <= 12:
            raise ConfigurationRefused("The financial year starts in a month from 1 to 12.")
        if cleaned["timezone"] not in available_timezones():
            raise ConfigurationRefused("Choose a timezone name such as Asia/Kolkata.")
    elif kind.kind == "outcome_window":
        days = sorted({_number("Days", part, whole=True) for part in _csv(cleaned["days"])})
        if not days or days[0] < 1 or days[-1] > 730:
            raise ConfigurationRefused("Give each window as days from 1 to 730.")
        cleaned["days"] = ", ".join(str(day) for day in days)
    elif kind.kind == "priority_values":
        names = _csv(cleaned["names"])
        if not 2 <= len(names) <= 10 or any(len(name) > 40 for name in names):
            raise ConfigurationRefused("Give between two and ten short priorities.")
        cleaned["names"] = ", ".join(names)
    elif any(cleaned.get(key, 1) < 1 for key in ("days", "hours", "units")):
        raise ConfigurationRefused("Give a number of one or more.")
    return cleaned


# ── Reading ──────────────────────────────────────────────────────────────────


@dataclass(frozen=True)
class Item:
    id: uuid.UUID
    kind: str
    scope_key: str
    values: dict[str, Any]
    effective_from: date
    effective_to: date | None
    created_by_name: str | None
    created_at: datetime

    def covers(self, day: date) -> bool:
        return self.effective_from <= day and (self.effective_to is None or day <= self.effective_to)


@dataclass(frozen=True)
class Conventions:
    day_basis: str = "calendar"
    currency: str = "INR"
    timezone: str = "Asia/Kolkata"
    tax_basis: str = "exclusive"
    financial_year_start: int = 4
    configured: bool = False

    @property
    def business(self) -> bool:
        return self.day_basis == "business"

    def day(self, moment: datetime) -> date:
        return moment.astimezone(ZoneInfo(self.timezone)).date()

    def today(self) -> date:
        return self.day(datetime.now(timezone.utc))

    def noon(self, day: date) -> datetime:
        """A moment that is `day` in the reporting timezone, for a date a person typed."""
        return datetime.combine(day, time(12), tzinfo=ZoneInfo(self.timezone))

    def due(self, start: datetime, hours: float) -> datetime:
        """`hours` after `start`; weekends do not count on a business-day basis."""
        if not self.business:
            return start + timedelta(hours=hours)
        zone = ZoneInfo(self.timezone)
        moment, left = start.astimezone(zone), timedelta(hours=hours)
        while True:
            midnight = datetime.combine(moment.date() + timedelta(days=1), time.min, tzinfo=zone)
            if moment.weekday() < 5:
                if left <= midnight - moment:
                    return moment + left
                left -= midnight - moment
            moment = midnight


@dataclass(frozen=True)
class Configuration:
    items: tuple[Item, ...] = ()
    conventions: Conventions = field(default_factory=Conventions)

    def of(self, kind: str) -> list[Item]:
        return [item for item in self.items if item.kind == kind]

    def on(self, kind: str, day: date) -> list[Item]:
        return [item for item in self.of(kind) if item.covers(day)]

    def one(self, kind: str, day: date) -> Item | None:
        return next(iter(self.on(kind, day)), None)

    def priorities(self, day: date) -> list[str]:
        item = self.one("priority_values", day)
        return _csv(item.values["names"]) if item else list(DEFAULT_PRIORITIES)

    def windows(self, day: date) -> list[int]:
        item = self.one("outcome_window", day)
        return [int(part) for part in _csv(item.values["days"])] if item else []

    def target_days(self, level: str | None, role_family: str | None, day: date) -> int | None:
        """The most specific default that fits: a role family beats a level, both beat either."""
        fitting = [
            (bool(item.values.get("role_family")), bool(item.values.get("level")), int(item.values["days"]))
            for item in self.on("time_target", day)
            if item.values.get("level") in (None, level)
            and item.values.get("role_family", role_family or "").lower() == (role_family or "").lower()
        ]
        return max(fitting)[2] if fitting else None


async def load(session: AsyncSession, tenant_id: uuid.UUID | str) -> Configuration:
    """Every item the company has stated, in one query."""
    rows = (
        await session.execute(
            text(
                "SELECT i.id, i.kind, i.scope_key, i.values_json, i.effective_from, i.effective_to, "
                "i.created_at, COALESCE(u.full_name, u.email) AS created_by_name "
                "FROM hr_configuration_items i LEFT JOIN users u ON u.id = i.created_by "
                "WHERE i.tenant_id = :tid AND (i.effective_to IS NULL OR i.effective_to >= i.effective_from) "
                "ORDER BY i.kind, i.effective_from DESC, i.created_at DESC, i.id"
            ),
            {"tid": str(tenant_id)},
        )
    ).mappings().all()
    items = tuple(
        Item(
            id=row["id"], kind=row["kind"], scope_key=row["scope_key"], values=row["values_json"],
            effective_from=row["effective_from"], effective_to=row["effective_to"],
            created_by_name=row["created_by_name"], created_at=row["created_at"],
        )
        for row in rows
    )
    # Which conventions are in force today needs a timezone first; the default settles it.
    stated = Configuration(items).one("reporting_conventions", Conventions().today())
    return Configuration(items, Conventions(**stated.values, configured=True) if stated else Conventions())


def money(amount: float | Decimal, currency: str) -> str:
    return f"{currency} {Decimal(str(amount)):,.2f}"


def summary(kind: Kind, values: dict[str, Any]) -> str:
    """One readable line: the values in field order, choices by their label."""
    parts = []
    for item in fields_of(kind):
        value = values.get(item.key)
        if value is None:
            continue
        labels = dict(item.options or ())
        if item.type == "money":
            parts.append(money(value, values["currency"]))
        elif item.type == "percent":
            parts.append(f"{value}%")
        elif item.type == "number":
            parts.append(f"{item.label}: {value}")
        elif isinstance(value, list):
            parts.append(", ".join(labels[v] for v in value))
        else:
            parts.append(labels.get(value, value))
    return ", ".join(parts)


def describe(config: Configuration, *, can_edit: bool) -> list[dict[str, Any]]:
    """The kinds with their items. What a team is paid is not for every viewer:
    only an editor sees the items."""
    from app.services.intelligence_dictionary import METRICS  # noqa: PLC0415 -- it imports this module

    today = config.conventions.today()
    out = []
    for kind in KINDS.values():
        items = config.of(kind.kind)
        missing = not any(item.covers(today) for item in items)
        out.append({
            "kind": kind.kind,
            "label": kind.label,
            "description": kind.description,
            "fields": [f.out() for f in fields_of(kind)],
            "period_required": kind.period_required,
            "items": [
                {
                    "id": item.id,
                    "kind": item.kind,
                    "values": item.values,
                    "summary": summary(kind, item.values),
                    "effective_from": item.effective_from,
                    "effective_to": item.effective_to,
                    "created_by_name": item.created_by_name,
                    "created_at": item.created_at,
                    "status": (
                        "current" if item.covers(today)
                        else "scheduled" if item.effective_from > today else "ended"
                    ),
                }
                for item in items
            ] if can_edit else [],
            "missing": missing,
            "missing_reason": kind.missing_reason if missing else None,
            "unlocks": [METRICS[metric].title for metric in kind.unlocks],
        })
    return out


# ── Writing ──────────────────────────────────────────────────────────────────


async def _refuse_mixed_money(
    session: AsyncSession, tenant_id: uuid.UUID, config: Configuration, values: dict[str, Any]
) -> None:
    """One currency and one tax treatment: refuse the change rather than add unlike amounts."""
    spent = (
        await session.execute(
            text("SELECT DISTINCT currency, tax_basis FROM recruitment_expenses "
                 "WHERE tenant_id = :tid AND voided_at IS NULL"),
            {"tid": str(tenant_id)},
        )
    ).all()
    stated = {
        item.values["currency"] for item in config.items
        if item.kind != "reporting_conventions" and "currency" in item.values
    }
    if (stated | {row[0] for row in spent}) - {values["currency"]}:
        raise ConfigurationConflict("Amounts are already recorded in another currency, so it cannot change now.")
    if {row[1] for row in spent} - {values["tax_basis"]}:
        raise ConfigurationConflict(
            "Expenses are already recorded with the other tax treatment, so it cannot change now."
        )


async def add(
    session: AsyncSession,
    *,
    tenant_id: uuid.UUID,
    user_id: uuid.UUID,
    kind: str,
    values: dict[str, Any],
    effective_from: date,
    effective_to: date | None = None,
) -> uuid.UUID:
    """State one item. The item it replaces ends the day before; nothing is edited."""
    definition = KINDS.get(kind)
    if definition is None:
        raise ConfigurationRefused("Unknown configuration kind.")
    if effective_to is not None and effective_to < effective_from:
        raise ConfigurationRefused("The end date is before the start date.")
    if definition.period_required and effective_to is None:
        raise ConfigurationRefused("Give the end date of the period this amount covers.")
    await locks.advisory_xact_lock(session, locks.HR_CONFIGURATION, tenant_id)
    config = await load(session, tenant_id)
    cleaned = clean_values(definition, values, config.conventions.currency)
    if kind == "reporting_conventions":
        await _refuse_mixed_money(session, tenant_id, config, cleaned)
    scope_key = " | ".join(str(cleaned.get(key, "")).lower() for key in definition.scope)
    for item in config.of(kind):
        if item.scope_key != scope_key:
            continue
        if item.effective_from > effective_from:
            if effective_to is None or effective_to >= item.effective_from:
                raise ConfigurationConflict(
                    f"A later entry already starts on {item.effective_from.isoformat()}. "
                    "End this one before that date, or start it later."
                )
        elif item.effective_to is None or item.effective_to >= effective_from:
            await _end(session, item.id, effective_from - timedelta(days=1))
    item_id = uuid.uuid4()
    await session.execute(
        text(
            "INSERT INTO hr_configuration_items (id, tenant_id, kind, scope_key, values_json, "
            "effective_from, effective_to, created_by) VALUES (:id, :tid, :kind, :scope, "
            "CAST(:stated AS jsonb), :starts, :ends, :uid)"
        ),
        {"id": str(item_id), "tid": str(tenant_id), "kind": kind, "scope": scope_key,
         "stated": json.dumps(cleaned), "starts": effective_from, "ends": effective_to, "uid": str(user_id)},
    )
    if kind == "action_sla":
        from app.services import intelligence_events  # noqa: PLC0415 -- it imports this module

        await intelligence_events.set_missing_deadlines(session, tenant_id)
    return item_id


async def _end(session: AsyncSession, item_id: uuid.UUID, day: date) -> None:
    await session.execute(
        text("UPDATE hr_configuration_items SET effective_to = :day WHERE id = :id"),
        {"day": day, "id": str(item_id)},
    )


async def end(session: AsyncSession, *, tenant_id: uuid.UUID, item_id: uuid.UUID, effective_to: date) -> None:
    """Stop one item on a day. LookupError when it is not this company's."""
    await locks.advisory_xact_lock(session, locks.HR_CONFIGURATION, tenant_id)
    item = next((i for i in (await load(session, tenant_id)).items if i.id == item_id), None)
    if item is None:
        raise LookupError("Configuration item not found")
    if effective_to < item.effective_from - timedelta(days=1):
        raise ConfigurationRefused("The end date is before the start date.")
    if item.effective_to is not None and effective_to > item.effective_to:
        raise ConfigurationConflict("This entry has already ended. Add a new one instead.")
    await _end(session, item_id, effective_to)
