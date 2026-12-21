"""RBAC resolution (ESD §6): tenant override > global template > deny."""
import pytest

from app.models.enums import Role
from app.services.capabilities import (
    ALL_CAPABILITIES,
    CREATE_JOB,
    DEFAULT_PERMISSION_MATRIX,
    EDIT_ROLE_PERMISSIONS,
    MANAGE_STAFF,
    SEND_OUTREACH,
    VIEW_DATABANK,
)
from app.services.rbac import resolve_capability_set, resolve_permission


def test_tenant_override_beats_global_allow() -> None:
    # Global template says yes; the tenant explicitly revoked it.
    assert resolve_permission({VIEW_DATABANK: False}, {VIEW_DATABANK: True}, VIEW_DATABANK) is False


def test_tenant_override_beats_global_deny() -> None:
    # Global template says no; the tenant explicitly granted it.
    assert resolve_permission({SEND_OUTREACH: True}, {SEND_OUTREACH: False}, SEND_OUTREACH) is True


def test_global_fallback_when_no_tenant_row() -> None:
    assert resolve_permission({}, {VIEW_DATABANK: True}, VIEW_DATABANK) is True
    assert resolve_permission({}, {VIEW_DATABANK: False}, VIEW_DATABANK) is False


def test_missing_rows_deny() -> None:
    assert resolve_permission({}, {}, VIEW_DATABANK) is False


def test_unrelated_rows_do_not_grant() -> None:
    assert resolve_permission({SEND_OUTREACH: True}, {SEND_OUTREACH: True}, VIEW_DATABANK) is False


def test_capability_constants_are_unique_strings() -> None:
    assert len(ALL_CAPABILITIES) == len(set(ALL_CAPABILITIES))
    assert all(isinstance(c, str) and c for c in ALL_CAPABILITIES)


def test_default_matrix_uses_known_capabilities_only() -> None:
    for role, caps in DEFAULT_PERMISSION_MATRIX.items():
        assert isinstance(role, Role)
        for capability in caps:
            assert capability in ALL_CAPABILITIES, capability


#: Owner specification 2026-12-21, section 5, at the default layer: capability
#: -> the account roles that hold it before anybody changes anything. The
#: specification's HR Manager is `recruitment_manager`, its Head HR `hr_manager`.
OWNER_MATRIX_DEFAULTS: dict[str, set[Role]] = {
    CREATE_JOB: {
        Role.client, Role.recruiter, Role.hiring_manager, Role.recruitment_manager,
        Role.hr_manager, Role.chro,
    },
    "publish_job": {
        Role.client, Role.recruiter, Role.recruitment_manager, Role.hr_manager, Role.chro,
    },
    "view_all_jobs": {
        Role.client, Role.recruitment_manager, Role.hr_manager, Role.chro, Role.functional_head,
    },
    "assign_recruiter": {Role.client, Role.recruitment_manager, Role.hr_manager, Role.chro},
    "decide_profile": {
        Role.client, Role.recruiter, Role.hiring_manager, Role.recruitment_manager,
        Role.hr_manager,
    },
    SEND_OUTREACH: {
        Role.client, Role.recruiter, Role.hiring_manager, Role.recruitment_manager,
    },
    # L that the role already did: on, for assigned jobs (SCOPED, below).
    "close_job": {
        Role.client, Role.recruiter, Role.recruitment_manager, Role.hr_manager, Role.chro,
    },
    "delete_job": {
        Role.client, Role.recruiter, Role.recruitment_manager, Role.hr_manager, Role.chro,
    },
    "delete_profile": {
        Role.client, Role.recruiter, Role.recruitment_manager, Role.hr_manager, Role.chro,
    },
    "manage_job_team": {Role.client, Role.recruitment_manager, Role.hr_manager, Role.chro},
    "view_bgv_findings": {Role.client, Role.chro, Role.bgv_officer},
    "download_reports": {Role.client, Role.recruiter, Role.chro},
    "approve_decision": {
        Role.client, Role.hiring_manager, Role.recruitment_manager, Role.hr_manager,
        Role.chro, Role.cxo, Role.ceo, Role.md,
    },
    # FORWARD is on for nobody but the owner: every cell of the matrix is L.
    "share_profiles": {Role.client},
    "share_reports": {Role.client},
}


@pytest.mark.parametrize("capability", sorted(OWNER_MATRIX_DEFAULTS))
def test_the_default_template_is_the_owners_matrix(capability: str) -> None:
    held = {
        role
        for role, grants in DEFAULT_PERMISSION_MATRIX.items()
        if grants.get(capability)
    }
    assert held == OWNER_MATRIX_DEFAULTS[capability]


def test_staff_management_is_the_owners_and_the_tier_beneath() -> None:
    held = {role for role, grants in DEFAULT_PERMISSION_MATRIX.items() if grants.get(MANAGE_STAFF)}
    assert held == {Role.client, Role.recruitment_manager, Role.hr_manager}


def test_edit_role_permissions_stays_owner_only() -> None:
    # No default-matrix role may hold EDIT_ROLE_PERMISSIONS (Super Admin only).
    for grants in DEFAULT_PERMISSION_MATRIX.values():
        assert EDIT_ROLE_PERMISSIONS not in grants


# ── Bulk resolver (contract rev 2: capabilities in auth responses) ───────────

def test_bulk_resolver_agrees_with_single_resolution() -> None:
    tenant_rows = {VIEW_DATABANK: False, SEND_OUTREACH: True}
    global_rows = {VIEW_DATABANK: True, MANAGE_STAFF: True}
    resolved = resolve_capability_set(tenant_rows, global_rows)
    for cap in ALL_CAPABILITIES:
        assert (cap in resolved) == resolve_permission(tenant_rows, global_rows, cap), cap


def test_bulk_resolver_applies_tenant_override_both_ways() -> None:
    resolved = resolve_capability_set(
        {VIEW_DATABANK: False, SEND_OUTREACH: True},
        {VIEW_DATABANK: True, SEND_OUTREACH: False},
    )
    assert VIEW_DATABANK not in resolved  # tenant revoke beats global allow
    assert SEND_OUTREACH in resolved      # tenant grant beats global deny


def test_bulk_resolver_empty_rows_deny_everything() -> None:
    assert resolve_capability_set({}, {}) == []


def test_bulk_resolver_preserves_canonical_order() -> None:
    global_rows = {c: True for c in ALL_CAPABILITIES}
    assert resolve_capability_set({}, global_rows) == ALL_CAPABILITIES


def test_bulk_resolver_ignores_unknown_capabilities_in_rows() -> None:
    # Stray/legacy rows (e.g. a retired capability name) never leak into the
    # resolved list — only ALL_CAPABILITIES entries are considered.
    resolved = resolve_capability_set({}, {"create_hiring_managers": True})
    assert resolved == []
