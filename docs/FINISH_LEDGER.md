# Finish ledger (2026-12-19)

Branch `finish/vivekium-final` from `origin/main` 71c31d0d. Resume protocol: read this file, continue from the first row that is not DONE.

Statuses: TODO, IN_PROGRESS, DONE (proof), FAILED (exact error).

## Ownership map (no two lanes edit the same files)

| Lane | Branch | Owns |
|---|---|---|
| L-W8 roles | `finish/w8-roles` | `backend/app/services/role_hierarchy.py`, staff routes in `backend/app/api/companies.py`, new migration `0152_staff_hierarchy`, `frontend/app/(org)/org/staff/`, `frontend/lib/staff-roles.ts`, `docs/ROLES.md`, new tests `backend/tests/test_staff_hierarchy*.py` |
| L-W7 leaders | `finish/w7-leaders` | `backend/app/api/leadership.py`, new `backend/app/api/leader_inputs.py`, `backend/app/services/leadership/`, new models + migration `0153_leader_inputs`, publish/apply/outreach/invite gate call sites, leader email templates, `frontend/app/(org)/org/jobs/[id]/` leader tab, new `frontend/app/leader/[token]/`, tests |
| L-W6 website | `finish/w6-website` | `frontend/app/(public)/**`, `frontend/components/landing/**`, `frontend/lib/site.ts`, `frontend/next.config.js` redirects, public assets under `frontend/public/landing/` |
| L-W9 org sweep | `finish/w9-terms` | "credits" wording and agent names in `frontend/app/(org)/**` (except staff, jobs/[id] leader tab), `frontend/app/(super-admin)/**`, `frontend/components/billing/**`, `frontend/components/job-skills*`, `job-swot-analysis*`, `role-type-badge*`, `candidate-ranking-table*`, candidate five stages in `frontend/app/(candidate)/**`, rollover/trial logic in `backend/app/services/credit_packs.py` |
| L-W1 demo | `finish/w1-demo` | new `frontend/app/(demo)/**`, new `frontend/lib/demo-sim/**`, new `frontend/public/demo/**`, `frontend/proxy.ts` demo-host routing, `docs/DEMO_COVERAGE.md`, `scripts/check-demo-coverage.mjs` |
| Orchestrator | `finish/vivekium-final` | rename (W2), ledger, merges, docs move (W4), deploy (W3), report |

Migration chain: `0152_staff_hierarchy` (down `0151_tenant_archive`), `0153_leader_inputs` (re-chained to `0152` at merge).

## Rows

| ID | Area | What's wrong | Fix | Status | Proof |
|---|---|---|---|---|---|
| R-001 | Local dev | Docker containers and pg17 volume deleted | Rebuilt stack, migrations to head | DONE | `/health` `{"status":"ok","database":"ok","cache":"ok"}`, frontend 200, `alembic current` head |
| R-002 | Dev script | `upgrade-postgres.sh` refuses every complete dump (marker check on last line) | Check last 5 lines | DONE | commit 689396e7; rerun reached restore step |
| R-003 | Frontend tests | 24 tests fail on Node 26 (`window.localStorage` undefined) | `--no-experimental-webstorage` in vitest | DONE | `components/assessment` 133 passed |
| R-004 | Backend tests | `scripts/test.sh` needs `python` on PATH (exit 49 without it) | Run with `backend/.venv/Scripts` on PATH. Baseline taken from CI, local full run stopped at 9% to free the shared test stack | DONE | CI run 49878704187 on 71c31d0d: success |
| R-010 | W2 rename | "Client-Org Portal" in `org/layout.tsx:195`, `showcase-screens.tsx:96`, comments, `docs/spec/RBAC_SPECIFICATION.md` | Spec, seed and tests done by the orchestrator; `org/layout.tsx` in L-W9, showcase deleted in L-W6, backend comments in L-W8. Applied migration `0002` keeps its comment | DONE | `git grep -iE "client[ _-]?org"` outside history: only applied migration `0002`; "Customer Portal" also replaced |
| R-020 | W8 | No last-owner protection, ownership transfer, reporting lines, org chart, role-change audit action, `docs/ROLES.md` | Build in L-W8 | DONE | 153 role tests passed on a real database (`test_staff_hierarchy.py`, `test_privilege_escalation.py`) |
| R-030 | W7 | No leader guest invites, statuses, conflict surface, role brief, confirm step, server gate, leader emails | Build in L-W7 | DONE | CI full run 50529670611: every backend shard, the golden journey, the harness and "previous release on the new schema" passed |
| R-040 | W5 | Landing `ProductShowcase` + `showcase-screens.tsx` + `ProductGallery` leak product UI | Delete components and assets | DONE | Components and 7 SVGs deleted; `website-spec.test.tsx`; `docs/verification/finish-2026-12-19/www-home-*.jpeg`. Live check in R-080 |
| R-041 | W6 | Company page lacks six sections | Rebuild per Appendix A | DONE | `website-spec.test.tsx`; `www-company-*.jpeg`. Live check in R-080 |
| R-042 | W6 | Report page has elements to remove | Per Appendix A §3 | DONE | `website-spec.test.tsx`; `www-report-*.jpeg`. Live check in R-080 |
| R-043 | W6 | Why page shows agent names, three outcome rows | Seven-spoke wheel | DONE | `website-spec.test.tsx`; seven taps at 390px each show their description; `www-why-*.jpeg`. Live check in R-080 |
| R-044 | W6 | Terms say "credits", Starter one-time top-up | Rewrite per Appendix A §5 | DONE | `website-spec.test.tsx`, `investment-section.test.tsx`; `www-terms-*.jpeg`, `www-investment-*.jpeg`. Live check in R-080 |
| R-045 | W6 | `/about` stale (Recruitrix customer counts, credits) | Merge into `/company`, 301 | DONE | `GET /about` 308 to `/company`. Live check in R-080 |
| R-046 | W6 | Demo form has no consent line at mobile number | Add consent line | DONE | `website-spec.test.tsx`; `www-demo-*.jpeg`. Live check in R-080 |
| R-047 | W6 | HITEC CITY ASCII art in footer | Delete | DONE | `ascii-skyline.tsx` deleted. Live check in R-080 |
| R-048 | W6 | `llms.txt` and `/docs` say credits | Reports | DONE | `llms.txt` fixed; `/docs` retired (F-11), 307 to `/why`. Live check in R-080 |
| R-050 | W9 | "credits" across org billing, layout, jobs, badges, admin | "reports" | DONE | Merged `finish/w9-terms`; `vitest` 946 passed |
| R-051 | W9 | Agent name "Sutra" in `job-skills.tsx`, `job-swot-analysis.tsx` | Plain wording | DONE | Merged `finish/w9-terms`; `job-skills.test.tsx` |
| R-052 | W9 | Candidate status not in five stages | Applied, In process, Action needed, Decision, Closed | DONE | `frontend/lib/candidate-stage.ts`, test reads the backend enum (13 statuses) |
| R-053 | W9 | Rollover three months from purchase, Trial once per customer: verify backend | Fix if wrong, tests | DONE | `backend/tests/test_plan_terms.py`; 247 billing tests passed; Trial race closed for free checkout |
| R-060 | W1 | No demo simulation | Build demo app on demo host | DONE | Candidate and BD portals merged; 73 demo tests; 23 addresses at 1440 and 390 with no off-origin request |
| R-070 | W4 | Old docs at top level; stale README | Move to `docs/history/`, rewrite README | DONE | 32 documents moved, links checked; `ARCHITECTURE.md`, `DEPLOYMENT.md`; README refreshed |
| R-080 | W3 | Deploy finish branch via main and smoke-test live | Released twice through `release.yml` | DONE | `release-20261219-0b7fd80324b3`, `release-20261219-0891ce6235ef`; see FINISH_REPORT |
| R-005 | Local dev | Dev database empty | Seeded with `app.scripts.seed_dev_data` | DONE | 21 users, 32 jobs; 19 pages probed: 200, or 307 to login for portals |
| R-049 | W3 | Every marketing page logged `401 /auth/me` for signed-out visitors | Session probe waits until a page that needs it | DONE | `auth-context.test.tsx`; 10 pages at 1440 and 390: zero console errors, zero failed requests, zero overflow, 21 internal links OK |
| R-054 | W6 | Public `/docs` published that plaintext secrets exist, and stale infrastructure | Page retired | DONE | commit in `finish/vivekium-final`; F-11 |
| R-061 | W1 | Company Workspace and Provider demo portals | Both halves merged; CI fails on any page without a demo twin | DONE | 56 real pages, 47 simulated, 9 reading-only, 0 pending; 18 browser journeys at 1440 and 390; `vitest` 1046 passed. Live check in R-080 |
| R-071 | W4 | Unused code and packages in the frontend | 7 files, 7 packages and 5 motion helpers removed (knip) | DONE | `tsc`, `eslint`, `vitest` 946 passed; backend `check-dead-code.py`: "No dead code" |
| R-081 | W3 | Web image failed its scan: busybox CVE-2026-124747 has no arm64 fix in Alpine | Image moved to Debian slim | DONE | Trivy exit 0 on the built image; it serves every public page and the demo host |
| R-082 | W3 | Web image could not build: a demo test imported a script outside `frontend/` | Script moved to `frontend/scripts/` | DONE | Local production build exit 0 |
| R-090 | W8 | Permissions above the RBAC ceiling were advertised as refused but accepted by the API | `rbac.has_capability` enforces the ceiling; Company Admin and HR Head may manage staff below them (W-53) | DONE | Same 153 tests; every ceiling row refused from all three sources |
| R-091 | W9 | Click-through of every real portal at 1440 and 390 | `finish/w9-sweep-org` (12 groups of defects fixed) and `finish/w9-sweep-rest` (R-094) | DONE | `vitest` 1066 passed on the merged tree; 303 selected backend tests; 135 and 73 screenshots. Not exercised: live models, real mail, recorded assessments, real identity-provider sign-in |
| R-092 | Local dev | The local backend pointed at the live mail relay | The compose file now sends mail to a dead loopback port; the text stays in `email_log` | DONE | `email_log` was empty when found |
| R-093 | Local dev | Nobody could sign in on the Docker stack (no session store), and uploads had no storage | DynamoDB Local and MinIO added to `infra/docker-compose.yml` | DONE | `/auth/me` and the portal answer 200 for six roles; a file written and read back |
| R-094 | W9 | Candidate, BD and Provider click-through: 13 groups of defects | Fixed in `finish/w9-sweep-rest` | DONE | 958 and 204 backend tests; `vitest` 1053 passed on the merged tree; 73 screenshots |
| R-095 | W3 | Links between `vivekium.com` and `app.vivekium.com` were fetched in the background and refused by the browser | Plain anchors | DONE | `cross-host-links.test.ts`; live "Buy Now" lands on registration with its plan |
| R-096 | W1 | 11 demo defects from the independent test | Fixed, with the product faults behind them | DONE | `vitest` 1081 passed; released |
