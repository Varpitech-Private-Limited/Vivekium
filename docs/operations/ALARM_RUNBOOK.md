# Alarm runbook

**Status:** current. Alarms publish to the `vivekium-alerts` topic; the weekly `scheduled.yml` fails if its email subscription is pending. Account, region and profile: [DEPLOY_AWS.md](DEPLOY_AWS.md).

The assessment's alarms (`vivekium-assessment-task-failed`, `vivekium-papers-not-swept`, `vivekium-ai-check-failed`, `vivekium-assessment-ungraded`) are in [ASSESSMENT_RUNBOOK.md](ASSESSMENT_RUNBOOK.md). Voice streaming (the `voice_stream_limit_hit` alarm and the Transcribe budget alert, W-106, released 2026-12-25) is in [TRANSCRIBE_STREAMING.md](TRANSCRIBE_STREAMING.md).

## http-5xx

`vivekium-api-http-5xx` or `vivekium-web-http-5xx`: the function answered HTTP 5xx at least 3 times in 5 minutes. Lambda `Errors` does not see this, because an API that returns 500 has not crashed.

- **First check:** the function's log group (`/aws/lambda/vivekium-api`, `vivekium-web`) for the traceback; `curl https://app.vivekium.com/api/health` and `/api/health/wake` (the second reaches the database).
- **Stop the harm:** if it began with a release, run the Rollback workflow with no input (it serves the release before the newest), then read the logs. A failed release already rolls itself back; this alarm is for a version that passed its tests and still fails for users.
- **Not yet proven:** that the metric appears for a real 500 in production. Prove it after the next release with a request that returns 500, then record it in `docs/verification/`.

## edge-5xx

`vivekium-edge-5xx` (us-east-1, topic `vivekium-edge-alerts`, its own email subscription to confirm once): more than 5 percent of CloudFront requests answered 5xx in 3 of 5 minutes. It also sees the 5xx CloudFront makes itself, which the function alarms above cannot: an origin that did not answer within 120 s, or could not be reached.

- **First check:** whether `http-5xx` fired too (the function is failing: start there). If not, the function URL is slow or unreachable: the api log group for requests near 120 s, and the CloudFront console's error breakdown for 502 and 504.
- **Stop the harm:** a release-related cause is rolled back as above.

## nat-not-forwarding

`vivekium-production-nat-not-forwarding`: the NAT instance reported `NatForwarding` below 1, or reported nothing, in 3 of 5 minutes. Every call from the functions to AWS outside the gateway endpoints and to vendors fails. The NAT is an Auto Scaling group of one across both public subnets (owner decision W-33): an instance whose forwarding check fails three times in a row marks itself unhealthy and the group starts a new one, which takes the Elastic IP and the private default route at boot.

- **First check:** the group `vivekium-production-nat` in the EC2 console (activity history: is a replacement starting?). The new instance needs about 7 minutes to install and take over; the alarm clears by itself after that.
- **Stop the harm:** if no replacement starts (for example, no `t4g.nano` capacity in either zone), set the group's desired capacity to 0 and back to 1, or raise the instance type in `infra/modules/nat` and release.
- **Once, after the 2026-12-16 change ships:** the pre-group instance left Terraform without being destroyed so egress had no gap. When the group's instance holds the route (the alarm is OK), terminate the old instance by hand.
