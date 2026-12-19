# Vivekium documentation

**Status:** current. **Reviewed:** 2026-10-14; the `verification/` table below was brought up to date 2026-12-16. The index of every document. Read the row you need, not the library: each page links to the next one it depends on.

Six files stay at the repository root because a tool or a convention resolves them there: [`README.md`](../README.md) (entry point), [`CLAUDE.md`](../CLAUDE.md) and [`AGENTS.md`](../AGENTS.md) (agent instructions), [`CONTRIBUTING.md`](../CONTRIBUTING.md), and [`PRODUCT.md`](../PRODUCT.md) with [`DESIGN.md`](../DESIGN.md) (the Impeccable design tooling reads them from the root). Path-scoped agent rules are in `.claude/rules/`.

## Start here

| I want to... | Read |
|---|---|
| Understand what the product does | [product/PRD.md](product/PRD.md) |
| Learn the whole system in plain words (new team members) | [intern.md](intern.md) |
| Understand how it is built | [architecture/ESD.md](architecture/ESD.md) |
| Know what is decided, what is owed, what is open | [decisions/REGISTER.md](decisions/REGISTER.md), [decisions/OPEN.md](decisions/OPEN.md) |
| Change code without breaking a rule | [../CLAUDE.md](../CLAUDE.md), then the page in [engineering/](engineering/) for the area |
| Find where a change goes | [engineering/where-to-change.md](engineering/where-to-change.md) |
| Run it locally and test it | [../CONTRIBUTING.md](../CONTRIBUTING.md) |
| Release it, or get the data back | [operations/DEPLOY_AWS.md](operations/DEPLOY_AWS.md), [operations/DISASTER_RECOVERY.md](operations/DISASTER_RECOVERY.md) |
| Know what runs where on AWS | [operations/INFRA_TOPOLOGY.md](operations/INFRA_TOPOLOGY.md) |
| Know who may do what | [spec/RBAC_SPECIFICATION.md](spec/RBAC_SPECIFICATION.md), [reference/RBAC.md](reference/RBAC.md) |
| Know how candidates are evaluated | [product/Readypick Hiring Philosophy.md](product/Readypick%20Hiring%20Philosophy.md) |
| Set up a job: JD, Skills, approval, publish, the freeze | [spec/JOB_SETUP_FLOW.md](spec/JOB_SETUP_FLOW.md) |
| Follow an assessment from invitation to V-HINT Analysis | [spec/ASSESSMENT_FLOW.md](spec/ASSESSMENT_FLOW.md) |
| Follow a candidate or a job end to end | [spec/HIRING_WORKFLOW.md](spec/HIRING_WORKFLOW.md) |
| Add, route or debug a background task | [spec/BACKGROUND_WORK.md](spec/BACKGROUND_WORK.md) |
| Prove a change works end to end | [spec/HARNESS.md](spec/HARNESS.md) |
| See what the demo simulation covers, or extend it | [DEMO_COVERAGE.md](DEMO_COVERAGE.md), [its README](../frontend/lib/demo-sim/README.md) |
| Keep disk, worktrees and Docker clean | [development-storage-policy.md](development-storage-policy.md) |
| Learn why something is the way it is | [history/README.md](history/README.md) |

## Precedence, when two documents disagree

Details in [engineering/documentation-policy.md](engineering/documentation-policy.md). In short: (1) the latest dated owner statement in the decision register; (2) the RBAC specification, as amended; (3) the Runbook; (4) the specifications in `spec/`; (5) implementation documents. Code and tests show what exists, not what was intended. An unanswered question is never approved.

## The map

### `product/` and `decisions/`: what the product is and what is decided

| File | Holds |
|---|---|
| [product/PRD.md](product/PRD.md) | Product requirements, current behaviour, with decided-pending sections labelled |
| [product/LANDING_PAGE.md](product/LANDING_PAGE.md) | The landing page rule book of 2026-12-07: wording, sections, plans and prices, open items (decided, pending) |
| [product/LEGAL_PAGES.md](product/LEGAL_PAGES.md) | The legal drafts: which set, conflicts to close, placeholders, checklist before publishing (decided, pending) |
| [product/Readypick Hiring Philosophy.md](product/Readypick%20Hiring%20Philosophy.md) | The Runbook, RPN-PHIL-001 v1.4. Owner-filed. Loaded by code at this path |
| [decisions/REGISTER.md](decisions/REGISTER.md) | Every decision in force, with status and the Pending changes table |
| [decisions/OPEN.md](decisions/OPEN.md) | Unresolved questions, accepted debt and contradictions found in audits |

### `architecture/`: how it is built

| File | Holds |
|---|---|
| [ESD.md](architecture/ESD.md) | Engineering and system design: the map, the invariants, where each concern lives |
| [EMAIL_DELIVERY.md](architecture/EMAIL_DELIVERY.md) | Platform email: providers, senders, retries, bounces, SES status |
| [AI_DESIGN.md](architecture/AI_DESIGN.md) | New models, approved AI fixes and principles; decided, pending |
| [AI_RUNTIME.md](architecture/AI_RUNTIME.md) | The AI runtime as built: retrieval, tool layer, scoring lock, evaluation, and what is not built |
| [adr/](architecture/adr/) | Architecture decision records |
| [CLOUD_WORKLOADS.md](architecture/CLOUD_WORKLOADS.md) | New AWS placement, workload by workload; decided, pending |
| [DEVOPS_DELIVERY.md](architecture/DEVOPS_DELIVERY.md) | Account set-up, Terraform, pipelines, release, monitoring and recovery; decided, pending |
| [RELIABILITY_PERFORMANCE.md](architecture/RELIABILITY_PERFORMANCE.md) | Speed and crash targets, protections, tests; decided, pending |

### `spec/`: normative specifications

| File | Holds |
|---|---|
| [RBAC_SPECIFICATION.md](spec/RBAC_SPECIFICATION.md) | Rank 1 (owner-filed, amended by the register): roles, capabilities, isolation, lifecycle |
| [HIRING_WORKFLOW.md](spec/HIRING_WORKFLOW.md) | The candidate and client journeys and the eight gates |
| [JOB_SETUP_FLOW.md](spec/JOB_SETUP_FLOW.md) | JD, Skills, Save Skills, the Final Job Posting, publish, the freeze; section 7 is the decided approval flow |
| [ASSESSMENT_FLOW.md](spec/ASSESSMENT_FLOW.md) | Invitation to V-HINT Analysis: question budget, the start, the server clock, scoring stages, Miti and Siddhi interfaces |
| [ASSESSMENT_QUESTION_FORMATS.md](spec/ASSESSMENT_QUESTION_FORMATS.md) | The six question formats, scoring and the candidate boundary |
| [CODING_ASSESSMENT.md](spec/CODING_ASSESSMENT.md) | Coding questions without a sandbox: decided, not built |
| [PROCTORING.md](spec/PROCTORING.md) | Mandatory monitoring: principles, paths including the device pause, audio rules, the report, retention |
| [SESSION_RECORDING.md](spec/SESSION_RECORDING.md) | Assessment video: compressed storage and on-demand viewing; decided, pending |
| [RETRIEVAL.md](spec/RETRIEVAL.md) | Candidate Retrieval (Yukti) and Evidence RAG: ownership and boundaries |
| [CANDIDATE_COMMUNICATIONS.md](spec/CANDIDATE_COMMUNICATIONS.md) | Candidate identity, the idle rule, the application form, messages, the one email writer |
| [CANDIDATE_DASHBOARD_SPECIFICATION.md](spec/CANDIDATE_DASHBOARD_SPECIFICATION.md) | The candidate list surface (owner-filed, rank 4) |
| [PROJECT_EVIDENCE_INTELLIGENCE.md](spec/PROJECT_EVIDENCE_INTELLIGENCE.md) | Project evidence: pipeline, security, retention |
| [BACKGROUND_WORK.md](spec/BACKGROUND_WORK.md) | Dispatch, routing, retries and schedules |
| [HARNESS.md](spec/HARNESS.md) | RPN-HARNESS-001: scenarios, fault injection, replay, baselines |
| [ARCHITECTURE.md](spec/ARCHITECTURE.md) | Normative architecture decisions (AD-1: the database is authoritative) |
| [V_HINT_ANALYSIS.md](spec/V_HINT_ANALYSIS.md) | The V-HINT Analysis report for new jobs: rules, sections, output shape, acceptance criteria, owner open items (decided, pending) |

### `engineering/`: how to change the code

| File | Holds |
|---|---|
| [where-to-change.md](engineering/where-to-change.md) | "I want to change X" to the right file and the forgotten half |
| [backend.md](engineering/backend.md), [database.md](engineering/database.md), [security.md](engineering/security.md), [ai-runtime.md](engineering/ai-runtime.md), [frontend.md](engineering/frontend.md), [testing.md](engineering/testing.md), [infrastructure.md](engineering/infrastructure.md) | The rules per area |
| [documentation-policy.md](engineering/documentation-policy.md) | Status labels, precedence, lifecycle, checks |
| [agent-workflow.md](engineering/agent-workflow.md) | Context management, handoff, compaction, the extension audit |
| [sdlc-automation.md](engineering/sdlc-automation.md) | Lifecycle, agent access and quality gates; decided, pending |
| [rebuild-prompt.md](engineering/rebuild-prompt.md) | The prompt that starts the approved rebuild |
| [rebuild/phase-4-v-hint.md](engineering/rebuild/phase-4-v-hint.md) | Plan for the next build: V-HINT Analysis, landing page, legal pages and plans (decided, pending) |
| [rebuild/](engineering/rebuild/) | One plan per rebuild phase ([phase 0](engineering/rebuild/phase-0.md), [phase 1](engineering/rebuild/phase-1.md), [phase 2](engineering/rebuild/phase-2.md), [phase 3](engineering/rebuild/phase-3.md)) and the [sign-in across hosts proposal](engineering/rebuild/sign-in-across-hosts.md) (proposed) |

### `reference/`: lookup material

| File | Holds |
|---|---|
| [RBAC.md](reference/RBAC.md) | The implemented capability matrix |
| [JOB_SETUP_API.md](reference/JOB_SETUP_API.md) | The job setup API shapes the frontend builds against |

### `operations/`: running it

| File | Holds |
|---|---|
| [HOW_A_CHANGE_REACHES_PRODUCTION.md](architecture/HOW_A_CHANGE_REACHES_PRODUCTION.md) | One page, with a diagram: from a commit to production and back |
| [ALARM_RUNBOOK.md](operations/ALARM_RUNBOOK.md) | What each production alarm means, the first check and how to stop the harm |
| [DEPLOY_AWS.md](operations/DEPLOY_AWS.md) | Releasing to production: the release workflow step by step, the other workflows, rollback, secrets |
| [EMAIL_DELIVERY.md](operations/EMAIL_DELIVERY.md) | Google Admin setup, release, rollback and troubleshooting of platform email |
| [INFRA_TOPOLOGY.md](operations/INFRA_TOPOLOGY.md) | What runs where in production: edge, compute, data, object store, queues and schedules, network, mail, alarms |
| [AWS_BOOTSTRAP.md](operations/AWS_BOOTSTRAP.md) | The AWS account, how GitHub signs in, repository variables, bootstrap apply and recovery |
| [DEMO_MODE.md](operations/DEMO_MODE.md) | Public demo mode in the code: flags, confirm gate, who is refused, credits, rollback. Off on production (I-36) |
| [DISASTER_RECOVERY.md](operations/DISASTER_RECOVERY.md) | What is kept and how to get data back; never rehearsed |
| [BRANCH_PROTECTION.md](operations/BRANCH_PROTECTION.md) | The protection on `main` (applied) and its ten required checks |
| [BGV_LEGACY_DOCUMENTS.md](operations/BGV_LEGACY_DOCUMENTS.md) | Candidate verification-document upload is retired; retention and erasure plan for the legacy files (purge decided, pending) |
| [LEGACY_TABLES.md](operations/LEGACY_TABLES.md) | Every table and column dropped or kept as history, with the reason |
| [SKIPS.md](operations/SKIPS.md) | The declared skip inventory, enforced by a test |
| [development-storage-policy.md](development-storage-policy.md) | Permanent workspace hygiene policy |

### `verification/`: what has been proven

| File | Holds |
|---|---|
| [VERIFICATION_RESULTS.md](verification/VERIFICATION_RESULTS.md) | Live vendor runs that succeeded, with dates |
| [VERIFICATION_PENDING.md](verification/VERIFICATION_PENDING.md) | What remains unproven, stated plainly |
| [VHINT_ACCEPTANCE_2026-12-12.md](verification/VHINT_ACCEPTANCE_2026-12-12.md) | V-HINT phase 4 step 10: the 18 acceptance criteria against tests, with the gaps (current) |
| [PRODUCTION_WIRING_AUDIT_2026-12-11.md](verification/PRODUCTION_WIRING_AUDIT_2026-12-11.md) | Code against live AWS configuration: findings, severity, what is still owed |
| [JOURNEY_TEST_2026-12-11.md](verification/JOURNEY_TEST_2026-12-11.md) | Every journey driven locally: what passed, what was fixed, what is open or not run |
| [DNS_DELEGATION_2026-12-02.md](verification/DNS_DELEGATION_2026-12-02.md) | Route 53 zone, Google Workspace records, certificate and the Squarespace nameserver change, as read from public DNS and the AWS CLI (measurement) |
| [DNS_MAIL_LOSS_2026-12-09.md](verification/DNS_MAIL_LOSS_2026-12-09.md) | Why moving the name servers cost mail, the DNS state since, and the pending certificate (measurement) |
| [ACCOUNT_CHECKS_2026-12-02.md](verification/ACCOUNT_CHECKS_2026-12-02.md) | Bedrock model access as measured (record only), quotas, SES state and tool versions at the start of the rebuild, plus the quota requests filed (measurement) |
| [EMAIL_SMTP_RELAY_2026-12-15.md](verification/EMAIL_SMTP_RELAY_2026-12-15.md) | STARTTLS connection to the Google SMTP relay from a laptop; no mail sent (measurement) |
| [GITHUB_AWS_OIDC_2026-12-05.md](verification/GITHUB_AWS_OIDC_2026-12-05.md) | Bootstrap of account `646145579297` and the runs that prove GitHub can sign in (measurement) |
| [GITHUB_AWS_OIDC_2026-12-02.md](verification/GITHUB_AWS_OIDC_2026-12-02.md) | Historical: the same proof for the suspended account `589885114704` |
| [PHASE2_RELEASE_2026-12-03.md](verification/PHASE2_RELEASE_2026-12-03.md) | First release of the new foundation: the two failed runs and their fixes, the digest served, the database asleep, DNS unchanged (measurement) |
| [BUG_PUBLIC_ECR_PULL_LIMIT_2026-12-09.md](verification/BUG_PUBLIC_ECR_PULL_LIMIT_2026-12-09.md) | A release build hit the public ECR anonymous pull limit; a rerun passed (measurement) |
| [BUG_WORKER_DB_AND_SES_2026-12-11.md](verification/BUG_WORKER_DB_AND_SES_2026-12-11.md) | Workers could not reach the database or send mail; cause and fix (measurement) |
| [DEVOPS_SCOREBOARD_2026-12-15.md](verification/DEVOPS_SCOREBOARD_2026-12-15.md) | The DevOps upgrade, measured figures only (measurement) |
| [DEVOPS_UPGRADE_PHASE0_2026-12-15.md](verification/DEVOPS_UPGRADE_PHASE0_2026-12-15.md) | The upgrade findings re-checked read-only against AWS (measurement) |
| [DNS_DELEGATION_2026-12-10.md](verification/DNS_DELEGATION_2026-12-10.md) | Name servers moved to Route 53 without stopping mail, as read from public DNS and the AWS CLI (measurement) |
| [EMAIL_DELIVERY_2026-12-14.md](verification/EMAIL_DELIVERY_2026-12-14.md) | Why no security code email arrived in production (measurement) |
| [JOIN_AND_STAY_RELEASE_2026-12-14.md](verification/JOIN_AND_STAY_RELEASE_2026-12-14.md) | The Join and Stay release: run, approval and what was served (measurement) |
| [LANDING_VS_REPORT_AUDIT_2026-12-16.md](verification/LANDING_VS_REPORT_AUDIT_2026-12-16.md) | T7: every landing page claim checked against the report the code produces; awaiting owner review (measurement) |
| [OVERNIGHT_PROGRESS.md](verification/OVERNIGHT_PROGRESS.md) | Live log of the unattended run under register I-57 |
| [OVERNIGHT_REPORT.md](verification/OVERNIGHT_REPORT.md) | Report of the overnight run under register I-54: what was done, what was not |
| [WAVE1_RELEASES_2026-12-10.md](verification/WAVE1_RELEASES_2026-12-10.md) | Two releases of 2026-12-10 through release.yml, with the migration and the digests (measurement) |
| [WAVE3_RELEASE_2026-12-15.md](verification/WAVE3_RELEASE_2026-12-15.md) | Releases of 2026-12-14 and 2026-12-15 (PRs 107 to 112) (measurement) |

### `history/`: provenance, never instructions

[history/README.md](history/README.md) indexes the records and the old paths. Do not read a history file as a description of how the product works today.

## Documents that tests or code resolve on disk

Moving or rewording one breaks a test or a service; the table is [engineering/testing.md](engineering/testing.md#documents-that-tests-read). Also: `.impeccable-exceptions.md` (root) is read by `frontend/scripts/impeccable-gate.mjs`, and the Runbook's filename has spaces, a known wart kept because renaming it would touch 103 citations.
