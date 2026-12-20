"""Client company endpoints (FR-2.x / contract rev 2): company profile, staff
management (every Company Workspace role beneath the Company Owner), invitations,
approval-level configuration, and per-tenant email templates. The whole staff
hierarchy belongs to the Company Workspace — staff creation moved here from
the Owner console (Readypick.docx §2).

STAFF HIERARCHY (docs/ROLES.md): who may manage whom is decided by rank in
`services/role_hierarchy`, reporting lines live in `services/reporting_lines`,
and gating stays `require_capability`.

INVITE LIFECYCLE — there is no password anywhere (claude.md rule 2):
  create staff row (status=invited)
    -> mint a single-use, 7-day, SHA-256-hashed token
    -> dispatch `pickready.send_email` (never inline — rule 4) with a
       /join?invite=<token> link, and ALSO return the link so an admin can
       copy it
    -> invitee opens /join, signs in with Firebase (Google / email+password)
    -> /auth/firebase/session links the Firebase uid to this row BY EMAIL and
       flips invited -> active
    -> /companies/invites/{token}/accept burns the token (single use).
"""
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Form, HTTPException, Query, status
from fastapi.responses import Response
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import (
    CurrentUser,
    get_current_user,
    get_public_db,
    get_tenant_db,
    require_capability,
    require_organisation_wide,
)
from app.core import cache
from app.core.config import get_settings
from app.models.company import Company, EmailTemplate, HiringManager
from app.models.compliance import (
    DOCUMENT_GROUPS,
    DOCUMENT_LABELS,
    DOCUMENT_TYPES,
    ComplianceDocument,
)
from app.models.enums import Role, UserStatus
from app.models.invite import (
    INVITE_ACCEPTED,
    INVITE_PENDING,
    StaffInvite,
    build_invite_link,
    generate_invite_token,
    hash_invite_token,
    invite_expiry,
    invite_state,
)
from app.models.tenant import Tenant
from app.models.department import CompanyDepartment
from app.models.user import User
from app.schemas.companies import (
    CompanyFactsIn,
    CompanyProfileResearchOut,
    CompanyProfileResearchStartOut,
    CompanyProfileIn,
    CompanyProfileOut,
    InviteAcceptOut,
    PublicInviteOut,
    OrgChartNode,
    StaffAuditPage,
    StaffCreateIn,
    StaffPermissionsIn,
    StaffPermissionsOut,
    StaffUpdateIn,
    StaffOut,
    DepartmentCreateIn,
    DepartmentOut,
)
# The compliance slot shapes are shared with api/provider.py on purpose: the
# HR Head who files a document and the owner who reads it must be looking at
# the same six-slot structure, and one schema is how that stays true.
from app.schemas.provider import (
    ComplianceDocumentOut,
    ComplianceDocumentSlot,
    document_slots,
)
from app.services import auth_sessions
from app.services import capabilities as caps
from app.services import company_logo
from app.services import department_access
from app.services import departments
from app.services import direct_uploads, document_storage
from app.services import locks
from app.services import rbac
from app.services import reporting_lines
from app.services import staff_audit
from app.services import role_hierarchy
from app.services import tenant_cache
from app.services.audit import audit
from app.services.owner import OwnerRoleViolation, ensure_owner_invariant
from app.workers import status as run_status
from app.workers.dispatch import dispatch_after_commit
from app.workers.tasks_company import RESEARCH_TASK

# The invitation's password setup (auth hardening, 2026-09-29).
import logging

from sqlalchemy.exc import IntegrityError
from starlette.concurrency import run_in_threadpool

from app.core.db import get_identity_session
from app.core.security import audience_for_role
from app.schemas.auth import InviteSetupPasswordIn, SessionOut
from app.services import firebase_auth, password_policy, staff_invites
from app.services.audit import AUTH_LOGIN_SUCCEEDED, record_auth_event
from app.services.rate_limit import rate_limit

logger = logging.getLogger(__name__)

router = APIRouter()

MAX_HIRING_MANAGERS = 5  # FR-2.2

# Roles creatable via POST /companies/me/staff. `client` (the customer's Super
# Admin), super_admin and candidate are explicitly NOT creatable here: the
# Super Admin seat is minted at onboarding by the Provider, and a portal that
# could mint another one would let a Recruitment Manager promote themselves past
# every rule in `services/role_hierarchy`.
STAFF_ROLES: frozenset[Role] = role_hierarchy.MANAGEABLE_ROLES

#: Everyone in a Company Workspace: the staff roles and the Company Owner.
COMPANY_ROLES: frozenset[Role] = STAFF_ROLES | {Role.client}

#: A company has exactly one active Company Owner (RBAC 7.1, and the partial
#: unique index behind it), so the owner's own seat is always the last one.
LAST_OWNER_DETAIL = (
    "A company must always have an active Company Owner. Transfer ownership to "
    "someone else first."
)


# ── Pure staff rules (DB-free, unit-testable) ────────────────────────────────

def validate_staff_role(role: str) -> Role:
    """One of the manageable staff roles. Raises ValueError (mapped to 400) for
    anything else, including client, super_admin, and candidate."""
    try:
        parsed = Role(role)
    except ValueError as exc:
        raise ValueError(f"unknown role: {role!r}") from exc
    if parsed not in STAFF_ROLES:
        raise ValueError(
            f"role must be one of {sorted(r.value for r in STAFF_ROLES)}"
        )
    return parsed


def ensure_can_manage(actor_role: Role | str | None, target_role: Role) -> None:
    """Refuse a staff action against a peer or a superior (spec §29).

    STRICTLY above, and the strictness is the point: two Recruiters editing each
    other would make the hierarchy meaningless, because everyone at a level would
    hold everyone else's permissions.

    Raised as 403 rather than 404. The actor can see this person on their own
    team screen, so pretending the row does not exist would be a lie they can
    immediately disprove.
    """
    if not role_hierarchy.can_manage(actor_role, target_role):
        raise HTTPException(
            status_code=403,
            detail=(
                "You can only manage team members below you. A "
                f"{role_hierarchy.ROLE_LABELS.get(target_role, target_role.value)} "
                "is not below your own role."
            ),
        )


def ensure_can_edit(user: CurrentUser, member: User) -> None:
    """`ensure_can_manage`, and the plain reason when the owner would remove the
    last Company Owner: themselves."""
    if member.role == Role.client and member.id == user.user_id:
        raise HTTPException(status_code=409, detail=LAST_OWNER_DETAIL)
    ensure_can_manage(user.role, member.role)


def hiring_manager_cap_reached(
    active_hiring_managers: int, max_hiring_managers: int = MAX_HIRING_MANAGERS
) -> bool:
    """FR-2.2: at most 5 ACTIVE (i.e. not disabled) Hiring Managers per
    tenant. HR Managers / Recruiters are uncapped (contract rev 2)."""
    return active_hiring_managers >= max_hiring_managers


async def _get_company(session: AsyncSession, user: CurrentUser) -> Company | None:
    # Explicit tenant filter is defense in depth; RLS is the boundary.
    return (
        await session.execute(select(Company).where(Company.tenant_id == user.tenant_id))
    ).scalars().first()


# ── Company Profile (spec §3.2 — the page formerly called Settings) ──────────

async def _company_profile_out(
    session: AsyncSession, tenant_id: uuid.UUID, company: Company | None
) -> CompanyProfileOut:
    tenant = await session.get(Tenant, tenant_id)
    return CompanyProfileOut(
        tenant_id=tenant_id,
        company_name=tenant.name if tenant else "Vivekium",
        industry=tenant.industry if tenant else None,
        website=(tenant.research_website or tenant.website_domain) if tenant else None,
        headquarters=tenant.headquarters if tenant else None,
        branches=tenant.branches if tenant else None,
        employee_band=tenant.employee_band if tenant else None,
        logo_url=company_logo.public_path(tenant_id, tenant.logo_sha256 if tenant else None),
        about_company=company.about_company if company else None,
        work_life=company.work_life if company else None,
        # `benefits_text` is the Company Profile field. The retired legacy
        # column remains only as preserved historical data.
        benefits=company.benefits_text if company else None,
    )


async def _profile_changed(tenant_id: uuid.UUID) -> None:
    """Drop the cached profile; the public job page picks the change up when
    its own ten-minute entry expires."""
    await tenant_cache.delete(cache.key("company_profile", tenant_id))


@router.get("/me/profile", response_model=CompanyProfileOut)
async def get_company_profile(
    user: CurrentUser = Depends(get_current_user),
    session: AsyncSession = Depends(get_tenant_db),
) -> CompanyProfileOut:
    """The company's facts, logo and About / Work Life / Benefits sections.

    Readable by any signed-in org user: these are the sections that appear on
    the public JD, so there is nothing here a colleague should not see. EDITING
    is gated separately (see the routes below).

    Never 404s: a tenant that has not authored a profile yet gets empty
    sections rather than an error, so the page opens straight into the form.
    """
    cache_key = cache.key("company_profile", user.tenant_id)
    cached = await tenant_cache.get_json(cache_key)
    if cached is not None:
        return CompanyProfileOut.model_validate(cached)
    company = await _get_company(session, user)
    output = await _company_profile_out(session, user.tenant_id, company)
    await tenant_cache.set_json(cache_key, output.model_dump(mode="json"), ttl=120)
    return output


async def _save_facts(
    session: AsyncSession, user: CurrentUser, body: CompanyFactsIn
) -> Tenant:
    tenant = await session.get(Tenant, user.tenant_id)
    if tenant is None:
        raise HTTPException(status_code=404, detail="No company for this account")
    # The tenant name is NOT changed here: it signs candidate emails and the
    # public employer page, so renaming stays a Provider action. The form shows
    # it read-only; whatever the request carries is ignored.
    # NOT website_domain: that column is Provider-controlled and the mailbox
    # domain allowlist trusts it (mailbox/service.py). A self-typed research
    # website must never widen which addresses a tenant may connect.
    tenant.research_website = body.website
    tenant.headquarters = body.headquarters
    tenant.industry = body.industry
    tenant.branches = body.branches
    tenant.employee_band = body.employee_band
    await session.flush()
    await _profile_changed(user.tenant_id)
    await audit(
        session,
        tenant_id=user.tenant_id,
        actor_user_id=user.user_id,
        action="company_facts_updated",
        target_type="tenant",
        target_id=user.tenant_id,
        metadata={"fields": sorted(body.model_dump(exclude_none=True))},
    )
    return tenant


@router.put("/me/profile/facts", response_model=CompanyProfileOut)
async def update_company_facts(
    body: CompanyFactsIn,
    user: CurrentUser = Depends(require_capability(caps.EDIT_COMPANY_PROFILE)),
    session: AsyncSession = Depends(get_tenant_db),
) -> CompanyProfileOut:
    """Save the company facts (name, website, headquarters, industry,
    branches, size) without researching."""
    await _save_facts(session, user, body)
    return await _company_profile_out(session, user.tenant_id, await _get_company(session, user))


@router.post(
    "/me/profile/research",
    response_model=CompanyProfileResearchStartOut,
    status_code=status.HTTP_202_ACCEPTED,
)
async def research_company_profile(
    body: CompanyFactsIn,
    user: CurrentUser = Depends(require_capability(caps.EDIT_COMPANY_PROFILE)),
    session: AsyncSession = Depends(get_tenant_db),
) -> CompanyProfileResearchStartOut:
    """Save the facts, then dispatch the research. Answers a task id to poll.

    The draft is never saved by the research: applying it is the PATCH below,
    made deliberately by a person who has read it.

    DISPATCHED, NOT IN THE REQUEST (rule 4). The research reads a dozen
    searches and the company's own pages, then writes in up to three attempts;
    that can run for minutes, past the load balancer's 65-second idle timeout.
    """
    await _save_facts(session, user, body)
    handle = dispatch_after_commit(
        session, RESEARCH_TASK, args=[str(user.user_id), str(user.tenant_id)]
    )
    return CompanyProfileResearchStartOut(
        task_id=handle.id,
        profile=await _company_profile_out(
            session, user.tenant_id, await _get_company(session, user)
        ),
    )


@router.get("/me/profile/research/{task_id}", response_model=CompanyProfileResearchOut)
async def read_company_research(
    task_id: str,
    user: CurrentUser = Depends(require_capability(caps.EDIT_COMPANY_PROFILE)),
) -> CompanyProfileResearchOut:
    """The research draft, once written, to the person who asked for it.

    A record written for anybody else reads exactly like one that does not
    exist (a 404): telling a caller another company's draft exists is the leak.
    """
    record = await run_status.read(task_id)
    if record.state == run_status.STATE_FAILURE:
        return CompanyProfileResearchOut(
            status="failed",
            degraded=True,
            message="The research could not finish just now. Run it again, or write the sections yourself.",
        )
    if record.state != run_status.STATE_SUCCESS:
        return CompanyProfileResearchOut(status="pending")
    payload = record.payload
    if str(payload.get("owner_user_id")) != str(user.user_id) or str(
        payload.get("tenant_id")
    ) != str(user.tenant_id):
        raise HTTPException(status_code=404, detail="Research not found")
    return CompanyProfileResearchOut.model_validate(
        {key: value for key, value in payload.items() if key in CompanyProfileResearchOut.model_fields}
        | {"status": "ready"}
    )


@router.patch("/me/profile", response_model=CompanyProfileOut)
async def update_company_profile(
    body: CompanyProfileIn,
    user: CurrentUser = Depends(require_capability(caps.EDIT_COMPANY_PROFILE)),
    session: AsyncSession = Depends(get_tenant_db),
) -> CompanyProfileOut:
    """Edit the company-wide profile sections.

    PATCH semantics: a field the caller did not send is left untouched; an
    explicit null clears it. `model_fields_set` is what separates the two — a
    plain `is None` test would silently wipe the other two sections every time
    someone edited one of them.

    Editing here affects FUTURE jobs only. Jobs already created keep the
    snapshot they were seeded with, and any per-job override they carry (spec
    §3.2) — a company rewriting its benefits blurb must not silently rewrite
    the JD of a role candidates are already applying to.
    """
    company = await _get_company(session, user)
    if company is None:
        company = Company(tenant_id=user.tenant_id)
        session.add(company)

    sent = body.model_fields_set
    if "about_company" in sent:
        company.about_company = body.about_company
    if "work_life" in sent:
        company.work_life = body.work_life
    if "benefits" in sent:
        company.benefits_text = body.benefits
    await session.flush()
    await _profile_changed(user.tenant_id)
    await audit(
        session,
        tenant_id=user.tenant_id,
        actor_user_id=user.user_id,
        action="company_profile_updated",
        target_type="company",
        target_id=company.id,
        metadata={"sections": sorted(sent)},
    )
    return await _company_profile_out(session, user.tenant_id, company)


@router.post("/me/profile/logo", response_model=CompanyProfileOut)
async def upload_company_logo(
    upload_id: uuid.UUID = Form(..., description=f"A checked company-logo upload: {company_logo.UPLOAD_HINT}"),
    user: CurrentUser = Depends(require_capability(caps.EDIT_COMPANY_PROFILE)),
    session: AsyncSession = Depends(get_tenant_db),
) -> CompanyProfileOut:
    """Set (or replace) the company logo shown on the public job page."""
    stored = await direct_uploads.claim(upload_id, kind="company-logo", user=user)
    tenant = await session.get(Tenant, user.tenant_id)
    if tenant is None:
        raise HTTPException(status_code=404, detail="No company for this account")
    tenant.logo_key = stored.key
    tenant.logo_mime_type = stored.mime_type
    tenant.logo_sha256 = stored.sha256
    await session.flush()
    await _profile_changed(user.tenant_id)
    await audit(
        session, tenant_id=user.tenant_id, actor_user_id=user.user_id,
        action="company_logo_updated", target_type="tenant", target_id=user.tenant_id,
        metadata={"mime_type": stored.mime_type, "size_bytes": stored.size_bytes},
    )
    return await _company_profile_out(session, user.tenant_id, await _get_company(session, user))


@router.delete("/me/profile/logo", response_model=CompanyProfileOut)
async def remove_company_logo(
    user: CurrentUser = Depends(require_capability(caps.EDIT_COMPANY_PROFILE)),
    session: AsyncSession = Depends(get_tenant_db),
) -> CompanyProfileOut:
    """Remove the logo; the public page shows the company's initials again.

    The stored object is left in place, as compliance removal leaves its own:
    the row no longer points at it, so nothing serves it.
    """
    tenant = await session.get(Tenant, user.tenant_id)
    if tenant is None:
        raise HTTPException(status_code=404, detail="No company for this account")
    tenant.logo_key = tenant.logo_mime_type = tenant.logo_sha256 = None
    await session.flush()
    await _profile_changed(user.tenant_id)
    await audit(
        session, tenant_id=user.tenant_id, actor_user_id=user.user_id,
        action="company_logo_removed", target_type="tenant", target_id=user.tenant_id,
    )
    return await _company_profile_out(session, user.tenant_id, await _get_company(session, user))


@router.get("/logos/{tenant_id}")
async def read_company_logo(
    tenant_id: uuid.UUID,
    session: AsyncSession = Depends(get_public_db),
) -> Response:
    """A company's logo, public: it is printed on the public job page.

    Filtered by the exact tenant id, and only the logo columns are read. An SVG
    is served sandboxed (see `services/company_logo`), and the URL carries the
    content hash, so the response may be cached for a year.
    """
    row = (
        await session.execute(
            select(Tenant.logo_key, Tenant.logo_mime_type).where(
                Tenant.id == tenant_id, Tenant.deleted_at.is_(None)
            )
        )
    ).first()
    if row is None or not row.logo_key:
        raise HTTPException(status_code=404, detail="No logo")
    content = await document_storage.fetch_document_bytes(row.logo_key)
    return Response(
        content=content,
        media_type=row.logo_mime_type or "application/octet-stream",
        headers={
            "Cache-Control": "public, max-age=31536000, immutable",
            "X-Content-Type-Options": "nosniff",
            "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'; sandbox",
        },
    )


#: One definition, in the module that owns the hierarchy, so a label and a
#: rank can never disagree about what a role is called.
ROLE_LABELS: dict[Role, str] = role_hierarchy.ROLE_LABELS


def _staff_out(
    u: User,
    approval_level: str | None = None,
    invite: StaffInvite | None = None,
    *,
    invite_link: str | None = None,
    email_dispatch: str | None = None,
    department_name: str | None = None,
    can_manage: bool = False,
) -> StaffOut:
    return StaffOut(
        id=u.id, email=u.email or "", full_name=u.full_name, phone=u.phone,
        role=u.role.value, role_title=u.role_title, status=u.status.value, approval_level=approval_level,
        department_id=u.department_id, department_name=department_name,
        reports_to_id=u.reports_to_id,
        can_manage=can_manage,
        created_at=u.created_at,
        invite_status=(
            invite_state(
                accepted_at=invite.accepted_at,
                revoked_at=invite.revoked_at,
                expires_at=invite.expires_at,
            )
            if invite is not None
            else None
        ),
        invite_sent_at=invite.created_at if invite is not None else None,
        invite_expires_at=invite.expires_at if invite is not None else None,
        invite_link=invite_link,
        email_dispatch=email_dispatch,
    )


# ── Invitations ──────────────────────────────────────────────────────────────

#: What the response says of the invite email: it is always a dispatched SES
#: task (rule 4, register I-20), so there is no "not configured" state.
EMAIL_DISPATCH_QUEUED = "queued"


async def _latest_invites(
    session: AsyncSession, tenant_id: uuid.UUID
) -> dict[uuid.UUID, StaffInvite]:
    """Newest invite per staff user for this tenant (oldest-first scan means
    the last write wins, i.e. the newest row survives)."""
    rows = (
        await session.execute(
            select(StaffInvite)
            .where(StaffInvite.tenant_id == tenant_id)
            .order_by(StaffInvite.created_at)
        )
    ).scalars().all()
    return {row.user_id: row for row in rows}


async def _ensure_invite_template(session: AsyncSession, tenant_id: uuid.UUID) -> None:
    """Seed a minimal, tenant-EDITABLE `staff_invite` template on first use.

    # ASSUMPTION: services/email_render.DEFAULT_TEMPLATES has no built-in
    # `staff_invite` entry, so rendering would raise inside the worker and the
    # invite email would never send. PRD §5 forbids *shipping fixed copy*, not
    # having a starting point. This writes a bare v1 row and does nothing if
    # one exists. (The company template editor that could change it was
    # deleted in the Vivekium release, PLAN-p7 WP-B6: no screen called it.)
    """
    existing = (
        await session.execute(
            select(EmailTemplate.id).where(
                EmailTemplate.tenant_id == tenant_id,
                EmailTemplate.name == "staff_invite",
            ).limit(1)
        )
    ).first()
    if existing is not None:
        return
    session.add(
        EmailTemplate(
            tenant_id=tenant_id,
            name="staff_invite",
            subject="You've been invited to {{company_name}} on Vivekium",
            body=(
                "Hi {{full_name}},\n\n"
                "{{invited_by}} has invited you to join {{company_name}} on "
                "Vivekium as a {{role_label}}.\n\n"
                "Accept your invitation here:\n\n{{invite_link}}\n\n"
                "You'll sign in with Google or with an email and password, "
                "Vivekium never asks you to set a separate password.\n\n"
                "This link expires on {{expires_on}}.\n\n"
                ", The {{company_name}} team"
            ),
            version=1,
            is_active=True,
        )
    )
    await session.flush()


async def _issue_invite(
    session: AsyncSession,
    actor: CurrentUser,
    staff_user: User,
    company_name: str,
    invited_by_name: str | None,
) -> tuple[StaffInvite, str, str]:
    """Revoke any live invite for this user, mint a fresh single-use token and
    enqueue the invite email. Returns (invite, raw_link, email_dispatch)."""
    now = datetime.now(timezone.utc)
    live = (
        await session.execute(
            select(StaffInvite).where(
                StaffInvite.tenant_id == actor.tenant_id,
                StaffInvite.user_id == staff_user.id,
                StaffInvite.accepted_at.is_(None),
                StaffInvite.revoked_at.is_(None),
            )
        )
    ).scalars().all()
    for previous in live:
        previous.revoked_at = now  # at most ONE pending invite per user

    token = generate_invite_token()
    invite = StaffInvite(
        tenant_id=actor.tenant_id,
        user_id=staff_user.id,
        email=staff_user.email or "",
        role=staff_user.role.value,
        token_hash=hash_invite_token(token),
        invited_by=actor.user_id,
        expires_at=invite_expiry(now),
    )
    session.add(invite)
    await session.flush()

    link = build_invite_link(get_settings().frontend_url, token)
    await _ensure_invite_template(session, actor.tenant_id)
    # Rule 4: delivery is ALWAYS a dispatched task, never inline in the handler.
    # After the COMMIT: the link carries a token whose hash is written above,
    # and an invitation mailed for a rolled-back invite would open onto
    # nothing. A lost invoke is logged at ERROR; Resend invite issues a new one.
    dispatch_after_commit(
        session,
        "pickready.send_email",
        args=[
            str(actor.tenant_id),
            staff_user.email,
            "staff_invite",
            {
                "full_name": staff_user.full_name or staff_user.email or "there",
                "role": staff_user.role.value,
                "role_label": role_hierarchy.title_of(staff_user),
                "company_name": company_name,
                "invited_by": invited_by_name or "Your team",
                "invite_link": link,
                "expires_on": invite.expires_at.strftime("%d %b %Y"),
            },
        ],
    )
    return invite, link, EMAIL_DISPATCH_QUEUED


async def _tenant_name(session: AsyncSession, tenant_id: uuid.UUID | None) -> str:
    if tenant_id is None:
        return "Vivekium"
    tenant = await session.get(Tenant, tenant_id)
    return tenant.name if tenant is not None else "Vivekium"


#: The two refusals a department choice can earn, each a sentence the invite
#: form shows as written.
DEPARTMENT_REQUIRED_DETAIL = "A department head belongs to one department. Choose it."
DEPARTMENT_NOT_APPLICABLE_DETAIL = (
    "Only a department head belongs to a department. Leave the department empty "
    "for this role."
)


async def _department_for_role(
    session: AsyncSession,
    tenant_id: uuid.UUID,
    role: Role,
    department_id: uuid.UUID | None,
    *,
    held: uuid.UUID | None = None,
) -> CompanyDepartment | None:
    """The department a staff seat carries (spec 11.2, 13.2), checked here and
    again by the database CHECK behind it: required for a department-scoped
    role (`role_hierarchy.DEPARTMENT_SCOPED_ROLES`), refused for every other,
    and only ever one of THIS tenant's departments."""
    if role in role_hierarchy.DEPARTMENT_SCOPED_ROLES:
        if department_id is None:
            raise HTTPException(status_code=422, detail=DEPARTMENT_REQUIRED_DETAIL)
        return await departments.require_department(
            session, tenant_id, department_id, held=held
        )
    if department_id is not None:
        raise HTTPException(status_code=422, detail=DEPARTMENT_NOT_APPLICABLE_DETAIL)
    return None


def _role_title(role: Role, title: str | None) -> str | None:
    try:
        return role_hierarchy.clean_title(role, title)
    except role_hierarchy.TitleRefused as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


async def _department_name(session: AsyncSession, staff_user: User) -> str | None:
    if staff_user.department_id is None:
        return None
    department = await session.get(CompanyDepartment, staff_user.department_id)
    return department.name if department is not None else None


async def _load_staff(
    session: AsyncSession,
    user: CurrentUser,
    user_id: uuid.UUID,
    roles: frozenset[Role] = STAFF_ROLES,
) -> User:
    staff_user = (
        await session.execute(
            select(User).where(
                User.id == user_id,
                User.tenant_id == user.tenant_id,  # defense in depth; RLS is the boundary
                User.role.in_(roles),
            )
        )
    ).scalars().first()
    if staff_user is None:
        raise HTTPException(status_code=404, detail="Team member not found")
    return staff_user


@router.get("/me/staff", response_model=list[StaffOut])
async def list_staff(
    user: CurrentUser = Depends(require_organisation_wide(caps.VIEW_STAFF)),
    session: AsyncSession = Depends(get_tenant_db),
) -> list[StaffOut]:
    """The team, as the caller may see it.

    A caller who MANAGES staff sees the people beneath them, as before, each
    row marked `can_manage`. A caller who only VIEWS staff (a CEO or MD,
    spec 12 and 26) sees the whole team read-only: the view-only reader
    manages nobody, so there is no subset of the hierarchy that is "theirs"
    and filtering it by rank would show them nothing. The team is company-wide,
    so a department-scoped account is refused (`require_organisation_wide`).
    """
    manages = await rbac.has_capability(
        session, user.tenant_id, user.role, caps.MANAGE_STAFF, user.user_id
    )
    if manages:
        visible_roles = role_hierarchy.subordinate_roles(user.role)
    else:
        visible_roles = sorted(STAFF_ROLES, key=lambda r: r.value)
    if not visible_roles:
        return []
    rows = (
        await session.execute(
            select(User, HiringManager.approval_level)
            .outerjoin(
                HiringManager,
                (HiringManager.user_id == User.id)
                & (HiringManager.tenant_id == User.tenant_id),
            )
            .where(User.tenant_id == user.tenant_id, User.role.in_(visible_roles))
            .order_by(User.created_at)
        )
    ).all()
    invites = await _latest_invites(session, user.tenant_id)
    names = {
        d.id: d.name
        for d in await departments.list_departments(
            session, user.tenant_id, include_inactive=True
        )
    }
    return [
        _staff_out(
            u,
            level,
            invites.get(u.id),
            department_name=names.get(u.department_id),
            can_manage=manages and role_hierarchy.can_manage(user.role, u.role),
        )
        for u, level in rows
    ]


@router.post("/me/staff", response_model=StaffOut, status_code=status.HTTP_201_CREATED)
async def create_staff(
    body: StaffCreateIn,
    user: CurrentUser = Depends(require_capability(caps.MANAGE_STAFF)),
    session: AsyncSession = Depends(get_tenant_db),
) -> StaffOut:
    try:
        role = validate_staff_role(body.role)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    # Defensive owner invariant (contract rev 2) — validate_staff_role already
    # excludes super_admin; this keeps the guarantee if STAFF_ROLES ever grows.
    try:
        ensure_owner_invariant(role, str(body.email))
    except OwnerRoleViolation as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    # Spec §29: a person may only create a role BELOW their own.
    ensure_can_manage(user.role, role)
    department = await _department_for_role(
        session, user.tenant_id, role, body.department_id
    )
    role_title = _role_title(role, body.role_title)

    if role == Role.hiring_manager:
        # FR-2.2: server-side cap on ACTIVE (not disabled) Hiring Managers.
        active_hms = (
            await session.execute(
                select(func.count()).select_from(User).where(
                    User.tenant_id == user.tenant_id,
                    User.role == Role.hiring_manager,
                    User.status != UserStatus.disabled,
                )
            )
        ).scalar_one()
        if hiring_manager_cap_reached(active_hms):
            raise HTTPException(
                status_code=409,
                detail=f"At most {MAX_HIRING_MANAGERS} Hiring Manager accounts per tenant (FR-2.2)",
            )

    # Duplicate check is email-only (not email+role): in the FLAT model one
    # person holds one staff seat, and a "same email, different role" row is
    # confusing rather than useful. Message is written for a human, not a log.
    dup = (
        await session.execute(
            select(User).where(
                User.tenant_id == user.tenant_id,
                func.lower(User.email) == str(body.email).strip().lower(),
                User.role.in_(STAFF_ROLES),
            )
        )
    ).scalars().first()
    if dup is not None:
        raise HTTPException(
            status_code=409,
            detail=(
                f"{body.email} is already on your team as a "
                f"{role_hierarchy.title_of(dup)}"
                + (" (deactivated, reactivate them instead)"
                   if dup.status == UserStatus.disabled else "")
            ),
        )

    staff_user = User(
        tenant_id=user.tenant_id, role=role, role_title=role_title, email=str(body.email),
        phone=body.phone, full_name=body.full_name, status=UserStatus.invited,
        department_id=department.id if department is not None else None,
        manager_user_id=user.user_id,
        # The creator ranks strictly above the new seat, so this first line is
        # always valid. "Reports to" on the edit form changes it.
        reports_to_id=user.user_id,
    )
    session.add(staff_user)
    await session.flush()

    approval_level: str | None = None
    if role == Role.hiring_manager:
        # Mirror into hiring_managers (approval assignments key off it).
        hm = HiringManager(
            tenant_id=user.tenant_id, user_id=staff_user.id,
            approval_level=body.approval_level,
        )
        session.add(hm)
        await session.flush()
        approval_level = hm.approval_level
    # ASSUMPTION: approval_level on non-HM staff is silently ignored — only
    # Hiring Managers hold approval assignments (FR-2.2/2.3).

    await audit(session, tenant_id=user.tenant_id, actor_user_id=user.user_id,
                action="staff_created", target_type="user", target_id=staff_user.id,
                metadata={
                    "role": role.value,
                    "role_title": role_title,
                    "email": str(body.email),
                    "department_id": str(department.id) if department else None,
                })

    # New staff activate on their first verified Firebase sign-in — Vivekium
    # never generates a password or an app OTP for them (rule 2).
    actor = await session.get(User, user.user_id)
    invite, link, dispatch = await _issue_invite(
        session, user, staff_user,
        company_name=await _tenant_name(session, user.tenant_id),
        invited_by_name=(actor.full_name or actor.email) if actor else None,
    )
    await audit(session, tenant_id=user.tenant_id, actor_user_id=user.user_id,
                action="staff_invited", target_type="user", target_id=staff_user.id,
                metadata={"invite_id": str(invite.id), "email_dispatch": dispatch})
    return _staff_out(
        staff_user, approval_level, invite, invite_link=link, email_dispatch=dispatch,
        department_name=department.name if department is not None else None,
        can_manage=True,
    )


@router.put("/me/staff/{user_id}", response_model=StaffOut)
async def update_staff(
    user_id: uuid.UUID,
    body: StaffUpdateIn,
    user: CurrentUser = Depends(require_capability(caps.MANAGE_STAFF)),
    session: AsyncSession = Depends(get_tenant_db),
) -> StaffOut:
    """Edit a staff member without replacing their identity or invite history."""
    await locks.advisory_xact_lock(session, locks.STAFF_HIERARCHY, user.tenant_id)
    staff_user = await _load_staff(session, user, user_id, COMPANY_ROLES)
    ensure_can_edit(user, staff_user)
    try:
        role = validate_staff_role(body.role)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    # BOTH ends are checked, and both are necessary. The role they hold NOW
    # (above) decides whether this person may be edited at all; the role they
    # are being moved to decides whether the edit is a promotion past the actor.
    ensure_can_manage(user.role, role)
    department = await _department_for_role(
        session, user.tenant_id, role, body.department_id, held=staff_user.department_id
    )
    # Omitted leaves the name as it is, unless the role it named has changed.
    role_title = (
        staff_user.role_title
        if "role_title" not in body.model_fields_set and role == staff_user.role
        else _role_title(role, body.role_title)
    )

    if (
        role == Role.hiring_manager
        and staff_user.role != Role.hiring_manager
        and staff_user.status != UserStatus.disabled
    ):
        active_hms = (
            await session.execute(
                select(func.count()).select_from(User).where(
                    User.tenant_id == user.tenant_id,
                    User.role == Role.hiring_manager,
                    User.status != UserStatus.disabled,
                )
            )
        ).scalar_one()
        if hiring_manager_cap_reached(active_hms):
            raise HTTPException(
                status_code=409,
                detail=f"At most {MAX_HIRING_MANAGERS} Hiring Manager accounts per tenant (FR-2.2)",
            )

    hm = (
        await session.execute(
            select(HiringManager).where(
                HiringManager.tenant_id == user.tenant_id,
                HiringManager.user_id == staff_user.id,
            )
        )
    ).scalars().first()
    if role == Role.hiring_manager:
        if hm is None:
            hm = HiringManager(
                tenant_id=user.tenant_id,
                user_id=staff_user.id,
                approval_level=body.approval_level,
            )
            session.add(hm)
        else:
            hm.approval_level = body.approval_level
    elif hm is not None:
        await session.delete(hm)

    previous_role = staff_user.role
    previous_department = staff_user.department_id
    staff_user.full_name = body.full_name.strip()
    staff_user.phone = body.phone
    # The role and the department change in ONE flush: the database CHECK
    # (`ck_users_department_iff_functional_head`) holds them together.
    staff_user.role = role
    previous_title, staff_user.role_title = staff_user.role_title, role_title
    staff_user.department_id = department.id if department is not None else None
    await session.flush()
    if role != previous_role:
        # The role rides in the access token, so the old one must stop now.
        await auth_sessions.revoke_all(staff_user.id)
        await audit(
            session,
            tenant_id=user.tenant_id,
            actor_user_id=user.user_id,
            action=staff_audit.ROLE_CHANGED,
            target_type="user",
            target_id=staff_user.id,
            metadata={"old": previous_role.value, "new": role.value},
        )
    lines: reporting_lines.Changes = {}
    if "reports_to_id" in body.model_fields_set:
        lines |= await reporting_lines.set_line(session, staff_user, body.reports_to_id)
    if role != previous_role:
        lines |= await reporting_lines.clear_invalid(session, staff_user)
    for member_id, (old, new) in lines.items():
        await audit(
            session,
            tenant_id=user.tenant_id,
            actor_user_id=user.user_id,
            action=staff_audit.REPORTS_TO_CHANGED,
            target_type="user",
            target_id=member_id,
            metadata={
                "old": str(old) if old else None,
                "new": str(new) if new else None,
            },
        )
    await audit(
        session,
        tenant_id=user.tenant_id,
        actor_user_id=user.user_id,
        action="staff_updated",
        target_type="user",
        target_id=staff_user.id,
        metadata={
            "previous_role": previous_role.value,
            "role": role.value,
            "previous_role_title": previous_title,
            "role_title": role_title,
            "previous_department_id": (
                str(previous_department) if previous_department else None
            ),
            "department_id": str(staff_user.department_id)
            if staff_user.department_id
            else None,
        },
    )
    invites = await _latest_invites(session, user.tenant_id)
    return _staff_out(
        staff_user,
        body.approval_level if role == Role.hiring_manager else None,
        invites.get(staff_user.id),
        department_name=department.name if department is not None else None,
        can_manage=True,
    )


@router.post("/me/staff/{user_id}/resend-invite", response_model=StaffOut)
async def resend_staff_invite(
    user_id: uuid.UUID,
    user: CurrentUser = Depends(require_capability(caps.MANAGE_STAFF)),
    session: AsyncSession = Depends(get_tenant_db),
) -> StaffOut:
    """Revoke the previous token and mint a fresh one (see INVITE_TTL_DAYS).
    Returns the new link so it can be copied as well as emailed."""
    staff_user = await _load_staff(session, user, user_id)
    ensure_can_manage(user.role, staff_user.role)
    if staff_user.status == UserStatus.disabled:
        raise HTTPException(
            status_code=409,
            detail="This account is deactivated, reactivate it before resending an invite",
        )
    if staff_user.status == UserStatus.active:
        raise HTTPException(
            status_code=409,
            detail="This team member has already signed in, they can use the normal sign-in page",
        )
    if not staff_user.email:
        raise HTTPException(
            status_code=422, detail="This account has no email address to invite"
        )

    actor = await session.get(User, user.user_id)
    invite, link, dispatch = await _issue_invite(
        session, user, staff_user,
        company_name=await _tenant_name(session, user.tenant_id),
        invited_by_name=(actor.full_name or actor.email) if actor else None,
    )
    await audit(session, tenant_id=user.tenant_id, actor_user_id=user.user_id,
                action="staff_invite_resent", target_type="user", target_id=staff_user.id,
                metadata={"invite_id": str(invite.id), "email_dispatch": dispatch})
    return _staff_out(
        staff_user, None, invite, invite_link=link, email_dispatch=dispatch,
        department_name=await _department_name(session, staff_user),
        can_manage=True,
    )


@router.post("/me/staff/{user_id}/reactivate", response_model=StaffOut)
async def reactivate_staff(
    user_id: uuid.UUID,
    user: CurrentUser = Depends(require_capability(caps.MANAGE_STAFF)),
    session: AsyncSession = Depends(get_tenant_db),
) -> StaffOut:
    """Undo a deactivation. Someone who already linked a Firebase identity goes
    straight back to `active`; someone who never signed in returns to `invited`
    so the invite flow still applies."""
    staff_user = await _load_staff(session, user, user_id)
    ensure_can_manage(user.role, staff_user.role)
    if staff_user.status != UserStatus.disabled:
        raise HTTPException(status_code=409, detail="This account is already active")
    department = await session.get(
        CompanyDepartment, staff_user.department_id, with_for_update=True
    ) if staff_user.department_id else None
    if department is not None and not department.is_active:
        raise HTTPException(
            status_code=409,
            detail=(
                f"{department.name} was removed from your departments. Add it again, "
                "then reactivate them."
            ),
        )

    staff_user.status = (
        UserStatus.active if staff_user.firebase_uid else UserStatus.invited
    )
    await session.flush()
    await audit(session, tenant_id=user.tenant_id, actor_user_id=user.user_id,
                action="staff_reactivated", target_type="user", target_id=staff_user.id,
                metadata={"role": staff_user.role.value, "status": staff_user.status.value})
    invites = await _latest_invites(session, user.tenant_id)
    return _staff_out(
        staff_user,
        None,
        invites.get(staff_user.id),
        department_name=await _department_name(session, staff_user),
        can_manage=True,
    )


@router.delete("/me/staff/{user_id}", response_model=StaffOut)
async def deactivate_staff(
    user_id: uuid.UUID,
    user: CurrentUser = Depends(require_capability(caps.MANAGE_STAFF)),
    session: AsyncSession = Depends(get_tenant_db),
) -> StaffOut:
    """Deactivate (status=disabled), never a hard delete. The Company Owner is
    refused with 409: a company always keeps one (`ensure_can_edit`).
    Any live invitation is revoked so a mailed link cannot be used later."""
    staff_user = await _load_staff(session, user, user_id, COMPANY_ROLES)
    ensure_can_edit(user, staff_user)

    staff_user.status = UserStatus.disabled
    now = datetime.now(timezone.utc)
    for live in (
        await session.execute(
            select(StaffInvite).where(
                StaffInvite.tenant_id == user.tenant_id,
                StaffInvite.user_id == staff_user.id,
                StaffInvite.accepted_at.is_(None),
                StaffInvite.revoked_at.is_(None),
            )
        )
    ).scalars().all():
        live.revoked_at = now
    await session.flush()
    # Without this a deactivated person keeps working until the token expires.
    await auth_sessions.revoke_all(staff_user.id)
    await audit(session, tenant_id=user.tenant_id, actor_user_id=user.user_id,
                action="staff_deactivated", target_type="user", target_id=staff_user.id,
                metadata={"role": staff_user.role.value})
    invites = await _latest_invites(session, user.tenant_id)
    return _staff_out(
        staff_user,
        None,
        invites.get(staff_user.id),
        department_name=await _department_name(session, staff_user),
        can_manage=True,
    )


@router.post("/me/staff/{user_id}/transfer-ownership", response_model=StaffOut)
async def transfer_ownership(
    user_id: uuid.UUID,
    user: CurrentUser = Depends(require_capability(caps.TRANSFER_OWNERSHIP)),
    session: AsyncSession = Depends(get_tenant_db),
) -> StaffOut:
    """Hand the one Company Owner seat to an active colleague (RBAC 7.1).

    One transaction: the actor becomes a Company Admin, then the colleague
    becomes the Company Owner, so the one-owner index holds at every step. Both
    are signed out, because the role rides in the access token.
    """
    await locks.advisory_xact_lock(session, locks.STAFF_HIERARCHY, user.tenant_id)
    owner_id = (
        await session.execute(
            select(User.id).where(
                User.tenant_id == user.tenant_id,
                User.role == Role.client,
                User.status != UserStatus.disabled,
            )
        )
    ).scalar_one_or_none()
    # The seat is a fact about a person, so a pinned capability is not enough.
    if owner_id != user.user_id:
        raise HTTPException(
            status_code=403, detail="Only the Company Owner can transfer ownership."
        )
    target = await _load_staff(session, user, user_id, COMPANY_ROLES)
    if target.id == user.user_id:
        raise HTTPException(status_code=409, detail="You are already the Company Owner.")
    if target.status != UserStatus.active:
        raise HTTPException(
            status_code=409,
            detail=(
                "Ownership can only go to an active team member who has already "
                "signed in."
            ),
        )
    previous_role = target.role
    try:
        await rbac.transfer_super_admin(
            session,
            tenant_id=user.tenant_id,
            to_user_id=target.id,
            demoted_role=Role.recruitment_manager,
        )
    except rbac.SuperAdminTransferError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    await auth_sessions.revoke_all(target.id)
    await audit(
        session,
        tenant_id=user.tenant_id,
        actor_user_id=user.user_id,
        action=staff_audit.OWNERSHIP_TRANSFERRED,
        target_type="user",
        target_id=target.id,
        metadata={
            "previous_owner_id": str(user.user_id),
            "previous_owner_new_role": Role.recruitment_manager.value,
            "new_owner_old_role": previous_role.value,
        },
    )
    await session.refresh(target)
    return _staff_out(target)


@router.get("/me/staff/org-chart", response_model=list[OrgChartNode])
async def get_org_chart(
    user: CurrentUser = Depends(require_organisation_wide(caps.VIEW_STAFF)),
    session: AsyncSession = Depends(get_tenant_db),
) -> list[OrgChartNode]:
    """The whole company as a tree: the Company Owner first, then anybody who
    has no active manager set. Names and titles only."""
    return await reporting_lines.org_chart(session, user.tenant_id)


@router.get("/me/staff/audit", response_model=StaffAuditPage)
async def get_staff_audit(
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    user: CurrentUser = Depends(require_organisation_wide(caps.VIEW_STAFF_AUDIT)),
    session: AsyncSession = Depends(get_tenant_db),
) -> StaffAuditPage:
    """Every change to the team, newest first."""
    return await staff_audit.page(session, user.tenant_id, limit=limit, offset=offset)


# ── Departments (the leadership release, 2026-09-29, spec 13) ────────────────


def _department_out(department: CompanyDepartment) -> DepartmentOut:
    return DepartmentOut(
        id=department.id, name=department.name, is_active=department.is_active
    )


@router.get("/departments", response_model=list[DepartmentOut])
async def list_company_departments(
    user: CurrentUser = Depends(get_current_user),
    session: AsyncSession = Depends(get_tenant_db),
) -> list[DepartmentOut]:
    """The tenant's active departments, for the job and staff pickers.

    Open to every org session, like the company profile it sits beside: a
    department's NAME is company context, not a hiring record. A
    department-scoped caller (a Functional Head) is listed their own
    department and no other, so the picker cannot become a directory of the
    departments they are kept out of.
    """
    scope = await department_access.department_scope(session, user)
    rows = await departments.list_departments(session, user.tenant_id)
    return [
        _department_out(d) for d in rows if department_access.in_scope(scope, d.id)
    ]


@router.post(
    "/departments",
    response_model=DepartmentOut,
    status_code=status.HTTP_201_CREATED,
)
async def create_company_department(
    body: DepartmentCreateIn,
    user: CurrentUser = Depends(require_organisation_wide(caps.MANAGE_DEPARTMENTS)),
    session: AsyncSession = Depends(get_tenant_db),
) -> DepartmentOut:
    """Add a department, on the Departments and Staff page.

    Departments come before jobs and before the people who head them, and the
    Super Admin sets them up (W-55). Idempotent on the name
    (`departments.resolve_or_create`): adding "engineering" where "Engineering"
    exists answers the existing department, and a removed one comes back.
    """
    department = await departments.resolve_or_create(session, user.tenant_id, body.name)
    await audit(
        session,
        tenant_id=user.tenant_id,
        actor_user_id=user.user_id,
        action="department_saved",
        target_type="company_department",
        target_id=department.id,
        metadata={"name": department.name},
    )
    return _department_out(department)


@router.put("/departments/{department_id}", response_model=DepartmentOut)
async def rename_company_department(
    department_id: uuid.UUID,
    body: DepartmentCreateIn,
    user: CurrentUser = Depends(require_organisation_wide(caps.MANAGE_DEPARTMENTS)),
    session: AsyncSession = Depends(get_tenant_db),
) -> DepartmentOut:
    """Rename a department. Its jobs, its head and its leadership input stay."""
    department = await departments.get_department(session, user.tenant_id, department_id)
    if department is None:
        raise HTTPException(status_code=404, detail="Department not found")
    previous = department.name
    await departments.rename(session, department, body.name)
    await audit(
        session,
        tenant_id=user.tenant_id,
        actor_user_id=user.user_id,
        action="department_renamed",
        target_type="company_department",
        target_id=department.id,
        metadata={"previous_name": previous, "name": department.name},
    )
    return _department_out(department)


@router.delete("/departments/{department_id}", response_model=DepartmentOut)
async def remove_company_department(
    department_id: uuid.UUID,
    user: CurrentUser = Depends(require_organisation_wide(caps.MANAGE_DEPARTMENTS)),
    session: AsyncSession = Depends(get_tenant_db),
) -> DepartmentOut:
    """Take a department off the lists. Nothing is deleted: a job already in it
    keeps it, and adding the name again brings it back. Refused while somebody
    heads it, because that person would be left with a page about nothing."""
    department = await departments.get_department(session, user.tenant_id, department_id)
    if department is None:
        raise HTTPException(status_code=404, detail="Department not found")
    await departments.retire(session, department)
    await audit(
        session,
        tenant_id=user.tenant_id,
        actor_user_id=user.user_id,
        action="department_removed",
        target_type="company_department",
        target_id=department.id,
        metadata={"name": department.name},
    )
    return _department_out(department)


# ── Invitation acceptance (/join) ────────────────────────────────────────────
# PUBLIC + tokenized, like the employer-verification form: the tenant is
# unknown until the token resolves, so these run under get_public_db and MUST
# filter by the exact token hash and expose nothing beyond that one row.

async def _resolve_invite(
    session: AsyncSession, token: str, *, accepted_by: uuid.UUID | None = None
) -> StaffInvite:
    """The pending invitation behind a token, or the refusal a person reads.

    `accepted_by` admits ONE non-pending state: an invitation already accepted
    by that very user. Signing in as the invited user accepts the invitation
    (`services/staff_invites`), and the /join page signs the invitee in BEFORE
    it posts the acceptance, so without this the page's own second step would
    be told its link "has already been used".
    """
    invite = (
        await session.execute(
            select(StaffInvite).where(StaffInvite.token_hash == hash_invite_token(token))
        )
    ).scalars().first()
    if invite is None:
        raise HTTPException(status_code=404, detail="This invitation link is not valid")
    state = invite_state(
        accepted_at=invite.accepted_at,
        revoked_at=invite.revoked_at,
        expires_at=invite.expires_at,
    )
    if (
        accepted_by is not None
        and state == INVITE_ACCEPTED
        and invite.user_id == accepted_by
    ):
        return invite
    if state != INVITE_PENDING:
        raise HTTPException(
            status_code=410,
            detail={
                "accepted": "This invitation has already been used, sign in as usual.",
                "revoked": "This invitation was withdrawn. Ask your admin for a new one.",
                "expired": "This invitation has expired. Ask your admin to resend it.",
            }[state],
        )
    return invite


@router.get("/invites/{token}", response_model=PublicInviteOut)
async def read_invite(
    token: str, session: AsyncSession = Depends(get_public_db)
) -> PublicInviteOut:
    """Explain an invitation on /join before any sign-in happens."""
    invite = await _resolve_invite(session, token)
    staff_user = await session.get(User, invite.user_id)
    inviter = (
        await session.get(User, invite.invited_by) if invite.invited_by else None
    )
    return PublicInviteOut(
        email=invite.email,
        full_name=staff_user.full_name if staff_user else None,
        # What they are NOW: the role may have been changed since the invitation.
        role=staff_user.role.value if staff_user else invite.role,
        role_title=staff_user.role_title if staff_user else None,
        company_name=await _tenant_name(session, invite.tenant_id),
        invited_by_name=(inviter.full_name or inviter.email) if inviter else None,
        expires_at=invite.expires_at,
        status=INVITE_PENDING,
    )


@router.post("/invites/{token}/accept", response_model=InviteAcceptOut)
async def accept_invite(
    token: str,
    user: CurrentUser = Depends(get_current_user),
    session: AsyncSession = Depends(get_tenant_db),
) -> InviteAcceptOut:
    """Burn the token AFTER the invitee has proven their identity via Firebase.

    Firebase + /auth/firebase/session already did the real work (link uid by
    email, flip invited -> active). This only marks the invitation consumed,
    and only by the very user it was issued to — a signed-in member of the
    tenant cannot burn someone else's invite.
    """
    invite = await _resolve_invite(session, token, accepted_by=user.user_id)
    if invite.user_id != user.user_id:
        raise HTTPException(
            status_code=403,
            detail="You're signed in as someone else. Sign out and use the invited email address.",
        )
    if invite.accepted_at is not None:
        # The sign-in this page just performed accepted it already, and wrote
        # the audit row then. Re-stamping would move the FIRST acceptance.
        return InviteAcceptOut(
            accepted=True,
            role=invite.role,
            company_name=await _tenant_name(session, invite.tenant_id),
        )
    invite.accepted_at = datetime.now(timezone.utc)
    await session.flush()
    await audit(session, tenant_id=invite.tenant_id, actor_user_id=user.user_id,
                action="staff_invite_accepted", target_type="user",
                target_id=invite.user_id, metadata={"invite_id": str(invite.id)})
    return InviteAcceptOut(
        accepted=True,
        role=invite.role,
        company_name=await _tenant_name(session, invite.tenant_id),
    )


# ── Invitation account setup (auth spec 11.4) ────────────────────────────────
#
# THE SERVER CREATES THE PASSWORD IDENTITY, FOR EXACTLY THE INVITED EMAIL.
# The /join page used to create a Firebase user in the browser for whatever
# address it held and then exchange it; now the address comes from the
# invitation row and nowhere else, so an invitation cannot be spent on a
# different mailbox. No Google here: every company role signs in with a
# password (firebase_auth.providers_for_role). An address that already has an
# identity gets a 409 and the screen offers "sign in with your existing
# password", which goes through the ordinary exchange with purpose
# `invite_join` and then `/accept`.

INVITE_IDENTITY_EXISTS_DETAIL = (
    "This email address already has a Vivekium sign-in. Sign in with your "
    "existing password to join."
)


@router.post(
    "/invites/{token}/setup-password",
    response_model=SessionOut,
    dependencies=[Depends(rate_limit("invite_setup", limit=10, window=600))],
)
async def setup_invite_password(
    token: str,
    body: InviteSetupPasswordIn,
    response: Response,
    session: AsyncSession = Depends(get_identity_session),
) -> SessionOut:
    """Create the invited person's password sign-in, bind it, accept the
    invitation and open their company session, in that order.

    The password rule comes first; the token is resolved before any identity
    is created; the Firebase identity is created before the rows are written,
    and deleted again when the rows cannot be committed, so a failed setup
    never leaves a sign-in that no account owns. A proof on the body is not
    read (A-24). The route stays rate limited.
    """
    from app.api import auth as auth_api
    from app.services import demo_access

    if demo_access.enabled():
        invite = await _resolve_invite(session, token)
        tenant = await session.get(Tenant, invite.tenant_id)
        if tenant is not None and tenant.public_demo:
            return await _accept_public_demo_invite(body, response, session, invite)

    password_policy.require_valid(body.password)
    invite = await _resolve_invite(session, token)
    staff_user = await session.get(User, invite.user_id)
    if staff_user is None or staff_user.status == UserStatus.disabled:
        raise HTTPException(
            status_code=403,
            detail="This invitation is no longer available. Ask your admin for a new one.",
        )
    if staff_user.firebase_uid:
        raise HTTPException(status_code=409, detail=INVITE_IDENTITY_EXISTS_DETAIL)
    name = (body.full_name or "").strip() or staff_user.full_name
    try:
        uid = await firebase_auth.create_password_user(invite.email, body.password, name)
    except firebase_auth.IdentityAlreadyExists as exc:
        raise HTTPException(status_code=409, detail=INVITE_IDENTITY_EXISTS_DETAIL) from exc
    except firebase_auth.IdentityOperationFailed as exc:
        raise HTTPException(
            status_code=503,
            detail="We could not set up your sign-in right now. Please try again in a moment.",
        ) from exc

    staff_user.firebase_uid = uid
    staff_user.auth_providers = sorted(set((staff_user.auth_providers or []) + ["password"]))
    staff_user.email_verified_at = staff_user.email_verified_at or datetime.now(timezone.utc)
    if name and not staff_user.full_name:
        staff_user.full_name = name
    if staff_user.status == UserStatus.invited:
        staff_user.status = UserStatus.active
    # Writes the `staff_invite_accepted` audit row in the same transaction.
    await staff_invites.accept_pending_invite(session, staff_user.id)
    await record_auth_event(
        session, action=AUTH_LOGIN_SUCCEEDED, actor_user_id=staff_user.id,
        tenant_id=staff_user.tenant_id,
        metadata={"provider": "password", "via": "invite_setup"},
    )
    try:
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        # The identity exists and no account owns it: take it back out.
        try:
            await run_in_threadpool(firebase_auth.delete_identity, uid)
        except firebase_auth.IdentityDeletionFailed:
            logger.error("invite_setup.orphan_identity_left")
        raise HTTPException(
            status_code=409, detail="This sign-in could not be linked to an account"
        ) from exc
    await auth_api._issue_session(response, staff_user, audience_for_role(staff_user.role))  # noqa: SLF001
    return SessionOut(
        user=await auth_api._user_out(session, staff_user),  # noqa: SLF001
        capabilities=await auth_api._capabilities(session, staff_user),  # noqa: SLF001
    )


async def _accept_public_demo_invite(
    body: InviteSetupPasswordIn,
    response: Response,
    session: AsyncSession,
    invite,
) -> SessionOut:
    """Accept a public demo invite without Firebase or a password rule.

    The invite token is the authorization. The password is nonempty and is
    not stored. firebase_uid stays empty so a later real sign-in cannot bind
    this row.
    """
    from app.api import auth as auth_api

    staff_user = await session.get(User, invite.user_id)
    if staff_user is None or staff_user.status == UserStatus.disabled:
        raise HTTPException(
            status_code=403,
            detail="This invitation is no longer available. Ask your admin for a new one.",
        )
    if staff_user.firebase_uid:
        raise HTTPException(status_code=409, detail=INVITE_IDENTITY_EXISTS_DETAIL)
    name = (body.full_name or "").strip() or staff_user.full_name
    staff_user.public_demo = True
    staff_user.auth_providers = sorted(set((staff_user.auth_providers or []) + ["demo"]))
    if name and not staff_user.full_name:
        staff_user.full_name = name
    if staff_user.status == UserStatus.invited:
        staff_user.status = UserStatus.active
    await staff_invites.accept_pending_invite(session, staff_user.id)
    await record_auth_event(
        session, action=AUTH_LOGIN_SUCCEEDED, actor_user_id=staff_user.id,
        tenant_id=staff_user.tenant_id,
        metadata={"provider": "demo", "via": "invite_setup"},
    )
    try:
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        raise HTTPException(
            status_code=409, detail="This sign-in could not be linked to an account"
        ) from exc
    await auth_api._issue_session(response, staff_user, audience_for_role(staff_user.role))  # noqa: SLF001
    return SessionOut(
        user=await auth_api._user_out(session, staff_user),  # noqa: SLF001
        capabilities=await auth_api._capabilities(session, staff_user),  # noqa: SLF001
    )


# ── Per-user permission matrix (spec §7.1) ───────────────────────────────────
# The HR Head (anyone holding MANAGE_STAFF) tunes what each colleague can do.
# Grants are stored as a SPARSE overlay on `users.permissions_json`: a
# capability the HR Head never touched stays absent and keeps tracking its role
# default, so a later change to the role matrix still reaches everyone it
# should. Only deliberately pinned capabilities are frozen per person.

@router.get("/me/staff/{user_id}/permissions", response_model=StaffPermissionsOut)
async def get_staff_permissions(
    user_id: uuid.UUID,
    user: CurrentUser = Depends(require_capability(caps.MANAGE_STAFF)),
    session: AsyncSession = Depends(get_tenant_db),
) -> StaffPermissionsOut:
    """What this colleague can do, and where each answer comes from.

    Returns the EFFECTIVE set alongside the role default and the explicit
    overlay, so the checkbox UI can show "on, because their role grants it"
    differently from "on, because you granted it to them".
    """
    staff_user = await _load_staff(session, user, user_id)
    ensure_can_manage(user.role, staff_user.role)
    role_defaults = await rbac.resolve_role_capabilities(
        session, user.tenant_id, staff_user.role
    )
    # Only what this role can hold at all: a switch the ceiling keeps off is not
    # offered, and neither is a platform-only one. A stored pin for either is
    # inert and goes away on the next save.
    holdable = [
        c
        for c in rbac.apply_invariant_ceiling(staff_user.role, caps.ALL_CAPABILITIES)
        if c in caps.DEFAULT_PERMISSION_MATRIX[Role.client]
    ]
    overrides = {
        c: allowed
        for c, allowed in rbac.sanitize_overrides(staff_user.permissions_json).items()
        if c in holdable
    }
    effective = await rbac.resolve_role_capabilities(
        session, user.tenant_id, staff_user.role, staff_user.id
    )
    # What the CALLER holds, which is exactly what they may grant (spec §29).
    # Returned so the screen does not offer a switch the server will refuse.
    mine = await rbac.resolve_role_capabilities(
        session, user.tenant_id, user.role, user.user_id
    )
    return StaffPermissionsOut(
        user_id=staff_user.id,
        role=staff_user.role.value,
        role_label=role_hierarchy.title_of(staff_user),
        full_name=staff_user.full_name,
        email=staff_user.email,
        all_capabilities=holdable,
        role_defaults=role_defaults,
        overrides=overrides,
        effective=effective,
        grantable=sorted(role_hierarchy.grantable_capabilities(set(mine))),
    )


@router.patch("/me/staff/{user_id}/permissions", response_model=StaffPermissionsOut)
async def update_staff_permissions(
    user_id: uuid.UUID,
    body: StaffPermissionsIn,
    user: CurrentUser = Depends(require_capability(caps.MANAGE_STAFF)),
    session: AsyncSession = Depends(get_tenant_db),
) -> StaffPermissionsOut:
    """Grant or revoke capabilities for one colleague.

    `overrides` REPLACES the stored overlay — the UI sends the full set of
    pins it wants, and omitting a capability returns it to its role default.
    That is the behaviour a checkbox screen needs: unticking "granted" should
    mean "stop pinning this", not "leave the old pin in place".

    Four guards now, and the two new ones are what makes the hierarchy real
    (spec §29):
      * An unknown capability name is dropped, not stored (rbac.sanitize_
        overrides) — a typo must never sit in the database looking like a grant.
      * MANAGE_STAFF cannot be revoked from YOURSELF. A tenant that locks its
        last administrator out of staff management has no in-app way back.
      * STRICTLY BENEATH. A peer or a superior cannot be edited, or the
        hierarchy would mean nothing: everyone at a level would hold everyone
        else's permissions.
      * ONLY WHAT YOU HOLD. Without this the hierarchy is a privilege-escalation
        ladder: a Recruiter grants a Hiring Manager `manage_billing`, then has
        that Hiring Manager grant it back. Restricting a GRANT to the actor's own
        effective set makes the capabilities in a tenant monotonically
        non-increasing as you descend, which is what a hierarchy means.
        REVOKING is deliberately unrestricted: it can only reduce what a
        subordinate can do, and a manager who inherited a team must be able to
        close a permission they were never given the ability to open.
    """
    staff_user = await _load_staff(session, user, user_id)
    ensure_can_manage(user.role, staff_user.role)
    overrides = rbac.sanitize_overrides(body.overrides)

    mine = set(
        await rbac.resolve_role_capabilities(
            session, user.tenant_id, user.role, user.user_id
        )
    )
    escalating = sorted(
        capability
        for capability, allowed in overrides.items()
        if allowed and capability not in mine
    )
    if escalating:
        raise HTTPException(
            status_code=403,
            detail=(
                "You can only grant permissions you hold yourself. These are "
                "not yours to give: " + ", ".join(escalating)
            ),
        )

    granted = [c for c, allowed in overrides.items() if allowed]
    above = sorted(set(granted) - set(rbac.apply_invariant_ceiling(staff_user.role, granted)))
    if above:
        raise HTTPException(
            status_code=422,
            detail=(
                f"The role {role_hierarchy.ROLE_LABELS[staff_user.role]} can never "
                "hold these permissions: " + ", ".join(above)
            ),
        )

    if staff_user.id == user.user_id and overrides.get(caps.MANAGE_STAFF) is False:
        raise HTTPException(
            status_code=409,
            detail=(
                "You can't remove your own staff-management access, ask another "
                "administrator to do it."
            ),
        )

    previous = rbac.sanitize_overrides(staff_user.permissions_json)
    # Store None rather than {} when nothing is pinned: "no overlay" and "an
    # empty overlay" mean the same thing, and NULL says it unambiguously.
    staff_user.permissions_json = overrides or None
    await session.flush()

    changed = sorted(
        key
        for key in set(previous) | set(overrides)
        if previous.get(key) != overrides.get(key)
    )
    await audit(
        session,
        tenant_id=user.tenant_id,
        actor_user_id=user.user_id,
        action="staff_permissions_updated",
        target_type="user",
        target_id=staff_user.id,
        metadata={
            "role": staff_user.role.value,
            "changed": changed,
            "granted": sorted(k for k, v in overrides.items() if v),
            "revoked": sorted(k for k, v in overrides.items() if not v),
        },
    )
    return await get_staff_permissions(staff_user.id, user=user, session=session)


# â”€â”€ Compliance & legal documents (Company Workspace side) â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
#
# The WRITE half of the Provider Portal's compliance section (spec Â§3.3): the
# customer's HR Head files their own tax and commercial records here, and the
# Vivekium owner reads them through api/provider.py. The split is deliberate
# and complete â€” the Provider router has no upload route, this router has no
# cross-tenant read, and RLS confines every statement below to the caller's own
# tenant regardless.
#
# Gated on MANAGE_COMPLIANCE_DOCUMENTS, granted to the Company Admin alone by
# default. This is the one place the flat staff model is not flattened: a
# recruiter has no business filing the signed agreement. It stays a capability
# rather than a role check (claude.md rule 3), so an HR Head can delegate it to
# one named person through the per-user overlay.


async def _compliance_slots(
    session: AsyncSession, tenant_id: uuid.UUID
) -> list[ComplianceDocumentSlot]:
    """All six slots, present or not â€” the same shape the Provider sees, so
    the HR Head is looking at exactly the list the owner is looking at."""
    documents = (
        await session.execute(
            select(ComplianceDocument).where(ComplianceDocument.tenant_id == tenant_id)
        )
    ).scalars().all()
    uploader_ids = [d.uploaded_by for d in documents if d.uploaded_by is not None]
    names: dict[uuid.UUID, str | None] = {}
    if uploader_ids:
        rows = (
            await session.execute(
                select(User.id, User.full_name, User.email).where(
                    User.id.in_(uploader_ids)
                )
            )
        ).all()
        names = {row.id: (row.full_name or row.email) for row in rows}
    by_type = {
        document.document_type: ComplianceDocumentOut(
            id=document.id,
            document_type=document.document_type,
            label=DOCUMENT_LABELS[document.document_type],
            group=DOCUMENT_GROUPS[document.document_type],
            file_name=document.file_name,
            mime_type=document.mime_type,
            size_bytes=document.size_bytes,
            uploaded_at=document.uploaded_at,
            uploaded_by_name=(
                names.get(document.uploaded_by) if document.uploaded_by else None
            ),
        )
        for document in documents
    }
    return document_slots(by_type)


async def _own_document(
    session: AsyncSession, tenant_id: uuid.UUID, document_type: str
) -> ComplianceDocument | None:
    if document_type not in DOCUMENT_TYPES:
        raise HTTPException(
            status_code=422, detail=f"Unknown document type: {document_type}"
        )
    return (
        await session.execute(
            select(ComplianceDocument).where(
                ComplianceDocument.tenant_id == tenant_id,
                ComplianceDocument.document_type == document_type,
            )
        )
    ).scalars().first()


def _own_tenant(user: CurrentUser) -> uuid.UUID:
    if user.tenant_id is None:
        raise HTTPException(status_code=404, detail="No company for this account")
    return user.tenant_id


@router.get("/me/compliance-documents", response_model=list[ComplianceDocumentSlot])
async def list_compliance_documents(
    user: CurrentUser = Depends(
        require_organisation_wide(caps.VIEW_COMPLIANCE_DOCUMENTS)
    ),
    session: AsyncSession = Depends(get_tenant_db),
) -> list[ComplianceDocumentSlot]:
    """The customer's own six compliance slots, in fixed spec order."""
    return await _compliance_slots(session, _own_tenant(user))


@router.post(
    "/me/compliance-documents",
    response_model=list[ComplianceDocumentSlot],
    status_code=status.HTTP_201_CREATED,
)
async def upload_compliance_document(
    document_type: str = Form(..., description="One of the six compliance types."),
    upload_id: uuid.UUID = Form(
        ..., description=f"A checked compliance-document upload: {document_storage.UPLOAD_LIMITS_HINT}"
    ),
    user: CurrentUser = Depends(require_capability(caps.MANAGE_COMPLIANCE_DOCUMENTS)),
    session: AsyncSession = Depends(get_tenant_db),
) -> list[ComplianceDocumentSlot]:
    """File (or REPLACE) one compliance document.

    One row per (customer, type) â€” uploading a second GSTIN certificate
    replaces the first rather than adding a row nobody can disambiguate. The
    existing row is updated in place so its id, and any link the Provider
    already holds, keeps resolving to the current document.

    The whole slot list comes back rather than the single row: the page renders
    the six slots together, and returning one row would make it reconcile two
    response shapes for the same view.
    """
    tenant_id = _own_tenant(user)
    existing = await _own_document(session, tenant_id, document_type)

    # The file went straight to storage and passed its checks on arrival
    # (task 3.7). Moved to its durable key FIRST, the row second: a failed move
    # leaves no row claiming a document exists, and the key is content-addressed,
    # so a retry after a lost response cannot orphan an asset.
    stored = document_storage.document_from_upload(
        await direct_uploads.claim(upload_id, kind="compliance-document", user=user)
    )

    row = existing or ComplianceDocument(
        tenant_id=tenant_id, document_type=document_type
    )
    row.file_url = stored.secure_url
    row.file_public_id = stored.public_id
    row.file_name = stored.original_filename
    row.mime_type = stored.mime_type
    row.size_bytes = stored.size_bytes
    row.uploaded_by = user.user_id
    row.uploaded_at = datetime.now(timezone.utc)
    if existing is None:
        session.add(row)
    await session.flush()

    await audit(
        session, tenant_id=tenant_id, actor_user_id=user.user_id,
        action="compliance_document_uploaded", target_type="compliance_document",
        target_id=row.id,
        metadata={"document_type": document_type, "replaced": existing is not None},
    )
    return await _compliance_slots(session, tenant_id)


@router.delete(
    "/me/compliance-documents/{document_type}",
    response_model=list[ComplianceDocumentSlot],
)
async def remove_compliance_document(
    document_type: str,
    user: CurrentUser = Depends(require_capability(caps.MANAGE_COMPLIANCE_DOCUMENTS)),
    session: AsyncSession = Depends(get_tenant_db),
) -> list[ComplianceDocumentSlot]:
    """Withdraw a document that was filed in error.

    The stored asset is deliberately NOT deleted. It is content-addressed, so
    an identical file filed by another customer resolves to the same object;
    deleting the bytes here would empty their record too. The slot simply
    returns to "Not Available Yet".
    """
    tenant_id = _own_tenant(user)
    row = await _own_document(session, tenant_id, document_type)
    if row is None:
        raise HTTPException(status_code=404, detail="Document not found")

    document_id = row.id
    await session.delete(row)
    await session.flush()
    await audit(
        session, tenant_id=tenant_id, actor_user_id=user.user_id,
        action="compliance_document_removed", target_type="compliance_document",
        target_id=document_id, metadata={"document_type": document_type},
    )
    return await _compliance_slots(session, tenant_id)


@router.get("/me/compliance-documents/{document_type}/download")
async def download_own_compliance_document(
    document_type: str,
    inline: bool = False,
    user: CurrentUser = Depends(
        require_organisation_wide(caps.VIEW_COMPLIANCE_DOCUMENTS)
    ),
    session: AsyncSession = Depends(get_tenant_db),
) -> Response:
    """View or download one of the customer's own filed documents.

    Addressed by TYPE rather than id, because the HR Head's page is a list of
    six slots and the slot is what they click. The Provider's equivalent is
    addressed by id, since it navigates from a specific stored row.
    """
    tenant_id = _own_tenant(user)
    row = await _own_document(session, tenant_id, document_type)
    if row is None:
        raise HTTPException(status_code=404, detail="Document not found")
    content = await document_storage.fetch_document_bytes(row.file_public_id or "")
    disposition = "inline" if inline else "attachment"
    return Response(
        content=content,
        media_type=row.mime_type or "application/octet-stream",
        headers={
            "Content-Disposition": f'{disposition}; filename="{row.file_name.replace(chr(34), "")}"',
            "Cache-Control": "private, no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )
