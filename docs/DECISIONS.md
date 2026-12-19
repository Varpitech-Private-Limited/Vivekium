# Decisions made during the 2026-12-19 finish run

The owner was unavailable and asked for the most conservative, reversible choice consistent with the spec, logged in one line each. Dated owner statements in [decisions/REGISTER.md](decisions/REGISTER.md) still take precedence.

| ID | Date | Decision | Why |
|---|---|---|---|
| F-01 | 2026-12-19 | Local pg17 dev volume was deleted; rebuilt fresh at `alembic upgrade head` instead of restoring the old pg16 volume. | The pg16 dump restores with a dangling `assessment_messages` FK row. Old volume and dump (`~/vivekium-pg-upgrade/`) are kept untouched. |
| F-02 | 2026-12-19 | Vitest runs with `--no-experimental-webstorage`. | Node 25+ global Web Storage shadows jsdom `localStorage`; 24 tests failed only on newer Node. |
| F-03 | 2026-12-19 | The demo is a standalone, client-only simulation inside the existing Next app, served only on `demo.vivekium.com`, with an in-browser store (localStorage) and seeded fictional data. | Reusing every real page would need a fake for hundreds of endpoints. Same web Lambda and CloudFront already serve the demo host, so no new infrastructure is applied. CSP and a test forbid any non-same-origin request. |
| F-04 | 2026-12-19 | Leader input from MD, CEO, CXO, Functional Head and Hiring Manager uses guest links (hashed, expiring tokens, no password) per job, in addition to the existing logged-in leadership profiles. | Spec W7; reuses the staff-invite token pattern. |
| F-05 | 2026-12-19 | A job cannot be published, shared by apply link, used for outreach or assessment invites until the company confirms the role brief. Jobs already published before this change are treated as confirmed (backfill), so live jobs keep working. | Hard server-side gate per spec without breaking live customers. |
| F-06 | 2026-12-19 | The Provider portal is the platform owner (`super_admin`) at `/admin`; the demo shows it as "Provider (platform admin)". | No separate provider role exists in code. |
| F-07 | 2026-12-19 | `/about` is merged into `/company` and permanently redirected. | Spec moves all About content to the Company page; `/about` carried stale claims. |
| F-08 | 2026-12-19 | Saravan's LinkedIn is `https://www.linkedin.com/in/saravankumarmk`; Manju's is `https://www.linkedin.com/in/manjuchro`. | Prompt-supplied; no other URL exists in the repo. |
| F-09 | 2026-12-19 | The Why-page wheel centre uses the existing inline four-chevron mark (`components/brand/logo.tsx`). | `Vivekium_Icon_Mark.png` is not in the repo; the inline SVG is the same mark at any resolution. |
| F-10 | 2026-12-19 | Leader-facing "CXO" is a guest leader type; it is not a staff role. | Keeps the staff hierarchy strict; CXO input is per job. |
| F-11 | 2026-12-19 | The public `/docs` page is retired; `/docs` redirects (temporary) to `/why`. | It published that plaintext secrets exist, described infrastructure that no longer exists, and listed retired features. |
| F-12 | 2026-12-19 | The home page's rotating screens and walkthrough are deleted, replacing register U-05 and that part of U-11; the hero city drawing stays, the footer ASCII city (U-06) goes. | The finish prompt (W5 and Appendix A 1.8) is the later owner statement. |
| F-13 | 2026-12-19 | The five-stage line for candidates is allowed despite U-10 (no stage track). | The finish prompt asks for five-stage tracking and is the later owner statement. |
| F-14 | 2026-12-19 | `Prices are per report, excluding GST.` stays word for word, and each card says `for N reports` under its price. | The wording is locked, but the figures are plan totals. |
| F-15 | 2026-12-20 | Six defaults that code comments left open are now the decision: employer pages do not depend on a subscription; automatic erasure of dormant profiles stays off; proctoring events follow the candidate-data policy; the old portable-evidence table is kept; HR Head and Company Admin do not publish jobs; alerts show on the dashboards only. | Each is the current, reversible, least destructive behaviour. |
| F-16 | 2026-12-20 | The low-report warning still starts at 20, so a new 20-report Trial shows it at once; invoice numbers still start with `RP-`. | The threshold is a documented fixed product value, and an invoice series is an accounting matter. |
| F-17 | 2026-12-20 | The web image is built on Debian slim instead of Alpine. | Alpine had no arm64 fix for busybox CVE-2026-124747. |
