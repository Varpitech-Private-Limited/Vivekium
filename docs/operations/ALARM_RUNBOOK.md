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

## ai-spend-and-injection

Metrics come from log lines of the api, `worker` and `worker-long` functions, namespace `Vivekium/vivekium` (`infra/modules/observability/ai.tf`). A line that is not logged counts nothing, so its alarm stays OK. Not yet proven in production.

| Alarm | Fires when | First check |
|---|---|---|
| `vivekium-ai-calls-spike` | more than `ai_calls_per_hour` (1000) `ai.call ` lines in an hour | the log groups for one tenant, task or client repeating; the OpenAI usage page |
| `vivekium-ai-spend-cap-exceeded` | any `ai.spend_cap_exceeded_live` line | which tenant or task the line names |
| `vivekium-ai-injection-spike` | more than `ai_injection_flags_per_hour` (10) `interview.injection_attempt` (every detection, `confirmed=true` or `false`) or `safety.chunk_quarantined` lines in an hour | the lines' `conversation_id` or `source`: one person probing, or a poisoned document |

This counts calls, not money: a CloudWatch metric filter cannot read the number out of `cost_usd=` in a text line. The vendor's own usage limit is the hard stop on spend. **Stop the harm:** for a flood, lower the route's limit or the daily cap (`AI_DAILY_CAP_PER_COMPANY`); for a leaked key, rotate it.

## ai-health

From the router's `ai.call ... outcome=` lines and the daily health and drift checks (`infra/modules/observability/ai.tf`). Not yet proven in production.

| Alarm | Fires when | Setting |
|---|---|---|
| `vivekium-ai-refusal-rate` | refusals over 5 percent of calls in an hour with at least 20 calls | `ai_refusal_rate_percent`, `ai_refusal_min_calls` |
| `vivekium-ai-truncated` | more than 5 `outcome=truncated` in an hour | `ai_truncated_per_hour` |
| `vivekium-ai-schema-violations` | more than 5 `outcome=schema_violation` in an hour | `ai_schema_violations_per_hour` |
| `vivekium-ai-unavailable` | more than 5 `outcome=unavailable` in an hour | `ai_unavailable_per_hour` |
| `vivekium-ai-health-breach` | any `ai.health metric=` line (a metric past its threshold) | the health check's own thresholds |
| `vivekium-ai-drift` | any `ai.drift ` line | the drift check's own threshold |

**First check:** the matching lines in the api and worker log groups (`task=`, `tier=`, `model=` name the call). A rise after a release or a model change is a reason to roll back. `unavailable` with `vivekium-model-vendor-trouble` is the vendor, the key or the balance.

## waf

**Status:** written, off (`enable_waf = false`; register W-34 decided "No WAF"). Never applied or tested against AWS.

`infra/modules/edge/waf.tf`, scope CLOUDFRONT in us-east-1. Per client IP per 5 minutes, answering 429: `/api/` 3000, `/api/v1/auth/` 200, `PUT .../portal/me/resume` 100, `.../bd/ai-reach/search` 100, assessment turns (`.../respond`) 600. Answering 413: a resume form over 8 KB, a voice audio chunk over 16000 bytes. The AWS common rule set and IP reputation list only **count**: the common set refuses bodies over 8 KB, which job descriptions and answers exceed. Every other body is capped at 1 MB by the origin-request function, and uploads go straight to S3.

To enable (owner):

1. Record the decision in the register (it reverses part of W-34). Cost at list price: about USD 12 a month plus USD 0.60 per million requests (web ACL 5, seven rules 7); check the pricing page.
2. Add `wafv2:*` to `release_services` in `infra/bootstrap/roles.tf` and apply bootstrap: the release role cannot create a web ACL today.
3. Set the default of `enable_waf` in `infra/production/variables.tf` to `true` and release.
4. Watch each rule's metric and sampled requests in the WAF console, above all during a campus drive (many candidates behind one address). Change `waf_rate_limits` if a real user was refused.

**Roll back:** set `enable_waf` back to `false` and release.
