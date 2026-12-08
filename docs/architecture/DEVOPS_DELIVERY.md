# DevOps and delivery design

**Status:** decided, pending (register I-39; access per I-42). **Reviewed:** 2026-11-30 (read against `.github/workflows/deploy.yml`, `infra/`, `scripts/`, `backend/tests` and the repository settings). Section 2 and this review date are history. Built since: `infra/bootstrap/` (applied to the current account 2026-12-05, [AWS_BOOTSTRAP.md](../operations/AWS_BOOTSTRAP.md)) and the phase 2 foundation and pipelines, which no account runs today. What runs where is [CLOUD_WORKLOADS.md](CLOUD_WORKLOADS.md). Direction: [register](../decisions/REGISTER.md) I-30 to I-38.

## 1. Fixed by the owner

New AWS account, nothing carried over. Mumbai. One production product, not staging. GitHub Actions and Terraform, designed from scratch. Serverless first with a few on-demand containers; idle cost close to zero. The owner is the GitHub administrator and approves releases. The repository stays public until the owner says otherwise.

## 2. Today (measured 2026-11-30)

| Item | State |
|---|---|
| Pipeline | One workflow, about 1,500 lines. Last 20 runs: 4 to 50 minutes, median 24 |
| `main` protection | Pull request and ten checks required, branch up to date, no force push, zero reviews, not enforced for administrators |
| `Production` environment | Required reviewers configured: `manjuchro`, `SaravanKumarMK` |
| Repository secrets | Left over from earlier platforms (`GCP_*`, `TEST_BEARER_TOKEN`) beside the public Firebase settings; no AWS entry |
| Actions | 55 referenced by version tag, none by commit; no dependency update bot |
| Releases | The last pilot releases were applied by scripts beside Terraform, which left drift ([record](../verification/PRODUCTION_DEFECTS_2026-11-01.md)) |

The lesson carried forward: **one path changes production.**

## 3. Account setup, once

| The owner does | The engineer does |
|---|---|
| Creates the account on the **Paid plan** (the Free plan excludes AWS Marketplace, which bills Claude), adds a payment method, sets up IAM Identity Center access (I-52) | Works through the SSO profile `vivekium-admin` |
| Turns on MFA for root and the administrator; creates no root key | State storage, GitHub trust (OIDC), release roles, budgets |
| Accepts the AWS Marketplace model subscriptions and the Anthropic use-case form for Bedrock | Files quota requests (functions, Bedrock, Transcribe streams) and leaving the mail sandbox |
| Changes name servers at Squarespace when asked | Copies the Google Workspace mail records (MX, SPF, DKIM, verification) into AWS DNS **before** that change, and checks mail afterwards |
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
| `release` | Merge to `main` | Section 6 | Release role, after approval |
| `scheduled` | Weekly | Drift plan, dependency and image rescan | Read-only role |
| `rollback` | Manual | Moves `live` to a chosen earlier version | Release role, after approval |

Security rules for a public repository:

- Fork pull requests get no cloud credentials and no secrets. `pull_request_target` is not used.
- The release role trusts only this repository's `production` environment.
- Actions pinned by commit, updated by Dependabot together with Python, npm, Docker and Terraform dependencies.
- Secret scanning, CodeQL, Trivy (files, images, Terraform), dependency audits, a software bill of materials and build attestations. GitHub provides most free to public repositories (recalled, verify).
- Images built once, natively for ARM, and promoted by digest. This replaces the separate AWS build service.

## 6. A release

```
merge -> build images once -> scan -> terraform plan
      -> OWNER APPROVES (sees the plan)
      -> database snapshot -> migrate
      -> apply the saved plan (new versions exist, no traffic yet)
      -> smoke test the new versions directly
      -> upload web assets, move `live`, purge cached pages
      -> smoke test the site -> confirm served digests -> tag the release
```

- **No percentage rollout.** With few users, a small share of traffic gives no useful signal. Testing the new version before any user reaches it does.
- **Rollback** moves `live` back, in seconds, with the previous web assets still in place.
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

Automated database backups with point-in-time restore, a snapshot before every release, deletion protection, versioned storage. **A restore is rehearsed before launch** and its real duration recorded; the old restore document was never rehearsed.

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
| 7 | Name servers moved, launch, old pipeline and leftover code removed |

Tests that read the old Terraform or workflow (for example `test_deploy_secret_hygiene.py`, `test_schedule_parity.py`, `test_terraform_remote_state.py`, `test_deploy_workflow_guard.py`) are rewritten in phase 2, not deleted.

The build starts from [the rebuild prompt](../engineering/rebuild-prompt.md).

## 13. Choices ruled by the owner

| # | Choice | Ruling |
|---|---|---|
| D8 | One production environment plus a temporary copy for rehearsals | Approved |
| D9 | Test new versions before traffic, then switch; no percentage rollout | Approved |
| D10 | Terraform owns all except the `live` pointer | Approved |
| D11 | Enforce `main` protection for administrators too | Withdrawn (I-42): protection stays as today |
| D12 | No web application firewall at launch | Approved |
| D13 | Remove old infrastructure code, sandbox, analysis service and leftover secrets once the new site is live | Approved |
