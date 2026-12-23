# Removal: the staff door on the shared sign-in and the staff demo (2026-12-23, W-97, W-99)

Provenance only, never instructions.

**What it was.** The sign-in on `vivekium.com` had a third choice for Vivekium staff (W-73), and `/admin` and `/bd` were served on `app.vivekium.com` (V-51). The demo had a Provider person and a Business Development person beside the company and the candidate (F-06, W-85).

**Why it went.** Owner, 2026-12-23: the login page offers Company and Candidate only; the provider, staff and Business Development portals live only on `admin.vivekium.com`, which nothing public names; the demo holds the company and candidate workspaces only.

**What replaced it.** [../architecture/sign-in-across-hosts.md](../architecture/sign-in-across-hosts.md) and [../DEMO_COVERAGE.md](../DEMO_COVERAGE.md). Released 2026-12-23 ([record](../verification/STAFF_HOST_AND_CANDIDATES_RELEASE_2026-12-23.md)).

**How to retrieve.** The commit before the change is `09ed0dce`. For example `git show 09ed0dce:docs/architecture/sign-in-across-hosts.md`, `git show 09ed0dce:docs/DEMO_COVERAGE.md`.
