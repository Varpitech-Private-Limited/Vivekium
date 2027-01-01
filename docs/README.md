# Vivekium documentation

**Status:** current. **Reviewed:** 2026-10-14; the `spec/`, `architecture/` and `verification/` tables were brought up to date 2026-12-23. The index of every document. Read the row you need, not the library: each page links to the next one it depends on.

Six files stay at the repository root because a tool or a convention resolves them there: [`README.md`](../README.md) (entry point), [`CLAUDE.md`](../CLAUDE.md) and [`AGENTS.md`](../AGENTS.md) (agent instructions), [`CONTRIBUTING.md`](../CONTRIBUTING.md), and [`PRODUCT.md`](../PRODUCT.md) with [`DESIGN.md`](../DESIGN.md) (the Impeccable design tooling reads them from the root). Path-scoped agent rules are in `.claude/rules/`.

## Start here

| I want to... | Read |
|---|---|
| Understand what the product does | [product/PRD.md](product/PRD.md) |
| Understand how it is built | [ARCHITECTURE.md](ARCHITECTURE.md), then [architecture/ESD.md](architecture/ESD.md) |
| Know what is decided, what is owed, what is open | [decisions/REGISTER.md](decisions/REGISTER.md), [decisions/OPEN.md](decisions/OPEN.md) |
| Change code without breaking a rule | [../CLAUDE.md](../CLAUDE.md), then the page in [engineering/](engineering/) for the area |
| Find where a change goes | [engineering/where-to-change.md](engineering/where-to-change.md) |
| Run it locally and test it | [../CONTRIBUTING.md](../CONTRIBUTING.md) |
| Release it, or get the data back | [DEPLOYMENT.md](DEPLOYMENT.md), [operations/DEPLOY_AWS.md](operations/DEPLOY_AWS.md), [operations/DISASTER_RECOVERY.md](operations/DISASTER_RECOVERY.md) |
| Know what runs where on AWS | [operations/INFRA_TOPOLOGY.md](operations/INFRA_TOPOLOGY.md) |
| Know who may do what | [ROLES.md](ROLES.md), [spec/RBAC_SPECIFICATION.md](spec/RBAC_SPECIFICATION.md), [reference/RBAC.md](reference/RBAC.md) |
| Know how candidates are evaluated | [product/Readypick Hiring Philosophy.md](product/Readypick%20Hiring%20Philosophy.md) |
| Set up a job: JD, Skills, approval, publish, the freeze | [spec/JOB_SETUP_FLOW.md](spec/JOB_SETUP_FLOW.md) |
| Follow an assessment from invitation to V-HINT Analysis | [spec/ASSESSMENT_FLOW.md](spec/ASSESSMENT_FLOW.md) |
| Follow a candidate or a job end to end | [spec/HIRING_WORKFLOW.md](spec/HIRING_WORKFLOW.md) |
| Add, route or debug a background task | [spec/BACKGROUND_WORK.md](spec/BACKGROUND_WORK.md) |
| Prove a change works end to end | [spec/HARNESS.md](spec/HARNESS.md) |
| How the demo stays equal to the product, or answer a new API call there | [DEMO_COVERAGE.md](DEMO_COVERAGE.md), [the demo backend](../frontend/lib/demo-backend/README.md) |
| Keep disk, worktrees and Docker clean | [development-storage-policy.md](engineering/development-storage-policy.md) |
| Learn why something is the way it is | [history/README.md](history/README.md) |

## Precedence, when two documents disagree

Details in [engineering/documentation-policy.md](engineering/documentation-policy.md). In short: (1) the latest dated owner statement in the decision register; (2) the RBAC specification, as amended; (3) the Runbook; (4) the specifications in `spec/`; (5) implementation documents. Code and tests show what exists, not what was intended. An unanswered question is never approved.

## The map

### Top level

| File | Holds |
|---|---|
| [ARCHITECTURE.md](ARCHITECTURE.md) | The system on one page |
| [DEPLOYMENT.md](DEPLOYMENT.md) | How a change reaches production, on one page |
| [DECISIONS.md](DECISIONS.md) | Choices made during the 2026-12-19 finish run |
| [FINISH_LEDGER.md](FINISH_LEDGER.md) | Every task of that run, with its proof |
| [FINISH_REPORT.md](FINISH_REPORT.md) | What that run changed, what is live, and what was not tested |
| [ROLES.md](ROLES.md) | Who may do what in the Company Workspace, and who manages whom |

### `product/` and `decisions/`: what the product is and what is decided

| File | Holds |
|---|---|
| [product/PRD.md](product/PRD.md) | Product requirements, current behaviour, with decided-pending sections labelled |
| [product/LANDING_PAGE.md](product/LANDING_PAGE.md) | The public site: pages, wording rules, redirects, plans and prices (W-102, built, release pending) |
| [product/website-brief-2026-12-24.md](product/website-brief-2026-12-24.md) | The owner's website and violet rebrand brief, text verbatim |
| [product/LEGAL_PAGES.md](product/LEGAL_PAGES.md) | The Privacy Policy and Terms of 2026-12-21: source, versions, what changed, open points (built, not deployed) |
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
| [AI_INTERVIEW_DESIGN.md](architecture/AI_INTERVIEW_DESIGN.md) | The Vivekium AI interview: slot plan, turns and guardrails, the API, grading, voice, restart (W-106, released 2026-12-25) |
| [JOB_ACCESS_AND_INTELLIGENCE.md](architecture/JOB_ACCESS_AND_INTELLIGENCE.md) | Job teams, access and the Intelligence Dashboard: the contracts |
| [sign-in-across-hosts.md](architecture/sign-in-across-hosts.md) | Sign-in on `vivekium.com`, product on `app.vivekium.com`, staff on `admin.vivekium.com` only: how the session crosses (V-51, W-97) |
| [adr/](architecture/adr/) | Architecture decision records |
| [CLOUD_WORKLOADS.md](architecture/CLOUD_WORKLOADS.md) | New AWS placement, workload by workload; decided, pending |
| [DEVOPS_DELIVERY.md](architecture/DEVOPS_DELIVERY.md) | Account set-up, Terraform, pipelines, release, monitoring and recovery; decided, pending |
| [RELIABILITY_PERFORMANCE.md](architecture/RELIABILITY_PERFORMANCE.md) | Speed and crash targets, protections, tests; decided, pending |

### `spec/`: normative specifications

| File | Holds |
|---|---|
| [RBAC_SPECIFICATION.md](spec/RBAC_SPECIFICATION.md) | Rank 1 (owner-filed, amended by the register): roles, capabilities, isolation, lifecycle |
| [BILLING.md](spec/BILLING.md) | Plans, the 30 day Trial bought once per company, the GST tax invoice and its settings |
| [HIRING_WORKFLOW.md](spec/HIRING_WORKFLOW.md) | The candidate and client journeys and the eight gates |
| [JOB_SETUP_FLOW.md](spec/JOB_SETUP_FLOW.md) | JD, Skills, Save Skills, the Final Job Posting, publish, the freeze; section 7 is the decided approval flow |
| [ASSESSMENT_FLOW.md](spec/ASSESSMENT_FLOW.md) | Invitation to V-HINT Analysis: the AI interview, its questions, turns, clock, voice, consent, grading, restart and the API |
| [PROCTORING.md](spec/PROCTORING.md) | Conversation notes: facts only, never a warning, an ending or a grade; browser only, no camera; stored recordings |
| [RETRIEVAL.md](spec/RETRIEVAL.md) | Candidate Retrieval (Yukti) and Evidence RAG: ownership and boundaries |
| [CANDIDATE_COMMUNICATIONS.md](spec/CANDIDATE_COMMUNICATIONS.md) | Candidate identity, the idle rule, the application form, messages, the one email writer |
| [CANDIDATE_DASHBOARD_SPECIFICATION.md](spec/CANDIDATE_DASHBOARD_SPECIFICATION.md) | The candidate list surface (owner-filed, rank 4) |
| [INTELLIGENCE_DASHBOARD.md](spec/INTELLIGENCE_DASHBOARD.md) | The Intelligence Dashboard: seven sections, sources, rules, cost, accountability |
| [PROJECT_EVIDENCE_INTELLIGENCE.md](spec/PROJECT_EVIDENCE_INTELLIGENCE.md) | Reading a candidate's projects: the record, its uses, security, retention |
| [BACKGROUND_WORK.md](spec/BACKGROUND_WORK.md) | Dispatch, routing, retries and schedules |
| [HARNESS.md](spec/HARNESS.md) | RPN-HARNESS-001: scenarios, fault injection, replay, baselines |
| [ARCHITECTURE.md](spec/ARCHITECTURE.md) | Normative architecture decisions (AD-1: the database is authoritative) |
| [V_HINT_ANALYSIS.md](spec/V_HINT_ANALYSIS.md) | The V-HINT Analysis, report 4.0: order, grades, how it is written, consent and access, Join and Stay |

### `engineering/`: how to change the code

| File | Holds |
|---|---|
| [where-to-change.md](engineering/where-to-change.md) | "I want to change X" to the right file and the forgotten half |
| [backend.md](engineering/backend.md), [database.md](engineering/database.md), [security.md](engineering/security.md), [ai-runtime.md](engineering/ai-runtime.md), [frontend.md](engineering/frontend.md), [testing.md](engineering/testing.md), [infrastructure.md](engineering/infrastructure.md) | The rules per area |
| [documentation-policy.md](engineering/documentation-policy.md) | Status labels, precedence, lifecycle, checks |
| [agent-workflow.md](engineering/agent-workflow.md) | Context management, handoff, compaction, the extension audit |
| [sdlc-automation.md](engineering/sdlc-automation.md) | Lifecycle, agent access and quality gates; decided, pending |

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
| [TRANSCRIBE_STREAMING.md](operations/TRANSCRIBE_STREAMING.md) | The old voice streaming, kept until release 2: what runs, the quota and its increase request, the `voice_stream_limit_hit` alarm, the budget alert, the AI services opt-out policy |
| [VOICE_RELEASE_2_REMOVAL.md](operations/VOICE_RELEASE_2_REMOVAL.md) | What release 2 of the voice change deletes, file by file, and when it may run (decided, pending) |
| [ASSESSMENT_RUNBOOK.md](operations/ASSESSMENT_RUNBOOK.md) | The assessment's background work: each failure in the logs, its alarms, dead-letter queues and re-drive, the paper sweep, the AI check, rollback and migrations 0165 to 0168 |
| [DEPLOY_AWS.md](operations/DEPLOY_AWS.md) | Releasing to production: the release workflow step by step, the other workflows, rollback, secrets |
| [EMAIL_DELIVERY.md](operations/EMAIL_DELIVERY.md) | Google Admin setup, release, rollback and troubleshooting of platform email |
| [INFRA_TOPOLOGY.md](operations/INFRA_TOPOLOGY.md) | What runs where in production: edge, compute, data, object store, queues and schedules, network, mail, alarms |
| [AWS_BOOTSTRAP.md](operations/AWS_BOOTSTRAP.md) | The AWS account, how GitHub signs in, repository variables, bootstrap apply and recovery |
| [DEMO_MODE.md](operations/DEMO_MODE.md) | Public demo mode in the code: flags, confirm gate, who is refused, credits, rollback. Off on production (I-36) |
| [DISASTER_RECOVERY.md](operations/DISASTER_RECOVERY.md) | What is kept and how to get data back; never rehearsed |
| [BRANCH_PROTECTION.md](operations/BRANCH_PROTECTION.md) | The protection on `main` (applied) and its ten required checks |
| [SECURITY_HARDENING_2026-12-25.md](operations/SECURITY_HARDENING_2026-12-25.md) | The infrastructure and CI/CD hardening of 2026-12-25: what was built (release and a bootstrap apply pending) and the decisions owed by the owner (review gate, WAF, DMARC, egress, logging, CAA) |
| [BGV_LEGACY_DOCUMENTS.md](operations/BGV_LEGACY_DOCUMENTS.md) | Candidate verification-document upload is retired; retention and erasure plan for the legacy files (purge decided, pending) |
| [LEGACY_TABLES.md](operations/LEGACY_TABLES.md) | Every table and column dropped or kept as history, with the reason |
| [EVALUATION.md](operations/EVALUATION.md) | The evaluation sets, the solo labelling tool, `scripts/eval.sh`, the release gate and the AI health, drift and calibration reports |
| [HUMALLIGENCE_RUNBOOK.md](operations/HUMALLIGENCE_RUNBOOK.md) | Humalligence (H-01 to H-04): how to label, evaluate, read the AI health report, flip each setting and roll back |
| [SKIPS.md](operations/SKIPS.md) | The declared skip inventory, enforced by a test |
| [development-storage-policy.md](engineering/development-storage-policy.md) | Permanent workspace hygiene policy |

### `verification/`: what has been proven

Dated measurements from earlier releases are in [history/README.md](history/README.md#dated-verification-records).

| File | Holds |
|---|---|
| [VERIFICATION_RESULTS.md](verification/VERIFICATION_RESULTS.md) | Live vendor runs that succeeded, with dates |
| [VERIFICATION_PENDING.md](verification/VERIFICATION_PENDING.md) | What remains unproven, stated plainly |
| [VOICE_BROWSER_RESEARCH_2027-01-01.md](verification/VOICE_BROWSER_RESEARCH_2027-01-01.md) | What Chrome and Safari do when they turn speech into text, from their own sources, each fact marked verified or not, 2027-01-01 |
| [VOICE_MIC_TEST_SHEET.md](verification/VOICE_MIC_TEST_SHEET.md) | The microphone test a person does in Chrome on Windows, Chrome on a Mac and Safari on a Mac. Not done yet |
| [LEADERSHIP_RELEASE_2026-12-20.md](verification/LEADERSHIP_RELEASE_2026-12-20.md) | The release of three-field leader input, departments first and the internal skill matrix (W-54 to W-56) |
| [WALKTHROUGH_RELEASE_2026-12-21.md](verification/WALKTHROUGH_RELEASE_2026-12-21.md) | The release of the owner walkthrough of 2026-12-21 and the incident fixes (W-57 to W-71) |
| [DEMO_IS_THE_PRODUCT_RELEASE_2026-12-22.md](verification/DEMO_IS_THE_PRODUCT_RELEASE_2026-12-22.md) | The demo runs the product: release and live check, 2026-12-22 |
| [VHINT_DETAIL_AND_WEBSITE_RELEASE_2026-12-22.md](verification/VHINT_DETAIL_AND_WEBSITE_RELEASE_2026-12-22.md) | Detailed V-HINT Analysis and website: release and live check, 2026-12-22 |
| [STAFF_HOST_AND_CANDIDATES_RELEASE_2026-12-23.md](verification/STAFF_HOST_AND_CANDIDATES_RELEASE_2026-12-23.md) | Staff host, two-way sign-in, demo scope and the candidates page: release and live check, 2026-12-23 |
| [DEMO_WALK_2026-12-23.md](verification/DEMO_WALK_2026-12-23.md) | Every page and control of the demo walked in CI as every sample person: 0 faults |
| [ASSESSMENT_RELEASE_2026-12-24.md](verification/ASSESSMENT_RELEASE_2026-12-24.md) | The 30 question paper, readiness, projects, V-HINT report 4.0 and the demo (W-89 to W-99): release and live check, 2026-12-24 |
| [FINAL_BUILD_RELEASE_2026-12-28.md](verification/FINAL_BUILD_RELEASE_2026-12-28.md) | The Final Build Document release (W-115 to W-125, PR 229): release, live checks and what was not checked, 2026-12-28 |
| [EMAIL_DELIVERY_CHECK_2026-12-30.md](verification/EMAIL_DELIVERY_CHECK_2026-12-30.md) | Undelivered assessment emails: the live email check, what it found, and the release of W-132 to W-137 (PR 235 to 237), 2026-12-30 |
| [CHANGES_RELEASE_2027-01-01.md](verification/CHANGES_RELEASE_2027-01-01.md) | Release and live check of the website and product changes, W-142 to W-146 (PR 243), 2027-01-01 |
| [FRONTEND_AUDIT_2027-01-02.md](verification/FRONTEND_AUDIT_2027-01-02.md) | The frontend audit: measured before and after, what was fixed, what is proposed and what was not checked, 2027-01-02 |
| [CHANGES_RELEASE_2026-12-30.md](verification/CHANGES_RELEASE_2026-12-30.md) | Release and live check of the website and product changes, W-138 to W-141 (PR 238), 2026-12-30 |
| [SITE_EDITS_RELEASE_2026-12-26.md](verification/SITE_EDITS_RELEASE_2026-12-26.md) | Insights, office-only demo booking, film v2 and the stage table in Intelligence (W-108 to W-112): release and live checks, 2026-12-26 |
| [AI_VISIBLE_RELEASE_2026-12-26.md](verification/AI_VISIBLE_RELEASE_2026-12-26.md) | AI work shown as it happens and the V-HINT delay fixed (PRs 225, 227): cause from logs, release, the stuck report rerun live, 2026-12-26 |
| [HUMALLIGENCE_RELEASE_2026-12-26.md](verification/HUMALLIGENCE_RELEASE_2026-12-26.md) | Humalligence release (PR 222): digests, settings, schedules, alarms and pages checked live, and what was not checked, 2026-12-26 |
| [HUMALLIGENCE_BUILD_2026-12-26.md](verification/HUMALLIGENCE_BUILD_2026-12-26.md) | Humalligence branch: full suite, harness, lint, types and live checks against the base, and what was not checked, 2026-12-26 |
| [HUMALLIGENCE_SOL_GRADING_2026-12-26.md](verification/HUMALLIGENCE_SOL_GRADING_2026-12-26.md) | Sol tier live acceptance; old against new grading on the same answers; settings switched on in production, 2026-12-26 |
| [AI_REVIEWER_BATCH1_2026-12-26.md](verification/AI_REVIEWER_BATCH1_2026-12-26.md) | First labelling batch graded by an AI reviewer (not human labels) against the product grader: 41 of 60 same word, product one word higher on the other 19, 2026-12-26 |
| [HUMALLIGENCE_LIVE_SMOKE_SOL_2026-12-26.md](verification/HUMALLIGENCE_LIVE_SMOKE_SOL_2026-12-26.md) | Live smoke with the Sol key: 36 of 36 schema and effort checks, 2026-12-26 |
| [HUMALLIGENCE_LIVE_SMOKE_2026-12-26.md](verification/HUMALLIGENCE_LIVE_SMOKE_2026-12-26.md) | Humalligence model layer: every strict JSON schema and reasoning effort accepted live on Luna and Terra (synthetic prompts, USD 0.0017); Sol and Astra not run (no key), 2026-12-26 |
| [AI_INTERVIEW_RELEASE_2026-12-25.md](verification/AI_INTERVIEW_RELEASE_2026-12-25.md) | The Vivekium AI interview and Sarvam voice relay (W-106, W-107): release, live checks and what was not checked, 2026-12-25 |
| [HARDENING_RELEASE_2026-12-25.md](verification/HARDENING_RELEASE_2026-12-25.md) | The security, performance and token hardening pass (PRs 213 to 217): releases, live Lighthouse and what was not done, 2026-12-25 |
| [SITE_REWORK_RELEASE_2026-12-24.md](verification/SITE_REWORK_RELEASE_2026-12-24.md) | The website rework, light only and violet as accent (W-102 to W-105): release and live check, 2026-12-24 |
| [DEMO_DATA_RELEASE_2026-12-24.md](verification/DEMO_DATA_RELEASE_2026-12-24.md) | The demo's sample names and the jobs across industries (W-101): release and live check, 2026-12-24 |
| [OWNER_SPECS_RELEASE_2026-12-22.md](verification/OWNER_SPECS_RELEASE_2026-12-22.md) | The release of job access, the Intelligence Dashboard and the owner's website text |
| [OPTIMISATION_2026-12-22.md](verification/OPTIMISATION_2026-12-22.md) | Local before and after measurements of the 2026-12-22 performance and reliability change: defects fixed, query growth, read latency, first-load scripts, suites |
| [DEMO_BOOKINGS_RELEASE_2026-12-21.md](verification/DEMO_BOOKINGS_RELEASE_2026-12-21.md) | The release of demo bookings, the theme choice, loaders and the legal card (W-72 to W-75) |
| [HUMALLIGENCE_ATTACKS_2026-12-26.md](verification/HUMALLIGENCE_ATTACKS_2026-12-26.md) | Live prompt-injection attack run over every builder: why it stalled, the fix, held and moved per builder, USD 0.24, 2026-12-26 |
| [AI_SECURITY_L2_2026-12-26.md](verification/AI_SECURITY_L2_2026-12-26.md) | Test evidence for the AI security findings AI-01, 02, 04, 08, 09, 12, 13 and the attack suite (released 2026-12-26) |

### `history/`: provenance, never instructions

[history/README.md](history/README.md) indexes the records and the old paths. Do not read a history file as a description of how the product works today.

## Documents that tests or code resolve on disk

Moving or rewording one breaks a test or a service; the table is [engineering/testing.md](engineering/testing.md#documents-that-tests-read). Also: `.impeccable-exceptions.md` (root) is read by `frontend/scripts/impeccable-gate.mjs`, and the Runbook's filename has spaces, a known wart kept because renaming it would touch 103 citations.
