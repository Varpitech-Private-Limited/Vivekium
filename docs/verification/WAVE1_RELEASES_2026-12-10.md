# Wave 1 releases, 2026-12-10

Two releases through `release.yml`, each approved for Production by the run under register I-57.

## Release of PR #77 (run 48466007153)

| Check | Evidence |
|---|---|
| Apply | step "Apply the reviewed plan": success. NAT instance replaced: `i-07fdf2dac0692d33f`, ap-south-1b, launched 03:50:31 UTC, user data with swap before `dnf install`. |
| Smoke test | steps "Smoke test the new versions directly" and "Smoke test the site and confirm the served digest": success |
| Served digest | `GET https://app.vivekium.com/api/health` through public DNS (dns.google) answered 200, `image_digest` `sha256:ced1aa6b784519896b6534cc90cab85466a794dc408127bc04c258a4bf33bdb6` |
| DNS | dns.google answers CloudFront addresses (99.86.147.x) for `vivekium.com` and `app.vivekium.com`; `https://vivekium.com/` serves the Vivekium page. A local resolver still held the old parking page from cache at 09:20 IST. |
| Parameter grant | role `vivekium-wl-vivekium-api` policy `least-privilege`, `OwnParameters` lists both `parameter/vivekium/production/` and `parameter/vivekium/production`; `iam simulate-principal-policy` for `ssm:GetParametersByPath` on the slash form: `allowed`. |
| Temporary access removed | inline policy `temp-ssm-slash` deleted from `vivekium-wl-vivekium-api` and `vivekium-wl-vivekium-worker` at 09:21 IST; each role keeps only `least-privilege`. |

## Release of PR #78 (run 48469290876)

PR #78 carried #66, #65, #64, #63, #67 and #68 (closed as landed through it).

| Check | Evidence |
|---|---|
| Every step | snapshot, apply, migrate, direct smoke test, move live, purge, site smoke test with digest, tag: all `success` |
| Migration | `/aws/lambda/vivekium-migrate` 04:19 UTC: upgraded through `0139_iam_app_user`; result `{"migrated_to": "0139_iam_app_user", "owner_created": true}` (provider admin seed, I-35) |
| Served digest | `GET https://app.vivekium.com/api/health`: 200, `image_digest` `sha256:4358a5f1c2515cfbed91600b8816f8b20e14b233f5cac131e34aba44162ba84e` |
| Database through IAM sign-in | `GET /api/health/wake`: 200 `{"status":"ok"}` in 17.9 s (paused Aurora resumed); `GET /api/v1/billing/public/plans`: 200 with the plan list read from the database |
| Pages | `vivekium.com`, `www`, `app`, `demo`: 200, title "Vivekium"; `app.vivekium.com/login`: 200, title "Sign in \| Vivekium" |

## Not yet verified

- Sign-in, posting a job, applying with a resume and sitting an assessment need a signed-in person on production; the run does not type production credentials. Owed by the owner or a test account on the live site.
- The home page's structured data still names `readypick.ai` (Wave 2: vivekium.com everywhere).
