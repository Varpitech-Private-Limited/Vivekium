"""Shapes of the Intelligence Dashboard API.

No field carries a per-candidate score: V-HINT results are counts of the
engine's own words.
"""
from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

Status = Literal[
    "available", "partial", "waiting", "needs_hr_input", "needs_external_data", "not_measurable", "not_applicable",
]


class PeriodOut(BaseModel):
    since: date | None
    until: date | None


class MetricCardOut(BaseModel):
    id: str
    title: str
    unit: Literal["count", "percent", "days", "hours", "money", "words"]
    status: Status
    #: Null unless the status is available or partial.
    value: float | int | str | None
    display: str
    average: float | None
    median: float | None
    numerator: float | None
    denominator: float | None
    sample_size: int
    status_reason: str | None
    missing_inputs: list[str]
    period: PeriodOut
    last_updated: datetime
    section: str


class SectionOut(BaseModel):
    key: str
    number: int
    title: str
    question: str
    metrics: list[MetricCardOut]


class ConventionsOut(BaseModel):
    day_basis: Literal["calendar", "business"]
    currency: str
    timezone: str
    tax_basis: Literal["exclusive", "inclusive"]
    #: The month the financial year starts in, 1 to 12.
    financial_year_start: int
    #: False while the standard conventions are used because HR has set none.
    configured: bool


class OverviewOut(BaseModel):
    sections: list[SectionOut]
    filters_applied: dict[str, Any]
    conventions: ConventionsOut
    computed_at: datetime


class RequiredInputOut(BaseModel):
    label: str
    source: str
    entered_by: str
    present: bool


class EvidenceOut(BaseModel):
    numerator: float | None
    denominator: float | None
    sample_size: int


class SegmentOut(BaseModel):
    label: str
    value: float | int | str | None
    display: str
    numerator: float | None
    denominator: float | None
    sample_size: int
    #: What this row opens: the word (`?word=`) and the job (`?job_id=`).
    word: str | None = None
    job_id: uuid.UUID | None = None


class RecordOut(BaseModel):
    #: None for a company-wide row, such as credits.
    job_id: uuid.UUID | None
    job_title: str | None
    label: str
    detail: str
    at: datetime | date | None


class TargetOut(BaseModel):
    value: float
    source: str
    effective_from: date


class OptionOut(BaseModel):
    value: str
    label: str


class MetricDetailOut(MetricCardOut):
    definition: str
    purpose: str
    formula: str
    required_inputs: list[RequiredInputOut]
    calculation_rules: list[str]
    evidence: EvidenceOut
    segments: list[SegmentOut]
    segment_by: str
    segment_options: list[OptionOut]
    records: list[RecordOut]
    records_total: int
    target: TargetOut | None
    calculation_version: str
    conventions: ConventionsOut
    filters_applied: dict[str, Any]


class AlertOut(BaseModel):
    id: str
    severity: str
    title: str
    detail: str
    link_path: str | None = None


class AlertsOut(BaseModel):
    alerts: list[AlertOut]
    computed_at: datetime


class _In(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class ConfigurationIn(_In):
    kind: str = Field(max_length=40)
    values: dict[str, Any]
    effective_from: date
    effective_to: date | None = None


class EndIn(_In):
    effective_to: date


class ReasonIn(_In):
    reason: str = Field(min_length=1, max_length=1000)


class ExpenseIn(_In):
    kind: Literal["planned", "approved", "committed", "actual"]
    category: Literal["agency_fee", "job_portal", "advertising", "assessment", "bgv", "referral", "other"]
    amount: float = Field(gt=0, le=999999999999)
    spent_on: date
    job_id: uuid.UUID | None = None
    link_id: uuid.UUID | None = None
    channel: Literal[
        "careers_board", "apply_link", "databank", "recruiter_sourced", "agency", "referral"
    ] | None = None
    allocation_method: Literal["actual_usage", "recruiter_time", "requisition_count", "joiner_count"] | None = None
    vendor: str | None = Field(default=None, max_length=255)
    description: str | None = Field(default=None, max_length=1000)
    evidence_reference: str | None = Field(default=None, max_length=255)


class OfferEventIn(_In):
    event: Literal["accepted", "declined", "withdrawn", "joined"]
    on: date
    reason: str | None = Field(default=None, max_length=1000)


class OutcomeIn(_In):
    exited_on: date | None = None
    #: Where HR confirmed it, for example the payroll system.
    source: str = Field(min_length=1, max_length=255)
    note: str | None = Field(default=None, max_length=1000)
