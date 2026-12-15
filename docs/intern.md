# Vivekium: how the whole system works (start here)

**Audience:** a new team member with no background on the project. **Scope:** what the system is today, what is decided but not yet built, and how the pieces fit together. This page explains; the rules are in [../CLAUDE.md](../CLAUDE.md) and the detailed documents linked at the end.

**Status labels used on this page**

| Label | Meaning |
|---|---|
| **Built** | Exists in the code and has tests or evidence |
| **Decided, pending** | The owner has decided it. It is not built or not deployed yet. Never describe it as working |
| **Not built** | Planned or discussed, but no decision yet |

---

## 1. What Vivekium is

Vivekium is a **recruitment platform** for companies in India. It helps a company:

1. Describe a job and the **Skills** a good candidate needs.
2. Collect candidates and **rank** them against those Skills, using AI to read their resumes.
3. Invite shortlisted candidates to one **timed, proctored assessment**: a chat-style conversation with questions about their real work and understanding.
4. Receive a report for each candidate: graded in **words**, never numbers, with every claim tied to evidence. Today that report is the **V-HINT Analysis** in its current structure. For new jobs it will use the new V-HINT Analysis structure, which is decided but not yet built ([spec/V_HINT_ANALYSIS.md](spec/V_HINT_ANALYSIS.md)).
5. Move candidates through a hiring **pipeline** (applied, assessed, shortlisted, interview, offer, joined), with a person making the final decisions.

The company behind it is Varpitech Private Limited. The product was formerly called ReadyPick, so you may still see that name in old code or URLs.

**The one rule that shapes everything:** no number ever reaches a browser. Scores exist inside the system for calculation only. They are turned into words on the server before anything is shown.

---

## 2. The people who use it

The application has four signed-in **workspaces** and some public pages.

| Workspace | Who uses it | What they do |
|---|---|---|
| **Company** | Recruiters and hiring teams at a customer company | Create jobs, review candidates, run assessments, read reports, move candidates through the pipeline |
| **Candidate** | Job seekers | Apply, keep a profile, take an assessment, see their application status |
| **Provider** | The platform operators (Vivekium staff) | Manage tenants, support, configuration |
| **Business Development (BD)** | Sales staff | Track leads, which become prospect tenants when agreements are signed |
| **Public pages** | Anyone with a link | Job pages, apply pages, employment verification, profile keeping |

Roles are not hard-coded. A user gets **capabilities** (things they may do), from defaults plus individual overrides. Code checks a capability, never a role name.

---

## 3. The journey, end to end

This is the main flow. Each step names the part of the system that does it.

```mermaid
flowchart LR
    A[Company creates a job] --> B[Skills are drafted and approved]
    B --> C[Job is published]
    C --> D[Candidate applies]
    D --> E[Resume is read and ranked]
    E --> F[Candidate is invited to assessment]
    F --> G[Timed, proctored conversation]
    G --> H[Answers are graded]
    H --> I[Report is written]
    I --> J[Recruiter moves candidate in pipeline]
```

Step by step:

1. **Create a job.** The company writes a job description (JD). An AI agent called **Sutra** drafts the Skills the job needs. The team edits and saves them.
2. **Publish.** The job is published. The first real application **freezes** the JD and Skills into an immutable snapshot. Every candidate is judged against that snapshot, never against live edits.
3. **Apply.** A candidate applies with a profile and resume (PDF or DOCX). The resume is stored privately and parsed. If the candidate gave public GitHub links or a ZIP of projects, those are parsed too (projects are never executed).
4. **Read and rank.** An AI agent called **Yukti** reads each resume against the job's Skills, in small batches. Every quote it returns is checked by code against the resume text. Compensation is never sent to a model. Ranking is one calculation in the database that blends the assessment result and Yukti's reading. Search (vectors plus keyword search) only chooses which candidates are considered; it never decides who gets read.
5. **Invite.** Shortlisted candidates receive an invitation. The email is drafted by a background worker after the database write is committed.
6. **Assess.** The candidate opens a **conversation**. Questions are written per candidate from the job's Skills by an agent called **Vaada**. Answers can be typed or spoken (see section 12). The server holds the clock, so the browser cannot cheat the timer.
7. **Grade.** An agent called **Miti** grades each answer against the rubric. Miti is the only authority on scores. A set of separate evaluators checks the grades, and a plain arithmetic step (the aggregator) combines them. The aggregator calls no AI model.
8. **Write the report.** An agent called **Siddhi** composes the report (the V-HINT Analysis today). It may only state things it can cite from the evidence. Any statement without a citation is removed (there is no bypass). The report contains words, not numbers.
9. **Decide.** A recruiter reads the report and moves the candidate through the pipeline. Rejection is always allowed. An offer needs a verified employer record, checked by a person. Every move is written to history, and each one creates a timeline entry the candidate can see.

---

## 4. The big picture

```mermaid
flowchart TB
    Browser["Browser: Next.js web app"] -->|HTTPS, secure cookies| API["Backend API: FastAPI (Python)"]
    Browser -->|sign-in| Firebase["Firebase Authentication"]
    API -->|checks identity| Firebase
    API --> DB[("PostgreSQL with pgvector (Aurora)")]
    API --> Cache[("Caches and short-lived state: DynamoDB")]
    API --> Files[("Private file storage: S3, encrypted")]
    API -->|after commit| Workers["Background workers: Lambda (short), on-demand containers (long)"]
    Workers --> DB
    Workers --> AI["AI models: OpenAI, embeddings: Voyage"]
    Workers --> Web["Web search: Tavily"]
    Workers --> Mail["Email: Amazon SES"]
    Workers --> Voice["Voice-to-text: Amazon Transcribe today, Whisper small decided"]
    API --> Pay["Payments: Razorpay"]
    Schedules["Scheduled sweeps: EventBridge"] --> Workers
```

**Read it like this:** the browser only ever talks to the API. The API saves data in the database and hands slow work to background workers. The workers call AI models and outside services. Nothing outside the API talks to the database directly, except the workers, through the same rules.

---

## 5. Frontend (what the user sees)

- **Framework:** Next.js 16 (App Router), React 18, TypeScript in strict mode.
- **Look:** Tailwind CSS with shadcn and Radix building blocks, Framer Motion for animation, Recharts for charts, Monaco for the code editor.
- **Sign-in:** the Firebase browser SDK. After sign-in, the browser sends an ID token to the backend, which issues its own session cookies.
- **Route groups** (under `frontend/app/`): `(org)` for the company workspace, `(candidate)`, `(bd)`, `(super-admin)` for the provider workspace, `(auth)`, `(public)`, plus `apply`, `assessments`, `verify-employment` and `keep-profile`.
- **Chat screens** refresh their message list every five seconds while their tab is visible, and pause when the tab is hidden. There is no WebSocket.
- **Tests:** Vitest for components and logic.
- **Design rules:** see [../DESIGN.md](../DESIGN.md) and [../PRODUCT.md](../PRODUCT.md).

---

## 6. Backend (what does the work)

- **Language and framework:** Python 3.12, FastAPI, Pydantic v2 for data shapes, SQLAlchemy (async) with asyncpg, Alembic for database migrations, served by Uvicorn inside the `api` Lambda function.
- **Layout** (under `backend/app/`):
  - `api/`: the HTTP routes, one file per area (auth, jobs, candidates, pipeline, assessments, billing, BD, and so on). Routes check access and transport, then call services.
  - `services/`: the business rules and lifecycle. This is where most logic lives (for example `services/hiring/`, `services/assessment_pipeline/`, `services/llm_router.py`).
  - `workers/`: background tasks and the dispatch code that sends them to the SQS queues.
  - `models/` and `schemas/`: database tables and request/response shapes.
  - `prompts/`: the instructions given to AI models, stored as text files.
  - `config/` and `core/`: settings, database sessions, security helpers.
  - `evaluation/`: the offline AI quality checks. It is kept separate from the product (section 11).
- **Rules that matter for every change** (summarised; full list in [../CLAUDE.md](../CLAUDE.md)):
  - Every tenant-scoped database query goes through the row-security session.
  - Slow work is dispatched after the database commit, never done inside a request.
  - Permissions are checked with `require_capability(...)`.
  - No bare `except`. A degraded result is recorded, never silently replaced.
  - No em dashes in any user-facing text.

---

## 7. Data and storage

- **Database:** PostgreSQL with the pgvector extension: Aurora Serverless v2 (version 17) in production, which pauses when idle; PostgreSQL 17 locally. Vectors are 1024 numbers wide. Migrations form one linear chain and run once, as a separate job, before traffic moves.
- **Row-level security:** the database itself refuses to show one company's rows to another. A cross-tenant read returns "not found".
- **Main table groups** (see [ESD.md section 6](architecture/ESD.md)):
  - Identity and tenancy: users, tenants, roles, capabilities, audit log.
  - Jobs: jobs, Skills (`job_competencies`), frozen snapshots.
  - Candidates: candidates, applications (`job_candidate_links`), pipeline history, interview rounds.
  - Assessments: conversations, questions, answers, voice answers, recordings, proctoring events, evidence, evaluations, reports.
  - Verification, commercial (credits, billing) and business development.
- **Files:** private S3 buckets (application files, session media, static web files), encrypted by S3 (SSE-S3). Files are named by their SHA-256 hash. No raw bucket link ever reaches a browser; files are served through authenticated, tenant-checked routes.
- **Retention:** voice audio is deleted after the transcript is kept. Recordings carry a purge date. Some tables are insert-only (for example reports and contract snapshots), so history cannot be rewritten.
- **Caches and short-lived state:** tenant-keyed caches, sessions, rate limits, proctoring state and run status live in DynamoDB (`core/kv.py`). Production has no Redis; the local test stack still runs one.

---

## 8. Sign-in and security

1. The user signs in with Firebase (Google, or email and password).
2. The browser sends the Firebase ID token to `/api/v1/auth/firebase/session`.
3. The backend verifies the token and works out the user's workspace from its own records. The sign-in form never asks which workspace.
4. The backend issues its own session cookies: httpOnly, Secure on HTTPS, SameSite=Strict, no fixed expiry, so they end when the browser closes.
5. The access token lasts 15 minutes. A server-side session expires after 30 minutes of no real activity. Logout or a password change revokes the server record at once.
6. Separate audiences (provider, company, candidate) mean a token for one workspace cannot be used in another.
7. Production secrets are SSM SecureString parameters under `/vivekium/production/`, typed by the owner and read when a function starts. Each function has its own narrow role. The database is reached with IAM sign-in, not a password. No secret goes into the code, the repository or a document.
8. Uploaded files are treated as hostile input. They are never executed. Resume previews are sanitised.

---

## 9. Background work

- **Every task is a message** in one of five SQS queues. **Short tasks** (seconds) run on the `worker` Lambda function: for example, parsing a resume or sending an email.
- **Long tasks** (up to 15 minutes) run on a second worker function, `worker-long`: for example, scoring a whole assessment. Only processing a recording starts an **on-demand Fargate container**, which stops when it ends.
- **Scheduled sweeps** (for example, re-checking the search index every hour) are run by **EventBridge Scheduler**.
- **No Celery.** Work is dispatched with `dispatch_after_commit`: it starts only after the database write it depends on has been committed.
- **Retries** live in one place (`runtime.run_task`). Lambda's own automatic retries are turned off, so nothing is retried twice.
- **Concurrency:** the AWS Lambda limit is 400 concurrent executions for now. AWS declined a request for 1000 and suggested reviewing it later with usage history. Plan load against 400.

---

## 10. AI: models, agents, search and safety

### 10.1 Which models we use

Decided on 2026-12-08 (register **A-32**). The code already uses this setup.

| Job | Model | Key |
|---|---|---|
| Judgment and writing | OpenAI `gpt-6.1-terra` | `OPENAI_GPT_TERRA` |
| Extraction and classification | OpenAI `gpt-6-luna` | `OPENAI_GPT_LUNA` |
| Embeddings (every vector) | Voyage `voyage-4`, 1024 dimensions | `VOYAGE_CONTEXT_4` (the key name is historical; the model is `voyage-4`) |
| Reranking (ordering search results) | Voyage rerank model | `VOYAGE_RERANK_2_5` |

- **No AWS for AI models or embeddings for now.** AWS is used for hosting, storage, email and queues.
- **No Anthropic model** is in the plan.
- The model for each task is set in `backend/app/config/llm_providers.py`. Each task maps to exactly one model. There is no fallback chain.
- **The two model tiers are never crossed:** the extraction model must not do evaluation.

### 10.2 One door to every model

Every model call goes through one function, `invoke_llm` in `services/llm_router.py`. It provides:

- A timeout per task, and a total time budget.
- Bounded retries with backoff. It honours the vendor's retry-after header.
- A circuit breaker that stops calls after the first authentication failure (401 or 403).
- Structured JSON output checked against a contract. A cut-off response is retried once with more room.

### 10.3 Search (retrieval)

- Each piece of a document has its own vector, stored with the model and version that made it.
- Search combines vector similarity and keyword search, then merges the two rankings.
- A reranker re-orders the top results. If the reranker is unreachable, the system falls back to a simple keyword reranker and **records that it degraded**.
- Retrieval is only a hint. A candidate linked to a job is always scored. Search can never lower a score or change a band.

### 10.4 The agents, by name

| Name | Job |
|---|---|
| Bodha | Hiring intelligence (SWOT) for a job |
| Sutra | Drafts the Skills for a job |
| Yukti | Reads resumes against Skills and ranks candidates |
| Vaada | Writes each candidate's questions and rubrics |
| Miti | Grades answers. The only authority on scores |
| Siddhi | Composes the report (current structure today; new structure for new jobs once built). Removes uncited statements |
| Aggregator | Plain arithmetic. Imports no model |

Gates: **G1** checks that the job's Skills are locked and adequate. **G2** and **G3** raise warnings without blocking. **G4** needs a recorded human decision before a report leaves as a PDF.

### 10.5 Safety rules for AI

- Compensation never reaches a model.
- Hidden text in a resume is recorded as evidence of a trick, never as an automatic rejection.
- Outside web addresses go through an allowlist. Redirects outside it are refused, including ones that resolve to private addresses.
- Embeddings are personal data. Deleting a person removes their vectors and caches too.

**Not yet wired:** the screen for prompt-injection in retrieved text exists but no live path calls it (register A-20, decided, pending). Treat this as a known gap.

### 10.6 Voice answers

- The candidate speaks their answer in the browser. The audio is uploaded to private storage.
- **Today (built):** Amazon Transcribe produces the transcript. The audio is deleted after the transcript is kept.
- **Decided, pending (register A-33):** replace Transcribe with **Whisper small**, an open speech model that runs on our own compute, one transcription per answer. A test on 50 Indian-accented English clips gave 6.68% word error rate for Whisper small (5.23% for the larger large-v3, which is much slower on CPU). The build comes before any deployment.

---

## 11. How AI output is checked and watched

**Checking quality (offline, never in the product path):**

- **Golden datasets** (`backend/app/evaluation/datasets/`): sets of test cases with known correct answers. Retrieval has 60 cases against a target of 300.
- **Human labels are required** for the reasoning and decision sets. These sets are empty today. A model must never be used to label its own test data.
- **Judges:** a panel of other models (Groq-hosted) compares answers. These judges are isolated from the product by tests. Their results report agreement statistics, not raw percentages.
- **Release gate** (`release_gate.py`): if the human-labelled sets are empty, the gate returns "not releasable". Unavailable is never treated as a pass.
- **Harness:** `backend/harness/` runs end-to-end journeys and injects faults (for example, a failing model) to check the system degrades cleanly.

**Watching it live (observability):**

- **Token and cost tracking** exists in code (`models/cost.py`). The approved plan is to use AWS CloudWatch and Cost Explorer for engineers, with a cost summary in the existing provider portal.
- **OpenTelemetry GenAI spans** are instrumented in the code, but no exporter endpoint is configured locally.
- **Alarms** (CloudWatch) are planned in the production design.
- **Full model conversations are not stored** in any AWS logging service, because they would store candidates' answers.

**Rule for claims:** a statement that a live vendor call worked must be backed by evidence in [../verification/VERIFICATION_RESULTS.md](verification/VERIFICATION_RESULTS.md). A test checks this.

---

## 12. Assessments, proctoring and recordings

- **Conversation:** the candidate sees a chat window with a text box and a microphone button. Each turn has a server-held clock and pauses. Every answer carries a turn number, so late or duplicate answers are detected.
- **Proctoring today (built):** signals from the browser: leaving full screen, switching tabs or windows, attempts to copy or paste (blocked), typing implausibly fast, and very short answers after long gaps. The server decides every threshold.
- **Three strikes:** after the third browser-detected malpractice, the clock holds and the **recruiter** decides whether the candidate continues or the exam stops. Nothing happens automatically.
- **No picture or sound analysis (P-32):** the camera and microphone only record. The old analysis service is no longer called and is being removed (register pending item 10).
- **Recording (built):** video with audio is saved as one compressed MP4 in private storage, with a purge date. Only the job's hiring team can watch it, and each watch loads the video again. Nothing decompressed is stored.
- **Coding questions:** a code sandbox exists in code but is switched off. The decided replacement is a static checker plus AI review (S-20, decided, pending).

---

## 13. Payments and email

- **Payments:** Razorpay. Monthly plans run through Razorpay subscriptions. A top-up uses Razorpay Orders. Webhooks are verified and de-duplicated. A credit ledger in whole sub-units records every credit, with idempotency keys.
- **Decided, pending (C-10):** move companies still on a retired monthly plan to the C-11 plans at renewal. The terms still need the owner (OPEN T-04).
- **Email:** one writer, `email_outbox.queue_candidate_email`. It picks the sender, claims the row before sending, and is idempotent per stage.
- **Email transport:** Amazon SES only (I-20), sesv2 under the configuration set. Platform mail from `contact@vivekium.com`, security codes from `noreply@vivekium.com`, company mail from the company's active sender (else `contact@` under the company name, recorded as a fallback).

---

## 14. Where it runs in the cloud

- **One environment, production,** in AWS account `646145579297`, Mumbai (`ap-south-1`), live at `vivekium.com` and `app.vivekium.com` since the releases of 2026-12-10 ([verification/WAVE1_RELEASES_2026-12-10.md](verification/WAVE1_RELEASES_2026-12-10.md)). There is no staging site.
- **Serverless, near-zero idle cost.** No load balancer, no standing server. A request wakes what it needs; slow work waits in queues.
- **Parts:** CloudFront at the front (no WAF); Lambda functions for the API, the web app, two queue workers, migrations and webhooks; one on-demand Fargate task for recordings; Aurora PostgreSQL Serverless v2, which pauses after five idle minutes; DynamoDB; S3; five SQS queues; EventBridge schedules (nightly); SES for email; CloudWatch alarms; one small NAT instance.
- **Known gaps on production** (SES still in the sandbox, missing webhook secrets, transcription off): [verification/PRODUCTION_WIRING_AUDIT_2026-12-11.md](verification/PRODUCTION_WIRING_AUDIT_2026-12-11.md).
- **People sign in to AWS** through IAM Identity Center (SSO), not with access keys. GitHub signs in through OIDC roles ([operations/AWS_BOOTSTRAP.md](operations/AWS_BOOTSTRAP.md)).
- **Load target:** 100 people using the platform at once (not 100 simultaneous assessments).
- Full detail: [operations/INFRA_TOPOLOGY.md](operations/INFRA_TOPOLOGY.md), [architecture/CLOUD_WORKLOADS.md](architecture/CLOUD_WORKLOADS.md), [architecture/DEVOPS_DELIVERY.md](architecture/DEVOPS_DELIVERY.md), [architecture/RELIABILITY_PERFORMANCE.md](architecture/RELIABILITY_PERFORMANCE.md).

---

## 15. How a change gets to production

The team rule is: **build first, then deploy.** A decision in the register is not a deployment.

1. **Build** the change in code, with its configuration and its tests.
2. **Test** it locally and in the test suite.
3. **Update the documents** that describe it, the register row, and any index.
4. **Ask for approval** before any deployment. Approval is per step, unless the owner has given a standing instruction.
5. **Release** by merging to `main`: `.github/workflows/release.yml` builds the images once for ARM in GitHub Actions, plans, waits for the owner's approval, snapshots the database, migrates, smoke tests the new versions by image digest, then moves them live. Rollback is `rollback.yml` ([operations/DEPLOY_AWS.md](operations/DEPLOY_AWS.md)).

Decided but not built: the Whisper change (A-33) and the model layer (A-32).

---

## 16. External services and keys

This table lists each outside service, what it is for, and its status. **"Set locally"** means the value exists in the developer's own environment or `.env` file (never committed). It does **not** mean production has it. **Never write a key value into a file, a document or a chat.** Names only. Production secrets are parameters the owner types under `/vivekium/production/`; whether each one works on production is not verified unless [verification/](verification/) says so.

| Service | Used for | Set locally? | Production status |
|---|---|---|---|
| Firebase Authentication | Sign-in identity | Yes (service account) | Sign-in page served; a real production sign-in not yet recorded |
| OpenAI | Models `gpt-6.1-terra` and `gpt-6-luna` (A-32) | Yes (two key slots) | Not verified live |
| Voyage | Embeddings `voyage-4` and reranking (A-32) | Yes (embedding and rerank keys) | Not verified live |
| Tavily | Web research | Yes | Not verified live |
| Razorpay | Payments | Key ID and secret yes; webhook secret no | Webhook secret missing on production (audit H3) |
| Amazon Web Services | Hosting, storage, queues, email (SES), current speech (Transcribe) | Via SSO profile, no keys (I-52) | Account `646145579297`; SES in the sandbox (audit C2) |
| Amazon Transcribe | Voice-to-text in code | No key; uses the AWS account | Off on production (audit L2); to be replaced by Whisper small (A-33) |
| Whisper small (open model) | Voice-to-text, decided | Not in code yet; tested on a PC | No key needed; runs on our compute |
| Groq | Judge models for offline evaluation only | Yes (three key slots) | Not in production; evaluation only, not in the product |
| GitHub token | Optional, for project parsing | No | Optional |
| Judge0 | Code sandbox | Not used | Not deployed; removal decided (S-20) |
| Squarespace and Google Workspace | Domain registrar and company email | Registrar only | Name servers moved to Route 53 on 2026-12-10; mail stays on Google Workspace |

---

## 17. Known gaps and open items

- **Not built, decided:** Whisper small for voice (A-33); the job approval states of pending item 1; per-credit pricing (C-10); the coding checker (S-20); the retrieval injection screen (A-20).
- **Not built, to be designed:** durable execution for long workflows; shadow evaluation and drift detection.
- **Quality is not measured yet:** retrieval quality is unmeasured. The gate blocks releases until human-labelled data exists.
- **Open questions** are in [decisions/OPEN.md](decisions/OPEN.md). An unanswered question is never treated as approved.
- **Known weaknesses:** no comprehensive browser end-to-end test across all four workspaces; no load-test baseline; no accessibility audit in CI.

---

## 18. Running it locally

From the repository root (Docker must be running):

```bash
docker compose -f infra/docker-compose.yml up --build   # frontend at :3000, backend docs at :8000/docs
docker compose exec backend alembic upgrade head        # apply database migrations
./scripts/test.sh                                       # full backend test suite, fresh database
./scripts/test.sh unit --keep -- -k name -x            # one test, keeping the stack running
```

Python runs on the developer's machine. Tests use Docker for PostgreSQL, Redis and MinIO. Never run two test suites against one database at the same time.

---

## 19. Where to read more

| Question | Read |
|---|---|
| What the product does | [product/PRD.md](product/PRD.md) |
| How it is built | [architecture/ESD.md](architecture/ESD.md) |
| The AI setup as built | [architecture/AI_RUNTIME.md](architecture/AI_RUNTIME.md) |
| The AI design (vendor tables being updated) | [architecture/AI_DESIGN.md](architecture/AI_DESIGN.md) |
| Cloud placement | [architecture/CLOUD_WORKLOADS.md](architecture/CLOUD_WORKLOADS.md) |
| What runs where on AWS | [operations/INFRA_TOPOLOGY.md](operations/INFRA_TOPOLOGY.md) |
| Assessment step by step | [spec/ASSESSMENT_FLOW.md](spec/ASSESSMENT_FLOW.md) |
| Decisions, pending work, open questions | [decisions/REGISTER.md](decisions/REGISTER.md), [decisions/OPEN.md](decisions/OPEN.md) |
| Where a change goes | [engineering/where-to-change.md](engineering/where-to-change.md) |
| All documents | [README.md](README.md) |

---

## 20. Glossary

- **Tenant:** one customer company, isolated from every other.
- **Skills:** the things a job needs, written as competencies with priorities. Frozen at the first application.
- **Must-have:** a Skill that a candidate cannot be ranked above without.
- **Assessment:** the timed, proctored conversation a candidate takes.
- **V-HINT Analysis:** the report used today, in words, with citations.
- **New V-HINT Analysis structure:** the report for new jobs (decided, pending build): an overall phrase, four parameters and a BGV section, all in words.
- **Citation:** a link from a statement to the evidence behind it.
- **Capability:** one permission, such as "view candidates", granted to a user.
- **RLS (row-level security):** the database rule that hides other companies' rows.
- **Embedding:** a list of numbers that represents the meaning of a piece of text, used for search.
- **Reranker:** a model that re-orders search results by relevance.
- **Dispatch after commit:** starting background work only once the database write is saved.
- **Pending (decided):** agreed by the owner but not built. Never describe it as working.
