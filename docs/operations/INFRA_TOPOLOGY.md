# Infrastructure topology

**Status:** current. **Reviewed:** 2026-10-14 against `infra/legacy/environments/pilot` composition names; counts and sizes are as last recorded.

What runs where on AWS, as composed by `infra/legacy/environments/pilot/main.tf`
after the Vivekium simplification release (2026-09-25). Pilot IS the live site
(region `ap-south-2`); `infra/legacy/environments/staging` and `production` have never
been applied, and `production` is DERIVED from `staging` by
`infra/legacy/environments/derive-production.py` (run it, then review
`git diff infra/legacy/environments/production`). Deploying is `DEPLOY_AWS.md`;
disaster recovery is `DISASTER_RECOVERY.md`. The code sandbox described
below is decided removal (register S-20), not a live component.

## Decided, pending (owner, 2026-11-29 and 2026-11-30)

Not designed in detail and not built. The rest of this page records the previous `ap-south-2` pilot, whose account and domain the owner no longer uses (I-33, I-35).

- **From scratch (I-32, I-33):** a new AWS account, new Terraform and GitHub Actions pipelines, no data carried over.
- **Mumbai, `ap-south-1` (I-30).** **Production** (I-34), domain `vivekium.com`, registered through Squarespace, mail on Google Workspace (I-35). No demo mode (I-36). Firebase, Razorpay and Tavily stay (I-37).
- **Load (I-32):** 100 concurrent people using the platform, not 100 simultaneous assessments.
- **Near-zero idle cost (I-31):** costly services sleep or are off; a request wakes them; work queues in SQS; a long task keeps its worker until done. A slow first visit after days idle is accepted.
- **Constraints for the design:** a database can only auto-pause with no open connection and no RDS Proxy (AWS Aurora documentation, minimum idle window five minutes), so today's five and fifteen minute sweeps would keep it awake; always-on items (load balancer, NAT gateway, standing Fargate services, provisioned database and Redis) cannot meet I-31 as they are.
- **Account change (2026-12-05, I-52):** the current account is `646145579297` ([AWS_BOOTSTRAP.md](AWS_BOOTSTRAP.md)). The 2026-12-02 and 2026-12-03 entries below were built in the now suspended account `589885114704`; only `infra/bootstrap/` has been applied in the current one.
- **Account set-up facts:** the AWS plan is the owner's choice; no Marketplace billing is needed for the current models (A-32). People sign in through IAM Identity Center (I-52).
- **Direction (I-38):** serverless first with a few on-demand containers. Approved design: [workload placement](../architecture/CLOUD_WORKLOADS.md) and [delivery](../architecture/DEVOPS_DELIVERY.md).
- **Reliability and lifecycle:** [targets and accepted failure points](../architecture/RELIABILITY_PERFORMANCE.md), [agent automation](../engineering/sdlc-automation.md).
- **Built so far (2026-12-02, I-44):** `infra/production/` holds a state bucket, the Route 53 zone for `vivekium.com` with the Google Workspace records, an ACM certificate in `us-east-1` and a budget. DNS stays at Squarespace and the Route 53 zone is not delegated (I-53). Evidence: [DNS_MAIL_LOSS_2026-12-09.md](../verification/DNS_MAIL_LOSS_2026-12-09.md). Everything else in this list is still not built. Re-apply with `terraform init -backend-config=backend.hcl` in that folder (`backend.hcl` and `terraform.tfvars` are gitignored and hold the bucket name and the alert address).
- **GitHub to AWS (2026-12-02, I-45):** `infra/bootstrap/` (applied once from the administrator's machine; its own state key `bootstrap/terraform.tfstate`; `backend.hcl` and `terraform.tfvars` gitignored) holds the GitHub OIDC provider, the read-only role `vivekium-gha-plan`, the release role `vivekium-gha-release` and the permissions boundary `vivekium-workload-boundary`. Workload roles the release role creates are named `vivekium-wl-*` and must carry the boundary. Role ARNs are repository variables (`AWS_PLAN_ROLE_ARN`, `AWS_RELEASE_ROLE_ARN`), not secrets. Evidence: [GITHUB_AWS_OIDC_2026-12-02.md](../verification/GITHUB_AWS_OIDC_2026-12-02.md). `infra/bootstrap/` also holds the image registry `vivekium-app` and the account activity trail `vivekium-account-activity` (the release role may not change a trail), both applied 2026-12-03.
- **New foundation (2026-12-03, phase 2, released; served only on its CloudFront domain until the hosts switch):** `infra/modules/` (network, nat, database, tables, storage, queues, functions, media_task, edge, mail, schedules, observability) composed by `infra/production/main.tf`; released by `.github/workflows/release.yml` after approval in the `Production` environment. Plan: [phase-2.md](../engineering/rebuild/phase-2.md). The old Terraform is in `infra/legacy/` and its pipeline (`deploy.yml`) runs only by hand until launch. Images (phase 3 task 3.1, not yet released): one registry `vivekium-app` holds a Python image from `backend/` (api through the Lambda Web Adapter, worker through `awslambdaric`, video task as the `agent` role) and a Node image from `frontend/` (web through the adapter), tagged `python-sha-*` and `node-sha-*`; each function runs its image by digest.
- **Ruled:** session media is removed at job closure (V-30); the viewing copy ends with the browser session (V-49).

## 1. Compute

| Unit | Kind | Runs | Notes |
|---|---|---|---|
| `api` | ECS Fargate service | the backend image, FastAPI | behind the ALB; holds `lambda:InvokeFunction` on the two drafting functions and SES send |
| `frontend` | ECS Fargate service | the Next.js image | behind the ALB (default target group) |
| `analysis` | ECS Fargate service | the analysis-service image (diarization, the flagged AI-text detector) | one secret, `HUGGINGFACE_TOKEN`; reached through Cloud Map |
| `agent` | on-demand Fargate task definition | the backend image, `command = ["agent"]` | one task per `Route.ECS` dispatch (scoring, question generation, recording processing), started by the trigger, stops on exit |
| `migrate` | on-demand Fargate task definition | the backend image, `command = ["migrate"]` | the only container with `POSTGRES_MIGRATION_ROLE`; `scripts/run-migration.sh` polls it to STOPPED |
| `readypick-task-worker` | Lambda, backend image `<tag>-fn` | every `Route.LAMBDA` task | invokes ITSELF for Lambda-to-Lambda dispatch; holds the object-store, SES and Transcribe grants |
| `readypick-jd-gen`, `readypick-company-profile` | Lambda, backend image | the two synchronous drafting agents | invoked by the API only |
| `readypick-assessment-trigger` | Lambda, zip | `ecs:RunTask` for the `agent` family | the ONLY holder of `iam:PassRole`; thirty lines and boto3 |
| `inbound_email` | Lambda, zip | parses SES inbound mail from S3 via SNS | exists only when `INBOUND_EMAIL_DOMAIN` is set: pilot has none (inert) |
| Judge0 host | EC2 t3.medium, AL2023, optional | the code sandbox. **Decided removal (S-20)**; stage A resources were destroyed on 2026-09-28 and nothing is provisioned | `judge0_enabled` / `judge0_instance_enabled` / `judge0_clients_enabled`, all default false |
| Image builder | CodeBuild, native arm64 | image builds from a commit on main | `infra/legacy/modules/image_builder`, `scripts/build-images-remote.sh`; the role can push to ECR and never deploy |

**Retries live in one place**: `runtime.run_task` owns them and every Lambda
event invoke config sets `maximum_retry_attempts = 0`.

**Every task declares its RLS scope** (`@task(..., rls=...)`); a `tenant`
task opens `tenant_worker_session`, scoped by connection startup parameters on
a private engine.

## 2. Data

| Store | Module | Notes |
|---|---|---|
| Postgres + pgvector | `rds` (`db.t4g.medium`, 50 GB floor, 200 GB ceiling, `multi_az = false`) | the app connects as `pickready_app` (NOINHERIT, its own rotated password); `?ssl=require`; no RDS Proxy (pinning, 2026-09-10) |
| Redis | `elasticache`, `noeviction` | rate limiter and the web-search breaker; every client is a `LoopBoundRedis`. Caches, auth sessions, context tokens, security codes, run-status records and proctoring state are on DynamoDB (`core/kv.py`, task 3.4) |
| Object store | `s3`, one bucket, KMS | see section 3 |
| Transcribe working bucket | `aws_s3_bucket.transcribe`, in the Transcribe region, SSE-S3 | spoken answers are copied here for Transcribe and expire |
| Secrets | `secrets` | read map per service, enumerated; `service_secret_writers` for the rotation; `LLM_KEY_ENCRYPTION_SECRET` HELD, granted to no service |

## 3. The object store

One bucket per environment, default encryption `aws:kms` under the
environment's key (`aws_kms_key.this`). **The bucket policy refuses any
encryption other than `aws:kms`, any KMS key other than this environment's,
and `aws:kms` without a key id**, so every writer sends `aws:kms` and
`S3_KMS_KEY_ID` (the key's ARN) through `object_storage.sse_arguments`; an
empty key id refuses before any request. Versioning is on
(`noncurrent_retain_days`, thirty in pilot).

| Prefix | Written by | Lifecycle (the BACKSTOP, not the clock) |
|---|---|---|
| resumes, compliance, attachments, legacy BGV documents (no new uploads) | `object_storage` | none |
| `project-intake/` | project evidence intake | deleted by the pipeline after derivation, HEAD-confirmed |
| `assessment-raw/` | session recording segments (multipart) | 7 days; noncurrent versions 1 day |
| `assessment-compressed/` | the processed recording | 90-day backstop in the legacy stack (the database removes it at job closure); noncurrent 1 day |
| `voice-answers/` | spoken answers | 1 day; noncurrent 1 day |

The clock for a recording is `video_recordings.media_purge_due_at`, stamped
once at finalize; `pickready.reconcile_assessment_recordings` purges at the
earlier of that and the job-closure purge. A HEAD-confirmed delete on a
versioned bucket leaves the bytes readable at their version, which is why each
media prefix expires noncurrent versions after one day. The media prefixes are
kept out of the Infrequent Access transition.

## 4. Network

VPC with public subnets (ALB, NAT), private subnets (ECS, in-VPC Lambdas) and
data subnets with NO route to the internet in either direction (RDS,
ElastiCache). The Judge0 host sits in its own subnet with no route out of the
VPC except a dedicated S3 gateway endpoint limited to ECR layers and the AL2023
repository; its security group admits port 2358 from the `judge0_client`
group only, never from the shared `ecs` group. WAF in front of the ALB; ACM and
DNS for `readypick.ai` (the domain stays; the product name is Vivekium).

## 5. Schedules

The pilot's `module "scheduler"` holds the `rate()` rules of the code it runs.
On `main`, timed work is nightly or one-time (rebuild task 3.8) and
`tests/test_schedule_parity.py` compares `app/workers/schedule.py` with
`infra/modules/schedules`, not with this environment. Sweeps added or rewritten by
this release: `reconcile_job_setup` (rewritten), `remind_unsaved_skills`,
`reconcile_queued_emails`, `reconcile_assessment_recordings`,
`reconcile_coding_submissions`, `probe_code_execution`,
`repair_semantic_index` (`purge_closed_job_assessments` is the 2026-09-22 closure sweep). `reconcile_coding_submissions` and `probe_code_execution` belong to the sandbox and go with it.
`verify_code_execution_sandbox` is registered and deliberately NOT scheduled.

## 6. Alarms added by this release

`infra/legacy/modules/observability`, each a log metric filter over a token the code
logs, each pinned to its constant by a test:

| Alarm | Token | Log group | Meaning |
|---|---|---|---|
| `*-prism-statement-withheld` | `prism.statement_withheld_for_review` | agent | a report withheld an uncited statement (a prompt regression or wiring defect) |
| `*-miti-not-assessed-final` | `miti.not_assessed_final_report` | agent | a report was written with skills "Not assessed" on its final attempt |
| `*-rag-repair-degraded` | `rag.repair.degraded` | task worker | the semantic repair sweep could not embed for three consecutive hours |
| `*-judge0-*` | host metrics and log lines | Judge0 host | defined with the sandbox module; moot while nothing is provisioned |

## 7. Switches that are OFF on pilot, and why

| Switch | State | Why |
|---|---|---|
| `CODE_EXECUTION_BACKEND` | `disabled` | the sandbox is decided removal (S-20); the setting is removed with the code |
| `judge0_enabled`, `judge0_instance_enabled`, `judge0_clients_enabled` | false | nothing is provisioned; removed with the sandbox module |
| `transcribe_enabled` | true on the task-worker Lambda; the API task definition must carry `TRANSCRIBE_ENABLED=true` too (decided, pending apply: it does not on `readypick-pilot-api:57`) | the API decides whether the microphone is offered; the Lambda transcribes |
| `INBOUND_EMAIL_DOMAIN` | empty | the region does not receive SES mail; reply threading is inert |

`DEMO_MODE` is not one of the switches above. As of 2026-10-30 the pilot API task definition `readypick-pilot-api:56` sets `DEMO_MODE=true` and `DEMO_MODE_CONFIRM=public-demo`. The frontend image `readypick-pilot-frontend:46` (tag `sha-cdf9b73d358a`) was built with `NEXT_PUBLIC_DEMO_MODE=true`. The code default is off. tfvars were not changed and must not say `demo_mode=true`. The CAPTCHA removal is deployed on `readypick-pilot-api:56` and `readypick-pilot-frontend:46`. [DEMO_MODE.md](DEMO_MODE.md)
