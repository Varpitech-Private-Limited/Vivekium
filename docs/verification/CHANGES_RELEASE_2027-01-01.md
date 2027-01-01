# Website and product changes of 2026-12-31: release, 2027-01-01

**Status:** current. Evidence for register rows W-142 to W-146 (PR 243, merge `a591a81b`).

| Check | Result |
|---|---|
| CI on `d697dc19` | 39 checks passed, 4 skipped, none failed, all 16 demo walk parts included |
| Release run 53169523095 | Images built, scanned and attested; plan, apply and promote succeeded; the AI check was not due |
| Migration | `alembic upgrade head: 0183_candidate_mobile` (release log) |
| Served digest | The smoke test confirmed `sha256:3cdd7ace...` and the home page scripts |
| Home, Why, Report, Pricing, Company, Humalligence, Privacy | 200 at 1440 and 390 px, no sideways scroll, no console error |
| New wording | Address in the bottom bar; "Built for every level" on Why; "BGV Confirmed" on Report; the credit line on Pricing; "official email" on Book Demo; contact@vivekium.com on Humalligence |
| Login, `/company/login?plan=growth`, Register, Create your account | 200 at both widths, "Back to Home" present, Create your account asks for a mobile number |
| An invitation link that is not real | "This invitation could not be opened", with one button |
| `GET /api/v1/auth/me` without a session | 401 |

The snapshot pruning step of the release warned "Permission denied" on its script. Earlier releases warned the same.

## Not checked live

No account was created and no email was sent on production: the invitation email in a mail client, Google sign-in from an invitation, a corrected email, the plan kept through registration and payment, and the demo message in the calendar booking. They are covered by the automated tests of PR 243.
