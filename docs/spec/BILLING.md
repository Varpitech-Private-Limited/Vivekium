# Billing: plans, the Trial and the GST invoice

Decided by the owner on 2026-12-21 (walkthrough 1). Built. Prices and the report rule stay with register C-11, V-48 and V-39.

## Plans

Five plans, read from `billing_plans` through the billing API. A plan is a fixed number of reports for a price excluding GST (18%). One report is one credit.

| Plan | Reports last |
|---|---|
| Trial, shown to customers as **First Time Purchase** | 30 days from purchase |
| Starter, Growth, Scale, Pro | Three calendar months from purchase |

`billing_plans.validity_days` (30 for the Trial, NULL for the rest) overrides the three-month rule. The term is copied onto the purchase (`credit_validity_days`, or `credit_validity_months`) so an invoice downloaded later states the term sold. A purchase made before 2026-12-21 keeps its three months.

## When a report is charged

- One completed assessment spends one credit, once, on completion. The ledger write carries an idempotent key, so a retried completion charges nothing more (V-39, PRD section 12).
- An assessment that ends without completing spends none, including an interview ended because its questions could not be written (`end_reason = 'generation_failed'`).
- **Restart (W-106, built, release pending).** An assessment not yet completed when the AI interview ships restarts in the new format with fresh time and new questions. The credit fields are untouched and no second credit is used; the one charge still happens on completion. A test of each in-progress state proves there is no double charge.

## The Trial is bought once per company, ever

- Checkout (`credit_packs.create_purchase`, the free grant and the demo grant) takes an advisory lock per company, then refuses with 422 and "The Trial can be bought once per company, and this company has used it. Choose another plan." when a paid Trial exists. Two requests at once: the second waits and is refused.
- Settlement re-checks under the same lock. Two gateway orders opened before either was paid can both be paid; the first to settle is granted, the second grants nothing and is logged at error level (`billing.second_trial_payment_needs_refund`) for a manual refund. There is no automatic refund (no refund call exists in `services/razorpay.py`).
- `GET /billing/plans` returns `available: false` for a used Trial. The billing page shows it disabled with the reason; the Investment page and registration show the First Time Purchase label.

## Expiry is a ledger entry

A grant opens a credit lot with an expiry. `credit_lots.expire_due` writes an `expiry` ledger row and zeroes the lot when the date passes; the grant row is never touched. The Trial's lot expires `validity_days` after it opens; nothing else about expiry differs.

## The GST tax invoice

One renderer, `services/gst_invoice.py`, in the owner's template (`gst-invoice-format.pdf`): used for plan purchases (`credit_packs.render_invoice_pdf`) and legacy monthly charges (`monthly_plans.charge_invoice`). A4, one page, generated on request and attached to the purchase email. Downloaded from the company's billing page for each paid purchase (`GET /billing/purchases/{id}/invoice`); another company's purchase and an unpaid one are the same 404.

Contents: supplier block, **TAX INVOICE**, bill to (legal name, address, GSTIN, state and code), invoice number (`RP-YYYY-NNNNNN`), date (India), place of supply, supply type (intra-state or inter-state), reverse charge (No), a line table (description "Vivekium reports: <plan>", SAC, quantity, unit, rate, discount, taxable value, GST %, CGST, SGST, IGST, amount), totals with round off and grand total, the amount in words (lakh, crore), bank details when configured, terms, and the signature blocks. "Ship to" and the transporter copies of the template are for goods and are left out.

Tax. The supplier is in Telangana (code 36). A buyer whose place of supply is Telangana pays CGST 9% and SGST 9%; any other state pays IGST 18%. Place of supply is the state the company chose, else the state in its GSTIN, else (no address on record) the supplier's own state. Amounts are integer paise. The grand total is the stored `total_inr`; the round off is its difference from the exact total of the lines, and an invoice whose stored total differs from its lines by a rupee or more is refused rather than printed.

Bill-to is read when the invoice is downloaded, not frozen at purchase: a company that completes its details later gets them on the invoice. Amounts, term and number come from the stored purchase row. The company sets its details on the billing page (`GET` and `PUT /billing/details`, `manage_billing` to write): legal name, address, GSTIN (15 character format, state digits must match the chosen state) and state. They live on `tenants` (`billing_legal_name`, `billing_address`, `billing_state_code`, `gstin`).

### Supplier settings

Varpitech Private Limited, Tower 9, 13th Floor, Raheja Mindspace, Hitec City, Hyderabad, Telangana is in code. Everything else is configuration with no committed value (`.env.example`): `READYPICK_GSTIN`, `INVOICE_SUPPLIER_PIN`, `INVOICE_SUPPLIER_PHONE`, `INVOICE_SUPPLIER_EMAIL`, `INVOICE_SAC_CODE`. A missing value is left off the page, never replaced by a placeholder. In production every invoice issued with a gap logs `gst_invoice.supplier_incomplete` at error, naming the missing settings, so a paying customer still receives an invoice while the owner supplies the values (decision of 2026-12-21). `INVOICE_BANK_NAME`, `INVOICE_BANK_ACCOUNT` and `INVOICE_BANK_IFSC` print a bank block when all three are set (`INVOICE_UPI_ID` optional); setting some but not all stops the process starting.

## Not built

- Automatic refund of a second paid Trial.
- A check digit test on the GSTIN (the format is checked; the GST portal is the authority).
- A configured SAC code has no default: the owner supplies it.
