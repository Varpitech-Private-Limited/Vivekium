# Owner walkthrough: release of 2026-12-21

**Status:** measurement. Rows W-57 to W-71 of [the register](../decisions/REGISTER.md). Merge `749ba661` ([PR 178](https://github.com/Varpitech-Private-Limited/Vivekium/pull/178)), release run 50712524054.

| Check | Result |
|---|---|
| CI on the merged tree | 23 checks passed, none failed (backend shards, golden journey, harness, frontend tests, design gate, build, CodeQL) |
| Release run | Success, smoke test and served digest included; finished 02:31 UTC |
| Migrations | `0154_leadership_three_fields` to `0160_candidate_walkthrough` (0155 to 0160), in the migrate function's log |
| Tracebacks, error-level lines, missing columns, import errors, timeouts in the api, worker, worker-long, web and webhooks logs since 02:28 UTC | None |
| CloudWatch alarms | 33 OK, 1 in alarm: `vivekium-bulk-dead-letters`, one message from 2026-12-20 15:11 UTC, before this release (the `index_document` connection failure this release fixes) |
| Public pages `/`, `/report`, `/company`, `/investment`, `/demo`, `/why` | 200; none contains "in plain words", "fictional candidate", "sample wording", "One analysis per candidate", "Powered by agentic AI", "One-time purchase" or the city hero; `/company` carries the founder's Recruitrix.ai sentence |
| Sign in, in a browser | Three roles (Company, Candidate, Vivekium Staff), Google on Candidate only, "By Applied Agentic AI" |
| `GET /api/v1/search`, `/companies/me/profile/research/{id}` signed out | 401 (routes exist) |
| `GET /api/v2/assessments/jobs/{id}/swot-analysis` | 404 (removed) |

**Not checked live:** the signed-in company workspace, a candidate starting an assessment end to end in production, a real company research run (Tavily extract and the model), Google or Microsoft mailbox sign-in, and a real invoice download. These were exercised in the test suites and the golden journey only.

**Owner items:** the invoice supplier settings (`READYPICK_GSTIN`, `INVOICE_SAC_CODE`, `INVOICE_SUPPLIER_PIN`, `INVOICE_SUPPLIER_PHONE`, `INVOICE_SUPPLIER_EMAIL`) are not set in SSM; invoices print without them and log `gst_invoice.supplier_incomplete`.

**Rollback:** `rollback.yml` moves the `live` alias back. The migrations add columns and tables only (the SWOT tables stay, pending row 32), so the previous release reads the new schema.
