# Rebuild phase 2: Terraform foundation and new pipelines (plan)

Status: **released 2026-12-03** (placeholder image; evidence [PHASE2_RELEASE_2026-12-03.md](../../verification/PHASE2_RELEASE_2026-12-03.md)). Public hosts are not switched yet. Choices made while building: register I-49 (origin access control instead of a secret header; trail in bootstrap; old Terraform in `infra/legacy/` with its tests kept); the worker's time limit is 120 s until phase 3 gives long queues their own function. Design: [DEVOPS_DELIVERY.md](../../architecture/DEVOPS_DELIVERY.md) sections 4 to 8, [CLOUD_WORKLOADS.md](../../architecture/CLOUD_WORKLOADS.md), register I-44, I-45, I-46. That release lives in the suspended account `589885114704`; the current account has not had it (I-52).

## In simple words

Write, as code, every piece of the new AWS setup, and the GitHub jobs that test, plan and release it. Then release a nearly empty application through them: the site answers "healthy", the database sleeps, and the bill when idle matches the design. Nothing is applied to AWS without the owner approving the plan in the `Production` environment.

## Choices made (technical, the agent's)

- **One composition, two copies.** `infra/production/` takes `env_name` (`production` or `rehearsal`). The rehearsal copy is the same code with its own state key (`rehearsal/terraform.tfstate`) and hosts under `rehearsal.vivekium.com`, created and destroyed in phase 6. This answers how D8's copy comes "from the same Terraform".
- **Certificate.** A new `us-east-1` certificate for `vivekium.com`, `www`, `app`, `demo` (and `*.rehearsal`) replaces today's apex-and-www one. Its validation records are added at Squarespace by the owner (I-53); a `*.rehearsal` name needs its own record there.
- **Hosts stay dark until launch.** CloudFront is built with its aliases, but the apex and `www` records keep pointing at Squarespace and `app`/`demo` records are not created until phase 7, with the owner. Phase 2 smoke tests use the CloudFront domain name with a `Host` header.
- **Near-empty application** means: the API function answers `/api/health` (no database) and `/api/health/deep` (wakes the database, one query); the frontend function serves one page; five queues with dead-letter queues exist and a worker logs and deletes; schedules exist but are disabled; the video task definition exists, no service runs.
- **Old pipeline.** The rebuild prompt (2026-12-02, latest) removes the old pipeline at launch (phase 7); I-45 said phase 2. Taking the latest: `deploy.yml` stays until phase 7, but its trigger on `main` becomes manual-only in this phase, so a merge never deploys the old system and the new `release` alone runs on merge.

## Tasks

| # | Task | Test or check | Acceptance |
|---|---|---|---|
| 2.1 | Modules: `network` (one VPC, private subnets, no NAT gateway), `nat` (one ARM instance, auto-replaced on failed health check) | `terraform validate`, tflint, checkov, Trivy config | Plan shows no NAT gateway and one instance |
| 2.2 | `database`: Aurora PostgreSQL Serverless v2, minimum 0 capacity, 5 minute auto-pause, no public address, deletion protection, backups with point-in-time restore, pgvector | Policy test: `min_capacity == 0`, `publicly_accessible == false`, `deletion_protection == true` | Plan attributes match |
| 2.3 | `tables` (DynamoDB on demand, with time-to-live, for today's Redis uses: sessions, security codes, rate limits, warning counter, caches, run status) | Unit test on the table list | Plan shows on-demand billing |
| 2.4 | `storage` (private, encrypted, versioned buckets; web assets; uploads with CORS for signed uploads only from `app.vivekium.com`) | Policy test: block public access on every bucket | Plan |
| 2.5 | `queues`: five SQS queues (waiting person, scoring, bulk, mail, data duties) and their dead-letter queues, each with its own concurrency cap | Test: exactly five, each with a redrive policy | Plan |
| 2.6 | `functions`: API, web, worker; one narrow role each; `live` alias the only thing outside Terraform (`lifecycle.ignore_changes` on the alias version) with the test that states it | Test reads the module and finds exactly one `ignore_changes` | Plan |
| 2.7 | `media_task` (ARM Fargate task definition, no service) | validate | Plan |
| 2.8 | `edge`: CloudFront with paths `/api/*` to the API function URL (secret origin header), everything else to web, security headers, `__/auth/*` forwarded to Firebase (sign-in across hosts, V-51); new certificate | Test: origin header comes from Secrets Manager, never a literal | Plan |
| 2.9 | `mail`: SES domain identity, DKIM, MAIL FROM, configuration set, events to a queue (phase 1 task 1.5) | validate | Plan shows the records; owner approves |
| 2.10 | `schedules` (EventBridge Scheduler, disabled) and `observability` (alarms of DEVOPS_DELIVERY section 8, budget and cost anomaly monitor, account activity trail, logs 30 days, alerts to `manjunath@vivekium.com`) | Test: alarm "database awake with no traffic" exists | Plan |
| 2.11 | Placeholder handlers for API, web and worker in the repository, built as ARM images | Unit tests on the handlers | Images build in CI |
| 2.12 | Workflows `ci`, `plan`, `release`, `scheduled`, `rollback`; actions pinned by commit; no `pull_request_target`; Dependabot for actions, Python, npm, Docker, Terraform; CODEOWNERS; pull request template; CodeQL; Trivy on files, images and Terraform; SBOM and attestation; ESLint and a Python linter as gates | Workflow lint (actionlint) and a test that every `uses:` is pinned by commit | `ci` green on a pull request |
| 2.13 | `deploy.yml` trigger on `main` made manual-only | Test asserts no `push` trigger | Merge runs only `release` |
| 2.14 | Rewrite, not delete, the tests that read the old Terraform or workflow: `test_terraform_remote_state`, `test_deploy_secret_hygiene`, `test_deploy_workflow_guard`, `test_schedule_parity`, `test_env_example_parity`, `test_app_db_credential`, `test_code_sandbox_infra`, `test_code_execution_provider`, `test_image_builder_infra`, `test_media_retention_d4`, `test_miti_not_assessed`, `test_prism_withheld_alarm`, `test_siddhi_uncited_goes_to_review`, `test_placeholder_secret`, `test_voice_transcribe_job_name`, `test_intercom_removed`, `test_health`, `test_no_live_vendor_claims`, and the sweeps `removal_sweep`, `test_grading_split_removed`, `test_yukti_legacy_removed`, `test_gcp_and_celery_wording_removed` | Each reads the new layout | Backend suite green |
| 2.15 | `plan` on the pull request, then the first `release` after the owner approves | Plan posted on the pull request; release run log | **Owner approves the apply** |
| 2.16 | Evidence: smoke tests through CloudFront, database asleep after 5 minutes idle, idle cost read from Cost Explorer after a quiet day | Recorded in `docs/verification/` | Idle bill matches CLOUD_WORKLOADS |

Subagents can take 2.1 to 2.10 (separate module folders), 2.12 to 2.13 (workflows) and 2.14 (tests) in parallel; 2.11 and 2.15 to 2.16 are serial.

**Phase done when** 2.16 is recorded and every check above is green.
