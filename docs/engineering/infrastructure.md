# Infrastructure and deployment rules

**Status:** current. **Reviewed:** 2026-12-14 against `infra/production/`, `infra/modules/` and `.github/workflows/`. Loaded on demand by `.claude/rules/infrastructure.md`.
What runs where: [../operations/INFRA_TOPOLOGY.md](../operations/INFRA_TOPOLOGY.md). Runbooks: [../operations/DEPLOY_AWS.md](../operations/DEPLOY_AWS.md), [../operations/DISASTER_RECOVERY.md](../operations/DISASTER_RECOVERY.md), [../operations/AWS_BOOTSTRAP.md](../operations/AWS_BOOTSTRAP.md). Design: [../architecture/DEVOPS_DELIVERY.md](../architecture/DEVOPS_DELIVERY.md), [../architecture/CLOUD_WORKLOADS.md](../architecture/CLOUD_WORKLOADS.md). Workspace hygiene: [../development-storage-policy.md](development-storage-policy.md).

## Environments and branches

- One environment, production: account `646145579297`, `ap-south-1`, composed by `infra/production/`. There is no staging site; a temporary copy from the same Terraform is the rehearsal (DEVOPS_DELIVERY section 11).
- `main` is the only deployable branch. A push to it starts `.github/workflows/release.yml`, which stops at the `production` environment's required reviewer. A pull request runs `ci.yml` (and `plan.yml` when `infra/` changes) and deploys nothing. Branch protection: [../operations/BRANCH_PROTECTION.md](../operations/BRANCH_PROTECTION.md).
- Fork pull requests get no cloud credentials; `pull_request_target` is not used. The release role trusts only this repository's `production` environment on `main`.

## Terraform

- Never apply from an agent task without explicit instruction. `infra/bootstrap/` is applied by the administrator; everything else only by `release.yml`.
- Terraform owns everything except which function version the `live` alias serves; the release and `rollback.yml` move it. No script updates a function behind Terraform.
- IAM is one narrow role per function, enumerated, never a prefix or wildcard, under the permissions boundary `vivekium-workload-boundary`. A `for_each` or `count` keyed on an ARN cannot be planned; key by a literal name.
- Secrets are SSM SecureString parameters under `/vivekium/production/`, typed by the owner; Terraform never writes a value. The application signs in to the database with IAM, not a password.
- Idle cost near zero: no load balancer, no NAT gateway (a NAT instance), no standing container, no customer-managed KMS key. A database that can pause must not be woken by frequent sweeps: no schedule runs more often than nightly (CLOUD_WORKLOADS group 4). The one exception is the outbox check `sweep_background_jobs`, hourly from 08:00 to 21:00 India time (owner decision W-38, 2026-12-16), so lost work is found within an hour while people use the product and the database still pauses at night.
- Never delete `*.tfstate`, `terraform.tfvars`, `backend.hcl`, retained plans or the lock file. `.terraform/providers` and downloaded modules are reproducible; the shared `TF_PLUGIN_CACHE_DIR` stays.

- AWS WAF is in `infra/modules/edge/waf.tf` behind `enable_waf`, **off** (register W-34). The AI spend, injection and health alarms are in `infra/modules/observability/ai.tf`. Both: [../operations/ALARM_RUNBOOK.md](../operations/ALARM_RUNBOOK.md).

- GenAI spans and metrics export only when `otel_exporter_otlp_endpoint` is set (empty by default); content capture stays `NO_CONTENT`.

## Releasing and verifying

- Images are built once, natively for ARM, in GitHub Actions and promoted by digest. Verify by digest, not exit code: the release checks each new function version's resolved image and the digest `/api/health` serves, directly and through CloudFront.
- Migrations run before `live` moves and are additive (expand, then contract: a destructive step carries a `# contract-after:` marker naming the release that stopped using the column, [database.md](database.md)).
- Rollback moves `live` back; it never rolls back the schema.
- Switches that are off on production (transcription, inbound email) are described as off until observed working ([../verification/PRODUCTION_WIRING_AUDIT_2026-12-11.md](../history/verification/PRODUCTION_WIRING_AUDIT_2026-12-11.md)).

## Supply chain checks in CI

- Secrets and fixable CRITICAL or HIGH advisories fail the `Security scan` job (Trivy, `.trivyignore.yaml`). `pip-audit` then lists every advisory against the hashed lock `backend/requirements.txt`; it reports and does not gate.
- Every backend package is pinned with hashes (`requirements.txt`, compiled from `requirements.in`).
- `Typing, structure and vendor honesty` runs `scripts/eval.sh` and `python -m app.evaluation.release_gate` offline, each only when its entry point exists.

## Workspace hygiene (permanent)

`C:\Vivekium` is canonical. Worktrees are temporary and need an owner and purpose; never trade tens of GB for agent parallelism without approval. One Compose project (`vivekium`, plus the test stack `readypick-test`); throwaways are named `pickready-tmp-<task>`, labelled `readypick.temporary=true` and removed before the task ends (`scripts/hygiene-check.sh --clean-temp`). Reproducible artifacts (`node_modules`, `.next`, caches, build output, provider downloads, Docker build cache) are not data. Never delete a PostgreSQL, MinIO or user-data volume without verifying and backing it up. End of every substantial task: confirm work is preserved, remove finished worktrees, clear safe artifacts, remove temporary containers, confirm the canonical stack config, report in two lines what was cleaned.

## One Terraform state, until it hurts

`infra/production/` is one root and one state (the bootstrap root, applied by the administrator, is the only other). A plan takes under a minute and one team uses it, so splitting would add ordering problems and save no time. **Split only when a plan passes 5 minutes, or two teams block each other's applies.** The one version of Terraform lives in `.github/terraform-version`; every workflow reads it through `./.github/actions/setup-terraform`. A plan that deletes or replaces a protected resource needs its exact address in `infra/destroy-overrides.txt` (DEVOPS_DELIVERY section 6).
