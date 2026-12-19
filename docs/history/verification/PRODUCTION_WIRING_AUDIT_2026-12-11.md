# Production wiring audit, 2026-12-11

Account 646145579297, ap-south-1, read-only calls. Live image `sha256:43c643dc...` (release of #87).
**Live** means seen in AWS or on the site; **code** means read from the repository only.
"Fixed here" means fixed in the repository, **not released**: nothing in AWS was changed.

Already fixed by #89 (merged during this audit; its release was still running when checked): workers build engines from localhost, and the worker roles
lack `ses:SendRawEmail` (live: the simulation still refuses it; worker log shows both errors).
Until that release no background task that reads the database can work.

## Findings

| ID | Severity | Finding | Evidence | User-visible effect | Status |
|---|---|---|---|---|---|
| C1 | Critical | Job description and company research invoked `readypick-jd-gen` and `readypick-company-profile` | Live: only `vivekium-*` functions exist; `lambda:InvokeFunction` denied to api | Both buttons answer 503; no job description can be generated | Fixed here: written in the API function (CLOUD_WORKLOADS group 1) |
| C2 | Critical | SES is in the sandbox, production access DENIED | Live: `sesv2 get-account` | Security codes, invitations and confirmations reach verified addresses only | Owner: answer the AWS case |
| H1 | High | Media task had no variables; its role reached only the `media` bucket, while recordings are in `uploads` | Live: task definition environment is empty; simulation denies `uploads` | No session recording is ever processed or playable | Fixed here: workers' variables and data policy |
| H2 | High | All 20 nightly schedules DISABLED (phase 2 default never changed) | Live: `scheduler list-schedules` | Lost jobs never re-driven, held assessments not released, retention purges, credit expiry and BGV reminders never run | Fixed here: `enabled = true` |
| H3 | High | `RAZORPAY_WEBHOOK_SECRET` absent under `/vivekium/production/webhooks/` | Live: parameter names; endpoint answers 503 | A payment confirmed only by webhook adds no credits | Owner: add the parameter |
| M1 | Medium | `INBOUND_WEBHOOK_SECRET` absent and `INBOUND_EMAIL_DOMAIN` unset | Live: parameter names, 403 in the webhook log | Emailed replies are never read (Q-24) | Owner |
| M2 | Medium | SES events go to `vivekium-mail-events`, which nothing consumes; `SES_SNS_TOPIC_ARN` unset | Live: event source mappings, variable names | Delivery, bounce and complaint are never recorded; a bounced BGV request looks sent | Open question T-03 |
| M3 | Medium | CloudFront waits 60 s for the API; the design needs 120 s | Code: `infra/modules/edge/distribution.tf` | A slow AI request can answer 504 | Owner: quota increase |
| M4 | Medium | `READYPICK_GSTIN` unset | Live: variable names | Invoices carry no Vivekium GSTIN | Owner: give the number |
| L1 | Low | `ses:GetIdentityVerificationAttributes` is in no role and not in the permissions boundary | Live: simulation; boundary document | Sender screen says eligibility could not be checked | Not fixed: needs a bootstrap boundary change |
| L2 | Low | Transcription off: `TRANSCRIBE_ENABLED` unset, no grant | Live: variable names, simulation | No microphone answers; typing works | Intended until A-33 (Whisper) |
| L3 | Low | The readiness route pings Redis at its localhost default | Code: `api/health.py` | None: CloudFront does not route to it | Not fixed |
| L4 | Low | `LLM_KEY_ENCRYPTION_SECRET` parameter has no reader | Live names, code | None | Not fixed |
| L5 | Low | `vivekium-waiting-person-dlq` holds 1 message | Live: queue attributes; matches the failed password mail in the log | That reset code was never sent and has expired | Purge or redrive after #89 |

## Logs, last 24 hours (live)

| Group | What | Cause |
|---|---|---|
| worker | security mail failed 5 times, ledger claim `OSError` | #89 |
| api | `ssm:GetParametersByPath` denied; SMTP preflight warnings | Earlier images; none in the last 7 hours |
| web | 100 "Server Reference ID did not match" | Outside scanners posting junk actions; not a defect |
| webhooks | inbound refused, no secret | M1 |
| worker-long, migrate | no errors | |
| `/ecs/vivekium-media` | no events: the task has never run | H1 would have shown on first use |

## Journey

| Step | Can it work in production now |
|---|---|
| Company sign-in | Parameters present. Registration and reset codes need #89 released and C2 (code and live names; no real sign-in tried) |
| Create job | Draft generation: no (C1). SWOT and skill drafts: only after #89 |
| Apply with resume | Bucket CORS, CSP, upload rule and queue consumer are wired (live); the check task needs #89 |
| Resume parse, scoring | After #89; model keys present by name |
| Assessment | Invitation mail needs C2. Voice off (L2). Recording processing: no (H1) |
| Report | After #89. Not exercised |

## Checked and wired (live)

DynamoDB, S3 `uploads` object actions, SQS send and receive, `scheduler:CreateSchedule` and its
PassRole, `ecs:RunTask` and PassRole for the media task, the five queue consumers, signed upload
links on the regional S3 host.

## Not checked

A real sign-in or journey; whether vendor keys work; Firebase authorised domains; whether the
`waiting-person` tasks fit in 120 s; `terraform plan` (the local Terraform is older than required).
Enabling H2 starts the nightly retention purges at the next release.
