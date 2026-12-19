# GitHub to AWS over OIDC

**Historical.** This measures account `589885114704`, which AWS Organizations reported `SUSPENDED` on 2026-12-05. Nothing below describes the current account: see [GITHUB_AWS_OIDC_2026-12-05.md](GITHUB_AWS_OIDC_2026-12-05.md).

**Status:** measurement. **Measured:** 2026-12-02, from GitHub Actions runs on `Varpitech-Private-Limited/Vivekium` against AWS account `589885114704` (register I-45).

## What exists

`infra/bootstrap/`, applied once from the administrator's machine (state key `bootstrap/terraform.tfstate`):

| Resource | Purpose |
|---|---|
| GitHub OIDC provider | Issuer `token.actions.githubusercontent.com`, audience `sts.amazonaws.com` |
| `vivekium-gha-plan` | Read-only. Trust: this repository's pull requests and `main`. Denied application data reads |
| `vivekium-gha-release` | Full service rights for the approved architecture. Trust: the `production` environment, a workflow defined on `main`, ref `refs/heads/main` |
| `vivekium-workload-boundary` | Ceiling for every role the release role creates (`vivekium-wl-*`) |

The trust uses GitHub's immutable subject `repo:OWNER@OWNER_ID/REPO@REPO_ID:...`. The plain `repo:owner/name` form does not match tokens from this repository.

Release role limits (Deny): regions other than `ap-south-1` and `us-east-1`; account, billing and Marketplace actions; IAM users, keys, groups and federation; the bootstrap roles, policy and provider; roles without the boundary; shell and bulk-export paths (SSM command, association and automation, ECS exec, DynamoDB export and restore, snapshot sharing, log export); secret, table, queue and log reads; object reads outside the state and `vivekium-web-*` and `vivekium-artifacts-*` buckets; `kms:Decrypt`; state bucket changes and deletion of state versions.

GitHub settings: variables `AWS_PLAN_ROLE_ARN` and `AWS_RELEASE_ROLE_ARN` (not secrets); `Production` environment with required reviewers `manjuchro` and `SaravanKumarMK`, deployment branches limited to `main`, administrator bypass unchanged (I-42); secret scanning and push protection on; fork pull request workflows need approval for every external contributor.

## Proof

Workflow `AWS connection check`, [run 46872116919](https://github.com/Varpitech-Private-Limited/Vivekium/actions/runs/46872116919), manual run on `main`:

| Check | Result |
|---|---|
| Plan role assumed; token `sub` = `...:ref:refs/heads/main` | passed |
| Plan role read (`s3api list-buckets`) | allowed |
| Plan role create bucket | refused (AccessDenied) |
| Release role assumed through the `production` environment; token `sub` = `...:environment:production`, `environment` = `production`, `job_workflow_ref` = `.../aws-connection-check.yml@refs/heads/main` | passed |
| Release role read (`ec2 describe-availability-zones`) | allowed |
| Release role read an IAM user's access keys | refused |
| Release role read the OIDC provider | refused |
| Release role call a region outside the approved two | refused |
| Release role read a secret value | refused |

The plan role was first proven from the pull request run [46859524141](https://github.com/Varpitech-Private-Limited/Vivekium/actions/runs/46859524141) (`sub` = `...:pull_request`). The `production` gate on run 46872116919 was approved by the agent under the owner's standing delegation of 2026-12-02; the run changes nothing in AWS.

## Not proven, and known limits

- No deployment pipeline uses either role yet (Phase 2 of [DEVOPS_DELIVERY.md](../../architecture/DEVOPS_DELIVERY.md)). `deploy.yml` is unchanged and its AWS jobs stay off.
- The review-bot role named in `docs/engineering/sdlc-automation.md` is not built.
- IAM has no condition key for the principal in a trust policy, so a role named `vivekium-wl-*` could be given a trust that names another account. Every such role still carries the boundary. The control is reading the plan at the `production` approval.
- The boundary allows the data verbs a workload needs (secrets, tables, queues, objects), so a role the release role creates can read what the release role itself cannot. The control is the same approval.
- `lambda:GetFunction*` and `ecs:DescribeTaskDefinition` stay readable because `terraform plan` needs them; secrets stay out of environment variables and task definitions.
- Plan runs on pull requests read the production state. State holds no secret values by design (secrets are created empty and filled by the owner).
- tflint was not run locally; the CI `Terraform gates` job ran it and passed.
- The administrator access key and its MFA are untouched (I-42; the owner enables MFA).
