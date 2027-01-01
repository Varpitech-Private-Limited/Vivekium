"""The job page's ranked candidate table: the row and the page.

EVERY FIELD THE SERIALIZER RETURNS IS DECLARED HERE, AND AN UNDECLARED ONE
FAILS. The previous row schema (`schemas/jobs.RankedCandidateOut`) ignored
extra keys, so the seven recruiter columns added on 2026-09-18 (the CTC,
notice and education words, the BGV status) were computed by the serializer,
dropped by pydantic, and never reached a browser: the table read its empty
word in every row in production while the serializer's own tests passed
(PLAN-p2 NF-1). `extra="forbid"` turns that silence into a 500 on the first
request, and `tests/test_ranked_candidates_api.py` asserts the RESPONSE JSON
rather than the serializer, which is where the bug was invisible.

NO NUMBER CROSSES THIS BOUNDARY (D3, with no exception since the Vivekium
release). There is no score, percentage, rank, weight or band index anywhere
on the row: the AI Match is a word, its tags are text, its provenance is
sentences. The only integers are the pager's counts.
"""
from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict


class TransitionOptionOut(BaseModel):
    """One entry of the Decision / "Move to" dropdown."""

    model_config = ConfigDict(extra="forbid")

    status: str
    label: str


class ValidationAnswerOut(BaseModel):
    model_config = ConfigDict(extra="forbid")

    key: str
    question: str
    #: Exactly as submitted. Null when this application predates the field or
    #: the candidate left it blank; the client says "Not answered" rather than
    #: hiding the row, because "never asked" and "did not answer" look
    #: identical when a row is simply missing and only one of them is the
    #: candidate's doing.
    answer: str | None = None
    #: "Application" for the mandatory fields, or the candidate profile form's
    #: own section title. Client-side grouping only.
    group: str | None = None


class EvidenceTagOut(BaseModel):
    """One piece of evidence the resume check found, or a Must-have it did not.

    `text` is a skill's CURRENT name (resolved at read time, so a rename moves
    the label and never the order) or a short phrase the check wrote and the
    server vetted (no digit, at most five words). `shown_in_row` is the
    server's decision about which tags fit on the row; the Details dialog
    shows every tag. `source` is "project" when only a project's files show the
    skill, so it is never presented as something the resume says.
    """

    model_config = ConfigDict(extra="forbid")

    text: str
    polarity: Literal["positive", "negative"]
    #: Which of the job's lists the skill is on. Null for a phrase the check
    #: wrote about experience, role fit or a company need.
    skill_group: Literal["must_have", "nice_to_have"] | None = None
    shown_in_row: bool = False
    source: Literal["resume", "project"] = "resume"


class RankedCandidateOut(BaseModel):
    """One row of the Candidates list (build document 2026-12-27, section 10).
    Words only."""

    model_config = ConfigDict(extra="forbid")

    link_id: uuid.UUID
    candidate_id: uuid.UUID
    full_name: str
    reference_code: str = ""
    email: str | None = None
    source: str | None = None
    archived_at: datetime | None = None

    profile_id: uuid.UUID | None = None
    has_resume: bool = False
    resume_filename: str | None = None
    resume_mime_type: str | None = None
    #: Whether the V-HINT Analysis (or an earlier report) can be opened.
    has_report: bool = False
    #: The application whose report opens: this one, or the one it was carried
    #: from on the earlier job (build document section 9).
    report_link_id: uuid.UUID | None = None
    #: The grade shown is the earlier job's report: "From the earlier job".
    earlier_report: bool = False

    source_type: str = "applied"
    source_type_label: str = "Applied"
    applicant_label: str | None = None
    profile_age: str = "new"
    profile_age_label: str = "New Profile"
    review_charged: bool = False

    #: V-HINT: the Overall Analysis grade (Very High, High, Medium, Low, Not
    #: enough information), only once the analysis is finished.
    vhint_grade: str | None = None
    #: Join: the Likely to join grade, beside a finished analysis.
    join_grade: str | None = None
    #: Matching, Marginally matching, Not matching, Not stated; None when the
    #: job has no budget to compare with.
    compensation_label: str | None = None
    #: Where an unfinished candidate stands (`job_candidates.progress`).
    progress_state: Literal[
        "not_invited", "sending", "invited", "not_delivered", "not_started", "in_progress",
        "stopped", "writing", "waiting_credits", "failed", "completed", "finished",
    ]
    #: The exact words shown for it; None once the analysis is finished.
    progress: str | None = None
    #: Under the V-HINT status (B3): Consent pending, Consent given, Delete by
    #: (date), Employee record or Not asked (`retention_period.standing`).
    consent_label: str
    can_send_assessment: bool = False
    #: Email not delivered, or sent to an earlier address, and not started: the
    #: email can be sent again.
    can_send_again: bool = False
    #: Invited, not started, and nobody has created an account on the record:
    #: the address can be corrected and the email sent there.
    can_correct_email: bool = False
    can_compare: bool = False

    status: str
    #: Shortlisted, On hold, Not shortlisted, Interview, Offer, Joined.
    decision_label: str | None = None
    #: What the Action control offers now; empty while unfinished.
    decision_options: list[TransitionOptionOut] = []

    #: Item 9: from the form first, then the resume. None only when unstated.
    expected_pay: str | None = None
    notice_period: str | None = None
    education: str | None = None

    validation_answers: list[ValidationAnswerOut] = []

    ai_match_status: Literal["pending", "scored", "not_assessed", "legacy", "withheld"]
    ai_match_label: str | None = None
    ai_match_status_word: str | None = None
    evidence_tags: list[EvidenceTagOut] = []
    provenance: list[str] = []
    ai_match_stale: bool = False


class RankedCandidatesOut(BaseModel):
    """A page of the Candidates list plus everything the pager needs."""

    model_config = ConfigDict(extra="forbid")

    job_id: uuid.UUID
    results: list[RankedCandidateOut]
    total: int
    page: int
    page_size: int
    total_pages: int
    has_next: bool
    has_previous: bool
    range_start: int
    range_end: int
    #: Candidates sent the assessment with no finished report yet.
    under_process: int = 0


class CompareRowOut(BaseModel):
    """One candidate in Compare candidates: name, grade, main reason. No total,
    no rank, nothing private."""

    model_config = ConfigDict(extra="forbid")

    link_id: uuid.UUID
    #: The application whose report Open report opens.
    report_link_id: uuid.UUID
    full_name: str
    vhint_grade: str
    reason: str


class CompareOut(BaseModel):
    model_config = ConfigDict(extra="forbid")

    results: list[CompareRowOut]


class InvitableOut(BaseModel):
    """Every candidate on the job not yet sent the assessment, best AI Match
    first: what Select all ticks."""

    model_config = ConfigDict(extra="forbid")

    link_ids: list[uuid.UUID]
