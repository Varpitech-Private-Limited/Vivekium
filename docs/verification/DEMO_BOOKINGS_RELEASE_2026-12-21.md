# Demo bookings, theme, loaders and legal card: release of 2026-12-21

**Status:** measurement. Rows W-72 to W-75 of [the register](../decisions/REGISTER.md). Merge `f948f97b` ([PR 180](https://github.com/Varpitech-Private-Limited/Vivekium/pull/180)), release run 50789614827.

| Check | Result |
|---|---|
| CI on the merged tree | Every required check passed (four backend shards, golden journey, harness, previous release on the new schema, frontend, CodeQL) |
| Local suites | Backend 9,571 passed, 0 failed, on a fresh database; frontend 1,171 passed |
| Release run | Success |
| Migration | `0160_candidate_walkthrough` to `0161_demo_bookings`, in the migrate function's log |
| `POST https://app.vivekium.com/api/v1/webhooks/cal`, unsigned and wrongly signed | 403, logged as `cal_events.refused reason=signature` |
| `GET /api/v1/provider/bookings` signed out | 401; `/admin/bookings` signed out redirects to sign in |
| `/demo` in a browser | Free slots from Cal.com, no console errors; `frame-src` names Cal.com and `script-src` does not |
| Public pages `/`, `/why`, `/report`, `/company`, `/investment`, `/demo`, `/terms`, `/privacy`, `/login` | 200 |
| Errors in the api, web, worker, worker-long and webhooks logs since the release began | None |
| CloudWatch alarms | 33 OK, 1 in alarm: `vivekium-bulk-dead-letters`, already in alarm in the [previous record](WALKTHROUGH_RELEASE_2026-12-21.md) |

**Not checked live:** a delivery signed by Cal.com, a real booking with its emails and Meet link, the Bookings page with a real row, and the theme, loaders and legal card in signed-in portals (seen in the demo simulation on the production build only).

**Rollback:** `rollback.yml` moves the `live` alias back. Migration 0161 only adds a table and one permission row.
