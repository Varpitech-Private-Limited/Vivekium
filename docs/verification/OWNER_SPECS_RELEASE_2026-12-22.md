# Job access, Intelligence Dashboard and website text: release of 2026-12-22

**Status:** measurement. Rows W-76 to W-83 of [the register](../decisions/REGISTER.md). Merge `858061b3` ([PR 182](https://github.com/Varpitech-Private-Limited/Vivekium/pull/182)), release run 50878238945, live at about 00:56 IST.

| Check | Result |
|---|---|
| CI on the merged tree | Every required check passed (four backend shards, golden journey, harness, previous release on the new schema, frontend, CodeQL, image and security scans) |
| Local backend suite | 10,125 passed, 0 failed, 1 skipped, 2 expected failures, in four shards on fresh databases; two later fixes ran with their own regression tests and in CI |
| Security review | An independent read-only review of the merged branch; every confirmed finding fixed with a regression test, then checked again by the same reviewer |
| Signed-in screens | Driven locally against the real API as owner, Company Admin, recruiter and CEO; no failed call except the intended 404 for a job the person is not on |
| Release run | Success |
| Migrations | `0162_job_access_foundation`, `0163_job_access_seed`, `0164_intelligence_layer`, in the migrate function's log, no error |
| Public pages `/`, `/why`, `/report`, `/company`, `/humalligence`, `/clients`, `/insights`, `/investment`, `/demo`, `/login`, `/privacy`, `/terms`, `/employers` | 200 with the new headings; "Applied Agentic AI" no longer on the home page |
| New routes signed out (`/intelligence/overview`, `/intelligence/configuration`, `/approvals`, `/companies/me/access/ceilings`, `/jobs/{id}/team`, `/jobs/{id}/access`) | 401 |
| `GET /api/v1/intelligence/dashboards` | 404 (removed) |
| Errors in the api, web, worker, worker-long, webhooks and migrate logs since the release began | None |
| CloudWatch alarms | 32 OK, 2 in alarm at 00:59 IST. `vivekium-bulk-dead-letters` has been in alarm since 2026-12-20, before this work. `vivekium-database-at-max-capacity` rose at 00:56 IST on readings that began at 00:41, before the merge and 14 minutes before the migration; capacity was back to 0.5 of 4 at 00:59 with processor use near 20 percent. It also rose for one minute at 02:51 IST on 2026-12-21, during an earlier release |

**Not checked live:** any signed-in page in production, a real company's figures after the backfill, an approval, a share or a download by a real user, and the new consent text in a real assessment.

**Not built:** limiting a team member to named candidates or report sections (OPEN O-A2). `export_records` and `download_bgv_documents` exist and no company route uses them yet.

**Owner items:** a lawyer's review of the Privacy and Terms text (OPEN O-L1); add colleagues to the jobs they work on, because staff now see only those; enter the HR configuration the dashboard asks for.

**Rollback:** `rollback.yml` moves the `live` alias back. The migrations only add tables, columns and rows, so the previous release reads the new schema. A rollback restores the old, wider access.
