# Infrastructure topology

**Status:** current. **Reviewed:** 2026-12-14 against `infra/production/` and `infra/modules/` (read, not re-measured in AWS); 2026-12-23 (hosts, the project rule and the paper schedule); 2026-12-25 (the voice-relay function and its narrow role; the media task removed, W-106, released 2026-12-25). Live state was last recorded in [PRODUCTION_WIRING_AUDIT_2026-12-11.md](../history/verification/PRODUCTION_WIRING_AUDIT_2026-12-11.md) and [WAVE1_RELEASES_2026-12-10.md](../history/verification/WAVE1_RELEASES_2026-12-10.md). Why each piece sits where it does: [CLOUD_WORKLOADS.md](../architecture/CLOUD_WORKLOADS.md). Releasing: [DEPLOY_AWS.md](DEPLOY_AWS.md). Recovery: [DISASTER_RECOVERY.md](DISASTER_RECOVERY.md).

One environment, production: AWS account `646145579297`, region `ap-south-1`, composed by `infra/production/main.tf` from the modules in `infra/modules/`. Name prefix `vivekium`. There is no staging site and no standing server; idle cost is meant to be close to zero (register I-31, I-38).

## 1. Edge (`edge`, `dns.tf`)

| Piece | Detail |
|---|---|
| Hosts | `vivekium.com`, `www`, `app`, `demo` and the unlisted staff host `admin` (W-97, [record](../verification/STAFF_HOST_AND_CANDIDATES_RELEASE_2026-12-23.md)), one CloudFront distribution (`PriceClass_200`), served with one wildcard ACM certificate in `us-east-1`, so a host name appears in no certificate log |
| DNS | Route 53 zone for `vivekium.com` with alias records; the name servers moved from Squarespace to this zone on 2026-12-10 ([DNS_DELEGATION_2026-12-10.md](../history/verification/DNS_DELEGATION_2026-12-10.md)); mail stays on Google Workspace |
| Origins | `/api/*` to the api function URL, everything else to the web function URL, `/_next/static/*` from the web assets bucket; the Razorpay and inbound-mail webhook paths to the webhooks function |
| Origin access | Function URLs use `AWS_IAM`; CloudFront signs requests, and a Lambda@Edge function (`vivekium-edge-body-hash`) adds the body hash a signed POST needs |
| Origin timeout | 120 s, equal to the api function timeout, one connection attempt (no edge retry re-runs work) |
| WAF | None (proposed only if abuse appears, [DEVOPS_DELIVERY.md](../architecture/DEVOPS_DELIVERY.md) section 9) |

## 2. Compute (`functions`, `webhooks`)

All functions run container images from ECR repository `vivekium-app`, by digest, on ARM. Traffic reaches the alias `live`, which only a release or rollback moves.

| Function | Image | Timeout | Role |
|---|---|---|---|
| `api` | python | 120 s | FastAPI behind a function URL |
| `voice-relay` | python (the api image) | 330 s | The Sarvam relay for spoken answers (W-107): CloudFront sends only `GET /api/voice-relay/*` here, a RESPONSE_STREAM function URL; `VOICE_RELAY_ONLY` answers every other path with 404. Its role reads only its own parameter path, `/vivekium/production/voice-relay/` (the Sarvam key), and the DynamoDB item actions on its own key namespaces of the short-lived store (`dynamodb:LeadingKeys`), nothing else. It signs nothing and holds no `JWT_SECRET` |
| `web` | node | 30 s | Next.js behind a function URL |
| `worker` | python | 120 s | Consumes `waiting-person` and `mail` |
| `worker-long` | python | 900 s | Consumes `scoring`, `bulk` and `data-duties` |
| `migrate` | python | 900 s | `alembic upgrade head`, invoked by the release |
| `webhooks` | python | | Checks the signature, queues one message, answers; outside the VPC, no database |

Memory is 1024 MB for each function in `functions` (512 MB for `voice-relay`). Nothing runs in a container task: the media task left with the session recording (W-106), and its removal from Terraform is applied with that release.

## 3. Data (`database`, `tables`)

| Store | Detail |
|---|---|
| PostgreSQL | Aurora PostgreSQL `17.11`, Serverless v2, 0 to 4 capacity units, pauses after about one hour (3600 s) idle (owner decision W-37); no RDS Proxy (W-35, revisit when many companies use the product at once), so each function environment holds at most one connection (`DB_POOL_SIZE=1`, `DB_MAX_OVERFLOW=0`); IAM database sign-in; backups kept 7 days; deletion protection on; private subnets only |
| Short-lived state | DynamoDB table `vivekium-state`, on demand, TTL on `expires_at` (`core/kv.py`): caches, sessions, rate limits, proctoring state, run status |

No Redis is created. The readiness route `/health` still pings Redis at its localhost default; CloudFront does not route to it (audit finding L3). The release smoke test uses `/api/health`, which touches no dependency.

## 4. Object store (`storage`)

Three private buckets, AES256, versioned, public access blocked: `uploads` (every application file; browsers upload with signed links; `incoming/` expires after 2 days; `project-intake/` after 30 days, for a project original whose deletion never succeeded), `media` (session media) and `web_assets` (`/_next/static`, read by CloudFront). Old versions expire after 30 days. An upload event goes to the `waiting-person` queue.

## 5. Queues and schedules (`queues`, `schedules`, `mail`)

Five SQS queues, each with a dead-letter queue: `waiting-person` and `mail` (300 s visibility), `scoring`, `bulk`, `data-duties` (1,200 s). EventBridge Scheduler runs one nightly schedule per sweep in `backend/app/workers/schedule.py` at 02:00 Asia/Kolkata (the drift check `check_ai_drift` weekly on Sundays at 03:00, built on the Humalligence branch and not released), enabled, each sending the dispatch message to `data-duties`; the code also creates one-time schedules. `reconcile_assessment_papers` is of both kinds. Detail: [BACKGROUND_WORK.md](../spec/BACKGROUND_WORK.md).

## 6. Network (`network`, `nat`)

One VPC across two availability zones, public and private subnets. Gateway endpoints for S3 and DynamoDB. Outbound traffic from the private subnets goes through one NAT **instance** (`t4g.nano`, pinned image), not a NAT gateway (owner decision W-33). It is an Auto Scaling group of one across both public subnets: each new instance takes the Elastic IP and the private default route at boot, checks its own forwarding every minute, publishes `NatForwarding`, and marks itself unhealthy after three failed checks so the group replaces it. The alarm `vivekium-production-nat-not-forwarding` fires when forwarding stops or no instance reports ([runbook](ALARM_RUNBOOK.md#nat-not-forwarding)).

## 7. Mail (`mail`)

Platform mail leaves through the Google Workspace SMTP relay from the NAT instance's Elastic IP, and through the SES resources below only when Google certainly did not accept a message (register I-60, [design](../architecture/EMAIL_DELIVERY.md)).

SES identity `vivekium.com` with DKIM and MAIL FROM, configuration set named on every send (register I-20). Delivery, bounce, complaint and reject events go to the SNS topic `vivekium-mail-events` (encrypted with its own KMS key, register I-59), which posts them to the api route `/api/v1/email-senders/events/ses`; the route checks the SNS signature and records them on `email_log`. SES account suppression stops further mail to a bounced or complaining address. SES production access was denied and the account is in the sandbox (audit finding C2).

**Sandbox rule (not in force).** Production access was granted, read 2026-12-15: 50,000 messages a day, 14 a second, to any recipient. If the account returns to the sandbox, the rest of this section applies. While `aws sesv2 get-account` shows `ProductionAccessEnabled: false`, SES delivers only to verified identities: any `@vivekium.com` address (the domain identity) and each address verified on its own. Every other recipient is refused with `MessageRejected` ("Email address is not verified"), at most 200 messages a day, 1 a second. In the sandbox SES also checks IAM against each recipient's identity ARN, so the worker role holds `identity/*` only under the condition `ses:FromAddress` is `contact@` or `noreply@vivekium.com` (statement `SandboxRecipients`).

**Verify a test recipient (owner action, AWS console or CLI as administrator):** `aws sesv2 create-email-identity --email-identity <address> --region ap-south-1`, then open the link AWS mails to that address. `aws sesv2 get-email-identity --email-identity <address> --region ap-south-1` shows `VerifiedForSendingStatus: true` once done. Remove it later with `delete-email-identity`.

**See a refused send:** the worker logs one line per refusal, `security_email.undeliverable template=... error_name=... cause=... hint=...` (`cause` is a fixed word such as `recipient_not_verified` or `iam_denied`; SES text, which names the recipient, is never logged and addresses are redacted from the error) in `/aws/lambda/vivekium-worker`; the person's next registration or password-change request answers with a plain sentence (422) instead of "sent". A password reset never shows it (enumeration safe). Evidence: [EMAIL_DELIVERY_2026-12-14.md](../history/verification/EMAIL_DELIVERY_2026-12-14.md).

## 8. Watching and cost (`observability`, `budget.tf`)

CloudWatch alarms on functions (crashes and HTTP 5xx), queues, the database, NAT forwarding, scoring, and the assessment's tasks, paper sweep and AI check ([runbook](ASSESSMENT_RUNBOOK.md)); with W-106 (released 2026-12-25) also the `voice_stream_limit_hit` alarm and a Budgets alert on Amazon Transcribe spend ([TRANSCRIBE_STREAMING.md](TRANSCRIBE_STREAMING.md)), to an SNS topic mailed to the alert address; the CloudFront 5xx rate alarm lives in us-east-1 with its own topic to the same address; cost anomaly detection; a monthly budget (default 25 USD) alerting at 80 and 100 percent. Function and database logs are kept 30 days.

## 9. Secrets

SecureString parameters under `/vivekium/production/` (webhooks: `/vivekium/production/webhooks/`), typed by the owner, read at cold start. The database needs no password: the application signs in with IAM. See [DEPLOY_AWS.md](DEPLOY_AWS.md).
