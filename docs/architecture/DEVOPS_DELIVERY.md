# DevOps and delivery design

**Status:** current (register I-39; access per I-42). Built and released: `infra/bootstrap/`, `infra/modules/`, `infra/production/` and the workflows `ci`, `plan`, `release`, `scheduled` and `rollback` (releases: [PHASE2_RELEASE_2026-12-03.md](../history/verification/PHASE2_RELEASE_2026-12-03.md), [WAVE1_RELEASES_2026-12-10.md](../history/verification/WAVE1_RELEASES_2026-12-10.md)). Not yet done: the restore rehearsal (section 10) and the temporary load-test copy (section 11). **Reviewed:** 2026-11-30 (design); 2026-12-14 (this status line against `.github/workflows/` and `infra/`). Runbook: [DEPLOY_AWS.md](../operations/DEPLOY_AWS.md). What runs where is [CLOUD_WORKLOADS.md](CLOUD_WORKLOADS.md). Direction: [register](../decisions/REGISTER.md) I-30 to I-38.

## 1. Fixed by the owner

New AWS account, nothing carried over. Mumbai. One production product, not staging. GitHub Actions and Terraform, designed from scratch. Serverless first with a few on-demand containers; idle cost close to zero. The owner is the GitHub administrator and approves releases. The repository stays public until the owner says otherwise.

## 3. Account setup, once

| The owner does | The engineer does |
|---|---|
| Creates the account on the **Paid plan** (the Free plan excludes AWS Marketplace, which bills Claude), adds a payment method, sets up IAM Identity Center access (I-52) | Works through the SSO profile `vivekium-admin` |
| Turns on MFA for root and the administrator; creates no root key | State storage, GitHub trust (OIDC), release roles, budgets |
| Creates the OpenAI and Voyage accounts and keys (A-32); keys are not pasted into chat or written into files | Files quota requests (functions, OpenAI and Voyage limits) and leaving the mail sandbox |
| Adds DNS records at Squarespace when asked; name servers stay there (I-53) | Gives the exact records, then checks them and the mail records |
| Types vendor secrets (Firebase, Razorpay live keys, Tavily) straight into AWS | Never receives them in chat, files or the repository |
| Adds `vivekium.com` to Firebase authorised domains and sets the Razorpay webhook | Gives the exact values |

## 4. Terraform

```
infra/
  bootstrap/     applied once: GitHub OIDC provider, roles, boundary, image registry, trail (the state bucket is made by hand; the budget is in production/)
  modules/       network, nat, database, tables, storage, queues, functions,
                 media_task, edge (CloudFront, certificate, DNS), mail,
                 schedules, observability
  production/    the one composition, region ap-south-1
```

- State in S3 with versioning and Terraform's own lock file; no lock table.
- The CloudFront certificate is issued in `us-east-1`; everything else is in Mumbai.
- Terraform owns everything **except one pointer**: which function version the `live` alias serves. The release moves it. A test states this exception.
- Two images, one registry (`vivekium-app`): Python (`backend/`: api through the Lambda Web Adapter, worker, video task) and Node (`frontend/`: web through the adapter). Each digest is a Terraform input (`python_image_digest`, `node_image_digest`). No script updates a function or service behind Terraform.
- Secrets are created empty by Terraform and filled by the owner; values never enter state.
- A weekly job plans without applying and raises an alert on drift.
- The old `infra/` is not reused as code. Its comments record real failures and are read as a checklist.

## 5. Pipelines

| Workflow | Starts on | Does | AWS access |
|---|---|---|---|
| `ci` | Pull request | Only the parts that changed: backend tests, harness, golden journey, frontend tests and build, types and structure, security scans, Terraform format, validate, lint, policy | None |
| `plan` | Pull request touching `infra/`, from this repository | Posts the plan on the pull request | Read-only role |
| `release` | Merge to `main`, except documentation-only changes (`docs/**`, root `*.md`) | Section 6 | Release role; the `production` environment decides whether a person approves (I-61) |
| `scheduled` | Weekly | Drift plan, dependency and image rescan | Read-only role |
| `rollback` | Manual | Moves all five functions to a chosen release (by name; empty means the previous one) | Release role; same environment |

Security rules for a public repository:

- Fork pull requests get no cloud credentials and no secrets. `pull_request_target` is not used.
- The release role trusts only this repository's `production` environment.
- Actions pinned by commit, updated by Dependabot together with Python, npm, Docker and Terraform dependencies.
- Secret scanning, CodeQL, Trivy (files, images, Terraform), dependency audits, a software bill of materials and build attestations. GitHub provides most free to public repositories (recalled, verify).
- Images built once, natively for ARM, and promoted by digest. This replaces the separate AWS build service.

## 6. A release

```
merge -> prove this exact tree was tested (a record from a pull request run of ci.yml;
         none found: run ci.yml and wait)       | build images once -> scan -> sign
      -> terraform plan -> destructive-change guard
      -> (approval only if the `production` environment requires a reviewer)
      -> verify the signatures -> copy to ECR by digest
      -> database snapshot only if the migrations changed -> apply -> migrate
      -> smoke test the new versions directly, including the database
      -> move all five `live` pointers, purge cached pages -> smoke test the site
      -> any failure after the move: all five pointers go back, automatically
      -> publish the release record (a GitHub Release) -> prune old snapshots
```

- **No percentage rollout.** With few users, a small share of traffic gives no useful signal. Testing the new version before any user reaches it does.
- **Rollback** moves all five `live` pointers to a release chosen by name, in seconds, with the previous web assets still in place. A release that fails after `live` moved is rolled back by the workflow itself.
- **Snapshots.** Aurora restores to any second of the last 7 days, so a snapshot is taken only when `backend/alembic/versions/` differs from the last release tag (or that cannot be told); the newest 10 `release-*` snapshots are kept (I-61).
- **Destroy guard.** A plan that deletes or replaces the database, DNS zone or records, buckets, state table, queues, mail identity or distribution fails unless the exact address is in `infra/destroy-overrides.txt`, reviewed in the same pull request. It also fails, with no override, if a role's trust names anything but an AWS service, if a resource policy allows anyone but this account or an AWS service bound to this account by `aws:SourceAccount` or `aws:SourceArn`, if a Lambda permission's source is not this distribution, a schedule or a queue of this account, or if any other resource type that looks like a grant is not on the guard's reviewed lists (it fails closed); such a change is applied from the administrator profile.
- Queue workers follow the same alias, so web and workers never differ.
- The video container uses the same Python image digest as the api and worker functions.

## 7. Database changes

Old and new code briefly share one database, and rollback keeps the new schema. So every migration **adds first and removes in a later release**, runs forward only, and is tested in CI from an empty database and from the previous release's schema. A destructive step needs its own approved release and a fresh snapshot.

## 8. Monitoring and cost control

| Watch | Alert when |
|---|---|
| Site and API | Server error rate, slow responses |
| Functions | Errors, throttling, runs near the time limit |
| Queues | Anything in a dead-letter queue; oldest message too old |
| Database | At maximum capacity, connections near the limit, **awake for hours with no traffic** (breaks the cost goal) |
| NAT instance | Failed health check, with automatic replacement |
| Models and mail | Throttling; bounce and complaint rate |
| Money | Budget thresholds and cost anomaly detection |

Alerts go to `manjunath@vivekium.com`; the subscription is confirmed by clicking the mail. Logs are structured, carry a request id, and are kept 30 days. Outside uptime checks call only a cached page or the liveness path, so monitoring never wakes the database. Every resource is tagged. The budget starts small and is adjusted after the first month's bill.

## 9. Security baseline

Account-wide activity trail; all storage private and encrypted; database with no public address; one narrow role per function; security headers and request limits at the edge; rate limits in the application; deletion protection on the database. A web application firewall bills monthly even when idle: proposed to add it only if abuse appears.

## 10. Backup and recovery

Automated database backups with point-in-time restore, a snapshot whenever the schema changes (point-in-time restore covers the rest), deletion protection, versioned storage. **A restore is rehearsed before launch** and its real duration recorded; the old restore document was never rehearsed.

## 11. Proving it without a staging site

Tests run in CI against real PostgreSQL. Before launch, and before large changes, a **temporary copy** is created from the same Terraform, load tested (100 people using the product, 25 assessing: an engineering assumption), then destroyed, so it costs only while it exists.

## 12. Order of work

| Phase | Result |
|---|---|
| 0 | Uncommitted local work committed through a pull request (owner's go-ahead needed) |
| 1 | Account, access, quota requests, DNS preparation |
| 2 | Terraform foundation and the new pipelines, deploying a near-empty application |
| 3 | Application changes for this architecture: queues, tables, direct uploads, schedules, function entry points |
| 4 | AI changes (designed next); must be complete before launch because OpenAI and Voyage leave |
| 5 | Product rulings: proctoring, projects, chat, recording |
| 6 | Load test, restore rehearsal, security review |
| 7 | Web records added at Squarespace (I-53), launch, old pipeline and leftover code removed |

Tests that read the old Terraform or workflow (for example `test_deploy_secret_hygiene.py`, `test_schedule_parity.py`, `test_terraform_remote_state.py`, `test_deploy_workflow_guard.py`) are rewritten in phase 2, not deleted.

The build starts from [the rebuild prompt](../history/rebuild/rebuild-prompt.md).

## 13. Choices ruled by the owner

| # | Choice | Ruling |
|---|---|---|
| D8 | One production environment plus a temporary copy for rehearsals | Approved |
| D9 | Test new versions before traffic, then switch; no percentage rollout | Approved |
| D10 | Terraform owns all except the `live` pointer | Approved |
| D12 | No web application firewall at launch | Approved |
| D13 | Remove old infrastructure code, sandbox, analysis service and leftover secrets once the new site is live | Approved |
