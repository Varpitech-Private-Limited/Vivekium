"""A tenant sees a self-registered candidate only by consent or by its own link (SEC-A06).

Revision ID: 0149_databank_visibility
Revises: 0148_vhint_kpi_file

`candidates_databank` showed every `tenant_id IS NULL` row, and
`profiles_databank` every `source_tenant_id IS NULL` row, to EVERY tenant. Every
candidate who registers themselves is such a row, so a recruiter holding any
candidate id (or typing any registered person's email into an upload) read that
person's contact details, profile-form answers and parsed resume, with no
consent and no link.

The shared rows are now visible to a tenant when the candidate consented to the
databank (`consent_databank`), or the tenant holds a link to the person
(`job_candidate_links`, which is how an applicant reaches the tenant). Rows the
tenant owns, and the bypass paths (candidate portal, workers, owner console),
are unchanged. Only USING changes; WITH CHECK is left as it was, so writes are
no wider and no narrower than before.

`ALTER POLICY` is declarative and the previous release runs on the new schema:
it simply sees fewer rows of other people's candidates. Downgrade restores the
0034 expressions.
"""
from alembic import op

revision = "0149_databank_visibility"
down_revision = "0148_vhint_kpi_file"
branch_labels = None
depends_on = None

TENANT = "nullif(current_setting('app.tenant_id', true), '')::uuid"
BYPASS = "current_setting('app.bypass_rls', true) = 'on'"

CANDIDATES_USING = (
    f"(tenant_id = {TENANT}) OR ({BYPASS})"
    " OR (tenant_id IS NULL AND ("
    "consent_databank = true"
    " OR EXISTS (SELECT 1 FROM job_candidate_links l"
    f" WHERE l.candidate_id = candidates.id AND l.tenant_id = {TENANT})))"
)
PROFILES_USING = (
    f"(source_tenant_id = {TENANT}) OR ({BYPASS})"
    " OR (EXISTS (SELECT 1 FROM candidates c"
    " WHERE c.id = profiles.candidate_id AND c.consent_databank = true))"
    " OR (source_tenant_id IS NULL AND EXISTS (SELECT 1 FROM job_candidate_links l"
    f" WHERE l.profile_id = profiles.id AND l.tenant_id = {TENANT}))"
)

OLD_CANDIDATES_USING = f"(tenant_id IS NULL) OR (tenant_id = {TENANT}) OR ({BYPASS})"
OLD_PROFILES_USING = (
    f"(source_tenant_id IS NULL) OR (source_tenant_id = {TENANT}) OR ({BYPASS})"
    " OR (EXISTS (SELECT 1 FROM candidates c"
    " WHERE c.id = profiles.candidate_id AND c.consent_databank = true))"
)


def _apply(candidates: str, profiles: str) -> None:
    # ALTER POLICY queues behind open transactions; fail fast, as 0034 did.
    op.execute("SET lock_timeout = '5s'")
    op.execute(f"ALTER POLICY candidates_databank ON candidates USING ({candidates})")
    op.execute(f"ALTER POLICY profiles_databank ON profiles USING ({profiles})")


def upgrade() -> None:
    _apply(CANDIDATES_USING, PROFILES_USING)


def downgrade() -> None:
    _apply(OLD_CANDIDATES_USING, OLD_PROFILES_USING)
