# GitHub to AWS over OIDC, account 646145579297

**Status:** measurement. **Measured:** 2026-12-05, from the AWS CLI and GitHub Actions on `Varpitech-Private-Limited/Vivekium` (register I-45, I-52). How it works and how to recover: [AWS_BOOTSTRAP.md](../../operations/AWS_BOOTSTRAP.md).

## Apply

`infra/bootstrap/` at commit `51c72b33` plus the trail-bucket deny in `roles.tf` (not committed at the time), Terraform 1.16.2, from the administrator's machine: `19 added, 0 changed, 0 destroyed`. A plan straight afterwards reported no changes. State is `bootstrap/terraform.tfstate` in the state bucket, AES256.

## Read back

| Item | Result |
|---|---|
| OIDC provider | one; `token.actions.githubusercontent.com`, audience `sts.amazonaws.com`; thumbprint filled in by AWS |
| `arn:aws:iam::646145579297:role/vivekium-gha-plan` | `ReadOnlyAccess`, inline `no-data-reads`, `state-read`; trust as designed |
| `arn:aws:iam::646145579297:role/vivekium-gha-release` | inline `approved-services`, `guardrails`, `scoped-iam`; no managed policy; trust on `sub`, `aud`, `ref`, `job_workflow_ref` |
| Boundary | `vivekium-workload-boundary` v1 |
| Trail | `vivekium-account-activity`, logging, multi-region, log validation; bucket private, AES256 |
| ECR | `vivekium-app`, immutable tags, scan on push, lifecycle policy |
| IAM users, account access keys | none; root MFA on |
| Budget | none |

The roles carry no permissions boundary of their own; the boundary is for the roles the release role creates.

## Policy simulation (`iam simulate-principal-policy`)

| Principal and action | Decision |
|---|---|
| Release: put, delete, delete version, put bucket policy, put lifecycle, delete bucket on the trail bucket | explicit deny |
| Release: put object in a `vivekium-web-*` bucket | allowed |
| Release: stop the trail, create an access key, delete its own role | explicit deny |
| Plan: create bucket, create role | implicit deny |
| Plan: read a secret value | explicit deny |
| Plan: describe VPCs | allowed |

## Connection check

[Run 47523492448](https://github.com/Varpitech-Private-Limited/Vivekium/actions/runs/47523492448), manual, `main`, completed successfully:

| Check | Result |
|---|---|
| Plan role assumed; token `sub` ends `:ref:refs/heads/main`, `job_workflow_ref` ends `aws-connection-check.yml@refs/heads/main` | passed |
| Identity | `assumed-role/vivekium-gha-plan/gha-plan-check` |
| Plan role read | allowed |
| Plan role create bucket | refused |
| Release role assumed after approval by `SaravanKumarMK`; token `sub` ends `:environment:production`, `environment` = `production`, `ref` = `refs/heads/main`, `job_workflow_ref` as above | passed |
| Identity | `assumed-role/vivekium-gha-release/gha-release-check` |
| Release role read (`ec2 describe-availability-zones`) | allowed |
| Release role read an IAM user's access keys | refused |
| Release role read the OIDC provider | refused |
| Release role call a region outside the approved two | refused |
| Release role read a secret value | refused |

## GitHub settings

Variables `AWS_PLAN_ROLE_ARN`, `AWS_RELEASE_ROLE_ARN` and `TF_STATE_BUCKET` set to this account on 2026-12-05; the other five were already right. `Production`: required reviewers `manjuchro`, `SaravanKumarMK`; deployment branches `main`; administrator bypass allowed.

## Not proven

- The trail-bucket deny is shown by policy simulation only; no pipeline job has attempted it.
- Log files reach the trail bucket (first objects 2026-12-05 13:10 UTC); their digest validation has not been run.
- No release, plan on a pull request, drift run or rollback has run against this account.
- `deploy.yml` stays manual; the variables that would enable its jobs are unset.
