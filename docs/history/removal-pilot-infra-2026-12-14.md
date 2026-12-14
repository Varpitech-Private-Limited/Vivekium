# The pilot Terraform, the manual deploy workflow and the pilot scripts (removed 2026-12-14)

**What it was.** `infra/legacy/` (the ReadyPick pilot, staging and production roots on ECS, ALB, ElastiCache, the code sandbox, the image builder, the two zip Lambdas, `validate.sh`, `plan-offline.sh`); `.github/workflows/deploy.yml` (manual only: pilot build, pilot deploy, staging and production plan and apply); and the scripts only it or the pilot used: `build-images-remote.sh`, `deploy-services.sh`, `update-lambda-code.sh`, `verify-deployment.sh`, `run-migration.sh`, `rotate-app-db-credential.sh`, `pilot-baseline.sh`, `mirror-judge0-images.sh`, `smoke-test.sh`, `mint-smoke-token.py`. The CI `terraform` job lost its validate, offline-plan and plan-upload steps; tests that read the pilot Terraform were deleted or ported (`test_terraform_remote_state`, `test_deploy_workflow_guard`, `test_code_sandbox_infra`, `test_image_builder_infra`, and the pilot halves of `test_deploy_secret_hygiene`, `test_placeholder_secret`, `test_app_db_credential`, `test_media_retention_d4`, `test_prism_withheld_alarm`, `test_voice_transcribe_job_name`, `test_code_execution_provider`).

**Why obsolete.** Register pending row 17 (code part): the pilot account is gone (I-33) and the live release is `release.yml` with `infra/production`. Neither `release.yml`, `rollback.yml`, `plan.yml` nor `infra/production` referenced any removed file.

**Replaced by.** `release.yml` (migrate function, smoke test of each new version, `live` alias), `infra/modules` and `infra/production`. The wildcard IAM check moved to `infra/check-no-wildcard-iam.py` and still gates CI; its pilot-only allowlist entries were dropped. `test_env_example_parity` now reads `infra/production` and `infra/modules`.

**Left on the owner's disk.** Ignored local files under `infra/legacy/environments/` (state pointers, `terraform.tfvars`, saved plans) and `infra/plan-output/`. They are not deleted by this change; `.gitignore` keeps ignoring the plans until the owner deletes them.

**Original text.** `git show 8e8d7b6b:.github/workflows/deploy.yml`; `git ls-tree -r 8e8d7b6b infra/legacy`; `git show 8e8d7b6b:scripts/smoke-test.sh`.
