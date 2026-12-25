# Insights, demo booking, film v2, copy and the stage table: release of 2026-12-26

**Status:** measurement. Rows W-108 to W-112 of [the register](../decisions/REGISTER.md). Merge `270237d7` ([PR 220](https://github.com/Varpitech-Private-Limited/Vivekium/pull/220)), release run 51840994621.

| Check | Result |
|---|---|
| CI on the PR | 39 checks passed, 4 skipped, none failed. The first run failed Demo walk part 13: its "unbuilt words" rule flagged "a simulated AI", which Article 1 quotes from a study. Fixed in the same PR by leaving Insights article prose out of that one rule |
| Release run | Success: both images built and scanned, plan, apply and promote |
| `vivekium.com/insights` and the five `/insights/<slug>` pages | All 200; `/insights/nope` is 404. Article pages carry no LinkedIn link. The sitemap lists all six |
| Covers and link previews | `/brand/insights/<slug>.webp` and `<slug>-share.jpg` answer 200 as `image/webp` and `image/jpeg` |
| Home film | Page points at `/assets/film/vivekium-film-v2.mp4` and its poster; both 200 through CloudFront (`Via: ... cloudfront.net`), 17,182,611 bytes, `video/mp4` |
| Copy | Home shows ₹9,320; Home and `/why` show "by voice or by typing"; `/terms` reads "assess the candidate for that job", effective 26 December 2026 |
| `/demo` | Shows "Office mobile number" and "Personal email addresses and numbers are not accepted" |
| `app.vivekium.com/org/dashboard` | 308 to `/org/intelligence#funnel` |
| Local tests before merge | 1,562 frontend tests, types and lint passed; 15 backend consent and legal version tests on a fresh database passed |

**Not checked live:** the Intelligence page signed in (the stage table under Hiring Funnel Effectiveness is covered by unit tests), a booking completed on Cal.com, and four source links whose sites refuse automated requests (Gartner, SIOP, WEF, Aon; the Aon address keeps the owner's spelling "fise").

**Rollback:** `rollback.yml` moves the `live` alias back. No migration.
