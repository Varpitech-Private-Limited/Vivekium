# Record: rebuild phase 3, the application on functions (2026-12-03 to 2026-12-11)

Provenance only, never instructions. Released ([../../ARCHITECTURE.md](../../ARCHITECTURE.md)).

**What it was.** Eleven tasks that moved an always-on application to functions: two images (3.1), settings from Parameter Store (3.2), one database connection per function with IAM sign-in (3.3), DynamoDB instead of Redis (3.4), five queues instead of Lambda and container routes (3.5), polling instead of the WebSocket (3.6), uploads straight to storage (3.7), nightly and one-time schedules (3.8), migrations as a release step (3.9), the webhook receiver (3.10) and waking the database on intent (3.11). Code comments and the register cite these task numbers.

**What it replaced.** Redis in 11 modules, the `Route.LAMBDA` and `Route.ECS` task routes, 21 EventBridge `rate()` rules, one WebSocket, and file uploads through the API.

**What replaced it.** [../../architecture/CLOUD_WORKLOADS.md](../../architecture/CLOUD_WORKLOADS.md), [../../spec/BACKGROUND_WORK.md](../../spec/BACKGROUND_WORK.md), [../../operations/INFRA_TOPOLOGY.md](../../operations/INFRA_TOPOLOGY.md); the reason for each choice is a comment at its code.

**Full text.** `git show 6c681b6f:docs/history/rebuild/phase-3.md`
