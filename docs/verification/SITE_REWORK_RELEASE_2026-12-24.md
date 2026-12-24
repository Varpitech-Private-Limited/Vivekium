# Website rework, light only and violet as accent: release of 2026-12-24

**Status:** measurement. Rows W-102 to W-105 of [the register](../decisions/REGISTER.md). Merge `711c82b7` ([PR 206](https://github.com/Varpitech-Private-Limited/Vivekium/pull/206)), release run 51604758353.

| Check | Result |
|---|---|
| CI on the PR | 39 checks passed, 4 skipped, none failed. Demo walk part 13 stalled once at its 40 minute limit and passed on the re-run |
| Release run | Success: both images built and scanned, plan, apply, smoke tests and served digest confirmed |
| `vivekium.com` `/`, `/why`, `/report`, `/humalligence`, `/pricing`, `/company`, `/demo` | All 200. No h1, h2 or h3 holds a full stop, comma or em dash. Primary buttons are ink `rgb(6, 14, 54)`. No page error |
| Light only, with `dark` stored from before and the device set to dark | The `dark` class is never set on any page checked |
| `/why` tables | No `<tr>` directly inside `<table>`; no hydration error |
| `app.vivekium.com/login` and `/company/login` at 1440x900 | The whole card shows with no page scroll; the selected role card and Sign in are ink |
| Local tests before merge | 2,363 frontend tests, types, lint, design gate, contrast tokens and the production build passed |

**Found live:** an unknown address returns the 404 page and then, about a second later, the session check sends it to Login (`/login?next=%2Fno-such-page`). This predates PR 206. Fixed in [PR 207](https://github.com/Varpitech-Private-Limited/Vivekium/pull/207), release run 51611199739: after it, `https://vivekium.com/no-such-page` still shows "We could not find that page" 3 seconds after load, at the same address.

**Not checked live:** each product portal page by page after the colour change (only sign-in was opened signed out), and the Cal.com booking page.

**Rollback:** `rollback.yml` moves the `live` alias back. No migration.
