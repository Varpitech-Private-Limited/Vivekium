# Join and Stay release, 2026-12-14

Release of PR #100 (merge commit `e336e30a`) through `release.yml`, run 49188812672, approved for Production by the agent under the owner's written instruction of 2026-12-14 (full permission to merge and release).

| Check | Evidence |
|---|---|
| CI on PR #100 | Every required check passed: backend tests and agent evaluation, harness, golden journey, frontend tests and build, typing, security scan, Terraform gates and plan |
| Backend suite, local | `./scripts/test.sh all`: 8913 passed, 1 failed (a test stub without `is_production`), fixed and rerun green |
| Release steps | snapshot, apply, migrate, direct smoke test, move live, purge, site smoke test with digest, tag: all `success` |
| Migration | the release log names `0143_join_and_stay` |
| Served digest | `GET https://app.vivekium.com/api/health`: 200, `image_digest` `sha256:ff70767a72e4be8c6894969088df72c2ba23f1d9178ee0faee5cc7981b87b6cd` |
| Landing | `https://vivekium.com/report`: 200, contains "Will they join? Will they stay?" |

## Shipped

- Join and Stay (V-53 to V-58): role-lock inputs, candidate questions before the timed assessment, grades in code, paragraphs checked on write, PDF section, landing block and sample.
- Retrieval injection screen (A-20), production guards for `pilot` (A-22), banned-word lint in CI (V-14).
- Removed: `analysis-service/`, `infra/legacy/`, `deploy.yml`, dead backend modules (records in `docs/history/`).

## Not verified

- No signed-in person has locked a job, answered the candidate step or read a generated Join and Stay section on production.
- The owner questions O-J1 to O-J5 stay open (docs/decisions/OPEN.md); the draft grading rules are live as built.
