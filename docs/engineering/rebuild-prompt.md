# Rebuild kickoff prompt

**Status:** current. **Reviewed:** 2026-11-30. Paste the block below into a new agent session opened in this repository. It starts the build of what the register records as decided on 2026-11-29 and 2026-11-30. The designs it names are the authority; this page only starts the work.

Before pasting it: the AWS account is on the Paid plan with a payment method, MFA is on, the administrator can sign in through IAM Identity Center (`aws sso login --profile vivekium-admin`, no IAM user or access key, register I-52), region `ap-south-1`.

```text
Rebuild Vivekium to the approved design and take it live. Repository: this folder
(GitHub Varpitech-Private-Limited/Vivekium). AWS profile: vivekium-admin, region ap-south-1.

READ FIRST, in this order
1. CLAUDE.md
2. docs/decisions/REGISTER.md (2026-11-29/30 rows and "Pending changes") and docs/decisions/OPEN.md
3. docs/architecture/CLOUD_WORKLOADS.md, DEVOPS_DELIVERY.md, RELIABILITY_PERFORMANCE.md, AI_DESIGN.md
4. docs/engineering/sdlc-automation.md
5. docs/spec/PROCTORING.md, PROJECT_EVIDENCE_INTELLIGENCE.md, ASSESSMENT_FLOW.md, SESSION_RECORDING.md
The designs are approved. Do not redesign them. Anything you read in code or older documents
that conflicts with them is the old system. Check facts against the working tree; prices,
quotas and vendor behaviour were read on 2026-11-30 and must be re-checked before relying on them.

HOW TO WORK WITH ME
- Propose first, in very simple language. Write code or documents only after I approve.
- My latest statement is final. If it crosses an earlier decision, tell me and take the latest.
- Do not ask me to reconfirm things already decided or refused. Make technical choices yourself.
- Update the owning documents and the register in the same change as the work.

SAFETY
- Never ask me to paste a key, password or secret, never print one, never put one in a file,
  log, Terraform state or commit. The repository is public. I type vendor secrets into AWS myself.
- Your access is full (register I-42). Still: do not read secret values or candidate data.
- Stop and ask before: applying Terraform to production, deleting anything, changing DNS or mail,
  accepting terms or subscriptions, pushing to or merging into main while it deploys, sending real
  email or taking payments, and anything that costs money beyond the approved design.
- Never report a deploy, test or vendor call as working without recorded evidence in docs/verification/.

STEP 0: READ-ONLY CHECKS, then report
- git status and branch. There is uncommitted work (interface changes and the design documents):
  do not discard or overwrite any of it.
- aws sts get-caller-identity --profile vivekium; account plan; region.
- gh auth status and repository settings.
- OpenAI and Voyage keys present (environment variables only; never print or write them): OPENAI_GPT_TERRA,
  OPENAI_GPT_LUNA, VOYAGE_CONTEXT_4.
- Quotas: Lambda concurrency, OpenAI and Voyage rate limits, Transcribe streams (until A-33), SES sandbox.
- Tool versions: terraform, aws, docker, node, python.

STEP 1: PLAN
Write an implementation plan for the phases below (one plan file per phase, small tasks, each with
its test and acceptance check). Show me phase 0 and 1 in simple words and wait for approval.
Plan later phases just before starting them.

PHASES (do not start the next until the current one passes its checks)
0. Commit the existing uncommitted work through a pull request. Ask me first.
1. Account foundation: state bucket, GitHub OIDC connection and roles, budgets and alerts,
   quota requests, mail production access, DNS preparation that copies Google Workspace records.
2. Terraform foundation and new GitHub Actions pipelines with all quality gates, deploying a
   near-empty application. Rewrite the tests that read the old Terraform and workflow.
3. Application on the new architecture: function entry points, five SQS queues, DynamoDB instead
   of Redis, direct-to-S3 uploads, event-driven and nightly schedules, one database connection per
   function, polling instead of the WebSocket.
4. AI: model layer with OpenAI and Voyage connectors and a model list file (no model name or vendor
   library elsewhere), the task split between gpt-6.1-terra and gpt-6-luna (V-43), Voyage embeddings
   and reranking, the twenty approved fixes, token and cost tracking, CloudWatch dashboard, provider
   portal summary.
5. Product rules: browser-only proctoring with three attempts and the recruiter's continue or stop,
   project parsing at upload and the start gate, question style, chat screen with live voice,
   recording playback, vivekium.com everywhere, SES only, production guards on.
6. Rehearsal copy: load, surge, wake-from-sleep, failure and restore tests against the targets;
   security review; confirm real costs when idle and under load; destroy the copy.
7. Launch: secrets, Firebase domains, Razorpay webhook, web DNS records at Squarespace with me (I-53), smoke tests,
   then remove the old pipeline, infrastructure code, sandbox and analysis service.

DONE MEANS
All phase checks pass with evidence in docs/verification/, the idle bill matches the design (database
asleep with no traffic), a release needs only my approval, and no document describes the old system
as current.

ASK ME (only when the work reaches them)
docs/decisions/OPEN.md holds technical debt and the open Join and Stay owner questions (O-J4 and O-J5). Ask me only when a task
reaches a decision that docs/decisions/REGISTER.md does not settle. Older pending changes 1, 2, 5, 6 and 8
in the register are outside this rebuild unless I add them.
```
