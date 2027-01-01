# Billing: plans, credits by job level, the Trial and the GST invoice

Decided by the owner on 2026-12-21 (walkthrough 1), amended by the final build document of 2026-12-27 (sections 1 item 2, 2, 11, 12 and 15). Built. Prices stay with register C-11 and V-48.

## Plans

Five plans, read from `billing_plans` through the billing API (`credits` column, renamed from `reports` by migration 0173). A plan is a fixed number of credits for a price excluding GST (18%). Every page says "GST is additional, as applicable." and shows price, GST and total separately before payment. Credits start only after payment, or through the free checkout while payments are off (`PAYMENTS_ENABLED`, unchanged by this work). There is no discount code, no price change option, and no "Talk to us", "contact sales" or "custom price" in the product or on the pricing page.

| Plan | Price | Credits | Entry Level or Junior reports | Managerial reports | Leadership or CXO reports | Credits last |
|---|---|---|---|---|---|---|
| Trial | 9,999 | 20 | 20 | 10 | 5 | One calendar month from purchase, once per company |
| Starter | 24,000 | 48 | 48 | 24 | 12 | Carry forward three calendar months |
| Growth | 52,800 | 110 | 110 | 55 | 27 | Carry forward three calendar months |
| Scale | 1,19,600 | 260 | 260 | 130 | 65 | Carry forward three calendar months |
| Pro | 2,42,000 | 550 | 550 | 275 | 137 | Carry forward three calendar months |

Every balance is shown in credits. One report was one credit, so balances converted one to one (the ledger's 60 sub-units per credit are unchanged).

## Credits by job level

| Level | Credits for one report |
|---|---|
| Entry Level, Junior | 1 |
| Managerial | 2 |
| Leadership, CXO | 4 |

`models/billing.credits_for_level` is the one table. The level's credits are fixed on the job when it is published: `POST /jobs/{id}/publish` calls `credits.fix_job_credit_cost`, which writes `jobs.credit_cost_per_report` (1, 2 or 4, CHECK in migration 0173) from `job_vhint_settings.job_grade`. A job published with no level is priced at 1 and logged (`credits.job_level_missing_at_publish`). Jobs published before 2026-12-28 keep the 1 credit they were published at. The STEM classification no longer prices anything (`stem_classification.credit_cost` survives only because applied migration 0096 imports it; `tests/test_job_level_credit_rates.py` sweeps the rest).

## When credits are used

- Only when a V-HINT report is ready and visible to the company: `credits.charge_report` runs in the transaction that writes the `vhint_analyses` row (`vhint/generation.generate`). Credits used = 1 report x the job's credits. Once per application: a report rewritten for new settings, or one already paid for under the old completion charge, is not charged again (the sum of `completed_assessment`, `report_ready` and `report_refund` rows for the application decides).
- Never at upload, matching, the assessment email, the start, or the completion. A report that fails or never becomes ready uses nothing. A job on hold, closed or older than 30 days uses nothing except a report that becomes ready.
- The charge is never refused; the balance may go below zero when reports become ready at once. Credits that end first are spent first (`credit_lots.draw_fifo` orders by expiry, a never-expiring lot last).
- The ledger row records the job, its level, the credits and who sent the assessment (`metadata_json`: `job_id`, `job_level`, `credits`, `sent_by`), so usage by job, level and month is a query (section 15).

## Reports waiting for credits

- A candidate is never stopped for want of credits: sending and starting an assessment ask no credit question (`entitlements` keeps only `create_job` and `billable_ai_work`).
- When a candidate finishes, the report's credits are reserved before any model work (`credits.reserve_report` in `pickready.run_functional_assessment`), atomically per company: an advisory lock on the tenant (`locks.CREDIT_GATE`) held to the commit, so two candidates finishing at once with credits for one cannot both proceed. The V-HINT writer reserves again (renewing a released reservation) after its gate and lease and before its model call, and waits for credits the same way. The reservation (`report_credit_reservations`) is settled by the charge in the transaction that writes the report (clearing any earlier release), and released when grading or the writer fails on its last attempt, so a failed report uses nothing; one neither settled nor released within seven days no longer holds credits. The available balance, shown in the corner, the job hint and the billing page, is the ledger less the active reservations.
- A report that cannot be reserved waits: recorded in `report_credit_waits` with its date, once per application, and released when it is reserved.
- The company sees "Assessment completed. Buy a plan to receive the report." on that candidate (`vhint/reading.STATE_WAITING_FOR_CREDITS`, and the report status of the tables through `reading.standing`).
- Every grant dispatches `pickready.release_held_assessments` after its commit, so the report is prepared automatically once credits are added; the hourly sweep repairs a lost invoke.

## The corner and the job hint

- `GET /billing/credit-chip` feeds the top right of every company page: "84 credits | 62 days left | Buy plans". The days are to the nearest expiry; clicking them lists every expiry date. The corner refreshes every minute while the tab is visible, on focus and after a purchase (`components/billing/credit-chip.tsx`). It is shown, and asked for, only for a role that holds `view_billing`.
- `GET /billing/credit-hint?level=` feeds the job creation page: the credits for one report at the chosen level and how many reports the balance allows (`components/billing/job-credit-hint.tsx`); asked for only by a role that holds `view_billing`.
- Uploads are free: the billing page shows the candidates added this month with "Fair use applies". There is no limit.

## Find the right plan

`frontend/lib/plan-finder.ts`, simple arithmetic: hires x candidates for each hire (5 to start) x credits for the level = credits needed. The result shows only after ENTER (or the Enter key) and clears when a number changes. It is one plan, never a mix: the smallest that covers the need, above 550 credits Pro with "You can buy more credits when you need them.", with its price, credits and button (change document of 2026-12-31). The Trial only for a company that has not used it. Shown on the pricing page (the button opens the company login with the plan) and the billing page (the button pays for that plan there); the client can always choose any plan.

## From Buy Now to the company page

Owner, 2026-12-31. Buy Now and Start Trial open `/company/login?plan=<plan id>` on the Company side. The plan travels only in the address (`frontend/lib/chosen-plan.ts`) and only preselects: prices, availability and every purchase are the server's, and nothing is bought until Buy is pressed.

- A new company presses Register your company. The registration form and the email code are unchanged; the payment step then shows the chosen plan first, and after payment and the password the company page opens with the credits.
- A registered company signs in, or is already signed in, and `/org/billing?plan=<plan id>` opens with that plan first. After a payment the server confirmed, the company page opens. A payment that was closed or not confirmed stays on the billing page.
- A company that has used its Trial is told "Your company has already used its Trial. It is available once for each company. Please choose another plan." above the other plans.
- Without `manage_billing` the plan is shown but cannot be bought: "Ask your Company Admin to buy a plan." Without `view_billing` the page says billing is not part of their access. A candidate's sign-in ignores the plan.
- A plan id that is malformed or not published is ignored, and the ordinary page opens.

## The Trial

- One calendar month from purchase (`billing_plans.validity_months = 1`, migration 0173), once per company. A Trial is refused only when another account already bought one with the same verified registration email domain (the domain of `company_registrations.email`, proved at code verification). Free and shared mail families never count, under any country suffix (gmail., googlemail., yahoo., ymail., hotmail., live., outlook., msn., aol., gmx., yandex., mail., zoho., proton., protonmail., icloud., rediffmail., and me.com; `credit_packs.FREE_MAIL_FAMILIES`). The same normalised company name (lowercase, punctuation removed, trailing "private", "pvt", "limited", "ltd", "llp" removed) or the same GSTIN on another account's Trial is allowed, never withheld at settlement, and recorded for a person to review (`trial.review name_match` or `gstin_match` log and a `trial_review_name_match` or `trial_review_gstin_match` audit row). The keys are stored on the paid Trial (`credit_purchases.trial_domain_key`, `trial_name_key`, migration 0173, backfilled with the same rule). Every Trial refusal reads "The Trial is available once for each company.", naming nobody. The check runs only at checkout and settlement, under an advisory lock on the domain key (`locks.TRIAL_IDENTITY`); settlement asks again under it before granting, and a captured payment it refuses goes to the existing refund log. The price list (`GET /billing/plans`) reads only the company's own purchases. The invoice prints the GSTIN stored on the purchase at settlement (`buyer_gstin`). Every GSTIN change on the billing details is audited from what to what. No carry forward and no extension. An assessment already started can finish; its report waits for credits if the Trial has ended.
- Checkout (`credit_packs.create_purchase`, the free grant and the demo grant) takes an advisory lock per company, then refuses with 422 and "The Trial is available once for each company." Settlement re-checks under the same lock. Two gateway orders opened before either was paid can both be paid; the first to settle is granted, the second grants nothing and is logged at error level (`billing.second_trial_payment_needs_refund`) for a manual refund.
- Reminders 7 days and 1 day before the end: settling a Trial schedules `pickready.send_trial_reminders` at both moments (`schedule_once_after_commit`). The sweep stamps `credit_purchases.trial_reminder_7_sent_at` or `trial_reminder_1_sent_at` and queues the formal `trial_ending` email through the outbox, each once.

## The returned credit (item 2)

Migration 0173 returned every credit charged at completion for an application with no ready report (no V-HINT Analysis, unless its graded report is an older standalone report): a `report_refund` ledger row keyed on the charge it returns, the drawn sub-units back on their lots while those are live, and one `credit_returned_report_not_ready` audit row each. If the report later becomes ready it is charged by level.

## Expiry is a ledger entry

A grant opens a credit lot with an expiry. `credit_lots.expire_due` writes an `expiry` ledger row and zeroes the lot when the date passes; the grant row is never touched. The Trial's lot expires one calendar month after it opens (a Trial sold in days before 2026-12-28 keeps its 30 days); nothing else about expiry differs.

## The GST tax invoice

One renderer, `services/gst_invoice.py`, in the owner's template (`gst-invoice-format.pdf`): used for plan purchases (`credit_packs.render_invoice_pdf`) and legacy monthly charges (`monthly_plans.charge_invoice`). A4, one page, generated on request and attached to the purchase email. Downloaded from the company's billing page for each paid purchase (`GET /billing/purchases/{id}/invoice`); another company's purchase and an unpaid one are the same 404.

Contents: supplier block, **TAX INVOICE**, bill to (legal name, address, GSTIN, state and code), invoice number (`RP-YYYY-NNNNNN`), date (India), place of supply, supply type (intra-state or inter-state), reverse charge (No), a line table (description "Vivekium credits: <plan>", SAC, quantity, unit, rate, discount, taxable value, GST %, CGST, SGST, IGST, amount), totals with round off and grand total, the amount in words (lakh, crore), bank details when configured, terms, and the signature blocks. "Ship to" and the transporter copies of the template are for goods and are left out.

Tax. The supplier is in Telangana (code 36). A buyer whose place of supply is Telangana pays CGST 9% and SGST 9%; any other state pays IGST 18%. Place of supply is the state the company chose, else the state in its GSTIN, else (no address on record) the supplier's own state. Amounts are integer paise. The grand total is the stored `total_inr`; the round off is its difference from the exact total of the lines, and an invoice whose stored total differs from its lines by a rupee or more is refused rather than printed.

The bill-to name and address are read when the invoice is downloaded, so a company that completes them later gets them on the invoice; the GSTIN is the one stored on the purchase at settlement. Amounts, term and number come from the stored purchase row. The company sets its details on the billing page (`GET` and `PUT /billing/details`, `manage_billing` to write): legal name, address, GSTIN (15 character format, state digits must match the chosen state) and state. They live on `tenants` (`billing_legal_name`, `billing_address`, `billing_state_code`, `gstin`).

### Supplier settings

Varpitech Private Limited, Tower 9, 13th Floor, Raheja Mindspace, Hitec City, Hyderabad, Telangana is in code. Everything else is configuration with no committed value (`.env.example`): `READYPICK_GSTIN`, `INVOICE_SUPPLIER_PIN`, `INVOICE_SUPPLIER_PHONE`, `INVOICE_SUPPLIER_EMAIL`, `INVOICE_SAC_CODE`. A missing value is left off the page, never replaced by a placeholder. In production every invoice issued with a gap logs `gst_invoice.supplier_incomplete` at error, naming the missing settings, so a paying customer still receives an invoice while the owner supplies the values (decision of 2026-12-21). `INVOICE_BANK_NAME`, `INVOICE_BANK_ACCOUNT` and `INVOICE_BANK_IFSC` print a bank block when all three are set (`INVOICE_UPI_ID` optional); setting some but not all stops the process starting.

## Not built

- Automatic refund of a second paid Trial.
- A usage limit on uploads (fair use is recorded, not limited).
- A check digit test on the GSTIN (the format is checked; the GST portal is the authority).
- A configured SAC code has no default: the owner supplies it.
