# AWS bootstrap and GitHub access

**Status:** current as of 2026-12-05 (register I-45, I-52). Evidence: [GITHUB_AWS_OIDC_2026-12-05.md](../history/verification/GITHUB_AWS_OIDC_2026-12-05.md).

## Account

| Item | Value |
|---|---|
| AWS account | `646145579297` (also the organization management account) |
| Region | `ap-south-1`; `us-east-1` for the CloudFront certificate only |
| Human access | IAM Identity Center (SSO), CLI profile `vivekium-admin`. No IAM users, no access keys |
| State bucket | `vivekium-tfstate-646145579297-a2812fe1`, made by hand: versioned, AES256, public access blocked |

## How GitHub signs in

A workflow job with `id-token: write` asks GitHub for a signed token. `aws-actions/configure-aws-credentials` gives it to AWS STS (`AssumeRoleWithWebIdentity`), which checks it against the role's trust and returns credentials that last at most one hour. No AWS key or GitHub personal token is stored.

Subject prefix (immutable form): `repo:Varpitech-Private-Limited@313325933/Vivekium@1315872091`

| Role | Used by | Trust (audience `sts.amazonaws.com`) | Rights |
|---|---|---|---|
| `vivekium-gha-plan` | `plan.yml`, `release.yml` (plan job), `scheduled.yml`, connection check | `:ref:refs/heads/main`, or `:pull_request` with an `actor` that is not a bot (CICD-05; in code 2026-12-16, live once the administrator applies `infra/bootstrap/`) | `ReadOnlyAccess` with data, secret, object, database-log and console-output reads denied |
| `vivekium-gha-release` | `release.yml` (apply job), `rollback.yml`, connection check | `:environment:production`, `ref` `refs/heads/main`, workflow file from `main` | Services of the approved design, under explicit denies, a region lock and the permissions boundary `vivekium-workload-boundary` |

## Repository variables (not secrets)

| Variable | Value or source |
|---|---|
| `AWS_PLAN_ROLE_ARN`, `AWS_RELEASE_ROLE_ARN` | `terraform output` in `infra/bootstrap/` |
| `TF_STATE_BUCKET` | the state bucket above |
| `AWS_REGION` | `ap-south-1` |
| `CERT_REGION` | `us-east-1` |
| `ECR_REPOSITORY` | `vivekium-app` |
| `ALERT_EMAIL` | the alert mailbox |
| `FIREBASE_AUTH_HOST` | the Firebase auth handler host |

## Production environment

The GitHub environment `Production` (workflows write `production`; tokens carry the workflow's spelling) has no required reviewer (continuous deployment, I-61) and must keep deployment branches limited to `main` with administrator bypass off (W-32). The required checks on `main` are the gate and bind administrators too ([BRANCH_PROTECTION.md](BRANCH_PROTECTION.md)); `scripts/verify-approval-gate.sh` fails when either setting regresses.

## Applying `infra/bootstrap/`

Only the administrator applies it, from their machine. It needs Terraform 1.10 or later (CI pins 1.16.2). `backend.hcl` and `terraform.tfvars` are gitignored; `variables.tf` describes each value.

```powershell
aws sso login --profile vivekium-admin
$env:AWS_PROFILE = "vivekium-admin"
terraform -chdir=infra/bootstrap init -backend-config=backend.hcl
terraform -chdir=infra/bootstrap plan -out=bootstrap.tfplan
terraform -chdir=infra/bootstrap apply bootstrap.tfplan
```

Read the plan before the apply, and apply only the saved file.

## Checking the connection

Run the workflow `AWS connection check` on `main`. The plan role job runs at once. The release role job waits for approval in `Production`. It changes nothing in AWS.

## Recovery

| Symptom | Action |
|---|---|
| `Not authorized to perform sts:AssumeRoleWithWebIdentity` | Compare the token claims printed by the connection check with the role's trust. Check the variable holds the current ARN |
| Provider or role changed or deleted | `terraform plan` in `infra/bootstrap/` shows it; apply after reading. No pipeline can repair these, by design |
| State damaged | Restore the previous version of the object in the versioned state bucket |
| State lock left behind | Confirm no Terraform run is active, then `terraform force-unlock <lock id>` |
| Suspected misuse of a role | Detach or edit the role trust from the administrator profile, then read the trail in `vivekium-trail-646145579297` |

## Cost control

`infra/production/budget.tf` defines `vivekium-monthly`, 25 USD, with alerts at 50 and 80 percent actual or forecast and at 100 percent forecast (W-34); forecast alerts start after about five weeks of usage. `release.yml` creates it. A budget only notifies. There is no web ACL (W-34): the api and web functions hold reserved concurrency of 100 each, the workers 20 and 15, so a flood cannot take the account pool of 400 or starve the workers.


