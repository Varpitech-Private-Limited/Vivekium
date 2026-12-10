---
paths:
  - "infra/**"
  - ".github/**"
  - "scripts/**"
  - "**/Dockerfile*"
  - "docker-compose*.yml"
---
# Infrastructure (digest; full rules in docs/engineering/infrastructure.md)

- New foundation: `infra/modules/` + `infra/production/`, released only by `release.yml` with owner approval; `infra/bootstrap/` is applied by the administrator. The old Terraform is `infra/legacy/` (pilot); `deploy.yml` is manual-only.
- Pilot is the live site; legacy staging and production are never applied. Do not run `terraform apply` or deploy unless the owner says so.
- `main` is the only deployable branch; a push to it starts the pipeline. Verify a deploy by image digest, not exit code.
- IAM is per service and enumerated; no wildcards. Never delete state, tfvars, secrets, backend config or the lock file.
- A new nightly sweep needs the Python schedule entry AND its entry in `infra/modules/schedules`. No rule runs more often than nightly (CLOUD_WORKLOADS group 4).
- Never write credentials into a file. One Compose project; clean up temporary worktrees and containers (`docs/development-storage-policy.md`).
- Email is SES only (register I-20): `infra/modules/mail` holds the identity, DKIM, MAIL FROM and configuration set; production passes `SES_CONFIGURATION_SET`, `PLATFORM_SENDER_EMAIL` (`contact@vivekium.com`) and `PLATFORM_SECURITY_SENDER_EMAIL` (`noreply@vivekium.com`); the worker may `ses:SendEmail` only on that identity and set.
- Owner 2026-11-30: new from-scratch Mumbai deployment with near-zero idle cost (register I-30 to I-49; design in docs/architecture/CLOUD_WORKLOADS.md, DEVOPS_DELIVERY.md, RELIABILITY_PERFORMANCE.md, docs/engineering/sdlc-automation.md). Phase 2 foundation released 2026-12-03 (docs/verification/PHASE2_RELEASE_2026-12-03.md); public hosts still point elsewhere. Owner 2026-12-05 (I-52): the account is now `646145579297` (SSO profile `vivekium-admin`); only bootstrap is applied there (docs/operations/AWS_BOOTSTRAP.md).
