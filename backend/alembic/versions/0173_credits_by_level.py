"""Credits by job level, charged when a V-HINT report is ready (final build
document 2026-12-27, sections 1 item 2, 11 and 15).

1. `billing_plans.credits` and `validity_months` are added beside `reports`
   and `validity_days` (expand, then contract: the previous release still
   reads the old columns while this one migrates, database.md). `credits`
   copies `reports`: one report was one credit, so every balance converts one
   to one. The Trial lasts one calendar month (1), the paid plans three
   (NULL, the rule). The old columns are dropped in a later release (register,
   owed change 34).
2. The ledger learns two events: `report_ready` (the one charge, 1, 2 or 4
   credits by the job's level) and `report_refund` (a credit returned for a
   report that failed or never became ready).
3. `report_credit_waits`: a finished assessment whose report waits for
   credits, with the date it started waiting and the date it was released.
   Tenant table: RLS policy and grant.
   `report_credit_reservations`: the credits a report being prepared holds,
   reserved atomically at the grading gate, settled when the report is
   written, released when it fails. Tenant table: RLS policy and grant.
4. `credit_purchases.trial_reminder_7_sent_at` and `trial_reminder_1_sent_at`:
   each Trial reminder is sent once. `buyer_gstin`: the GSTIN the invoice
   prints (backfilled from the company's GSTIN for paid purchases).
   `trial_domain_key` and `trial_name_key`: a paid Trial's verified
   registration email domain (free mail families excluded) and normalised
   company name. The domain refuses a Trial under another account; the name
   is reviewed (backfilled for paid Trials).
5. `jobs.credit_cost_per_report` holds 1, 2 or 4 (the level's credits, fixed
   at publish); the retired STEM rate of 1.5 becomes the 1 it was charged at.
6. DATA FIX (item 2). Every credit charged at completion for an application
   with no ready report is returned: an application with no V-HINT Analysis,
   unless its graded report is an older standalone report (graded from an
   assessment taken before the paper). Idempotent (the refund's ledger key
   names the charge it returns), audited (one audit_log row per refund),
   and the drawn sub-units go back to the lots they came from while those
   lots are still live. The report is charged again, by level, if it later
   becomes ready.

Revision ID: 0173_credits_by_level
Revises: 0181_candidate_list
"""
from alembic import op

revision = "0173_credits_by_level"
down_revision = "0181_candidate_list"
branch_labels = None
depends_on = None

TABLE = "report_credit_waits"
RESERVATIONS = "report_credit_reservations"

_EVENTS_BEFORE = (
    "grant",
    "completed_assessment",
    "incomplete_assessment",
    "no_show",
    "old_profile_review",
    "adjustment",
    "expiry",
)
_EVENTS_AFTER = _EVENTS_BEFORE + ("report_ready", "report_refund")


def _event_check(values: tuple[str, ...]) -> str:
    joined = ", ".join(f"'{value}'" for value in values)
    return f"event_type IN ({joined})"


#: The refund, one statement: find, return, restore the lots, audit.
_REFUND_SQL = """
WITH unready AS (
    SELECT e.id, e.tenant_id, e.job_candidate_link_id AS link_id,
           -e.subunits_delta AS units
      FROM credit_ledger e
     WHERE e.event_type = 'completed_assessment'
       AND e.subunits_delta < 0
       AND e.job_candidate_link_id IS NOT NULL
       AND NOT EXISTS (
            SELECT 1 FROM vhint_analyses v
             WHERE v.job_candidate_link_id = e.job_candidate_link_id)
       AND NOT EXISTS (
            SELECT 1 FROM functional_skills_reports f
             WHERE f.job_candidate_link_id = e.job_candidate_link_id
               AND NOT EXISTS (
                    SELECT 1 FROM assessment_conversations c
                     WHERE c.job_candidate_link_id = f.job_candidate_link_id
                       AND c.mode NOT IN ('conversational', 'video_interview')))
), refunded AS (
    INSERT INTO credit_ledger
        (id, tenant_id, event_type, subunits_delta, job_candidate_link_id,
         idempotency_key, metadata_json, created_at)
    SELECT gen_random_uuid(), tenant_id, 'report_refund', units, link_id,
           'report-refund:' || id::text,
           jsonb_build_object(
               'refunds_entry', id::text,
               'reason', 'report_not_ready',
               'migration', '0173_credits_by_level'),
           now()
      FROM unready
    ON CONFLICT (idempotency_key) DO NOTHING
    RETURNING tenant_id, job_candidate_link_id, subunits_delta, metadata_json
), drawn AS (
    SELECT d.lot_id, sum(d.subunits) AS units
      FROM credit_lot_draws d
      JOIN refunded r ON d.ledger_entry_id = (r.metadata_json->>'refunds_entry')::uuid
     GROUP BY d.lot_id
), restored AS (
    UPDATE credit_lots lot
       SET remaining_subunits = least(lot.original_subunits, lot.remaining_subunits + drawn.units)
      FROM drawn
     WHERE lot.id = drawn.lot_id
       AND lot.expired_at IS NULL
       AND (lot.expires_at IS NULL OR lot.expires_at > now())
    RETURNING lot.id
)
INSERT INTO audit_log
    (id, tenant_id, actor_user_id, action, target_type, target_id, metadata_json,
     application_id, at)
SELECT gen_random_uuid(), tenant_id, NULL, 'credit_returned_report_not_ready',
       'job_candidate_link', job_candidate_link_id::text,
       jsonb_build_object(
           'credits', subunits_delta / 60,
           'refunds_entry', metadata_json->>'refunds_entry',
           'migration', '0173_credits_by_level'),
       job_candidate_link_id, now()
  FROM refunded
"""


#: As `services/credit_packs` on 2026-12-28 (a dated copy: a migration never
#: imports the application).
_FREE_MAIL_FAMILIES = (
    "gmail.", "googlemail.", "yahoo.", "ymail.", "rocketmail.", "hotmail.", "live.",
    "outlook.", "msn.", "aol.", "gmx.", "yandex.", "mail.", "zoho.", "zohomail.",
    "proton.", "protonmail.", "icloud.", "rediffmail.",
)
_FREE_MAIL_HOSTS = frozenset({"me.com", "mac.com", "pm.me"})
_SUFFIXES = frozenset({"private", "pvt", "limited", "ltd", "llp"})


def _name_key(name):
    import re

    words = re.sub(r"[^a-z0-9]+", " ", (name or "").lower()).split()
    while words and words[-1] in _SUFFIXES:
        words.pop()
    return " ".join(words) or None


def _domain_key(email):
    domain = (email or "").rpartition("@")[2].strip().lower()
    if not domain or domain in _FREE_MAIL_HOSTS or domain.startswith(_FREE_MAIL_FAMILIES):
        return None
    return domain


def _backfill_purchase_identity() -> None:
    import sqlalchemy as sa

    bind = op.get_bind()
    bind.execute(sa.text(
        "UPDATE credit_purchases p SET buyer_gstin = NULLIF(upper(btrim(t.gstin)), '') "
        "FROM tenants t WHERE t.id = p.tenant_id AND p.status = 'paid'"
    ))
    rows = bind.execute(sa.text(
        "SELECT p.id, t.name, (SELECT r.email FROM company_registrations r "
        "  WHERE r.tenant_id = p.tenant_id AND r.email_verified_at IS NOT NULL "
        "  ORDER BY r.email_verified_at DESC LIMIT 1) "
        "FROM credit_purchases p JOIN tenants t ON t.id = p.tenant_id "
        "JOIN billing_plans b ON b.id = p.pack_slug AND b.one_time WHERE p.status = 'paid'"
    )).all()
    for purchase_id, name, email in rows:
        bind.execute(
            sa.text(
                "UPDATE credit_purchases SET trial_domain_key = :d, trial_name_key = :n WHERE id = :i"
            ),
            {"d": _domain_key(email), "n": _name_key(name), "i": purchase_id},
        )


def upgrade() -> None:
    op.execute("SELECT set_config('app.bypass_rls', 'on', true)")

    # Added beside the old columns, never renamed: the release still serving
    # reads `reports` and `validity_days` until `live` moves.
    op.execute("ALTER TABLE billing_plans ADD COLUMN credits integer NOT NULL DEFAULT 1")
    op.execute("UPDATE billing_plans SET credits = reports")
    op.execute("ALTER TABLE billing_plans ALTER COLUMN credits DROP DEFAULT")
    op.execute(
        "ALTER TABLE billing_plans ADD CONSTRAINT ck_billing_plans_credits CHECK (credits > 0)"
    )
    # The Trial lasts one calendar month from purchase (build document: "one
    # month"), not 30 days; the paid plans keep the three-month rule (NULL).
    op.execute("ALTER TABLE billing_plans ADD COLUMN validity_months integer")
    op.execute(
        "ALTER TABLE billing_plans ADD CONSTRAINT ck_billing_plans_validity_months "
        "CHECK (validity_months IS NULL OR validity_months > 0)"
    )
    op.execute("UPDATE billing_plans SET validity_months = CASE WHEN one_time THEN 1 END")

    op.execute("ALTER TABLE credit_ledger DROP CONSTRAINT ck_credit_ledger_event_type")
    op.execute(
        "ALTER TABLE credit_ledger ADD CONSTRAINT ck_credit_ledger_event_type "
        f"CHECK ({_event_check(_EVENTS_AFTER)})"
    )

    op.execute(
        f"""
        CREATE TABLE {TABLE} (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            tenant_id uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
            job_candidate_link_id uuid NOT NULL
                REFERENCES job_candidate_links(id) ON DELETE CASCADE,
            job_id uuid NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
            job_level varchar(16),
            credits_needed integer NOT NULL CHECK (credits_needed > 0),
            released_at timestamptz,
            created_at timestamptz NOT NULL DEFAULT now(),
            CONSTRAINT uq_report_credit_waits_link UNIQUE (job_candidate_link_id)
        )
        """
    )
    op.execute(
        f"CREATE INDEX ix_report_credit_waits_tenant_open ON {TABLE} (tenant_id, released_at)"
    )
    scope = (
        "tenant_id = nullif(current_setting('app.tenant_id', true), '')::uuid "
        "OR current_setting('app.bypass_rls', true) = 'on'"
    )
    op.execute(f"ALTER TABLE {TABLE} ENABLE ROW LEVEL SECURITY")
    op.execute(f"ALTER TABLE {TABLE} FORCE ROW LEVEL SECURITY")
    op.execute(
        f"CREATE POLICY {TABLE}_tenant_isolation ON {TABLE} USING ({scope}) WITH CHECK ({scope})"
    )
    op.execute(f"GRANT SELECT, INSERT, UPDATE, DELETE ON {TABLE} TO pickready_app")

    op.execute(
        f"""
        CREATE TABLE {RESERVATIONS} (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            tenant_id uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
            job_candidate_link_id uuid NOT NULL
                REFERENCES job_candidate_links(id) ON DELETE CASCADE,
            job_id uuid NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
            credits integer NOT NULL CHECK (credits > 0),
            created_at timestamptz NOT NULL DEFAULT now(),
            settled_at timestamptz,
            released_at timestamptz,
            CONSTRAINT uq_report_credit_reservations_link UNIQUE (job_candidate_link_id),
            CONSTRAINT ck_report_credit_reservations_one_end
                CHECK (settled_at IS NULL OR released_at IS NULL)
        )
        """
    )
    op.execute(
        f"CREATE INDEX ix_report_credit_reservations_tenant ON {RESERVATIONS} (tenant_id) "
        "WHERE settled_at IS NULL AND released_at IS NULL"
    )
    op.execute(f"ALTER TABLE {RESERVATIONS} ENABLE ROW LEVEL SECURITY")
    op.execute(f"ALTER TABLE {RESERVATIONS} FORCE ROW LEVEL SECURITY")
    op.execute(
        f"CREATE POLICY {RESERVATIONS}_tenant_isolation ON {RESERVATIONS} "
        f"USING ({scope}) WITH CHECK ({scope})"
    )
    op.execute(f"GRANT SELECT, INSERT, UPDATE, DELETE ON {RESERVATIONS} TO pickready_app")

    op.execute(
        "ALTER TABLE credit_purchases "
        "ADD COLUMN trial_reminder_7_sent_at timestamptz, "
        "ADD COLUMN trial_reminder_1_sent_at timestamptz, "
        "ADD COLUMN buyer_gstin varchar(20), "
        "ADD COLUMN trial_domain_key varchar(255), "
        "ADD COLUMN trial_name_key varchar(255)"
    )
    for column in ("buyer_gstin", "trial_domain_key", "trial_name_key"):
        op.execute(
            f"CREATE INDEX ix_credit_purchases_{column} ON credit_purchases ({column}) "
            f"WHERE {column} IS NOT NULL"
        )
    _backfill_purchase_identity()

    # A job's credits per report come from its level: 1, 2 or 4. The STEM
    # rate of 1.5 was retired before this (every report was charged 1), so
    # such a row is set to the 1 it was charged at.
    op.execute("ALTER TABLE jobs DROP CONSTRAINT ck_jobs_credit_cost_per_report")
    op.execute("UPDATE jobs SET credit_cost_per_report = 1.0 WHERE credit_cost_per_report = 1.5")
    op.execute(
        "ALTER TABLE jobs ADD CONSTRAINT ck_jobs_credit_cost_per_report "
        "CHECK (credit_cost_per_report IN (1.0, 2.0, 4.0))"
    )

    op.execute(_REFUND_SQL)


def downgrade() -> None:
    op.execute("SELECT set_config('app.bypass_rls', 'on', true)")
    # REFUSES once a row only this revision can hold exists: dropping the new
    # ledger events would delete charges and refunds customers have seen.
    op.execute(
        """
        DO $$
        BEGIN
            IF EXISTS (SELECT 1 FROM credit_ledger
                        WHERE event_type IN ('report_ready', 'report_refund')) THEN
                RAISE EXCEPTION 'credit_ledger holds report_ready or report_refund rows; '
                    'they are customer history and cannot be removed by a downgrade';
            END IF;
            IF EXISTS (SELECT 1 FROM jobs WHERE credit_cost_per_report IN (2.0, 4.0)) THEN
                RAISE EXCEPTION 'jobs are priced at 2 or 4 credits per report by level; '
                    'the earlier constraint cannot hold them';
            END IF;
            IF EXISTS (SELECT 1 FROM report_credit_reservations
                        WHERE settled_at IS NULL AND released_at IS NULL) THEN
                RAISE EXCEPTION 'report_credit_reservations holds credits for reports being prepared';
            END IF;
            IF EXISTS (SELECT 1 FROM report_credit_waits) THEN
                RAISE EXCEPTION 'report_credit_waits holds reports waiting for credits; '
                    'release them before a downgrade';
            END IF;
        END $$
        """
    )
    op.execute(
        "ALTER TABLE credit_purchases "
        "DROP COLUMN trial_reminder_7_sent_at, DROP COLUMN trial_reminder_1_sent_at, "
        "DROP COLUMN buyer_gstin, DROP COLUMN trial_domain_key, DROP COLUMN trial_name_key"
    )
    op.execute(f"DROP TABLE {RESERVATIONS}")
    op.execute(f"DROP TABLE {TABLE}")
    op.execute("ALTER TABLE jobs DROP CONSTRAINT ck_jobs_credit_cost_per_report")
    op.execute(
        "ALTER TABLE jobs ADD CONSTRAINT ck_jobs_credit_cost_per_report "
        "CHECK (credit_cost_per_report IN (1.0, 1.5))"
    )
    op.execute("ALTER TABLE credit_ledger DROP CONSTRAINT ck_credit_ledger_event_type")
    op.execute(
        "ALTER TABLE credit_ledger ADD CONSTRAINT ck_credit_ledger_event_type "
        f"CHECK ({_event_check(_EVENTS_BEFORE)})"
    )
    op.execute("ALTER TABLE billing_plans DROP CONSTRAINT ck_billing_plans_validity_months")
    op.execute("ALTER TABLE billing_plans DROP CONSTRAINT ck_billing_plans_credits")
    op.drop_column("billing_plans", "validity_months")
    op.drop_column("billing_plans", "credits")
