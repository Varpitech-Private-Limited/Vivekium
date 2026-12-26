# Cloud workload placement

**Status:** current for what `infra/production/` composes, which is released and live ([INFRA_TOPOLOGY.md](../operations/INFRA_TOPOLOGY.md)); a row that composition does not build is decided, pending (register I-39). **Reviewed:** 2026-11-30 (design, against `backend/app`, `frontend/`, `workers/schedule.py` and vendor documentation); 2026-12-14 (this status line). Direction: [register](../decisions/REGISTER.md) I-30 to I-38: **serverless first, a few on-demand containers, no conventional always-on servers, idle cost as close to zero as possible.** Delivery is [DEVOPS_DELIVERY.md](DEVOPS_DELIVERY.md).

Evidence marks: **M** measured here, **D** vendor documentation, **C** read from code, **E** estimate, **R** recalled price, not re-read. Prices are US East list prices; no Mumbai price was obtained.

## 0. Facts that decide the placement

| Fact | Mark |
|---|---|
| A function runs at most 30 minutes, takes at most 6 MB per request, and has up to 10 GB memory and disk; response streaming to 200 MB | D |
| The default concurrency quota is 1,000; new accounts get less | D |
| A function in a private network reaches the internet only through a NAT device | D |
| The CloudFront origin timeout can be set up to 120 s; API Gateway HTTP APIs stop at 30 s | D |
| A paused Aurora Serverless v2 database resumes in about 15 s, 30 s or more after a day; any open connection or an RDS Proxy stops it pausing; shortest idle window 5 minutes | D |
| Importing the API application took 5.0 to 7.0 s, the worker entry 1.3 to 1.5 s, on a Windows laptop. Linux Lambda start time is unmeasured | M |
| Slowest imports: `voyageai` about 0.96 s (leaves with A-26), FastAPI 0.54 s | M |
| Longest model budgets inside a request: company research 80 s, Save Skills 50 s, job description 50 s | C |
| 33 API route modules; 25 of 56 pages are client pages; one API proxy route; 9 dynamic page paths | C |
| 50 background tasks, none on a container; 21 timed jobs, 3 every 5 minutes | C |

## 1. Group 1: the web front

| Workload | Placement | Why | Start and speed | Scale | Cost and trade-off |
|---|---|---|---|---|---|
| Static files (scripts, styles, images, vision assets no longer needed) | S3 behind CloudFront | Never change per user | Served from the edge | Not a limit | Pay per use |
| Public pages (home, why, report, company, pricing, terms) | Cached at CloudFront, rendered by the web function | Visitors and crawlers must not wake anything | Instant while cached | Edge | Needs cache rules and purge on release |
| Signed-in pages (Next.js) | One function (container image) | Needs `proxy.ts` redirects, response headers and unknown ids, so a pure static export would need a rewrite (C) | Cold start 1 to 3 s (E) | Per request | Static export would be cheaper and have no cold start, at the price of that rewrite |
| API (FastAPI, all routers) | One function (container image, web adapter) | Request work is short and mostly waits on the database or a model | Cold start unmeasured; trim imports first | 1,000 environments per 10 s (D) | Waiting on a model is billed, but is small beside the model price (E). SnapStart bills for Python while idle, so measure before using it; warm up only before announced drives |
| Slow AI requests (job description, company research, Save Skills, business reach, chat turn) | Same API function, answered in the request | Separate drafting functions would make one function wait on another and bill twice | Up to 80 s | Model quota is the limit | Needs the 120 s CloudFront timeout. The two drafting functions are gone |
| Payment and mail webhooks | A small receiver function that checks the signature and queues; no database | Senders give up quickly and a sleeping database takes 15 s (E for each sender's limit) | Under a second (E) | Queue absorbs bursts | One more function; SES events can go to a queue with no function |
| Live recruiter and candidate messages | Socket dropped; both chat screens poll the newest page every 5 s while visible (built, task 3.6) | The socket only notified; the message list was always the truth (C) | Up to 5 s late | Cheap | The alternative, API Gateway WebSocket, keeps instant delivery and adds a connection registry |
| Screen polling | Keep, but stop in hidden tabs: every poller waits on `frontend/lib/visible-poll.ts` (built, task 3.6) | A forgotten tab kept the database awake (C) | none | none | Small frontend change |
| Wake-up on intent | The sign-in and apply pages ping the API | The database resumes while the person types | Hides most of the 15 s | none | A visitor who leaves still costs one wake |

Two things wake the database for nobody today and change: the landing page writes a visit row for every visitor (`api/telemetry.py`, C), moving to logs; public job, employer and price reads get a short edge cache, purged on edit.

## 2. Group 2: data, network and stores

| Workload | Placement | Why | Trade-off |
|---|---|---|---|
| PostgreSQL | Aurora Serverless v2, minimum zero | The product needs row-level security, `pgvector`, triggers and roles. Stopping an ordinary RDS instance is manual, slow and restarts by itself; Aurora DSQL is unsuitable without these features (R, verify) | First visit after idle waits. Compute is about 0.12 USD per capacity unit hour (D, US East): **hours awake drive the bill** |
| Database connections | One per function environment, closed by the server after short idleness; no RDS Proxy | A frozen function holding a connection stops the pause | Reconnect cost on some requests; concurrency caps must stay under the connection limit |
| Redis uses: sessions, security codes, rate limits, warning counter, caches, run status, publish and subscribe (C) | **DynamoDB, on demand** | Needs expiry, atomic counters and conditional writes. Publish and subscribe goes with the socket | Rewrite of about ten modules, including the session scripts; expiry must be checked on read. A: serverless Valkey needs no rewrite but bills about 6 USD a month for ever (D, E) and needs the private network. B: PostgreSQL adds no service, but then abusive traffic wakes the database |
| Outbound network | **A very small NAT instance** | The database stays private and the functions must reach Firebase, Razorpay, Tavily, GitHub and AWS services | **This is the one thing that runs all day.** About 7 USD a month with its address (E) against about 36 for a managed NAT gateway (D). It needs patching and automatic replacement. A public database avoids it and is rejected: candidate data would be exposed. The RDS Data API avoids it and means rewriting all database access |
| Files | S3, browser uploads directly with signed links | 6 MB request limit; video, ZIP and resumes should not pass through code | Upload checks move to after arrival |
| Secrets | Parameter Store for most, Secrets Manager for the database credential | Secrets Manager bills 0.40 USD per secret per month (D) | Parameter Store has no built-in rotation |
| Load balancer, managed NAT, standing containers, provisioned Redis | Removed | Bill when idle | CloudFront and function URLs replace them. Function URLs accept only requests CloudFront signs (origin access control). Signing needs a body hash the browser does not send, so a small edge function adds it; a shared secret header was rejected because its value would sit in Terraform state (I-49) |

## 3. Group 3: background work

All work is queued in SQS and keeps the `background_jobs` ledger as the status of record. Each queue has a dead-letter queue with an alarm and its own concurrency cap, so bulk work cannot use up the model quota a candidate is waiting on. Idle queue polling costs cents to about a dollar a month (E). Built (3.5): two worker functions run one handler, `worker` (120 s) for waiting-person and mail and `worker-long` (900 s) for scoring, bulk and data-duties, one message per invocation. The pinned task-to-queue table is `backend/tests/test_task_registry.py`; it adds `write_interview_question` to waiting-person (W-106, released 2026-12-25; the paper's `review_paper_coding` and the batch `transcribe_voice_answer` go with it).

| Queue | Tasks | Placement | Why |
|---|---|---|---|
| **Waiting person** | `send_security_email`, `process_candidate_project`, `generate_candidate_questions`, `write_interview_question`, `draft_job_skills`, `draft_leadership` | Function | A person watches. A container takes about a minute to start (E). Project parsing ran 13 to 26 s on the old pilot (record of 2026-11-02) |
| **Scoring** | `run_functional_assessment`, `generate_proctoring_report`, `generate_vhint_analysis` | Function, one checkpoint per stage | Mostly waiting on models. Total time is unmeasured; if a stage nears 30 minutes it is split per skill, not moved to a container |
| **Bulk** | `run_matching`, `yukti_score_profile`, `parse_resume`, `index_document`, `parse_bgv_reply` | Functions; `run_matching` fans out one message per batch of resumes, each resume judged in its own model call (decided, pending: today one message runs the whole pool within 900 s) | One run over many resumes at up to 120 s a batch can exceed any single limit |
| **Mail** | `send_email`, `send_lifecycle_email`, `send_application_confirmation`, `send_assessment_invitation`, `send_assessment_reminder`, `notify_candidate_of_message`, `notify_support_message`, `send_bgv_inquiry`, `send_credit_warning_email`, `send_credit_invoice_email` | Function | Short; capped at the mail send rate |
| **Data duties** | `cascade_erasure`, `release_held_assessments`, `bgv_auto_maintenance` and the timed jobs of group 4 | Function | Short, retried |

No workload runs in a container. Video processing was the last one, and it went with the session recording (W-106, released 2026-12-25): no new video is recorded, and the media task and its Terraform module are removed. Spoken answers stream through the `voice-relay` function (the api image, relay routes only), which records nothing.

## 4. Group 4: timed jobs

A 5 or 15 minute job keeps the database awake for ever. The replacement is: queue retries for failures, a one-time schedule at the moment something is due, and one nightly window. One exception: the outbox check runs hourly from 08:00 to 21:00 India time (owner decision W-38, 2026-12-16).

| Today | Jobs | Becomes |
|---|---|---|
| Every 5 min | `sweep_background_jobs` | Queue redrive and dead-letter alarm; an hourly check from 08:00 to 21:00 India time (W-38) |
| Every 5 min | `refresh_dashboard_views` | Nightly. No screen reads `dashboard_job_metrics` (the dashboard reads the live tables), so a refresh queued after every change would serve nobody |
| Every 5 min, 15 min | `probe_code_execution`, `reconcile_coding_submissions` | Deleted (no sandbox, S-20) |
| Every 15 min | `reconcile_job_setup`, `reconcile_queued_emails` | Delayed check queued with the work (needs the queue dispatch of rebuild task 3.5, not built); nightly check |
| Hourly, time-bound | `remind_unsaved_skills`, `reconcile_proctoring_sessions`, `reconcile_interviews`, `release_held_assessments` | One-time schedule at the due moment: draft landed plus the reminder hours, the interview clock; `release_held_assessments` keeps the credit purchase event. Nightly check for all four |
| Hourly, housekeeping | `reconcile_assessment_credits`, `reconcile_project_intake`, `purge_assessment_media`, `purge_closed_job_assessments`, `erase_archived_tenant_objects`, `reconcile_candidate_erasures`, `reconcile_context_index`, `repair_semantic_index`, `purge_proctoring_events` | Nightly |
| Daily | `sweep_consent_lifecycle`, `sweep_bgv_reminders`, `sweep_bgv_runs` (also one-time on days 3, 6, 8 and after a reply), `expire_credit_lots` | Nightly |
| New, Humalligence O2 (built on the branch, not released) | `report_ai_health` | Nightly, read only; logs the `ai.health` lines the alarm watches |
| New, Humalligence O4 (built on the branch, not released) | `check_ai_drift` | Weekly, Sundays 03:00 India time, less often than nightly; does nothing until `AI_DRIFT_CHECK_ENABLED` is set, because each case is a model call |

Trade-off: a silently lost task is found within an hour in working hours and by the next morning otherwise; other sweeps find their work within a day. Dead-letter alarms cover failures within minutes.

## 5. Group 5: media, AI and operations

| Workload | Placement | Why | Start, speed, scale | Cost and trade-off |
|---|---|---|---|---|
| Watching a stored video | Browser from a signed link, for videos stored before W-106 | No server decoding | Plays as it loads | Download traffic only |
| Voice to text | Sarvam AI realtime (`saaras:v4`) through the `voice-relay` function in response streaming mode, with Amazon Transcribe streaming on a URL the API presigns as the fallback (W-106, W-107, released 2026-12-25) | The candidate sees the words while speaking | The relay holds one Sarvam socket per mic session, at most 300 s; Transcribe needs no server work, the API only signs; capped at 25 concurrent streams by the account quota ([../operations/TRANSCRIBE_STREAMING.md](../operations/TRANSCRIBE_STREAMING.md)) | No audio stored, no job, no bucket |
| Project parsing (ZIP, GitHub) | Own function, more disk and memory, least permissions | Candidate waits at upload (S-30); each run is isolated, which suits untrusted files | Cold start seconds (E); 100 MB projects fit | Large repositories need strict size caps |
| Resume reading, report PDF | Bulk queue; PDF inside the API | Short | Fine | none |
| Models and embeddings | OpenAI and Voyage API calls from the functions above (A-32) | Not a compute workload | Rate limits are the limit | New database starts empty, so nothing is re-embedded at launch |
| Reranking (A-32) | Voyage rerank model over its API; nothing to host | Called only from scoring and question writing (C), never while a candidate waits for a reply | Network call; no cold start | Not chosen: own function with a small open-source model. Data leaves India in either case (V-44) |
| Database migrations | Function run by the release pipeline | Short on a young database | Seconds | Container only if one ever nears 30 minutes |
| Rare bulk jobs (full re-embed, repair) | `worker-long`, split into messages that each fit 900 s | Long and rare | Minutes | Pay only when run; a container only if one message ever cannot fit |

### Video processing

No new assessment records video (W-106, released 2026-12-25), so there is nothing to re-encode; the measurement that weighed the re-encode is in `git show 68409fc3:docs/architecture/CLOUD_WORKLOADS.md`. Videos stored before W-106 are only watched and downloaded.

## 6. Removed workloads

The speaker analysis service (P-32); the code sandbox and its tasks (S-20; deleted 2026-12-23, never enabled in production, [record](../history/removal-code-sandbox-2026-12-23.md)); with W-106 (released 2026-12-25): `transcribe_voice_answer` and the voice working bucket grants, `review_paper_coding`, the video upload and `process_assessment_video` with its container; demo mode (I-36); OpenAI and Voyage (A-26).

## 7. Latency a person will feel

| Situation | Expected |
|---|---|
| Public page, cached | Instant, even with everything asleep |
| Signed-in action, system warm | Under a second, plus model time (E) |
| First action after minutes idle | Function cold starts: a few seconds (E) |
| First action after the database paused | About 15 s more, 30 s or more after a day (D) |

## 8. Cost shape

- **All day, even idle:** the NAT instance and its address, database storage, files, images, DNS, a few secrets, logs, queue polling.
- **Only when used:** function time, database compute, model calls, transcription, containers, data transfer.
- **Largest levers:** hours the database is awake, then model tokens.

## 9. Before building: requests and checks

Raise Lambda concurrency and the OpenAI and Voyage rate limits; leave the SES sandbox (200 messages a day until approved, D); measure function cold start in Mumbai; load-test 100 concurrent users and 25 concurrent assessments (an engineering assumption); confirm Mumbai prices.

## 10. Choices approved by the owner

| # | Choice | Ruling |
|---|---|---|
| D1 | Web front as in group 1, WebSocket replaced by polling | Approved |
| D2 | One small always-on NAT instance, the single exception to "nothing always on" | Approved |
| D3 | DynamoDB instead of Redis | Approved |
| D4 | Five queues; no container since the video left (W-106) | Approved |
| D5 | Nightly window and one-time schedules instead of frequent sweeps | Approved |
| D6 | Video: measure first, then keep or drop the re-encode | Approved |
| D7 | Reranker: own function, not the Tokyo service | Approved |
