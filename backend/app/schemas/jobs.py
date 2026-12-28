"""Job schemas (API_CONTRACT.md `/jobs`)."""
import uuid
from datetime import datetime
from typing import Literal

from pydantic import (
    AliasChoices, BaseModel, ConfigDict, EmailStr, Field, computed_field, field_validator,
    model_validator,
)

from app.models.enums import JobStatus
from app.models.job import REPORTING_TO_OPTIONS
from app.schemas.matching import ActivityOut
from app.services.intelligence_requisitions import RequisitionIn

# Job grade (spec §5/§6) — REQUIRED on the Create Job form, stored on the
# existing jobs.assessment_grade column (additive: no duplicate column).
# Drives the technical question count (20/17/15/12) and the PPI question count
# (25/20/15/10). The PPI framework itself comes from the JD, not the grade.
JobGrade = Literal["non_managerial", "managerial", "leadership", "cxo"]

#: The job level a recruiter picks (owner 2026-12-21), the V-HINT `job_grade`.
#: `assessment_grade` above is derived from it (spec.ASSESSMENT_GRADE_FOR_LEVEL).
#: Pinned to `spec.JOB_GRADES` by tests/test_job_levels.py.
JobLevel = Literal["Entry Level", "Junior", "Managerial", "Leadership", "CXO"]
WorkMode = Literal["Work from office", "Work from home", "Hybrid"]

#: The hiring team's seats, in the order every screen shows them.
HIRING_TEAM_ROLES: tuple[str, ...] = ("recruiter", "hiring_manager", "hr_head", "functional_head")
HiringTeamRole = Literal["recruiter", "hiring_manager", "hr_head", "functional_head"]


class HiringTeamMember(BaseModel):
    """One seat of a job's hiring team. INTERNAL to the company: never on a
    public or candidate payload."""

    model_config = ConfigDict(extra="forbid")

    role: HiringTeamRole
    name: str = Field(min_length=1, max_length=200)
    email: EmailStr


def _clean_hiring_team(team: list[HiringTeamMember] | None) -> list[HiringTeamMember] | None:
    """One person per seat, returned in seat order."""
    if team is None:
        return None
    roles = [member.role for member in team]
    if len(set(roles)) != len(roles):
        raise ValueError("Name one person for each hiring team role.")
    return sorted(team, key=lambda member: HIRING_TEAM_ROLES.index(member.role))


class JobFactsMixin(BaseModel):
    """Compensation and location, captured on the Create Job form and stored
    on the job's V-HINT settings (`services/vhint/job_settings.save`, the one
    writer, which also validates them). Shown on the public JD."""

    pay_min_inr: int | None = Field(default=None, ge=0)
    pay_max_inr: int | None = Field(default=None, ge=0)
    work_mode: WorkMode | None = None
    work_location: str | None = Field(default=None, max_length=200)


# `JDIn`, the per-section JD input, is DELETED (Vivekium release). The
# document (`jd_markdown`) is the one canonical JD and its three writers are
# now one (`PATCH /jobs/{id}/jd`); the sections on `jd_json` are derived from
# it by `jd_generation.parse_jd_markdown`, never typed.


#: Sanity bound on the experience band. 60 years is well past any real career
#: and stops a typo ("50" for "5") from producing a nonsense JD sentence.
MAX_EXPERIENCE_YEARS = 60

#: The widest band a recruiter may advertise (workflow Gate 2). A 0-to-12-year
#: posting is not one role: it collects freshers and architects into a single
#: candidate pool that no scorecard can rank coherently, because the rubric
#: level a Must-have needs at 1 year and at 12 is not the same level. The
#: ceiling is on the SPAN, never on the values, so 15-to-20 is as valid as
#: 0-to-5.
MAX_EXPERIENCE_SPAN_YEARS = 5


class ExperienceBandMixin(BaseModel):
    """The `experience_min_years` / `experience_max_years` pair, validated once.

    Replaces the old free-text `Level` box on the Create Job form. The rule the
    recruiter cares about is the only one enforced here: a minimum above the
    maximum is a data-entry mistake, not a band, so it is refused rather than
    quietly swapped. Swapping would publish a JD advertising a range the
    recruiter never chose.

    `grade` is SEPARATE and unaffected: it drives the assessment, these two
    describe the candidate the recruiter wants.
    """

    experience_min_years: int | None = Field(default=None, ge=0, le=MAX_EXPERIENCE_YEARS)
    experience_max_years: int | None = Field(default=None, ge=0, le=MAX_EXPERIENCE_YEARS)

    @field_validator("experience_min_years", "experience_max_years", mode="before")
    @classmethod
    def _blank_is_missing(cls, value):
        return None if isinstance(value, str) and not value.strip() else value

    @model_validator(mode="after")
    def _min_not_above_max(self):
        low, high = self.experience_min_years, self.experience_max_years
        if low is not None and high is not None and low > high:
            raise ValueError(
                "Minimum years of experience cannot be greater than the maximum."
            )
        return self

    @model_validator(mode="after")
    def _span_within_ceiling(self):
        """Gate 2: the band may not be wider than MAX_EXPERIENCE_SPAN_YEARS.

        Refused rather than clamped. Clamping would have to choose which end of
        the recruiter's band to discard, and either choice publishes a JD
        advertising a range nobody agreed to. The message names the span it
        measured and the ceiling, because "invalid experience range" sends a
        recruiter back to the form to guess.

        Runs AFTER `_min_not_above_max` so an inverted pair is reported as the
        data-entry mistake it is rather than as an enormous span.
        """
        low, high = self.experience_min_years, self.experience_max_years
        if low is None or high is None or low > high:
            return self
        span = high - low
        if span > MAX_EXPERIENCE_SPAN_YEARS:
            raise ValueError(
                f"The experience range spans {span} years. A job may span at "
                f"most {MAX_EXPERIENCE_SPAN_YEARS} years, so raise the minimum "
                f"or lower the maximum."
            )
        return self


class JobCloseIn(BaseModel):
    """Closing a job because the hiring requirement was met (workflow Gate 8).

    The reason is OPTIONAL and free text. It is the client's own words about
    their own requisition: nothing reads it back, no model is shown it, and it
    never reaches a candidate. Bounded only so a paste of an entire email
    thread does not become a column value nobody can render.
    """

    reason: str | None = Field(default=None, max_length=1000)


class AssessmentDisputeIn(BaseModel):
    """Opening the dispute path on a closed job (change request 22).

    The reason is REQUIRED here, unlike `JobCloseIn`'s, and the asymmetry is
    the point. Closing a job is the client acting on their own requisition;
    opening a dispute re-opens access to records the candidate was told had
    been taken out of use, so an unlock with no stated reason is an unlock
    nobody can review afterwards. `min_length` is on the stripped value
    through the validator below, because a field of spaces satisfies a bare
    length bound and tells a reader the opener said something.
    """

    reason: str = Field(max_length=1000)

    @field_validator("reason")
    @classmethod
    def _must_say_something(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError(
                "Say why this assessment record is being retrieved. The "
                "reason is recorded against the retrieval."
            )
        return stripped


class AssessmentRetentionOut(BaseModel):
    """Where one job's assessment data sits in its thirty day lifecycle.

    NO CANDIDATE DETAIL AND NO COUNT OF PEOPLE. It answers "can these records
    still be retrieved, until when, and is a dispute open", which is what the
    screen needs to decide whether to offer the control. A count of assessed
    candidates here would be an assessment fact travelling on a route whose
    whole purpose is that assessment facts are withheld.
    """

    model_config = ConfigDict(from_attributes=True)

    #: `live`, `pending_deletion` or `purged`, derived server-side.
    state: str
    closed_at: datetime | None = None
    purge_due_at: datetime | None = None
    purged_at: datetime | None = None
    dispute_open: bool = False
    #: Whole days, rounded up, and never zero while the window is open.
    days_remaining: int | None = None
    #: The server's own refusal sentence, so the screen renders it verbatim
    #: rather than writing a second one that can contradict the gate.
    message: str | None = None
    dispute_reason: str | None = None


#: The refusal a create call carrying `publish: true` gets. Server-authored so
#: the screen renders it verbatim.
PUBLISH_IS_SEPARATE_DETAIL = (
    "Publishing is a separate step. Save the draft, save the skills, "
    "then publish."
)
#: The refusal for a create call with no job description in it.
JD_REQUIRED_DETAIL = (
    "Write the job description before saving the job. Generate a draft or "
    "type one."
)


def jd_body_is_empty(document: str | None) -> bool:
    """Headings alone are not a job description. True when nothing but
    headings and whitespace is left. The one test shared by create and
    publish, so the two can never disagree about what "empty" means."""
    body = "\n".join(
        line for line in (document or "").splitlines()
        if not line.lstrip().startswith("#")
    )
    return not body.strip()


class JobCreateIn(JobFactsMixin, ExperienceBandMixin):
    """Create Job saves a DRAFT, always (Vivekium release).

    The job goes live only through `POST /jobs/{id}/publish`, which checks the
    JD and the saved skills. Two inputs are GONE: the free-text
    `level` (the experience band and the grade replaced it on 2026-07-28, and
    nothing reads it now) and the per-section `jd` (the document is the one
    canonical JD; the sections are derived from it).
    """

    title: str = Field(min_length=1, max_length=255)
    #: The department, by id (the picker) or by name (an "add department"
    #: typed on the form, resolved or created). `department_id` wins when both
    #: are sent; `services/departments.assign_job_department` is the one
    #: writer and refuses an id that is not this tenant's.
    department: str | None = Field(default=None, max_length=255)
    department_id: uuid.UUID | None = None
    requirement_period: str | None = Field(default=None, max_length=100)
    #: Who the role reports to, from the Create Job dropdown. The one JD fact
    #: the document does not carry as its own section, so it is stored into
    #: `jd_json.reporting_to` beside the sections derived from the document.
    reporting_to: str | None = Field(default=None, max_length=255)
    #: REQUIRED: the job level. Anything outside the five names is a 422.
    grade: JobLevel
    #: Optional: the four seats, each at most once.
    hiring_team: list[HiringTeamMember] = []
    #: The unified JD document, REQUIRED and never only headings. The
    #: per-section `jd_json` is derived from it by the handler.
    jd_markdown: str = Field(max_length=60000)
    #: Kept in the schema only to refuse `true` LOUDLY. During a rolling deploy
    #: an old Create Job screen still sends `publish: true`; silently saving a
    #: draft it believes it published would be the mislabel this release
    #: exists to remove, so it is a 422 naming the new flow.
    publish: bool = False
    # Optional at creation: omit them and the job snapshots the company
    # profile's values (spec §3.2). Supplying one here is a per-job override
    # from the very first save.
    about_company: str | None = Field(default=None, max_length=4000)
    work_life: str | None = Field(default=None, max_length=4000)
    benefits: str | None = Field(default=None, max_length=4000)
    #: The server-side draft this job was created from (Master Directive
    #: Part 3 Rule 3). When present, the job inherits the classification that
    #: was locked to the RAW AI-generated JD at generation time. This is an
    #: opaque reference — the classification itself never travels through the
    #: client (Rule 2).
    jd_draft_id: uuid.UUID | None = None
    #: The hiring facts HR states at Job Creation, for the Intelligence
    #: Dashboard. Optional: a missing one never blocks the draft.
    requisition: RequisitionIn | None = None

    @field_validator("publish")
    @classmethod
    def _publish_is_a_separate_step(cls, value: bool) -> bool:
        if value:
            raise ValueError(PUBLISH_IS_SEPARATE_DETAIL)
        return value

    @field_validator("jd_markdown")
    @classmethod
    def _jd_has_a_body(cls, value: str) -> str:
        if jd_body_is_empty(value):
            raise ValueError(JD_REQUIRED_DETAIL)
        return value

    @field_validator("hiring_team")
    @classmethod
    def _one_per_seat(cls, value: list[HiringTeamMember]) -> list[HiringTeamMember]:
        return _clean_hiring_team(value) or []


class JobOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str
    department: str | None
    department_id: uuid.UUID | None = None
    status: JobStatus
    requirement_period: str | None
    created_by: uuid.UUID | None
    ratified_at: datetime | None
    archived_at: datetime | None = None
    assessment_status: str | None = "ready_for_candidates"
    assessment_grade: str | None = None
    #: The experience band that replaced the free-text Level field.
    experience_min_years: int | None = None
    experience_max_years: int | None = None
    created_at: datetime

    #: The job level (Entry Level to CXO), read from the V-HINT settings. None
    #: for a job created before levels were asked at creation and never set.
    grade: str | None = Field(default=None, validation_alias=AliasChoices("job_level", "grade"))
    # Public application link (FR-3.4) — app.vivekium.com/apply/{job_uuid}. Populated by
    # the endpoint (not a DB column); None when the job isn't published.
    public_url: str | None = None
    #: The same absolute link under the name the 2026-07-28 spec asks for. Both
    #: are emitted (evolve additively) and are computed from one builder, so
    #: they cannot drift. This is the string the copy-link popup shows after
    #: publishing, ready to paste into LinkedIn or Naukri.
    public_application_url: str | None = None

    #: The unified, canonical, candidate-facing JD document (Markdown). Present
    #: on the list read too, because the job cards render an excerpt from it.
    jd_markdown: str | None = None

    # ── Fixed 30-day posting window (spec §2.1) ──────────────────────────────
    # The recruiter never supplies these. `posting_start_date` is stamped at
    # publish; the other two are database-generated and immutable.
    posting_start_date: datetime | None = None
    posting_end_date: datetime | None = None
    grace_period_end_date: datetime | None = None
    #: closed | scheduled | active | grace_period | expired. Computed at READ
    #: time — it depends on `now()`, so it cannot be a stored column and must
    #: never be cached (see services/job_posting). `closed` is the client's own
    #: early stop and outranks the other four.
    posting_status: str | None = None
    days_until_posting_ends: int | None = None
    days_until_grace_ends: int | None = None
    #: The one-line description shown on the recruiter's job page.
    posting_summary: str | None = None
    #: When the client closed this job because the requirement was met, and
    #: what they said about it. Team-facing only: no candidate surface renders
    #: either, because why a requisition closed is the client's business.
    closed_at: datetime | None = None
    closed_reason: str | None = None
    #: When the job was put on hold, None when it is not. A hold never stops
    #: the 30 days (build document section 9).
    held_at: datetime | None = None
    #: draft | active | on_hold | closed | over: where the job is in its 30
    #: days, computed at read time (`job_posting.validity`).
    validity_state: str | None = None
    #: The days-left line ("12 days left for this job"), shown verbatim. None
    #: for a draft.
    validity_sentence: str | None = None
    #: The earlier job this one was activated from after its 30 days ended.
    previous_job_id: uuid.UUID | None = None
    #: The stated requisition facts, on the create and detail answers only.
    #: None also when the reader may not see the job's pay and settings.
    requisition: dict | None = None

    # ── STEM / Non-STEM classification (Master Directive Part 3 §7) ─────────
    # Visible to the client on the job card and detail page, READ-ONLY (Rule
    # 5). Confidence and signals are Provider Portal material and are not
    # emitted here. `credit_cost_per_report` is the credits one V-HINT report
    # uses, fixed from the job level at publish (`credits.fix_job_credit_cost`).
    role_classification: str = "NON_STEM"
    credit_cost_per_report: float = 1.0

    @field_validator("role_classification", mode="before")
    @classmethod
    def _classification_never_null(cls, value: object) -> object:
        # An unflushed ORM instance (unit tests, in-memory drafts) has not had
        # its column default applied yet; Part 3 §11's deployment default is
        # the same answer.
        return value or "NON_STEM"

    @field_validator("credit_cost_per_report", mode="before")
    @classmethod
    def _cost_never_null(cls, value: object) -> object:
        return 1.0 if value is None else value


class JobDetailOut(JobOut):
    jd_json: dict
    #: For a job activated from an earlier one: whether it states exactly what
    #: the earlier job stated. True: the earlier reports can be compared with
    #: new ones. False: they can only be viewed. None: no earlier job.
    same_details_as_earlier: bool | None = None
    compensation_json: dict | None
    #: INTERNAL: the hiring team. Never on `PublicJobOut` or a candidate read.
    hiring_team: list[HiringTeamMember] = Field(
        default=[], validation_alias=AliasChoices("hiring_team_json", "hiring_team")
    )
    @field_validator("hiring_team", mode="before")
    @classmethod
    def _unflushed_team_is_empty(cls, value: object) -> object:
        # An unflushed ORM instance has not had the column default applied.
        return [] if value is None else value

    #: The facts from the V-HINT settings, filled by the endpoint.
    pay_min_inr: int | None = None
    pay_max_inr: int | None = None
    work_mode: str | None = None
    work_location: str | None = None

    # ── Company-narrative JD sections (spec §3.1) ────────────────────────────
    # Resolved by the endpoint: the job's own per-job override when it has one,
    # otherwise the live company profile. The client always receives text to
    # render and never has to know which layer it came from.
    about_company: str | None = None
    work_life: str | None = None
    benefits: str | None = None
    #: Which of the three the JOB overrides. The edit form uses this to show
    #: "inherited from company profile" vs "overridden for this job".
    overridden_sections: list[str] = []

    # ── Serialization mirrors (2026-07-25) ───────────────────────────────────
    # The frontend `Job` type reads `job.jd` / `job.compensation`; the canonical
    # columns are `jd_json` / `compensation_json`. Both names are emitted so the
    # established contract is preserved (CLAUDE.md: evolve additively). They are
    # computed from the canonical column and therefore can never drift.
    @computed_field  # type: ignore[prop-decorator]
    @property
    def jd(self) -> dict:
        return self.jd_json

    @computed_field  # type: ignore[prop-decorator]
    @property
    def compensation(self) -> dict | None:
        return self.compensation_json


class PublicJobOut(BaseModel):
    """The canonical PUBLIC (unauthenticated) read of a published job — only
    the fields safe to show on the open application page. No internal ATS
    fields (status, created_by, compensation, approvals) leak here."""
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str
    department: str | None
    jd_json: dict
    #: The canonical candidate-facing document. The public apply page renders
    #: this and falls back to the per-section `jd_json` only for jobs written
    #: before 2026-07-28.
    jd_markdown: str | None = None
    experience_min_years: int | None = None
    experience_max_years: int | None = None
    #: The job level (Entry Level to CXO).
    grade: str | None = Field(default=None, validation_alias=AliasChoices("job_level", "grade"))
    #: The facts row of the public JD, filled by the endpoint from the V-HINT
    #: settings (owner 2026-12-21: compensation and location on every JD).
    pay_min_inr: int | None = None
    pay_max_inr: int | None = None
    work_mode: str | None = None
    work_location: str | None = None
    company_name: str | None = None
    #: The company logo, relative to the API base (`company_logo.public_path`);
    #: None without one, and the page shows the company's initials instead.
    company_logo_url: str | None = None
    # The narrative sections are candidate-facing by design — they are the part
    # of the JD written FOR the applicant — so the public page gets them too,
    # resolved through the same override -> company-profile chain.
    about_company: str | None = None
    work_life: str | None = None
    benefits: str | None = None
    #: No skill tiers here. Must-have, nice-to-have and behavioural skills are
    #: the hiring team's own (W-56).
    created_at: datetime

    @computed_field  # type: ignore[prop-decorator]
    @property
    def jd(self) -> dict:
        """Mirror of jd_json — the public /apply page reads `jd`."""
        return self.jd_json


# ── AI JD generation (FR-3.3 Path A) ─────────────────────────────────────────

class JDGenerateIn(ExperienceBandMixin):
    """The Create Job brief (reworked 2026-07-28).

    Three changes the client asked for, all visible here:
      * `company_context` is GONE. The company narrative lives in the three
        snapshotted company sections, so asking for it twice was noise.
      * the old "requirements brief" box is now **Skills** (`skills`).
      * the free-text Level box became the experience band (from the mixin).
        `grade` is unchanged and is a separate, required dropdown.

    Every field here is PUBLIC (build document item 11, 2026-12-27): it may
    appear in the job description. The private brief box, which was folded
    into the skills and so copied into the public text, is gone; `duties` is
    the public duties the hiring team writes for the description.
    """

    title: str = Field(min_length=1, max_length=255)
    #: Free text or a list. This is the renamed "Skills" box on the form.
    skills: list[str] | str = []
    #: The main duties, public: they shape Responsibilities and the level suggestion.
    duties: str | None = Field(default=None, max_length=4000)
    department: str | None = Field(default=None, max_length=255)
    #: The job level. Kept separate from the experience band: the level
    #: drives the assessment, experience describes the candidate.
    grade: JobLevel | None = None
    #: Whatever the recruiter picked from the dropdown or typed under "Others".
    reporting_to: str | None = Field(default=None, max_length=255)
    #: Required on the Create JD form, unlike on JobCreateIn where a draft may
    #: legitimately not have them yet.
    experience_min_years: int = Field(ge=0, le=MAX_EXPERIENCE_YEARS)
    experience_max_years: int = Field(ge=0, le=MAX_EXPERIENCE_YEARS)

    def skill_list(self) -> list[str]:
        """`skills` as a de-duplicated list."""
        items = self.skills if isinstance(self.skills, list) else [self.skills]
        out: list[str] = []
        for item in items:
            text = str(item).strip()
            if text and text not in out:
                out.append(text)
        return out


class JDGenerateOut(BaseModel):
    """The AI draft, before any recruiter edit.

    `jd_markdown` is the canonical document; `jd` is the per-section projection
    parsed straight back out of it, ready to drop into `JobCreateIn.jd`.
    """

    jd_markdown: str
    jd: dict
    #: False when the provider chain was unavailable and the deterministic
    #: template was used, so the UI can tell the recruiter to rewrite it.
    generated_by_ai: bool = True

    # ── STEM / Non-STEM classification (Master Directive Part 3 §3 Step 3) ──
    # Classified server-side on the RAW draft the moment it was generated,
    # BEFORE the recruiter edits anything. `jd_draft_id` is what the Create
    # Job call passes back so the job inherits this exact result; the label
    # and cost are display-only (read-only badge, Part 3 §7.1).
    jd_draft_id: uuid.UUID | None = None
    role_classification: str = "NON_STEM"

    # ── Legacy mirrors (evolve additively) ───────────────────────────────────
    # Before 2026-07-28 this endpoint returned the JD section dict at the TOP
    # level and callers read `res.role` / `res.skills` directly. Those keys are
    # still emitted, computed from `jd`, so a client that has not been rebuilt
    # keeps working and the two can never disagree.
    @computed_field  # type: ignore[prop-decorator]
    @property
    def description(self) -> str | None:
        return self.jd.get("description")

    @computed_field  # type: ignore[prop-decorator]
    @property
    def role(self) -> str | None:
        return self.jd.get("role")

    @computed_field  # type: ignore[prop-decorator]
    @property
    def reporting_to(self) -> str | None:
        return self.jd.get("reporting_to")

    @computed_field  # type: ignore[prop-decorator]
    @property
    def responsibilities(self) -> list[str]:
        return self.jd.get("responsibilities") or []

    @computed_field  # type: ignore[prop-decorator]
    @property
    def accountabilities(self) -> list[str]:
        return self.jd.get("accountabilities") or []

    @computed_field  # type: ignore[prop-decorator]
    @property
    def education(self) -> str | None:
        return self.jd.get("education")

    @computed_field  # type: ignore[prop-decorator]
    @property
    def skills(self) -> list[str]:
        return self.jd.get("skills") or []

    @computed_field  # type: ignore[prop-decorator]
    @property
    def experience_years(self) -> int | None:
        return self.jd.get("experience_years")


class JDMarkdownIn(BaseModel):
    """An explicit save of the unified JD document.

    Allowed at any time, before or after publish: the client asked for an
    always-available Edit button, and a live JD with a typo in it should be
    fixable without unpublishing the role.
    """

    jd_markdown: str = Field(min_length=1, max_length=60000)

    @field_validator("jd_markdown")
    @classmethod
    def _not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("The job description cannot be empty.")
        return value


class ReportingToOptionsOut(BaseModel):
    """The reporting-to dropdown contents.

    Served from the API rather than hardcoded in the UI so the list is one
    thing in one place. `other_value` is the sentinel that reveals the free
    text box; the value finally stored is always a plain string.
    """

    options: list[str] = list(REPORTING_TO_OPTIONS)
    other_value: str = "Others"


# ── Upload Candidate Data Bank (2026-07-28) ──────────────────────────────────

class DatabankUploadResultOut(BaseModel):
    """The outcome of ONE file in a bulk upload.

    Every file gets a row, succeeded or not. Partial success is the normal
    case: one unreadable PDF must never cost the recruiter the other 24, so
    each file is committed on its own and its failure is reported rather than
    raised.
    """

    filename: str
    ok: bool
    #: Present on success.
    candidate_id: uuid.UUID | None = None
    profile_id: uuid.UUID | None = None
    link_id: uuid.UUID | None = None
    #: The identity the resume was filed under. False when no email could be
    #: read and a placeholder identity was generated, so the recruiter knows
    #: which rows need a human to fill in a real address.
    email: str | None = None
    identified: bool = True
    #: Present on failure. Plain language, no stack traces, no vendor names.
    error: str | None = None


class DatabankUploadOut(BaseModel):
    job_id: uuid.UUID
    received: int
    created: int
    failed: int
    results: list[DatabankUploadResultOut] = []


class DatabankReadingOut(BaseModel):
    """One uploaded resume being read: the block AI Matching shows. `activity`
    is None until the reading run has started."""

    profile_id: uuid.UUID
    activity: ActivityOut | None = None


class DatabankReadingsOut(BaseModel):
    readings: list[DatabankReadingOut] = []


# ── The databank invitation (workflow sections 12 and 13) ────────────────────

class DatabankInviteIn(BaseModel):
    """Which sourced candidates to invite to apply.

    Explicit link ids rather than "everybody sourced on this job". Mailing a
    batch nobody enumerated is how a recruiter contacts people they never
    looked at, which is the same argument the candidate table already makes for
    keeping tick-box selection per page.
    """

    link_ids: list[uuid.UUID] = Field(min_length=1, max_length=50)


class DatabankInviteResultOut(BaseModel):
    """One invitation attempt. A skip is reported, never swallowed."""

    link_id: uuid.UUID
    invited: bool
    candidate_name: str | None = None
    #: Why this one was skipped. Present exactly when `invited` is false.
    reason: str | None = None


class DatabankInviteOut(BaseModel):
    job_id: uuid.UUID
    requested: int
    invited: int
    skipped: int
    results: list[DatabankInviteResultOut] = []


class PublishJobOut(JobOut):
    """The publish response. Carries the link the copy popup shows."""

    #: Always populated here: publishing is what creates it.
    public_application_url: str = ""


class CompensationIn(BaseModel):
    compensation: dict

    @field_validator("compensation")
    @classmethod
    def _not_empty(cls, v: dict) -> dict:
        if not v:
            raise ValueError("compensation must not be empty")
        return v


class JobPatchIn(JobFactsMixin, ExperienceBandMixin):
    """PARTIAL edit of a job's METADATA (spec §3.1): every field optional.

    PATCH semantics, honestly implemented: a field that is ABSENT is left
    untouched. That distinction matters here because the three narrative
    sections are inheritable: sending `about_company: null` explicitly clears
    the per-job override so the job falls back to the company profile, which is
    a different intent from not mentioning the field at all. `model_fields_set`
    is what tells the two apart, so the endpoint reads that rather than testing
    for None.

    THE JOB DESCRIPTION IS NOT HERE (Vivekium release). It has ONE edit path,
    `PATCH /jobs/{id}/jd`, which takes the document. This route used to take
    the document AND the per-section `jd`, and `PUT /jobs/{id}/jd` a third
    shape that left the document stale; three writers of one text is the shape
    rule 5 forbids. `extra="forbid"` makes an old client sending `jd` or
    `level` a loud 422 rather than a silently ignored field.
    """

    model_config = ConfigDict(extra="forbid")

    title: str | None = Field(default=None, max_length=255)
    #: Either names the department (see JobCreateIn); sending either one
    #: re-points the job, and sending `department: null` without an id takes
    #: the job out of every department.
    department: str | None = Field(default=None, max_length=255)
    department_id: uuid.UUID | None = None
    requirement_period: str | None = Field(default=None, max_length=100)
    #: The job level. Written through the V-HINT settings (a locked job needs
    #: a reason, on the V-HINT panel). Refused with 409 once the skills are
    #: locked when it changes the derived assessment grade (D5).
    grade: JobLevel | None = None
    about_company: str | None = Field(default=None, max_length=4000)
    work_life: str | None = Field(default=None, max_length=4000)
    benefits: str | None = Field(default=None, max_length=4000)
    #: The whole team, replacing what was stored. `[]` clears it.
    hiring_team: list[HiringTeamMember] | None = None
    #: Only the requisition facts sent change; `change_reason` says why.
    requisition: RequisitionIn | None = None

    @field_validator("hiring_team")
    @classmethod
    def _one_per_seat(cls, value: list[HiringTeamMember] | None) -> list[HiringTeamMember] | None:
        return _clean_hiring_team(value)


# The inline candidate ranking table's row and page live in
# `schemas/ranking.py` (Vivekium release, Phase 2), where every field is
# declared and an undeclared one fails the request.


class ReviewProfileOut(BaseModel):
    """What POST /jobs/{id}/candidates/{link}/review answers.

    `charged` is false for a New Profile and for a re-open, so the UI can say
    "already reviewed" instead of implying a second deduction.
    """

    profile_age: str
    charged: bool
    subunits_charged: int
