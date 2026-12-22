# Removal: the separate demo pages (2026-12-22, W-85)

Provenance only, never instructions.

**What it was.** From 2026-12-14 to 2026-12-22 `demo.vivekium.com` served a copy of the product written for the demo: 86 pages under `frontend/app/(demo)/demo-sim/` with their own shell (`DemoShell`, `DemoPage`), their own forms and tables, and data from `frontend/lib/demo-sim/`. `docs/DEMO_COVERAGE.md` mapped every real page to its demo page, and `frontend/scripts/check-demo-coverage.mjs` failed CI when a real page had no row.

**Why it went.** The copy drifted: the owner's founder found the demo and the app "looking very different". Owner, 2026-12-22: "Whatever we change in the platform, that should be properly represented and replicated in the demo ... Demo and the app should be same." (register W-85).

**What replaced it.** The demo host now runs the product's own pages, and every API call is answered in the browser by `frontend/lib/demo-backend/` from the same sample data in `frontend/lib/demo-sim/` (its store, seed and actions stay). `frontend/lib/demo-backend/coverage.test.ts` fails when the product calls an API path the demo does not answer. The demo keeps only its hub (`/`), its simulated mailbox (`/demo-sim/emails`) and a strip saying the data is invented.

**How to retrieve.** The last commit holding the pages is `881fba15`. For example `git show 881fba15:frontend/app/(demo)/demo-sim/_components/demo-shell.tsx`, `git show 881fba15:docs/DEMO_COVERAGE.md`, `git show 881fba15:frontend/scripts/check-demo-coverage.mjs`.
