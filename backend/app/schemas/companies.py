"""Client company schemas (API_CONTRACT.md `/companies`)."""
import uuid
from datetime import datetime

from typing import Literal

from pydantic import BaseModel, EmailStr, Field, field_validator, model_validator

from app.models.enums import APPROVAL_CHAIN


# ── Company Profile (spec §3.2 — the page formerly called Settings) ──────────
# The three narrative sections every new job snapshots. Read-only company
# identity travels alongside so the page can render without a second request.

_PROFILE_MAX = 4000


class CompanyProfileIn(BaseModel):
    """PATCH body. Every field optional — an ABSENT field is left untouched,
    an explicit null clears the section. `model_fields_set` distinguishes them
    (the endpoint reads that, not `is None`)."""
    about_company: str | None = Field(default=None, max_length=_PROFILE_MAX)
    work_life: str | None = Field(default=None, max_length=_PROFILE_MAX)
    benefits: str | None = Field(default=None, max_length=_PROFILE_MAX)


#: The company-size bands the profile form offers (owner 2026-12-21).
EMPLOYEE_BANDS: tuple[str, ...] = (
    "1 to 10",
    "11 to 50",
    "51 to 200",
    "201 to 500",
    "501 to 1,000",
    "1,001 to 5,000",
    "More than 5,000",
)
EmployeeBand = Literal[
    "1 to 10",
    "11 to 50",
    "51 to 200",
    "201 to 500",
    "501 to 1,000",
    "1,001 to 5,000",
    "More than 5,000",
]


def _clean_text(value: str | None) -> str | None:
    text = " ".join((value or "").split())
    return text or None


class CompanyFactsIn(BaseModel):
    """The facts the Company Profile form collects before "Research company".

    Saved on the tenant by POST /me/profile/research, then read by the
    research. Every field but the name may be blank.
    """
    company_name: str = Field(min_length=1, max_length=255)
    website: str | None = Field(default=None, max_length=255)
    headquarters: str | None = Field(default=None, max_length=200)
    industry: str | None = Field(default=None, max_length=100)
    branches: str | None = Field(default=None, max_length=1000)
    employee_band: EmployeeBand | None = None

    @field_validator("company_name", "headquarters", "industry", "branches")
    @classmethod
    def _strip(cls, value: str | None) -> str | None:
        return _clean_text(value)

    @field_validator("company_name")
    @classmethod
    def _named(cls, value: str | None) -> str:
        if not value:
            raise ValueError("Enter the company name.")
        return value

    @field_validator("website")
    @classmethod
    def _host(cls, value: str | None) -> str | None:
        """Stored as the bare host ("acme.in"); refused when it is not one."""
        from app.services.company_research import site_host

        if not _clean_text(value):
            return None
        host = site_host(value)
        if host is None:
            raise ValueError("Enter the website as a web address, for example acme.in.")
        return host


class CompanyProfileOut(BaseModel):
    """The Company Profile page's read model: the facts, the logo and the
    three narrative sections."""
    tenant_id: uuid.UUID
    company_name: str
    industry: str | None = None
    website: str | None = None
    headquarters: str | None = None
    branches: str | None = None
    employee_band: str | None = None
    #: Relative to the API base, versioned by content; None without a logo.
    logo_url: str | None = None
    about_company: str | None = None
    work_life: str | None = None
    benefits: str | None = None


# ── Per-user permission matrix (spec §7.1) ───────────────────────────────────

class StaffPermissionsIn(BaseModel):
    """The FULL set of capability pins for this person.

    Replaces the stored overlay rather than merging into it: omitting a
    capability returns it to the role default, which is what unticking a box on
    the permissions screen should mean.
    """
    overrides: dict[str, bool] = {}


class StaffPermissionsOut(BaseModel):
    """Effective permissions, plus enough provenance to render the UI honestly."""
    user_id: uuid.UUID
    role: str
    full_name: str | None = None
    email: str | None = None
    #: Every capability this person's ROLE can hold, so the screen renders a
    #: complete list without hardcoding one, and no switch that can never be on.
    all_capabilities: list[str]
    #: Granted by this person's ROLE, before any per-user pin.
    role_defaults: list[str]
    #: The explicit per-user pins. Sparse — absent means "follow the role".
    overrides: dict[str, bool]
    #: What actually applies: role defaults with the overlay on top.
    effective: list[str]
    #: The role's display name in the hierarchy (spec §29), so the screen names
    #: it the same way the org chart does.
    role_label: str | None = None
    #: What the CALLER may grant: exactly what the caller holds. A hierarchy
    #: whose managers can grant what they do not hold is a ladder, not a
    #: ceiling, so the screen must not offer a switch the server will refuse.
    grantable: list[str] = []


class StaffCreateIn(BaseModel):
    """POST /companies/me/staff (contract rev 2). `role` is a plain string so
    unknown/forbidden roles surface as an explicit 400 in the handler (the
    contract mandates 400, not a 422 validation error)."""
    email: EmailStr
    full_name: str = Field(min_length=1, max_length=255)
    phone: str | None = Field(default=None, max_length=20)
    role: str = Field(min_length=1, max_length=30)
    #: The company's own name for the seat ("Founder", "CFO"). Omitted or blank
    #: shows the role's name. It grants nothing (`role_hierarchy.clean_title`).
    role_title: str | None = Field(default=None, max_length=200)
    approval_level: str | None = None  # a JobStatus value if pre-assigned (HMs only)
    #: The one department a Functional Head belongs to (spec 11.2, 13.2):
    #: required for that role, refused for every other, and it must be one of
    #: THIS tenant's departments. Checked in the handler, where the role and
    #: the tenant are both known, and by the database CHECK behind it.
    department_id: uuid.UUID | None = None

    @model_validator(mode="after")
    def _valid_level(self) -> "StaffCreateIn":
        if self.approval_level is not None:
            valid = {s.value for s in APPROVAL_CHAIN}
            if self.approval_level not in valid:
                raise ValueError(f"approval_level must be one of {sorted(valid)}")
        return self


class StaffUpdateIn(BaseModel):
    full_name: str = Field(min_length=1, max_length=255)
    phone: str | None = Field(default=None, max_length=20)
    role: str = Field(min_length=1, max_length=30)
    #: The company's own name for the seat ("Founder", "CFO"). Omitted or blank
    #: shows the role's name. It grants nothing (`role_hierarchy.clean_title`).
    role_title: str | None = Field(default=None, max_length=200)
    approval_level: str | None = None
    #: As on create: required for a Functional Head, refused otherwise.
    department_id: uuid.UUID | None = None
    #: Who this person reports to. OMITTED leaves the line as it is; an explicit
    #: null clears it. Checked by `services/reporting_lines`.
    reports_to_id: uuid.UUID | None = None

    @model_validator(mode="after")
    def _valid_level(self) -> "StaffUpdateIn":
        if self.approval_level is not None:
            valid = {s.value for s in APPROVAL_CHAIN}
            if self.approval_level not in valid:
                raise ValueError(f"approval_level must be one of {sorted(valid)}")
        return self


class OrgChartNode(BaseModel):
    """One person on GET /companies/me/staff/org-chart, with their reports."""
    id: uuid.UUID
    name: str
    role: str
    role_label: str
    #: The title in words: the role, and the department where there is one.
    title: str
    reports: list["OrgChartNode"] = []


class StaffAuditEntry(BaseModel):
    """One staff change, as a server-written sentence."""
    id: uuid.UUID
    at: datetime
    action: str
    summary: str
    actor_name: str
    target_name: str | None = None


class StaffAuditPage(BaseModel):
    entries: list[StaffAuditEntry]
    has_more: bool


class StaffOut(BaseModel):
    """A team member row for /org/staff.

    The invite fields are the difference between a usable and a broken invite
    flow: `invite_link` is returned for a freshly minted invitation so an admin
    can copy it manually when email delivery is not configured, and
    `email_dispatch` states honestly whether the invite email could actually be
    delivered through SES.
    """
    id: uuid.UUID  # user id
    email: str
    full_name: str | None
    phone: str | None
    role: str
    #: The company's own name for the seat, or None when it uses the role's.
    role_title: str | None = None
    status: str
    approval_level: str | None = None  # hiring managers only
    #: A Functional Head's department, by id and by its display name.
    department_id: uuid.UUID | None = None
    department_name: str | None = None
    reports_to_id: uuid.UUID | None = None
    #: Whether THE CALLER may edit, re-invite, deactivate or re-permission
    #: this person: they hold `manage_staff` and this person sits beneath
    #: them (`role_hierarchy.can_manage`). A view-only reader (a CEO or MD
    #: holding `view_staff`) sees every row with this false, so the screen
    #: renders no control the server would refuse.
    can_manage: bool = False
    created_at: datetime | None = None
    # Invite lifecycle — pending | accepted | revoked | expired | None (no invite)
    invite_status: str | None = None
    invite_sent_at: datetime | None = None
    invite_expires_at: datetime | None = None
    # Raw single-use link. Only ever populated on the response to the request
    # that MINTED the token (create / resend) — never on plain list reads,
    # because the token is stored hashed and cannot be recovered.
    invite_link: str | None = None
    # "queued" | "not_configured" — set on create/resend only.
    email_dispatch: str | None = None


class PublicInviteOut(BaseModel):
    """GET /companies/invites/{token} — unauthenticated view shown on /join.
    Deliberately minimal: enough to explain the invitation, nothing more."""
    email: str
    full_name: str | None
    role: str
    role_title: str | None = None
    company_name: str
    invited_by_name: str | None
    expires_at: datetime
    status: str  # always "pending" here; other states return 410


class InviteAcceptOut(BaseModel):
    accepted: bool
    role: str
    company_name: str


class CompanyProfileResearchStartOut(BaseModel):
    """The research was dispatched; poll `GET /me/profile/research/{task_id}`."""
    task_id: str
    profile: CompanyProfileOut


class CompanyProfileResearchOut(BaseModel):
    """A researched DRAFT of the three profile sections (spec §30).

    Deliberately not the same shape as `CompanyProfileIn`: this is a proposal,
    not a submission. A client applies it by sending the sections it keeps to
    PATCH /companies/me/profile, which is the explicit human step the client
    asked for.
    """

    about_company: str = ""
    work_life: str = ""
    benefits: str = ""
    #: Section name -> a key in `generation_sufficiency.EMPTY_STATE_COPY`, for
    #: each section the sufficiency gate refused. A KEY, never a sentence:
    #: the whole point of the gate is that the model never gets to narrate
    #: its own uncertainty into a public page, and shipping a sentence here
    #: would reopen that by a different door. Empty when every section had
    #: enough material, so an older client simply sees nothing new.
    empty_state_keys: dict[str, str] = {}
    #: Section name -> the catalogue sentence for that key, said beside the
    #: field: the research found too little to write it.
    section_messages: dict[str, str] = {}
    #: The pages the sections were written from, so a recruiter can check them.
    #: Never a social-media host: `company_research.is_allowed_source` refuses
    #: Facebook, X, Reddit and Instagram on the URL rather than only in the
    #: search query.
    sources: list[str] = []
    #: True when nothing usable could be retrieved or drafted. The screen shows
    #: `message` instead of an empty form that looks like a finished draft.
    degraded: bool = False
    message: str | None = None
    #: pending | ready | failed. A pending poll carries no sections.
    status: Literal["pending", "ready", "failed"] = "ready"


class DepartmentOut(BaseModel):
    """One of the tenant's departments (the leadership release, spec 13)."""

    id: uuid.UUID
    name: str
    is_active: bool


class DepartmentCreateIn(BaseModel):
    """POST /companies/departments, PUT /companies/departments/{id}. The name is trimmed and matched case-
    insensitively (`services/departments.normalize`), so creating a name that
    exists answers the existing department rather than a second one."""

    name: str = Field(min_length=1, max_length=255)
