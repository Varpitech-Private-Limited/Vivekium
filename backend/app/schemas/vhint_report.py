"""V-HINT Analysis report 4.0: the one payload the screen and the PDF are built from
(docs/spec/V_HINT_ANALYSIS.md section 13).

Every value is a word. The only number is a transcript item's position, which
is what the reader calls the question by. `extra="forbid"` is the number ban
here: a field nobody declared cannot reach a client.
"""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict

from app.schemas.matching import ActivityOut

Match = Literal["Highly Matching", "Matching", "Partly Matching", "Not Matching", "Not assessed"]
Confidence = Literal["Strong evidence", "Moderate evidence", "Limited evidence"]
Likelihood = Literal["Very High", "High", "Medium", "Low", "Not enough information"]
ParameterKey = Literal[
    "job_requirements", "functional_alignment", "business_match", "performance_outcomes"
]
Result = Literal[
    "Right", "Partly right", "Wrong",
    "Strongest choice", "Acceptable choice", "Weak choice", "Harmful choice",
    "Strong solution", "Workable solution", "Weak solution",
    "No response recorded",
]


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Evidence(_Strict):
    source: Literal[
        "Resume", "Assessment", "Coding", "Project", "Employer input", "Candidate input", "Document"
    ]
    status: Literal[
        "Verified", "Candidate-reported", "Employer-reported", "Document-supported",
        "Observed in assessment", "Pending", "Contradictory",
    ]
    text: str


#: The words after the source of an evidence line, as the page says them. What
#: was seen in the assessment names its own place, so it has none.
EVIDENCE_STANDING = {
    "Verified": "verified",
    "Candidate-reported": "as the candidate stated it",
    "Employer-reported": "as the employer reported it",
    "Document-supported": "supported by a document",
    "Pending": "not confirmed yet",
    "Contradictory": "does not agree with other evidence",
}


class Line(_Strict):
    name: str
    grade: Match
    finding: str
    evidence: list[Evidence]


class Header(_Strict):
    title: str
    subtitle: str
    company: str
    legal_name: str
    confidentiality: str
    report_date: str
    candidate_reference: str
    job_reference: str


class LabelledValue(_Strict):
    label: str
    value: str


class Person(_Strict):
    name: str
    headline: str | None
    facts: list[LabelledValue]


class JobBrief(_Strict):
    employer: str
    title: str
    grade_level: str
    location: str | None
    reporting_line: str | None
    compensation: str | None
    joining_requirement: str | None


class ScaleRow(_Strict):
    grade: Match
    meaning: str


class RadarPoint(_Strict):
    key: str
    label: str
    grade: Match


class ChartPoint(_Strict):
    label: str
    grade: Match


class Overall(_Strict):
    grade: Match
    recommendation: str
    narrative: str
    confidence: Confidence
    radar: list[RadarPoint]
    strengths: list[str]
    gaps: list[str]
    focus: list[str]
    must_have_note: str | None
    #: Why the overall was lowered for abuse or an attempt to manipulate the AI
    #: during an AI interview. Absent from every report written before it.
    conduct_note: str | None = None


class Group(_Strict):
    key: str
    label: str
    grade: Match
    remarks: str
    lines: list[Line]


class Parameter(_Strict):
    key: ParameterKey
    label: str
    purpose: str
    grade: Match
    confidence: Confidence
    coverage: str
    chart: list[ChartPoint]
    groups: list[Group]
    aligned: list[str]
    partial: list[str]
    gaps: list[str]
    contradictions: list[str]
    assumptions: list[str]
    remarks: str
    probes: list[str]


class Check(_Strict):
    """One of the seven checks of Likely to join or Likely to stay."""

    key: str
    label: str
    grade: Likelihood
    reason: str


class Likely(_Strict):
    """Likely to join, or Likely to stay for the employer's years (section 6)."""

    title: str
    grade: Likelihood
    #: At least 75 words.
    remark: str
    checks: list[Check]
    #: The survey line; it never affects the grade.
    survey: str
    #: Three to five questions for the interview team.
    questions: list[str]
    limits: str


class ProctoringCheck(_Strict):
    label: str
    status: str


class ProctoringEvent(_Strict):
    at: str
    label: str
    detail: str


class Proctoring(_Strict):
    status: Literal["No flags observed", "Flagged for review", "Not captured", "Not enabled"]
    summary: str
    checks: list[ProctoringCheck]
    events: list[ProctoringEvent]
    review_note: str | None


class PreviousEmployer(_Strict):
    employer: str
    response: str
    period: str
    title: str
    compensation: str
    education: str
    address: str
    identity: str


class Background(_Strict):
    status: str
    employers: list[PreviousEmployer]


class Code(_Strict):
    language: str
    text: str


class TranscriptItem(_Strict):
    #: The question's position, what the reader calls it by.
    number: int
    kind: str
    case_title: str | None
    situation: str | None
    question: str
    code: Code | None
    answer: str
    answer_code: Code | None
    result: Result | None
    correct_answer: str | None
    explanation: str | None
    # An AI interview question (W-106). Absent from every report written before.
    #: The one follow-up or redirect, and the answer it received.
    extra_question: str | None = None
    extra_answer: str | None = None
    #: The question's grade word ("Not assessed" when it could not be graded),
    #: and the short reason for it.
    grade_word: Match | None = None
    reason: str | None = None
    #: How the report names the question when it is not "Q" and the number:
    #: "J1" for a Join and Stay question. Absent from reports written before.
    reference: str | None = None


class TranscriptSection(_Strict):
    key: str
    label: str
    items: list[TranscriptItem]


class Transcript(_Strict):
    note: str
    sections: list[TranscriptSection]


class VHintReport(_Strict):
    report_version: Literal["4.0"]
    from_earlier_assessment: bool
    header: Header
    candidate: Person
    job: JobBrief
    scale: list[ScaleRow]
    overall: Overall
    #: Exactly four, in `ParameterKey` order.
    parameters: list[Parameter]
    joining: Likely
    stay: Likely
    proctoring: Proctoring
    background: Background
    transcript: Transcript


class RecordedDecision(_Strict):
    choice: str
    reason: str | None
    at: str


class DecisionOut(_Strict):
    """What a reader may do about the report, beside it: the hiring manager's
    own recommendation. Never part of the PDF."""

    job_id: str
    decision: RecordedDecision | None
    can_decide: bool


class VHintReportOut(VHintReport, DecisionOut):
    """`GET /vhint/links/{link_id}`."""


class ReportStateOut(_Strict):
    """Where an application's report stands, in words."""

    state: Literal["ready", "being_written", "waiting", "failed", "waiting_for_credits"]
    message: str
    #: What has to happen first, one plain sentence each. Empty unless waiting.
    waiting_for: list[str]
    #: The writing run's milestones, the same block AI Matching shows. Only
    #: while being written and once a run has started.
    activity: ActivityOut | None = None
