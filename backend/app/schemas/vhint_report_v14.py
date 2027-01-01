"""V-HINT Analysis 5.0, the Version 14 report: the one payload the screen and the
PDF are built from (Final Build Document sections 7 and 8, the V14 sample).

Every value is a word. No grade is a number; the only figures are facts the
candidate or the employer stated (a period of work, a team size) and the
question references ("Q4", "J2"). `extra="forbid"` is the number ban here: a
field nobody declared cannot reach a client.

STABILITY. The report screen, the PDF and the candidate list are built against
this shape and `frontend/lib/vhint-report-v14.ts`. Change it additively only.
"""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict

from app.schemas.matching import ActivityOut

REPORT_VERSION = "5.0"

#: Section 7: the five grades, best first. Never a number.
Grade = Literal["Very High", "High", "Medium", "Low", "Not enough information"]
#: Section 7: beside every grade.
Proof = Literal["Shown", "Only stated", "Not shown"]
#: Section 3: each agreed result, from the candidate's own answers.
Reached = Literal["Reached", "Not reached", "Not clear"]
PartKey = Literal[
    "job_requirements", "functional_alignment", "business_match", "performance_outcomes"
]
#: What a sub-parameter is, as the report labels it.
ItemKind = Literal[
    "Must-have", "Nice-to-have", "Capability", "AI skills", "Area", "Agreed result"
]
#: Section 8: one row for each previous employer.
Reply = Literal["Replied", "Waiting", "Not asked"]
#: Expects and offers: both sides, with the difference.
Settled = Literal["Meets the need", "Please discuss"]


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Header(_Strict):
    title: str
    company: str
    legal_name: str
    confidentiality: str
    report_date: str
    candidate_reference: str
    job_reference: str


class Candidate(_Strict):
    name: str
    #: "Regional Sales Manager. Managerial level. 11 years in sales."
    headline: str


class Job(_Strict):
    employer: str
    title: str
    #: One of the five job levels.
    level: str
    #: "Assessed at Managerial level" when the client kept a level below the
    #: one suggested; None otherwise.
    assessed_at: str | None
    location: str | None
    reporting_to: str | None
    pay: str | None
    joining: str | None


class ScaleRow(_Strict):
    grade: Grade
    meaning: str


class Scale(_Strict):
    note: str
    rows: list[ScaleRow]


class PartGrade(_Strict):
    key: PartKey
    label: str
    grade: Grade


class Summary(_Strict):
    """The first page."""

    overall: Grade
    parts: list[PartGrade]
    remark: str
    #: Exactly three.
    strengths: list[str]
    #: "Confirm before you decide": two or three.
    confirm: list[str]
    #: Names a missing must-have and what it holds the grade at; None when none.
    missing_note: str | None
    #: "Code reading and reasoning was checked. Code writing was not tested."
    #: when the job's coverage says so; None otherwise.
    coverage_note: str | None


class GroupGrade(_Strict):
    """One heading grade of a part: Must have, Depth, Sector, Impact and so on."""

    key: str
    label: str
    grade: Grade


class Item(_Strict):
    """One sub-parameter: a must-have, a functional area, an agreed result."""

    key: str
    name: str
    kind: ItemKind
    #: The group heading it sits under (`GroupGrade.key`).
    group: str
    grade: Grade
    #: None only with "Not enough information".
    proof: Proof | None
    #: "Resume, Q4, Q5". Empty when nothing was asked.
    source: str
    #: 75 to about 120 words, or the one line that says why it was not graded.
    remark: str
    #: Why it reads "Not enough information" ("Not asked"); None otherwise.
    reason: str | None
    #: Agreed results only.
    reached: Reached | None = None


class ResumeClaim(_Strict):
    claim: str
    answers: str
    result: Literal["Supported", "Partly supported", "To be checked", "Not supported"]


class AfterJoining(_Strict):
    """The last block of Performance outcomes. Never above the part's grade."""

    grade: Grade
    proof: Proof | None
    source: str
    remark: str
    reason: str | None


class Part(_Strict):
    key: PartKey
    label: str
    purpose: str
    grade: Grade
    groups: list[GroupGrade]
    remark: str
    #: "Her words": one sentence copied exactly from a stored answer, or None.
    quote: str | None
    #: The line above the items ("The company's KRAs ..."), or None.
    note: str | None
    items: list[Item]
    #: Job requirements only; empty elsewhere.
    resume_claims: list[ResumeClaim]
    #: Performance outcomes only.
    after_joining: AfterJoining | None
    #: Three to five, from this part's weak or open points.
    questions: list[str]
    #: The proof level beside the part's grade: the middle of its graded items'.
    proof: Proof | None = None


class Check(_Strict):
    label: str
    grade: Grade
    reason: str


class Likely(_Strict):
    #: "Likely to join" or "Likely to stay for 3 years".
    label: str
    grade: Grade
    remark: str
    checks: list[Check]
    #: The survey line. It never affects a grade.
    survey: str | None
    #: "Only stated": Join and Stay rests on what the candidate said.
    proof: Proof | None = None


class JoinStay(_Strict):
    note: str
    join: Likely
    stay: Likely
    questions: list[str]


class ExpectOffer(_Strict):
    point: str
    expects: str
    offers: str
    result: Settled


class FirstDays(_Strict):
    period: str
    support: str
    agree: str


class Employer(_Strict):
    employer: str
    present: bool
    reply: Reply
    period: str
    title: str
    pay: str
    #: What the employer's reply says of the period and the title
    #: ("Confirmed", "Not confirmed", "After reply"); None when not asked.
    period_note: str | None = None
    title_note: str | None = None
    education: str
    address: str
    identity: str


class Background(_Strict):
    #: "3 of 3 replied".
    status: str
    employers: list[Employer]
    remark: str
    note: str


class Fact(_Strict):
    label: str
    value: str


class ConversationNotes(_Strict):
    note: str
    facts: list[Fact]
    remark: str
    #: "Identity: to be checked by the employer at the first meeting".
    identity: str
    #: Abuse or an attempt to direct the AI, as a fact; never changes a grade.
    conduct: str | None = None


class Clarity(_Strict):
    grade: Grade
    remark: str
    proof: Proof | None = None


class Answer(_Strict):
    #: "Q1" or "J1".
    ref: str
    #: "Must-have", "Follow-up", "Join and Stay" and so on.
    kind: str
    #: "Voice" or "Typed" on a report written before 2027-01-01; empty since:
    #: spoken and typed answers are one.
    mode: str = ""
    question: str
    #: The exact words; None for a private answer.
    answer: str | None
    #: The topic of a private answer, never its words.
    private_topic: str | None


class QuestionsAnswers(_Strict):
    note: str
    items: list[Answer]


class VHintReport(_Strict):
    report_version: Literal["5.0"]
    #: True for a report written before version 5.0 and read into this shape.
    earlier_format: bool
    header: Header
    candidate: Candidate
    job: Job
    scale: Scale
    summary: Summary
    #: Exactly four, in `PartKey` order.
    parts: list[Part]
    join_stay: JoinStay
    expects_offers: list[ExpectOffer]
    first_90_days: list[FirstDays]
    background: Background
    conversation_notes: ConversationNotes
    #: Shown only when the job needs clear speaking or writing.
    clarity: Clarity | None
    questions_answers: QuestionsAnswers


class RecordedDecision(_Strict):
    choice: str
    reason: str | None
    at: str


class DecisionOut(_Strict):
    job_id: str
    decision: RecordedDecision | None
    can_decide: bool


class VHintReportOut(VHintReport, DecisionOut):
    """`GET /vhint/links/{link_id}`."""


ReportState = Literal["ready", "being_written", "waiting", "failed", "waiting_for_credits"]


class ReportStateOut(_Strict):
    """Where an application's report stands, in words. `failed` is a stored
    status: the list and this route say "Report failed" and offer Try again."""

    state: ReportState
    message: str
    waiting_for: list[str]
    #: Only on a failed report: whether this reader may press Try again
    #: (`POST /vhint/links/{id}/retry`).
    can_retry: bool | None = None
    activity: ActivityOut | None = None
