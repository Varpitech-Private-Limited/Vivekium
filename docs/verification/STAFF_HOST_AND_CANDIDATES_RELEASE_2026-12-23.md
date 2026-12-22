# Staff host, two-way sign-in, demo scope and candidates page: release of 2026-12-23

**Status:** measurement. Rows W-97, W-98 and part of W-99 of [the register](../decisions/REGISTER.md). Merge `09ed0dce` ([PR 191](https://github.com/Varpitech-Private-Limited/Vivekium/pull/191)), release run 51175481213.

| Check | Result |
|---|---|
| CI on commit `587f7c68` | 24 checks passed, 4 skipped by design. The first run on `04a6b4fe` failed 5 backend tests, all from the groundwork commit, fixed before the merge |
| Release run | Success |
| `/admin`, `/bd`, `/staff/login` on `vivekium.com`, `app.vivekium.com` and `demo.vivekium.com` | 404. Before the release they answered 200 on the demo and a redirect elsewhere, except `/staff/login` on the demo |
| `admin.vivekium.com` | `/` and the two consoles redirect to its own `/login`, which shows one form; `/company/login`, `/portal`, `/register`, `/demo`, `/robots.txt` and `/sitemap.xml` answer 404. Every answer carries `X-Robots-Tag: noindex, nofollow` |
| Sign-in API, with an invalid token, on each host | Staff sign-in is refused with 403 on `vivekium.com` and `app.vivekium.com`; company and candidate sign-in is refused with 403 on the staff host. A request that forges `x-viewer-host` is still refused |
| `vivekium.com/login` | Company and Candidate only |
| Home pages, `robots.txt` and `sitemap.xml` | None names the staff host |
| Demo | One candidate and the company roles; no staff or Business Development person. As the recruiter, the candidates page lists 13 candidates, each with a Video button; no 90 day text; the page does not overflow |

**Not checked live:** a real staff sign-in with a password, a real candidate's recording from storage, and the PDF of a real report.

**Known limits:** `admin.vivekium.com` is not a Firebase authorised domain. Staff sign in with an email address and password, which does not need it; a Google button there would. At about 1200 px wide the PDF and Video buttons need a sideways scroll, and the demo bar covers "Switch workspace"; both are being corrected.

**Rollback:** `rollback.yml` moves the `live` alias back. Migration `0165_assessment_paper` only adds, and CI ran the previous release on the new schema.
