# Releasing Vivekium to production

**Status:** current. **Reviewed:** 2026-12-14 against `.github/workflows/release.yml`, `rollback.yml`, `plan.yml`, `scheduled.yml`, `infra/production/` and [WAVE1_RELEASES_2026-12-10.md](../history/verification/WAVE1_RELEASES_2026-12-10.md). Design: [DEVOPS_DELIVERY.md](../architecture/DEVOPS_DELIVERY.md) section 6. What runs: [INFRA_TOPOLOGY.md](INFRA_TOPOLOGY.md). Account, roles and repository variables: [AWS_BOOTSTRAP.md](AWS_BOOTSTRAP.md).

Do not run `terraform apply`, a migration or a release from an agent task unless the owner asks.

## The one path

There is one production environment: AWS account `646145579297`, region `ap-south-1` (Mumbai; `us-east-1` holds the CloudFront certificate only), composed by `infra/production/`. There is no staging site. A merge to `main` starts `release.yml`; nothing else changes production.

| Step (`release.yml`) | What it does |
|---|---|
| Tested tree | Looks for the record a pull request run of `ci.yml` left for this exact Git tree (this repository only). None: runs `ci.yml` and waits. Documentation-only merges (`docs/**`, root `*.md`) do not release |
| Build | Two images, built once natively for ARM (`python` from `backend/`, `node` from `frontend/`), pushed to GHCR by digest, scanned by Trivy (a fixable CRITICAL or HIGH fails), with an SBOM and a build attestation |
| Plan | `terraform plan` of `infra/production` with both digests, read-only role; the plan's fingerprint is kept |
| Approval | Only if the `production` environment has a required reviewer ([AWS_BOOTSTRAP.md](AWS_BOOTSTRAP.md)); remove the reviewer for continuous deployment (I-61) |
| Guard | The plan is refused if it deletes or replaces a protected resource not named in `infra/destroy-overrides.txt`, or if a role's trust, a resource policy or a Lambda permission reaches outside this account (no override: the administrator applies such a change) |
| Verify and copy | Both attestations verified (`gh attestation verify`, this repository and `release.yml`), then both digests copied to ECR (`vivekium-app`, tags `python-sha-<12>-<digest 12>` and `node-sha-<12>-<digest 12>`, so a re-run that rebuilt the images has its own tags); the digest is checked after the copy |
| Snapshot | Aurora cluster snapshot `release-<sha12>` only when `backend/alembic/versions/` differs from the last release tag; otherwise the restorable time is recorded |
| Apply | Re-plans and refuses if the fingerprint differs from the reviewed plan, then applies. New function versions exist; `live` is not moved |
| Migrate | Invokes the `vivekium-migrate` function (`alembic upgrade head`); a failure stops the release with `live` unmoved |
| Smoke test, direct | Each new version runs the expected digest; api `/api/health` answers 200 with the digest and `/api/health/wake` reaches the database, web `/` answers 200, webhooks refuses a GET with 405, and `worker` and `worker-long` each run `pickready.release_check` (SELECT 1 under the RLS role, no write) from an SQS-shaped event and report no failed message |
| Promote | Uploads `/_next/static` to the web assets bucket (nothing deleted), moves the `live` alias of api, web, worker, worker-long and webhooks together (`scripts/release/move_live.py`), purges CloudFront |
| Smoke test, site | `/api/health` through CloudFront serves the new digest; the home page and one of its scripts answer 200 |
| Undo | Any failure from the move to the site test: all five aliases are restored, the cache is purged and the site tested again; the run fails loudly |
| Tell | The result of every release (success, failure or undone) goes to the `vivekium-alerts` topic, which reaches the owner's email |
| Record | A GitHub Release `release-<date>-<sha12>` with `record.json` (commit, both digests, the five versions, migration head, time; no account number or secret) |
| Prune | `scripts/release/prune-snapshots.sh` keeps the newest 10 `release-*` snapshots and deletes older ones; nothing else is touched. A failure warns and never fails the release |

Migrations are additive and forward only, because the version still live runs on the new schema until `live` moves ([DEVOPS_DELIVERY.md](../architecture/DEVOPS_DELIVERY.md) section 7).

## Other workflows

| Workflow | Starts on | Does |
|---|---|---|
| `ci.yml` | Pull request | Tests, builds, scans and Terraform checks; no AWS access |
| `plan.yml` | Pull request touching `infra/` | Posts the production plan; read-only role, no credentials for forks |
| `scheduled.yml` | Monday 03:30 UTC | Drift plan that never applies; rescan of the newest released python and node images by digest (fails if one is missing); fails on a pending SNS subscription or more than 70 manual snapshots |
| `rollback.yml` | Manual, owner approval | Moves `live` back (below) |
| `ai-check.yml` | `release.yml`, after `live` moved and only when the code that writes interview questions, reports or project summaries changed, or manual | The live models write invented samples and the checks are shown ([HARNESS.md](../spec/HARNESS.md) section 9); undoes nothing |
| `aws-connection-check.yml` | Pull request touching the trust or that file, or manual | Checks the GitHub to AWS trust and its guardrails |

No other workflow reaches production. The pilot pipeline and its Terraform (`infra/legacy/`) are being retired (register pending item 17).

## Rollback

`rollback.yml` takes a release name (empty means the one before the newest), reads its record and moves all five functions together, then tests the site and puts them back if it fails. It shares the release concurrency group, so it never interleaves with a release. The earlier web assets are still in the bucket, and the media task revision that `worker-long` names is kept (`skip_destroy`), so video processing keeps working after a rollback. The schema is not rolled back: migrations are additive. Getting data back is [DISASTER_RECOVERY.md](DISASTER_RECOVERY.md).

## Secrets

Application secrets are SecureString parameters under `/vivekium/production/` (webhooks: `/vivekium/production/webhooks/`; the voice relay: `/vivekium/production/voice-relay/`, which holds only its copy of `SARVAM_API_KEY`), typed by the owner and read at cold start, one level deep: no function may read its path recursively. A new Sarvam key is written to both `SARVAM_API_KEY` parameters. Terraform never writes a value. Which are still missing on production is in [PRODUCTION_WIRING_AUDIT_2026-12-11.md](../history/verification/PRODUCTION_WIRING_AUDIT_2026-12-11.md).

The Cal.com webhook secret has its own script, `scripts/set-cal-webhook-secret.ps1`: it writes `CAL_WEBHOOK_SECRET` to the local `.env` and to Parameter Store without printing it. The api function reads it, so it is not under `webhooks/`. The webhook is `https://app.vivekium.com/api/v1/webhooks/cal`.

## Owed by the administrator (hardening of 2026-12-25)

Decided, pending until the owner does it. Reasons: [SECURITY_HARDENING_2026-12-25.md](SECURITY_HARDENING_2026-12-25.md).

1. **Before the release that narrows the voice relay's role:** copy the Sarvam key to the relay's own path, `/vivekium/production/voice-relay/SARVAM_API_KEY` (SecureString, the same value as `/vivekium/production/SARVAM_API_KEY`), without printing it. Until it exists the relay starts with no key, Sarvam refuses it and every mic session falls back to Amazon Transcribe (the `voice-provider-fallback` alarm fires).

   ```powershell
   $v = aws ssm get-parameter --name /vivekium/production/SARVAM_API_KEY --with-decryption --query Parameter.Value --output text --profile vivekium-admin --region ap-south-1
   aws ssm put-parameter --name /vivekium/production/voice-relay/SARVAM_API_KEY --type SecureString --value $v --profile vivekium-admin --region ap-south-1 | Out-Null
   Remove-Variable v
   ```

2. **Apply `infra/bootstrap`** ([AWS_BOOTSTRAP.md](AWS_BOOTSTRAP.md), plan then apply the saved file). The plan changes only the release role's `scoped-iam` policy (`iam:UpdateAssumeRolePolicy` removed) and its `guardrails` policy (new denies `NoTrustPolicyChanges`, `NoPublicFunctionUrls`, `OnlyCloudFrontMayInvoke`, `NoResourcePolicyGrants`, `NoDirectKeyGrants`, `NoAcls` (no bucket, object or object version ACL write on any bucket), `DataBucketAccessIsNotAReleaseResource`). After it, a change to a trust document, to the mail events key's policy, or to a data bucket's policy, ACL or public access block, is applied from the administrator profile, never by a release.

## Mail events subscription

SNS asks the api to confirm the subscription. The first release that creates it sends that request before `live` moves, so send it again once the release is done. Repeat calls are harmless.

```powershell
aws sns subscribe --topic-arn arn:aws:sns:ap-south-1:646145579297:vivekium-mail-events --protocol https --notification-endpoint https://app.vivekium.com/api/v1/email-senders/events/ses --profile vivekium-admin --region ap-south-1
```

Confirmed when `aws sns list-subscriptions-by-topic` shows an ARN in place of `PendingConfirmation`.

**Stop mailing a person who asks** (the privacy notice promises it):

```powershell
aws sesv2 put-suppressed-destination --email-address person@example.com --reason COMPLAINT --profile vivekium-admin --region ap-south-1
```

## Internal billing exemption (register C-12)

The database is private, so the operator script runs inside the `vivekium-migrate` function, from an explicit event. It is a dry run unless `apply` is the JSON value `true`; `revoke: true` clears the exemption. Run after the company has registered and verified its mailbox.

```powershell
'{"grant_internal_billing_exemption":{"domain":"straftstudio.com","admin_email":"admin@straftstudio.com","reason":"Owner statement 2026-12-14","apply":false}}' | Set-Content -Encoding ascii grant.json
```

```powershell
aws lambda invoke --function-name vivekium-migrate --payload fileb://grant.json --profile vivekium-admin --region ap-south-1 grant-result.json
```

`grant-result.json` holds `status` (0 done or dry run, 2 refused) and the sentence explaining it.

## Backfill: the expected pay a resume states

Resumes parsed before 2026-12-30 carry no stored expected pay, so a candidate with no form answer reads "Not stated" until this runs once after the release. The task `pickready.backfill_resume_expected_pay` (`backend/app/workers/tasks_backfill.py`) reads each stored resume with the same code the parse uses, writes only `stated_expected_pay`, calls no model, is safe to run twice, and logs counts only. It is not scheduled. Run the `Backfill expected pay` workflow (`.github/workflows/backfill-expected-pay.yml`, Actions, Run workflow), or send it to the `worker-long` function as an SQS-shaped event with no run id, the shape the release check uses; `batchItemFailures` must be `[]`. Not yet run in production.

```powershell
'{"Records":[{"messageId":"backfill-expected-pay","body":"{\"run_id\": \"\", \"task\": \"pickready.backfill_resume_expected_pay\", \"args\": [], \"kwargs\": {}}"}]}' | Set-Content -Encoding ascii backfill.json
```

```powershell
aws lambda invoke --function-name vivekium-worker-long --qualifier live --payload fileb://backfill.json --profile vivekium-admin --region ap-south-1 backfill-result.json
```

The function log line `backfill_resume_expected_pay read= stored=` gives the counts.

## Region

`ap-south-1` is the owner's choice (register I-30, I-44): the product bills in INR and its candidates and their personal data are in India. The region reaches Terraform as `TF_VAR_region` from the repository variable `AWS_REGION` and `infra/production/terraform.tfvars`.

## Rolling back past the assessment paper

Rolling back the functions to a version from before 2026-12-24 is not enough once a paper has started: the earlier version cannot serve it. Fix forward. What that release carried: [record](../verification/ASSESSMENT_RELEASE_2026-12-24.md). The AI interview (W-106, released 2026-12-25) moves the same line: once an interview has started, a release from before it cannot serve it, so fix forward there too.

## Not yet proven

- A signed-in journey on production (sign-in, post a job, apply, sit an assessment): owed ([WAVE1_RELEASES_2026-12-10.md](../history/verification/WAVE1_RELEASES_2026-12-10.md)).
- A database restore: never rehearsed ([VERIFICATION_PENDING.md](../verification/VERIFICATION_PENDING.md) row 12).
