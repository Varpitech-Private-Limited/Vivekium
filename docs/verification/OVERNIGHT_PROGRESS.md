# Run progress, 2026-12-10 (live log)

**Status:** live log of the run under register I-57 (owner away from 2026-12-10 09:00 IST). `OVERNIGHT_REPORT.md` is rewritten when the run ends.

**Heartbeat:** 2026-12-10 09:55 IST

## Done

- Name servers moved to Route 53 (I-56). Registry lists the four AWS name servers; five Google MX answer on 8.8.8.8 and 1.1.1.1; `vivekium.com`, `www`, `app`, `demo` answer HTTPS 200 with a valid certificate (placeholder page). Evidence: `DNS_DELEGATION_2026-12-10.md`.
- Owner confirmed 2026-12-10: a test mail to and from `@vivekium.com` works after the switch, and the four hosts are Firebase authorised domains.
- CloudFront `E25ORPO5F6LPS5` (`d1xlnyc0p5i2q5.cloudfront.net`) holds the four names, moved from the suspended account with TXT proof.
- Causes of release 48399133337's failed smoke test found: NAT never set up forwarding (dnf hung on 412 MB); SSM grant missing the trailing-slash path. Both patched by hand, api health answered 200; permanent fix in PR #77. Temporary NAT debug role removed.

- PR #77 released (run 48466007153): NAT replaced, site names point at CloudFront, parameter grant fixed; temporary `temp-ssm-slash` policy removed.
- PR #78 released (run 48469290876): #66, #65, #64, #63, #67, #68 in one release; database migrated to `0139_iam_app_user`, owner seeded, IAM database sign-in answers. The six PRs are closed. Evidence: `WAVE1_RELEASES_2026-12-10.md`.

## Doing

- Evidence of both releases (this change).

## Next

1. Resume 3.5, 3.7 and landing-page agents after the usage limit resets (10:10 IST); then 3.10.
2. Wave 1 acceptance on `app.vivekium.com`; then Waves 2 to 5.

## Blockers

- Wave 1 sign-in, job, apply and assessment checks need a signed-in person on production (see `WAVE1_RELEASES_2026-12-10.md`).
