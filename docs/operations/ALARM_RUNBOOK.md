# Alarm runbook

**Status:** current. Alarms publish to the `vivekium-alerts` topic; the weekly `scheduled.yml` fails if its email subscription is pending. Account, region and profile: [DEPLOY_AWS.md](DEPLOY_AWS.md).

## http-5xx

`vivekium-api-http-5xx` or `vivekium-web-http-5xx`: the function answered HTTP 5xx at least 3 times in 5 minutes. Lambda `Errors` does not see this, because an API that returns 500 has not crashed.

- **First check:** the function's log group (`/aws/lambda/vivekium-api`, `vivekium-web`) for the traceback; `curl https://app.vivekium.com/api/health` and `/api/health/wake` (the second reaches the database).
- **Stop the harm:** if it began with a release, run the Rollback workflow with no input (it serves the release before the newest), then read the logs. A failed release already rolls itself back; this alarm is for a version that passed its tests and still fails for users.
- **Not yet proven:** that the metric appears for a real 500 in production. Prove it after the next release with a request that returns 500, then record it in `docs/verification/`.
