# Website and product changes of 2026-12-29: release, 2026-12-30

**Status:** current. Evidence for register rows W-138 to W-141 (PR 238, merge `a00c0d13`).

The change document asked for a preview before going live. On 2026-12-30 Saravan told Claude to finish and release without waiting for it; this is Saravan's instruction, not a recorded approval by Manjunath.

| Check | Result |
|---|---|
| Release run 52674871752 | Images built, scanned and attested; plan, apply and promote succeeded; the AI check passed |
| Migration | `alembic upgrade head: 0178_retention_consent` (release log) |
| Served digest | The smoke test confirmed `sha256:cad3301f...` and the home page scripts |
| Film | `vivekium-film-v4.mp4` returns 200, 17,766,256 bytes, the committed size; played on the live home page (98.8 s, 1920 x 1080, audio decoded, no error) |
| Home | "What your hiring team gains" present; "13 hours" and the v2 film absent |
| Pricing | "Total credits", "RECOMMENDED" and the new prices present; no sideways scroll at 375 px |
| Why, Report, Company | 200; "13 hours", "Managerial grade" and "1, 2 or 4" absent |
| Privacy, Terms | 200, dated 30 December 2026 |
| Create account | Shows the background verification message once |
| Keep-period route | `GET /api/v1/portal/me/retention-periods` without a session: 401 |

## Not checked live

The signed-in screens were not opened on production: the voice tick, the keep-period question, the company's consent label and Consent box, the Monday reminder, and Vivai. They are covered by the automated tests of PR 238. Nobody has listened to the film on a phone; the sound track was only confirmed to decode.
