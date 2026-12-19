# The ReadyPick pilot as a current description, removed 2026-12-14

**What:** operational and architecture text that still described the ReadyPick pilot (`readypick-pilot`, `ap-south-2`, account `016617990245`) as the live site: ECS Fargate services behind an ALB with WAF, RDS PostgreSQL 16, ElastiCache Redis, Secrets Manager, KMS-encrypted S3, a zip trigger Lambda holding `iam:PassRole`, the analysis service, `deploy.yml` with `scripts/build-images-remote.sh`, `run-migration.sh`, `verify-deployment.sh`, and the never-applied `infra/legacy/environments/staging` and `production`.

**When:** written 2026-09 to 2026-10 (reviewed 2026-10-14); the pilot account was left on 2026-11-30 (register I-33). Production in account `646145579297` went live through `release.yml` on 2026-12-03 and 2026-12-10 ([../verification/PHASE2_RELEASE_2026-12-03.md](verification/PHASE2_RELEASE_2026-12-03.md), [../verification/WAVE1_RELEASES_2026-12-10.md](verification/WAVE1_RELEASES_2026-12-10.md)).

**Why obsolete:** none of it runs. The owner's rule is that no old documentation stays outside `docs/history/`.

**Replaced by:** [../operations/DEPLOY_AWS.md](../operations/DEPLOY_AWS.md) (releasing), [../operations/INFRA_TOPOLOGY.md](../operations/INFRA_TOPOLOGY.md), [../operations/DISASTER_RECOVERY.md](../operations/DISASTER_RECOVERY.md), [../engineering/infrastructure.md](../engineering/infrastructure.md), [../architecture/DEVOPS_DELIVERY.md](../architecture/DEVOPS_DELIVERY.md).

## Items

| Item | Removed or changed | Retrieve |
|---|---|---|
| Pilot deployment runbook (state bucket, OIDC steps, offline plan, staging, WAF, image-tag rollback, cost of Fargate) | `docs/operations/DEPLOY_AWS.md` rewritten for `release.yml` | `git show 8e8d7b6b:docs/operations/DEPLOY_AWS.md` |
| CI/CD short version for the pilot pipeline | `docs/operations/SETUP.md` deleted; its live parts are in `DEPLOY_AWS.md` | `git show 8e8d7b6b:docs/operations/SETUP.md` |
| Pilot topology: compute, data, buckets, network, `rate()` schedules, alarms, switches off on pilot | `docs/operations/INFRA_TOPOLOGY.md` rewritten from `infra/production` | `git show 8e8d7b6b:docs/operations/INFRA_TOPOLOGY.md` |
| RDS instance restore, `DATABASE_URL` and master credential repair, Redis loss, ECS service restart | `docs/operations/DISASTER_RECOVERY.md` rewritten for Aurora | `git show 8e8d7b6b:docs/operations/DISASTER_RECOVERY.md` |
| Demo mode on the pilot: task definitions `readypick-pilot-api:56`, `readypick-pilot-frontend:46`, September 2026 cost (about 116.60 USD), the `ap-south-2` Fargate quota of 2 vCPU and the analysis service scaled to 0 | Removed from `DEMO_MODE.md`, `security.md`, `where-to-change.md`, `docs/README.md`; "deployed on" sentences for the CAPTCHA removal removed from `ESD.md`, `PRD.md`, `README.md`, `security.md` | `git show 8e8d7b6b:docs/operations/DEMO_MODE.md` |
| Pilot infrastructure rules (derive-production, QEMU fallback, ECS digest checks, smoke token, `C:\pickready` canonical) | `docs/engineering/infrastructure.md` and `.claude/rules/infrastructure.md` rewritten | `git show 8e8d7b6b:docs/engineering/infrastructure.md` |
| ESD stack and deployment rows (ECS, ALB, RDS 16, ElastiCache, Secrets Manager, KMS bucket, `lambda/` zips, Gunicorn) | `docs/architecture/ESD.md` sections 2 to 4, 21, 23, 24 | `git show 8e8d7b6b:docs/architecture/ESD.md` |
| README and CONTRIBUTING: pilot deployment paragraph, Redis as shared state, ElastiCache version notes, `cd pickready` | Rewritten | `git show 8e8d7b6b:README.md`, `git show 8e8d7b6b:CONTRIBUTING.md` |
| New-team-member guide section 14 ("not yet deployed in this account") and the target design with ECS, ElastiCache, KMS, CodeBuild | `docs/history/intern-2026-12-15.md` sections 4, 6, 7, 8, 9, 14 to 16 | `git show 8e8d7b6b:docs/history/intern-2026-12-15.md` |
| DEVOPS_DELIVERY section 2 "Today (measured 2026-11-30)": the 1,500-line pipeline, old repository secrets, unpinned actions, scripted pilot releases | Section removed; status line updated | `git show 8e8d7b6b:docs/architecture/DEVOPS_DELIVERY.md` |
| BACKGROUND_WORK: "built, not released", the pilot's `readypick-jd-gen` and `readypick-company-profile` entry points, the pilot's `rate()` rules, Redis as the run-status store and section 9 "Redis and the health probe" | Rewritten; section 9 is now the short-lived store | `git show 8e8d7b6b:docs/spec/BACKGROUND_WORK.md` |
| AI_RUNTIME: "Pilot runs `voyage`", "the pilot held no candidates" | Rewritten | `git show 8e8d7b6b:docs/architecture/AI_RUNTIME.md` |
| Branch protection measured on `HanuLisa-Technologies-LLP/pickready` against `deploy.yml` jobs | Re-measured 2026-12-14 on `Varpitech-Private-Limited/Vivekium`; jobs are in `ci.yml` | `git show 8e8d7b6b:docs/operations/BRANCH_PROTECTION.md` |
| VERIFICATION_PENDING row 10 observation of the pilot (task-worker Lambda, `readypick-*` Transcribe job names) and "on pilot" proofs | Rows point at production | `git show 8e8d7b6b:docs/verification/VERIFICATION_PENDING.md` |
| `C:\pickready` as the canonical repository | `docs/engineering/development-storage-policy.md` names `C:\Vivekium` | `git show 8e8d7b6b:docs/engineering/development-storage-policy.md` |
| Pilot measurements: the AI upgrade baseline of 2026-09-09 and the production defects matrix of 2026-11-01 | Moved whole, as raw evidence, to [baseline/AI_UPGRADE_BASELINE.md](baseline/AI_UPGRADE_BASELINE.md) and [diagnostics/PRODUCTION_DEFECTS_2026-11-01.md](diagnostics/PRODUCTION_DEFECTS_2026-11-01.md) | the files themselves |
