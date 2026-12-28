# One credit per completed assessment (retired 2026-12-28)

Replaced by the final build document of 2026-12-27, sections 2, 11 and 15 ([../spec/BILLING.md](../spec/BILLING.md)).

- **The charge:** one completed assessment spent one credit ("one report") on completion (`credit_reconciliation.charge_completed`, ledger event `completed_assessment`), whatever the role. Now a V-HINT report uses 1, 2 or 4 credits by job level, charged when it is ready (`report_ready`).
- **The STEM price:** `stem_classification.CREDIT_COST` and `ClassificationResult.credit_cost_per_report` priced a job by classification (1.0 for both since 2026-12-07, 1.5 for STEM before). The classification remains as a label only.
- **The candidate gates (W-47):** an invitation batch and the first start were refused when the balance did not cover every open invitation and running assessment plus the new work (`credits.can_start_assessment`, `entitlements.ACTION_SEND_ASSESSMENT`, `ACTION_START_ASSESSMENT`). A candidate is no longer stopped; the report waits for credits.
- **Words:** balances were shown as "reports"; `billing_plans.reports` is now `credits` (migration 0173), one to one.
- **Draw order:** lots were spent oldest first by issue date; now the credits that end first are spent first.
- Originals: `git show 099ff60b:backend/app/services/credits.py`, `git show 099ff60b:backend/app/services/entitlements.py`, `git show 099ff60b:docs/spec/BILLING.md`.
