# Database rules

**Status:** current. **Reviewed:** 2026-12-26. Loaded on demand by `.claude/rules/database.md`.
**Scope:** `backend/app/models/`, `backend/alembic/versions/` (head `0173_billing_fk_restrict`; linear chain, `alembic heads` is one; `0127` was never used), RLS, grants.

## Tenant isolation

- Every tenant-scoped query goes through the RLS-aware session. A hand-written `WHERE tenant_id = ...` is defence in depth, never the only protection. A cross-tenant read answers 404.
- Application role: `pickready_app` (own credential, NOINHERIT; only the migration job holds the owner role through `POSTGRES_MIGRATION_ROLE`). The app cannot run DDL and cannot UPDATE or DELETE `audit_log`.
- Workers: `tenant_worker_session(tenant_id)` for `rls="tenant"` tasks; `resolve_tenant_id(kind, id)` is the one bypass read of a tenant. Every cache key contains the tenant id (`test_cache_tenant_keying.py`).
- `set_config('app.bypass_rls','on',true)` is transaction-local. Probing with it outside a transaction reads zero rows and looks like an empty database. Pass `false` for a session-level setting.
- A self-registered candidate (`tenant_id` or `source_tenant_id` NULL) is visible to a tenant session only by `consent_databank` or by that tenant's own `job_candidate_links` row (0149). The bypass paths (candidate portal, workers, owner console) see all; a tenant route reading a candidate by id also checks the link itself.
- FORCE RLS binds the table owner too: a count outside the bypass scope reads zero over a full table. Prove a guard can see rows before trusting its count.

## Migrations

- Tenants are never deleted: `services/tenant_deletion.archive_tenant` sets status `deleted` (W-43), so the `ON DELETE CASCADE` foreign keys onto `tenants` never fire in the product. Billing and credit rows (`billing_transactions`, `credit_ledger`, `credit_purchases`, `credit_lots`, `credit_lot_draws`) are `ON DELETE RESTRICT` onto `tenants` and their ledger and lot parents (0173, SEC-D11): a delete is refused while one names the parent. A test removes a tenant only through `harness/tenant_cleanup.purge_tenants_sql` (the harness world teardown and every test), which deletes those rows in the same statement.
- Every schema change is an Alembic migration, checked in. No manual production edits. A new table exports from `models/__init__.py` and carries its RLS policy and grant. 0014's default privileges grant UPDATE on every new table to the app role: omitting UPDATE from a GRANT omits nothing; REVOKE it.
- A live-data migration converts in place; never delete and re-insert rows that other rows cascade from.
- Never an irreversible drop of a table that may hold customer rows. A table proven empty may be dropped by a migration that counts first and raises. See [../operations/LEGACY_TABLES.md](../operations/LEGACY_TABLES.md) for what was dropped and what is kept as history.
- A migration is a dated record. Do not edit an applied one.
- All pending migrations run in one transaction, so a backfill holds every lock taken before it and the lock grows with the rows: 0166 held ACCESS EXCLUSIVE on `job_candidate_links` for 38.6 s at 100,000 applications (about 36 s the backfill, 2.7 s without rows).
  Above roughly 10,000 applications such a backfill belongs in its own batched step.
- Expand, then contract. The release migrates before `live` moves and a rollback keeps the newer schema, so the previous release must keep working on it. A new migration that drops, renames or retypes a column or table, or makes a column NOT NULL without a server default, carries `# contract-after: release-YYYYMMDD-<sha12>` naming the release that already stopped using it; `scripts/release/check_migrations.py` fails the pull request otherwise (CICD-14).

## Design rules that have cost defects

- **Derive, never store**, what depends on facts written at different times: posting status, profile age, BGV status, the rank key, who is "new". A stored copy needs a re-derivation nobody remembers.
- **Insert-only where history matters.** `functional_skills_reports`, `report_dimensions`, `job_skill_snapshots`, `coding_question_keys`, leadership versions, `candidate_consent_events`, `bgv_contact_corrections` and `review_dispositions` refuse UPDATE (revoked grant plus trigger where noted). A foreign key onto an insert-only table is an UPDATE waiting for the day the parent is deleted: the trigger must name the referential action (0131 admits exactly one nested `ON DELETE SET NULL` of `locked_by_link_id`). Rotating the app credential (`app/scripts/provision_app_db_role.py`) re-grants on ALL TABLES and then re-revokes `INSERT_ONLY_REVOKES`; a migration that revokes from the app role adds its table there too, or `tests/test_insert_only_grants.py` fails (SVC-13, X-08).
- **Soft delete under a UNIQUE constraint is a 500 with a date on it.** Revive the soft-deleted row; never re-insert. Adding a name already present is idempotent; a rename onto an occupied name is a 409 naming it. Move checks the target bucket first.
- **One row of any kind proves a generator landed.** "Emptied by a human" is not "never generated": ask the table without the `is_active` filter.
- A CHECK constraint must match its one writer's vocabulary (the `evaluations.confidence` CHECK once refused `moderate`). A column whose default lands at INSERT is `None` before flush.
- Consent history never lives in a table that survives erasure; `audit_log.candidate_id` has no foreign key on purpose and survives `cascade_erasure`.
- A table read by no code and written by no code is history. Say so in [../operations/LEGACY_TABLES.md](../operations/LEGACY_TABLES.md); do not leave it ambiguous.

## Verifying database changes

- Assert committed state from a second connection after the response: a response body describes the session, not the table.
- Real-Postgres tests for every `rls="tenant"` task and every policy. `scripts/test.sh` drops and recreates `readypick_test`: never run two suites against one database.
