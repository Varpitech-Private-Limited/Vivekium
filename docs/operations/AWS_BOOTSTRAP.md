# AWS bootstrap and GitHub access

**Status:** current as of 2026-12-05 (register I-45, I-52). Evidence: [GITHUB_AWS_OIDC_2026-12-05.md](../verification/GITHUB_AWS_OIDC_2026-12-05.md).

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
| `vivekium-gha-plan` | `plan.yml`, `release.yml` (plan job), `scheduled.yml`, connection check | `:pull_request` or `:ref:refs/heads/main` | `ReadOnlyAccess` with data, secret and object reads denied |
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

The GitHub environment `Production` (workflows write `production`; tokens carry the workflow's spelling) must keep required reviewers `manjuchro` and `SaravanKumarMK` and deployment branches limited to `main`. Administrator bypass and self-review stay allowed (I-42), so for the two administrators the gate is a pause, not a barrier.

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

**No budget exists in this account yet.** `infra/production/budget.tf` defines `vivekium-monthly`, 25 USD, alerts at 80 percent actual and 100 percent forecast, and it is created only by the first production release.

## Before the first release into this account

- `vivekium.com` name servers are at Squarespace (public DNS, 2026-12-05). `infra/production/` creates a new Route 53 zone and waits for certificate validation in it, so the apply is expected to stall until the name servers point at the new zone (read from code, not tried). Copy the mail records first.
- Merging to `main` now starts a release against this account. It stops at the `Production` approval.
- The weekly drift job will report the whole production stack as missing until that release.
