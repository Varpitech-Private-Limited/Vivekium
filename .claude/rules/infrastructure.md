---
paths:
  - "infra/**"
  - ".github/**"
  - "scripts/**"
  - "**/Dockerfile*"
  - "docker-compose*.yml"
---
# Infrastructure (digest; full rules in docs/engineering/infrastructure.md)

- One environment, production: account `646145579297`, `ap-south-1`, `infra/modules/` composed by `infra/production/`, released only by `release.yml` with owner approval; `infra/bootstrap/` is applied by the administrator. Do not run `terraform apply`, a migration or a release unless the owner says so.
- `main` is the only deployable branch; a push to it starts the release. Verify by image digest, not exit code. Rollback moves the `live` alias (`rollback.yml`).
- IAM is one narrow role per function, enumerated, no wildcards, under the workload boundary. Never delete state, tfvars, backend config or the lock file.
- A new nightly sweep needs the Python schedule entry AND its entry in `infra/modules/schedules`. No rule runs more often than nightly (CLOUD_WORKLOADS group 4).
- Secrets are SSM parameters under `/vivekium/production/`, typed by the owner. Never write credentials into a file. One Compose project; clean up temporary worktrees and containers (`docs/development-storage-policy.md`).
- Platform email is the Google Workspace SMTP relay (`EMAIL_PROVIDER=google_smtp`, register I-60). `infra/modules/mail` (SES identity, DKIM, MAIL FROM, configuration set, event topic) is reserved for SES and must not be destroyed.
- What runs: docs/operations/INFRA_TOPOLOGY.md. Releasing: docs/operations/DEPLOY_AWS.md. Live gaps: docs/verification/PRODUCTION_WIRING_AUDIT_2026-12-11.md.
