# Vivekium Engineering and System Design

**Status:** current. **Reviewed:** 2026-10-14 against the decision register, the specs it links and the module, table and test names it cites (names were checked to exist; behaviour is described from the specs and prior records, not re-run). **Updated:** 2026-10-30 (A-24); 2026-12-14 (deployment, storage and background sections read against `infra/production/`); 2026-12-23 (sections 2, 4, 6, 7 and 9 to 12: projects, readiness, report 4.0 and the staff host); 2026-12-25 (the assessment, speech and storage lines: the AI interview, W-106, released 2026-12-25, read against [AI_INTERVIEW_DESIGN.md](AI_INTERVIEW_DESIGN.md), not running code). Sections that rest on an owner decision not yet built say so.
**Authority:** the latest dated owner decisions ([../decisions/REGISTER.md](../decisions/REGISTER.md)) and the specifications in [../spec/](../spec/); code, migrations and tests are the evidence of what exists. Removed designs are in [../history/](../history/).

The serverless deployment in Mumbai is live ([../operations/INFRA_TOPOLOGY.md](../operations/INFRA_TOPOLOGY.md)). Sections 9 to 12 describe readiness and report 4.0, released 2026-12-24 (W-92 to W-96), and the AI interview, released 2026-12-25 (W-106). **Decided, pending:** the model layer (I-43). See [AI design](AI_DESIGN.md) and the [register](../decisions/REGISTER.md).

## 1. Purpose

How Vivekium (formerly ReadyPick) is built today: the shape of the system, the invariants that hold it together, and where each concern lives. It is a map, not a tutorial; each section links to the normative document for detail. What to change where: [../engineering/where-to-change.md](../engineering/where-to-change.md).

## 2. System context

```mermaid
flowchart TB
    Browser["Next.js web application (web function behind CloudFront)"]
    API["FastAPI application (api function behind CloudFront)"]
    Lambda["Queue workers: worker and worker-long functions"]
    Relay["Voice relay: voice-relay function"]
    DB[("Aurora PostgreSQL + pgvector")]
    Cache[("DynamoDB short-lived store")]
    S3[("Private S3 buckets, SSE-S3")]
    Firebase["Firebase Identity"]
    AI["OpenAI terra and luna, Voyage embeddings"]
    Tavily["Tavily search"]
    Razorpay["Razorpay"]
    SMTP["Google Workspace SMTP relay"]
    Transcribe["Amazon Transcribe streaming (fallback)"]
    Sarvam["Sarvam AI realtime speech to text (primary)"]

    Browser -->|HTTPS, secure session cookies| API
    Browser -->|sign-in| Firebase
    Browser -->|voice events, NDJSON stream| Relay
    Relay -->|audio, WebSocket| Sarvam
    Browser -->|voice fallback, presigned WebSocket| Transcribe
    API -->|verify identity| Firebase
    API --> DB
    API --> Cache
    API --> S3
    API --> Razorpay
    API -->|dispatch after commit| Lambda
    Lambda --> DB
    Lambda --> AI
    Lambda --> Tavily
    Lambda --> SMTP
```

Four authenticated workspaces plus public token and link workflows: Company and Candidate on `app.vivekium.com`, Provider and Business Development on `admin.vivekium.com` only (W-97). Platform email goes through the Google Workspace SMTP relay, with Amazon SES as failover (register I-60, [EMAIL_DELIVERY.md](EMAIL_DELIVERY.md)). What runs where: [../operations/INFRA_TOPOLOGY.md](../operations/INFRA_TOPOLOGY.md).

## 3. Technology stack

| Layer | Technology |
|---|---|
| Frontend | Next.js 16 App Router, React 18, TypeScript strict, Tailwind CSS 3, shadcn/Radix primitives, Framer Motion, Recharts, Firebase client SDK, Vitest |
| API | Python 3.12, FastAPI, Pydantic v2, Uvicorn, run as a Lambda function behind CloudFront |
| Persistence | SQLAlchemy async, asyncpg, Alembic; Aurora PostgreSQL 17 Serverless v2 in production, PostgreSQL 17 locally, with pgvector (1024-dimension vectors) |
| Background work | `app/workers/dispatch` to five SQS queues consumed by two Lambda worker functions; no container task; no Celery. EventBridge Scheduler for sweeps |
| Cache and state | DynamoDB on demand (`core/kv.py`, table `vivekium-state`): tenant-keyed caches, auth sessions, context tokens, security codes, rate limits, the web-search breaker, proctoring state and run status (rebuild task 3.4). No Redis in production; the readiness route `/health` still pings Redis at its localhost default (audit L3), and local Compose still runs Redis |
| Models | OpenAI `gpt-6.1-terra` (judge and write), `gpt-6-luna` (extract and classify), Voyage `voyage-4` (every embedding) plus a Voyage rerank model; closed mapping, no fallback chain |
| Identity | Firebase Authentication (Google, email and password) plus application-issued JWT sessions |
| Syntax of coding answers | `tree-sitter` with one grammar each for JavaScript, TypeScript, Java, C#, C++ and Go, every version pinned exactly; Python by its own parser |
| Files | Private S3, one object per upload (the sha256 is stored beside it, never the key), SSE-S3 (AES256) |
| Payments | Razorpay Orders (C-11 plans); subscription webhooks for the retired monthly plans; webhooks deduplicated |
| Email | Google Workspace SMTP relay, Amazon SES failover; company mailboxes by Gmail API and Microsoft Graph; see section 14 |
| Speech | The browser's own speech service (Google Chrome, or Safari on a Mac); the server receives text only (owner 2027-01-01, built, not yet released). The relay and Transcribe routes in the diagram serve pages opened before that release and go in release 2 ([../operations/VOICE_RELEASE_2_REMOVAL.md](../operations/VOICE_RELEASE_2_REMOVAL.md)) |
| Web research | Tavily |
| Containers and IaC | Docker, Docker Compose for local, Terraform in `infra/`, GitHub Actions |

## 4. Repository structure

```text
Vivekium/
├── backend/            FastAPI app (app/api, core, models, schemas, services, prompts, workers, evaluation, scripts), alembic/versions, tests, harness/
├── frontend/           Next.js app (app/ route groups, components, lib, public)
├── infra/              Terraform: bootstrap/, modules/, production/ (the live composition); local Compose
├── scripts/            test, harness, build, deploy and hygiene scripts
└── docs/               all documentation (index: docs/README.md)
```

Notable `backend/app/services/` packages: `hiring/` (Sutra, gates, runbook_data), `yukti/`, `miti/`, `siddhi/`, `assessment_pipeline/`, `vhint/`, `assessment_conversation/` (the AI interview, the only assessment engine since W-106), `assessment_formats/`, `proctoring/`, `evidence/`, `rag/`, `tools/`, `agents/`, `projects/`, `leadership/`, `safety/`. Single-file services include `skills.py`, `assessment_contract.py`, `hiring_pipeline.py`, `credits.py`, `monthly_plans.py`, `email_outbox.py`. The resilience harness lives in `backend/harness/` and is never imported by `backend/app/`.

## 5. Architectural principles

1. **Domain services behind thin routes.** Routes validate access and transport; services own lifecycle and rules.
2. **Explicit workflow state.** Jobs, applications, invitations, assessments, pipeline moves, billing events and verifications store durable state; retries never rely on in-memory progress.
3. **Tenant isolation in depth.** Application filtering is reinforced by PostgreSQL row-level security; provider and BD bypass is explicit and audited; every cache key contains the tenant id.
4. **Capability-based authorization.** Role defaults plus per-user overlay; business routes call `require_capability`, never a role-name branch.
5. **Internal numbers, qualitative output.** Numeric values exist for computation; `services/rating.py` is the only place they become one of four words, at the serializer. No number reaches a client.
6. **Idempotent external effects.** Ledger writes, webhooks, tasks and emails use stable keys or state guards.
7. **The database is authoritative (AD-1).** An A2A artifact is a typed hand-off built from committed rows, never a store ([../spec/ARCHITECTURE.md](../spec/ARCHITECTURE.md)).
8. **A degradation is recorded, never silent.** No substitute scores; no template presented as generation.

## 6. Data architecture

Migrations: one linear chain (`backend/alembic/versions/`; the paper, project, cycle and report 4.0 tables are `0165` to `0168`); additive and guarded; run as a one-off job before traffic moves, never from every replica.

- **Identity and tenancy:** users and Firebase mapping, tenants (`tenants.status`: onboarding, active, prospect, archived), company profiles and departments, roles, capabilities and per-user overrides, staff invitations, sessions on the short-lived store (`core/kv.py`), append-only `audit_log`.
- **Job setup and contract:** `jobs`, `job_competencies` (the Skills store: bucket, priority, hidden evidence line, `authored_by`), `job_skill_snapshots` (insert-only contract), `job_leadership_contexts`, `job_assignments`, `job_evaluation_cycles` (insert-only: what a matching run was measured against), `leadership_profiles` (insert-only versions of each leader's three fields).
- **Candidates and applications:** candidates, reusable profile form, resumes, `job_candidate_links` (source, validation fields, pipeline status mirror, Yukti columns), `pipeline_status` history, interview rounds, team reviews, `candidate_updates`, conversations and messages, `candidate_projects` (the derived record only).
- **Assessment:** `assessment_conversations` (the invitation, the interview's clock and state, and its slot plan in `composition_json`), `candidate_questions` (one main question each), `assessment_messages` (the chat, with the guardrail label on each answer), `assessment_answers`, `assessment_pauses`, `video_recordings` (videos stored before W-106 only), `assessment_cases`, `question_bank_items` and `voice_answers` (written only before W-106, kept until the owner approves a drop), proctoring sessions and events, the evidence ledger (`evidence_items`, claims and links), `evaluations`, `functional_skills_reports` and `report_dimensions` (insert-only), `vhint_analyses` (insert-only) with `job_vhint_settings` and the decision log, review dispositions, `context_chunks` (retrieval index with provenance).
- **Verification:** `candidate_employments` (immutable once finalized), `bgv_inquiries`, `bgv_verifications`, `bgv_contact_corrections`, consent catalogue and events.
- **Commercial:** `credit_ledger` and lots, `credit_purchases`, `billing_transactions`, `monthly_gateway_plans`, subscription columns on `tenants`, reconciliation markers.
- **Business development:** `bd_leads` (six milestones), AI Reach runs and results, lead-to-tenant linkage.
- **Kept as history, read by no live path:** `job_leader_invites`, `job_leader_inputs`, `job_role_briefs` and `leadership_department_expectations` (they may hold a customer's words; [../history/removal-job-leaders-2026-12-20.md](../history/removal-job-leaders-2026-12-20.md)), `job_swot_intakes` and `job_swot_analyses` (the Job SWOT, removed 2026-12-21; [../history/removal-swot-2026-12-21.md](../history/removal-swot-2026-12-21.md)), `agent_learnings`, `agent_actions`, `agent_execution_traces`, `portable_evidence_items`, `jobs.level` and the seven-stage `job_competencies` columns. See [../operations/LEGACY_TABLES.md](../operations/LEGACY_TABLES.md).

## 7. Authentication and sessions

The browser signs in with Firebase (Google, or email and password) and sends the ID token to `/api/v1/auth/firebase/session`. No challenge is drawn and no proof is checked (A-24). The field `captcha_purpose` is only the portal filter (candidate, org, staff). The login page offers Company and Candidate only. Staff sign in on `admin.vivekium.com` alone, which admits the Provider and business development accounts and no other; the API refuses staff sign-in on every other host and company or candidate sign-in there (W-97, [sign-in-across-hosts.md](sign-in-across-hosts.md)); Google sign-in is offered on the candidate surface only. `captcha_proof` may still be sent by an old client and is not read. The API verifies the token, resolves the account's workspace from its own record (the sign-in form never asks; a chooser appears only when one identity holds several memberships) and issues application sessions with distinct JWT audiences for provider owner, company and candidate; BD sessions use the owner audience with no tenant context. Google never signs in a company role.

Cookies (access, refresh, session hint) are httpOnly, Secure on HTTPS, SameSite=Strict, with no Max-Age, so a session ends with the browser. The access JWT lives 15 minutes; a session record on the short-lived store enforces 30 minutes idle, moved only by real user activity. Refresh rotation is atomic (one compare-and-set); logout or password change revokes the server record; a cookie with no session id is refused. Firebase identity is held only in memory. Password reset and change are server-side behind a security code and a single-use ticket. `tenants` and `users` have forced RLS; login, refresh and workspace resolution use the documented identity-resolution bypass. Candidate identity: one person, one record, resolved by `candidates.user_id`. Rules: [../engineering/security.md](../engineering/security.md).

## 8. Authorization and database isolation

Each request resolves identity, workspace and audience, tenant context, membership, role defaults and individual overrides; the capability set is checked before the operation. A scoped capability is further constrained by `job_assignments` and, for a Functional Head, by department (`services/department_access.py`, `rbac.decide`). RLS policies read session-local variables set by the RLS-aware session. Bypass routes stay narrow, logged and covered by cross-tenant tests; a cross-tenant read is 404. The authority is [../spec/RBAC_SPECIFICATION.md](../spec/RBAC_SPECIFICATION.md); the implemented matrix is [../reference/RBAC.md](../reference/RBAC.md).

## 9. Job setup

Create Job (draft with JD), Sutra drafts Skills, the team edits and saves them, the Final Job Posting is previewed, the job publishes and locks: publication freezes the JD and Skills into an immutable snapshot that every candidate is assessed against, and starts the job's 30 days (no Extend; Hold and Close never stop the count; after them the job is activated as a new job, `services/job_lifecycle.py`). The approval flow and publish rights decided on 2026-10-14 are not built. Normative: [../spec/JOB_SETUP_FLOW.md](../spec/JOB_SETUP_FLOW.md); API: [../reference/JOB_SETUP_API.md](../reference/JOB_SETUP_API.md).

Posting state is derived from publish, end and grace dates (generated columns), archive and closure; public lookup returns nothing after the window; application editing honours the five-day grace. Closing a job withholds then purges its assessment data after 30 days.

**Readiness and cycles (W-92).** `services/evaluation_readiness.py` is the one check before AI Matching: company, people, leadership, hiring team, job, Skills and report inputs. It reads the tables every time and answers 409 with the list when something is missing. An automatic run waits quietly and starts when the last input is saved. `services/evaluation_cycles.py` freezes one insert-only, numbered cycle for each run. Creating, publishing and applying never wait.

## 10. Candidate intake, files and parsing

An application creates or links the candidate record and snapshots the reusable profile and resume onto the job-candidate link; it writes no assessment. Resumes (PDF and DOCX) are one object per upload in S3, copied to the durable key only if the object is still the one that was checked, served only through authenticated routes, previewed as sanitized HTML. Bulk databank ingestion accepts up to 25 files with per-file results and enters candidates at `sourced`. Resume parsing is dispatched after commit and survives an embedding outage (text committed, vector backfilled). An uploaded PDF or Word file is opened only in a child process without credentials (`services/projects/reading.py`): 20 seconds and 400 MB for one file. A databank batch reads for 75 seconds in all (`DATABANK_SECONDS`, inside the 120 second request); a file not reached is reported as not read yet, with a request to upload it again. A reading that was too slow or stopped is no verdict on the file and is tried again; after six readings of one stored file (`resume_parsing.MAX_READS`, counted in `profiles.intake_scan_json`) the resume is refused with a sentence, matching asks for it no more, and nothing already read is removed. The check of a file on arrival may start three times (`direct_uploads.MAX_CHECKS`). Project Evidence Intelligence turns optional submissions, for every kind of job, into a durable record read back before the originals are deleted ([../spec/PROJECT_EVIDENCE_INTELLIGENCE.md](../spec/PROJECT_EVIDENCE_INTELLIGENCE.md)); uploads are hostile input and never executed.

### Leadership Intelligence (W-54)

Leaders write in one place: `api/leadership.py` and the `/org/leadership` page, where a leader lands at sign-in. Each writes three fields (goals, requirements, the ideal person), with an AI draft that is never saved by itself, as an insert-only version in `leadership_profiles` (`services/leadership/profiles.py`). A company leader (Founder, Chairman, CEO, MD) writes for the whole company, a department head (CFO, CHRO, CTO, CXO, Functional Head) for one department, read from the `users` row and never from the request. A seat's name is `users.role_title` and grants nothing.

The input ranks candidates and shapes assessments, and nothing else. It never creates, drafts or publishes a job and never blocks one (a job with no leadership input behaves as before). `services/skills.py` reads it at Save Skills into `job_leadership_contexts` (hidden assessment context); `leadership/context.refresh` brings that row up to date before each ranking run and at publication; after that the contract carries the frozen copy and a locked contract never moves. Question writing and Yukti read the frozen copy. In scoring it places a score inside the rubric band and never moves the band.

## 11. Resume reading and ranking

Yukti reads each resume against the job's saved Skills on fixed parts, one model call per resume (AI-03: no resume shares a prompt with another applicant's), returning words and verbatim quotes that code verifies against the resume; compensation never reaches the model; a failure is `not_assessed`. A databank discovery run joins consenting candidates and enters them at `sourced`. AI Match is one key derived in SQL (`yukti.ranking.pre_score_sql`): Yukti's reading of the resume alone, never blended with the assessment, read by the Candidates list and the Candidate Dashboard alike (build document 2026-12-27, item 8). Retrieval (pgvector and PostgreSQL full text, fused by rank) selects candidates; it never decides who is read. Normative: [../spec/RETRIEVAL.md](../spec/RETRIEVAL.md). The score has five parts (S-21, 45/15/20/15/5); compensation, notice period and document readiness are shown separately and never scored.

## 12. Assessment architecture

Specified in [../spec/ASSESSMENT_FLOW.md](../spec/ASSESSMENT_FLOW.md); summary of the structure:

- **Invitation.** One writer (`services/assessment_invitations.invite_batch`), no credit question, an email drafted by a worker after commit.
- **Interview.** `services/assessment_conversation`: the slot plan is code (`slots.py`), a function of the locked contract and the job level; projects are read first; about half the questions are written at invite and the rest one ahead (`generation.py`), each checked by `style.py`. One server clock with recorded pauses (`clock.py`), at most one extra turn per main question (`followup.py`), guardrails confirmed by a model, and `restart.py` for an unfinished assessment of an older format.
- **Conversation notes.** A consented session is required ([../spec/PROCTORING.md](../spec/PROCTORING.md)). Facts only: never a warning, an ending or a grade. No camera and no recording. The browser reports, the server decides every threshold, and nothing a scorer reads is imported. Videos stored before W-106 are removed with the job's records.
- **Scoring.** `functional_assessment.run_assessment` orchestrates load, grade, compose and persist in `services/assessment_pipeline`. Miti is the sole authority: each main question is graded with its hidden rubric on the answer and its extra turn; conduct during the interview never changes a grade. One run per application, serialized by a lease; no transaction is held across a model call (REL-D12). Durable stages (Humalligence T2, decided, pending: built behind `DURABLE_SCORING_PIPELINE`, default off): the graded and composed stage is stored (`assessment_pipeline/checkpoints`, table `scoring_checkpoints`, migration 0172) and committed before the writes, so a failure in the writes resumes from it with no new model call; the stage carries a digest of its inputs, is deleted in the report's transaction, and is removed by the job-closure purge. The sweep's re-runs go to the bulk queue ([../spec/BACKGROUND_WORK.md](../spec/BACKGROUND_WORK.md) section 3).
- **Report.** `services/vhint`: a gate waits for the graded report and the proctoring report, code grades, a model writes the prose, code checks it, and one insert-only row is stored. `schemas/vhint_report.py` is the one shape for the screen and the PDF. `services/report_access.sharing` is the one decision for who may view and download the report, its transcript and a stored video.
- **AI feedback (W-41).** A company user holding `give_ai_feedback` (every role that reads the Analysis) sends a verdict in words ("Accurate", "Partly accurate", "Not accurate"), optionally on one part, with an optional note: `POST /api/v2/vhint/links/{id}/feedback` (`api/ai_feedback.py`), stored in `ai_feedback` (tenant RLS, insert-only grant, migration 0150). It never changes the Analysis. The developers read it through `GET /api/v1/admin/ai-feedback` in the owner console, with the Analysis's model and prompt provenance.
- **Agents and gates.** Sutra (Skills), Yukti, the interview writer, Miti, Siddhi; gates G1 (a locked, adequate contract), G2 and G3 (loud, non-blocking). Evaluator isolation is a field set, the aggregator calls no model, citation enforcement has no bypass ([../engineering/ai-runtime.md](../engineering/ai-runtime.md)).

## 13. Hiring pipeline

Server-validated graph with append-only history and a current-state mirror, written only by `hiring_pipeline.apply_transition` (and `start_sourced` for a link created at `sourced`):

```text
sourced -> applied
applied -> assessment_invited | shortlisted
assessment_invited -> assessment_in_progress | assessment_completed   (system only)
assessment_in_progress -> assessment_completed                        (system only)
assessment_completed -> shortlisted
shortlisted -> interview_scheduled | offer_extended
interview_scheduled -> interview_completed
interview_completed -> interview_scheduled | offer_extended
offer_extended -> joined
non-terminal -> hold | rejected
```

The offer gate (a declared employer must be verified by a person before an offer) sits in `apply_transition`; rejection is never blocked. Every transition writes a candidate Update from a fixed catalogue.

Outcome calibration (Humalligence F1, decided, pending: built behind `CALIBRATION_OUTCOME_RECORDS`, default off). With the setting on, a move to shortlisted, interview completed, offer extended, joined or rejected writes one `calibration_records` row (`source = 'outcome'`, migration 0172) in the move's transaction: the outcome, a `signal_kind` (`recruiter_decision` for shortlisted, offered and rejected, a signal and not the truth; `observed_event` for an interview held and a joining) and a `prediction_snapshot` of the words that stood at that moment (the newest V-HINT Analysis's overall, recommendation, joining and stay words, the Yukti grade word, and their model and prompt versions), copied from stored rows and never containing a number. The first record of an outcome is kept. A candidate whose consent closes their result to the company gets no record. Erasing the candidate deletes their rows (cascade from the application); the job-closure purge de-identifies them. Nothing serves these rows, and nothing feeds them back into a prompt.

## 14. Communications and verification

One writer of candidate email (`email_outbox.queue_candidate_email`) stamps the tenant's connected mailbox (W-45; with none, `contact@vivekium.com` under the company name as a recorded fallback), claims the row before sending, and is idempotent per stage. Content is fixed, reviewed templates (`lifecycle_email`, `email_render`), never model-written, and editable where composition is offered. The transport is Amazon SES only; `services/email_sender_resolution` decides the From (security codes `noreply@vivekium.com`, other platform mail `contact@vivekium.com`) and the fallback is recorded on `email_log`.

Background verification: the candidate's employment history is submitted once and immutable; each hiring tenant runs its own verifications; a request carries a reply address; a person marks the result. Inbound reply threading is inert on production: `INBOUND_WEBHOOK_SECRET` and `INBOUND_EMAIL_DOMAIN` are not set (audit M1). Candidate chat is native: written to Postgres, and both chat screens poll the message list every 5 s while their tab is visible (no socket, rebuild task 3.6).

## 15. Billing

The C-11 plans live in `billing_plans` (read-only to the application, seeded by migration `0140_credits_billing_plans`), published by `GET /billing/public/plans` and bought as one Razorpay Order each. An append-only credit ledger in integer sub-units (60 per credit) with idempotency keys, charged 1, 2 or 4 credits by job level when a V-HINT report is ready (reports wait for credits in `report_credit_waits`), lots that carry forward three months and are spent soonest-ending first (the Trial's last one calendar month), GST tax invoices from one renderer ([../spec/BILLING.md](../spec/BILLING.md)). Retired monthly subscriptions still settle their renewals (OPEN T-04). Gates ask `services/entitlements.py`. Demonstration tenants are exempt from refusals, never from records. So is an internal company (`tenants.billing_exemption = 'internal'`, C-12, set only by `scripts/grant_internal_billing_exemption.py` and guarded by a trigger); both answer through the one `credits.is_billing_exempt`, which also lets such a company activate without a purchase. Register C-01 to C-11; code `services/credit_packs.py`, `credits.py`, `monthly_plans.py`.

## 16. Business development

Leads share one model with six milestone timestamps; marking an agreement signed creates a prospect tenant once; un-signing archives it; AI Reach runs in two independent modes and reports `ok`, `unconfigured`, `timeout` or `unavailable` with word confidence.

## 17. AI model router

`services/llm_router.invoke_llm(task_type, ...)` is the only path to a model; `config/llm_providers.py` is data only and maps every task type onto exactly one of two chat models or the embedding model. Guarantees: a per-task timeout and a total wall-clock budget with a predicting deadline; bounded retries with backoff honouring `retry-after`; a circuit breaker keyed by credential fingerprint that trips on the first 401 or 403; native JSON `response_format` with a contract check; a truncated response is a failure retried once at double tokens; two interactive tiers (15s/30s and 25s/50s). Verified limits to remember: `max_tokens` is refused (use `max_completion_tokens`), `temperature` 0 is refused (a seed is sent, best effort), `voyage-context-4` does not exist (`voyage-4` at 1024 dimensions). Re-run `scripts/verify_live.py` after changing the transport, ids or credentials; evidence is in [../verification/VERIFICATION_RESULTS.md](../verification/VERIFICATION_RESULTS.md). Rules: [../engineering/backend.md](../engineering/backend.md).

## 18. API organization

Routes are grouped by domain (authentication, companies and staff, jobs, job setup and assessment under `/api/v2/assessments`, candidates and files, pipeline and emails, billing, provider, BD, public). `api/assessment_reports.py` keeps the `/api/v2/assessments` prefix because issued links are URLs. The running OpenAPI explorer is the executable route contract; the frontend's route version is the guide for new clients.

## 19. Background processing and schedules

Every task is `@task(name, queue, rls)`: one of five SQS queues (waiting-person, scoring, bulk, mail, data-duties) consumed by two worker functions, which run every task (rebuild 3.5; the container task left with the recording, W-106). Requests dispatch with `dispatch_after_commit`. Retries live in `runtime.run_task` only. Sweeps run nightly from EventBridge Scheduler (`infra/modules/schedules`, mirrored in `workers/schedule.py`; a parity test compares them), and work due at a known moment gets a one-time schedule created by the code. Spec: [../spec/BACKGROUND_WORK.md](../spec/BACKGROUND_WORK.md).

## 20. Caching, pagination and performance

Tenant-keyed caches on DynamoDB (tool results, public jobs, dashboards), GZip above about 1 KB, a 25-row candidate page, async database access, materialized dashboard views refreshed about every five minutes, ANN indexes on embeddings. Not every list endpoint paginates identically. Debt: [../decisions/OPEN.md](../decisions/OPEN.md) Q-32.

## 21. Security and privacy

Controls are listed in [../engineering/security.md](../engineering/security.md): Firebase verification, httpOnly cookies and audience separation, capability checks, forced RLS, audited bypass, signed webhooks, tokenized public workflows, authenticated document routes, sanitized DOCX preview, compensation never reaching a model, hostile-input handling, server-side encryption on every write, rate limits, append-only audit. Open: the retrieval injection screen is mandatory and not wired (A-20); malware scanning on upload is not deployed; tested data-subject export workflows do not exist. Production secrets are SecureString parameters under `/vivekium/production/` and developer-local files are never committed or copied into documents.

## 22. Testing and verification

About 480 backend test modules plus Vitest, the agent evaluations, the golden journey, and the resilience harness. How to run and what each rule is pinned by: [../engineering/testing.md](../engineering/testing.md). Gaps: no comprehensive browser end-to-end suite across all four workspaces, no load-test baseline, no chaos tests for the short-lived store or object storage beyond the harness faults, no accessibility audit in CI.

## 23. Storage

Private S3 buckets (`uploads` for application files, `media` for session media, `web_assets` for static web files), SSE-S3 on every write; one object per upload, so erasing one owner never deletes another's file, and a file is copied to its durable key only if it is still the checked object (ETag match); no raw bucket URL or key ever reaches a browser; durable database values are `s3://` references read through authenticated, tenant-scoped, capability-checked routes. Prefixes and lifecycle (resumes and compliance durable; `project-intake/` temporary and HEAD-verified deleted; assessment recordings segmented with a stored purge date; voice answers one day; noncurrent versions expire after 30 days; unclaimed `incoming/` uploads after 2 days): [../operations/INFRA_TOPOLOGY.md](../operations/INFRA_TOPOLOGY.md). Not deployed: malware scanning on upload.

## 24. Deployment

AWS account `646145579297`, `ap-south-1`, one environment composed by `infra/production/`: CloudFront in front of the api and web Lambda functions (function URLs signed by CloudFront), two queue worker functions, a migrate function, a webhooks function, the voice-relay function (the api image, relay routes only, its own narrow role), Aurora PostgreSQL Serverless v2 with IAM sign-in, DynamoDB, S3, SQS, EventBridge Scheduler, SES, CloudWatch alarms and a NAT instance. No load balancer, no standing container, no WAF. Images are built natively for ARM in GitHub Actions and promoted by digest; a release moves the `live` alias after a direct smoke test. Procedures: [../operations/DEPLOY_AWS.md](../operations/DEPLOY_AWS.md), [../operations/INFRA_TOPOLOGY.md](../operations/INFRA_TOPOLOGY.md), [../engineering/infrastructure.md](../engineering/infrastructure.md).

## 25. Known gaps

Everything unresolved or deliberately accepted is in [../decisions/OPEN.md](../decisions/OPEN.md); everything decided and not yet built is in the register's Pending changes.
