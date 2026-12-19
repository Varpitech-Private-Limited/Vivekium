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
| R-004 | Backend tests | `scripts/test.sh` needs `python` on PATH | Run with `backend/.venv/Scripts` on PATH | IN_PROGRESS | |
| R-010 | W2 rename | "Client-Org Portal" in `org/layout.tsx:195`, `showcase-screens.tsx:96`, comments, `docs/spec/RBAC_SPECIFICATION.md` | Rename to Company Workspace | TODO | |
| R-020 | W8 | No last-owner protection, ownership transfer, reporting lines, org chart, role-change audit action, `docs/ROLES.md` | Build in L-W8 | TODO | |
| R-030 | W7 | No leader guest invites, statuses, conflict surface, role brief, confirm step, server gate, leader emails | Build in L-W7 | TODO | |
| R-040 | W5 | Landing `ProductShowcase` + `showcase-screens.tsx` + `ProductGallery` leak product UI | Delete components and assets | TODO | |
| R-041 | W6 | Company page lacks six sections | Rebuild per Appendix A | TODO | |
| R-042 | W6 | Report page has elements to remove | Per Appendix A §3 | TODO | |
| R-043 | W6 | Why page shows agent names, three outcome rows | Seven-spoke wheel | TODO | |
| R-044 | W6 | Terms say "credits", Starter one-time top-up | Rewrite per Appendix A §5 | TODO | |
| R-045 | W6 | `/about` stale (Recruitrix customer counts, credits) | Merge into `/company`, 301 | TODO | |
| R-046 | W6 | Demo form has no consent line at mobile number | Add consent line | TODO | |
| R-047 | W6 | HITEC CITY ASCII art in footer | Delete | TODO | |
| R-048 | W6 | `llms.txt` and `/docs` say credits | Reports | TODO | |
| R-050 | W9 | "credits" across org billing, layout, jobs, badges, admin | "reports" | TODO | |
| R-051 | W9 | Agent name "Sutra" in `job-skills.tsx`, `job-swot-analysis.tsx` | Plain wording | TODO | |
| R-052 | W9 | Candidate status not in five stages | Applied, In process, Action needed, Decision, Closed | TODO | |
| R-053 | W9 | Rollover three months from purchase, Trial once per customer: verify backend | Fix if wrong, tests | TODO | |
| R-060 | W1 | No demo simulation | Build demo app on demo host | TODO | |
| R-070 | W4 | Old docs at top level; stale README | Move to `docs/history/`, rewrite README | TODO | |
| R-080 | W3 | Deploy finish branch via main and smoke-test live | release.yml | TODO | |
