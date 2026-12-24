# Reliability and performance

**Status:** decided, pending (register I-40, approved 2026-11-30), partly built; section 7 says which parts and what has been measured. **Reviewed:** 2026-12-22 (read against `infra/modules/functions`, `infra/modules/edge`, `services/llm_router.py`, `services/direct_uploads.py`, `workers/entrypoints/webhooks.py`). No target in section 2 has been load tested. Placement is [CLOUD_WORKLOADS.md](CLOUD_WORKLOADS.md).

## 1. Requirement

The product must not crash, and must not be unreasonably slow while its services are awake and traffic is good. A slow first visit after long idleness is accepted (I-31). No design promises zero failure: the aim is tested limits, a clear refusal under overload, no lost work and quick recovery.

## 2. Targets (engineering figures, tuned by testing)

| Measure | Target while awake |
|---|---|
| Ordinary signed-in request, without a model call | 95 in 100 under 1 second |
| Next assessment question | 95 in 100 within 5 seconds (questions are written one ahead; a wait for one is a generation pause that the clock does not count, W-106) |
| Server errors under the planned load | Under 1 in 100 |
| Answers, submissions, uploads, payment events | None lost |
| Planned load | 100 people using the product, 25 of them assessing |
| Surge test | Three times that load: slower or politely refused, never corrupted |

## 3. Ways the code could fail on the serverless architecture

| Risk | Before the rebuild | Fix, and whether it is built (2026-12-22) |
|---|---|---|
| Database connections run out | Pool of 12 plus 3 overflow per process (`db_pool_size`, `db_max_overflow`). 100 function environments could ask for 1,500 | At most two connections per api environment (REL-D05; the second only when a request opens a side session), a concurrency cap per function, the total held under the database limit and checked by a test. **Built:** `DB_POOL_SIZE=2`, `DB_MAX_OVERFLOW=0` on every function, reserved concurrency on the api |
| Safety state held in memory | The model circuit breaker (`llm_router._breakers`) and request coalescing (`coalescing._inflight`) live in one process | Shared breaker state in DynamoDB; queue concurrency caps protect the model quota. **Not built:** the breaker is still per process (`llm_router._breakers`); the queue caps are |
| Requests over 6 MB | Video parts up to 16 MB and project files up to 100 MB pass through the API | Direct uploads to S3; large downloads by signed link. **Built** (`services/direct_uploads`) |
| New account limits | Few concurrent functions, sandboxed mail, model quotas | Raise all before launch; alarms near each limit |
| Slow routes | Company research may take 80 seconds | Edge timeout of 120 seconds; anything that can exceed it is queued. **Built** (`origin_read_timeout`) |
| Payment event while the database wakes | The webhook writes to the database | Receive, check the signature, queue, answer. **Built** (`workers/entrypoints/webhooks.py`) |

## 4. Protections

| Failure | Protection |
|---|---|
| Traffic spike | Edge cache for public content; functions add capacity; a reserved share for the API so background work cannot take it all |
| Overload | Refuse with "try again" and a wait time; the browser retries safe reads only |
| Slow or throttling model | Time limits, bounded retries with random delay, waiting candidates served first, a recorded "not assessed" and never an invented result |
| Repeated or half-finished work | A unique key on every money and job write; dead-letter queues with alarms |
| Database waking or scaling | Connection retry for at least 30 seconds; sign-in and apply pages wake it early; minimum capacity raised during an announced drive |
| Function cold starts | Smaller imports, more memory, instances prepared around announced drives |
| Bad release | Tested before traffic; one step back |

## 5. Accepted single points of failure

The owner decided on 2026-11-30 against a second network box and a second database (I-40), to keep cost low.

| Part | If it fails | What limits the damage |
|---|---|---|
| The one network box | Sign-in, payments, model calls and GitHub reads stop until it is replaced; a few minutes (estimate) | Health alarm and automatic replacement; storage and queue traffic uses free private endpoints and keeps working |
| The one database instance | The product is down until it is recovered; can take many minutes (estimate) | Automated backups, point-in-time restore, deletion protection, a rehearsed restore |

## 6. How it is proved

| Test | When |
|---|---|
| Load: browsing, a sign-in rush, 25 assessments, a bulk resume upload during assessments | Rehearsal copy, before launch and before large changes |
| Surge at three times the load | Same |
| Start from fully asleep | Same |
| Faults: throttled model, stopped network box, database restart, full queue | Before launch, then on a schedule |
| Budgets in every pull request: database queries per route (the existing query counter), page script size | Every change |
| Restore from backup | Before launch, then on a schedule |

A release that misses a target in rehearsal does not ship. In production the same measures raise alarms. The model vendor is watched through the router's own log lines (`llm_router.breaker_open`, `llm_router.degraded`), one alarm to the alerts topic (`infra/modules/observability/model_vendor.tf`, DOC-08); there is no vendor-side metric to read.

## 7. What exists to measure it, and what was measured (2026-12-22)

| Tool | Proves | Where it runs |
|---|---|---|
| `core/instrumentation` | `Server-Timing` and `X-Query-Count` per request; off unless `EXPOSE_REQUEST_DIAGNOSTICS` | local, never production |
| `python -m harness.bench` | Query count at a small and a large synthetic company for 27 reads (exit 1 when one grows), and warm p50, p95 and p99 of each on this machine | local test stack only; it refuses any other database |
| `tests/test_query_growth.py` | Statement counts of the team, approver, approval, team-change and restore paths do not grow with the data | every CI run |
| `tests/test_commit_before_response.py` | A request's writes are committed when its response starts, on every route | every CI run |
| `app/scripts/check_query_budget.py` | The same growth question against a running service and its own rows | manual |

Local measurements, with the commands and the numbers: [../verification/OPTIMISATION_2026-12-22.md](../verification/OPTIMISATION_2026-12-22.md). They compare code before and after on one machine; they are not the production figures section 2 asks for, and they do not include a cold start.

**Not measured:** the section 2 targets under the planned load, the surge, a start from fully asleep, and the fault tests of section 6. They need the rehearsal copy, which is infrastructure work outside a code change.
