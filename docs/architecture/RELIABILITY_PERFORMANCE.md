# Reliability and performance

**Status:** decided, pending (register I-40, approved 2026-11-30). **Reviewed:** 2026-11-30 (read against `core/config.py`, `services/llm_router.py`, `services/coalescing.py` and vendor documentation). Nothing here is built or load tested. Placement is [CLOUD_WORKLOADS.md](CLOUD_WORKLOADS.md).

## 1. Requirement

The product must not crash, and must not be unreasonably slow while its services are awake and traffic is good. A slow first visit after long idleness is accepted (I-31). No design promises zero failure: the aim is tested limits, a clear refusal under overload, no lost work and quick recovery.

## 2. Targets (engineering figures, tuned by testing)

| Measure | Target while awake |
|---|---|
| Ordinary signed-in request, without a model call | 95 in 100 under 1 second |
| Next assessment question | 95 in 100 within 5 seconds |
| Server errors under the planned load | Under 1 in 100 |
| Answers, submissions, uploads, payment events | None lost |
| Planned load | 100 people using the product, 25 of them assessing |
| Surge test | Three times that load: slower or politely refused, never corrupted |

## 3. Ways today's code would fail on the new architecture

Each is fixed before launch.

| Risk | Today | Fix |
|---|---|---|
| Database connections run out | Pool of 12 plus 3 overflow per process (`db_pool_size`, `db_max_overflow`). 100 function environments could ask for 1,500 | At most two connections per api environment (REL-D05; the second only when a request opens a side session), a concurrency cap per function, the total held under the database limit and checked by a test |
| Safety state held in memory | The model circuit breaker (`llm_router._breakers`) and request coalescing (`coalescing._inflight`) live in one process | Shared breaker state in DynamoDB; queue concurrency caps protect the model quota |
| Requests over 6 MB | Video parts up to 16 MB and project files up to 100 MB pass through the API | Direct uploads to S3; large downloads by signed link |
| New account limits | Few concurrent functions, 25 speech streams, sandboxed mail, model quotas | Raise all before launch; alarms near each limit |
| Slow routes | Company research may take 80 seconds | Edge timeout of 120 seconds; anything that can exceed it is queued |
| Payment event while the database wakes | The webhook writes to the database | Receive, check the signature, queue, answer |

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
