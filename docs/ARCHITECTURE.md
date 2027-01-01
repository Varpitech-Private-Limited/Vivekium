# Architecture

**Status:** current. **Reviewed:** 2026-12-23. **Updated:** 2026-12-25 (the voice relay; the media task removed). One page; the detail is in [architecture/ESD.md](architecture/ESD.md) and what runs where is in [operations/INFRA_TOPOLOGY.md](operations/INFRA_TOPOLOGY.md).

## Parts

| Part | Where in the code | Where it runs |
|---|---|---|
| Public site (`vivekium.com`) | `frontend/app/(public)/`, `frontend/components/landing/` | `web` Lambda behind CloudFront |
| Company Workspace (`/org`) and Candidate portal (`/portal`) on `app.vivekium.com` | `frontend/app/(org)`, `(candidate)` | the same `web` function |
| Provider portal (`/admin`) and BD portal (`/bd`) on `admin.vivekium.com` only | `frontend/app/(super-admin)`, `(bd)` | the same `web` function |
| Demo (`demo.vivekium.com`): the company and candidate workspaces on sample data, answered in the browser | `frontend/lib/demo-backend/`, `frontend/lib/demo-sim/` | the same `web` function; no API |
| API | `backend/app/api/`, rules in `backend/app/services/` | `api` Lambda, reached through `/api/*` |
| Voice relay (pages opened before the browser made the text; [release 2 deletes it](operations/VOICE_RELEASE_2_REMOVAL.md)) | `backend/app/api/voice_relay.py`, `backend/app/services/voice_relay.py` | `voice-relay` Lambda, the api image serving only `/api/voice-relay/*` (`VOICE_RELAY_ONLY`) |
| Background work | `backend/app/workers/` | SQS to the `worker` and `worker-long` Lambdas; nothing runs in a container |
| Data | `backend/app/models/`, `backend/alembic/` | Aurora PostgreSQL 17 with pgvector; DynamoDB for short-lived state; private S3 for files |
| Infrastructure | `infra/production/`, `infra/modules/` | AWS `ap-south-1` |

## Rules that shape the code

1. Every tenant query goes through the session that carries row-level security. The database policy is the boundary.
2. Permissions are data: `require_capability(...)` on every endpoint, denied by default. Roles and who manages whom: [spec/RBAC_SPECIFICATION.md](spec/RBAC_SPECIFICATION.md).
3. Slow work is dispatched after the commit, never run inside a request.
4. No score reaches a client. The server turns grades into words.
5. A candidate is assessed against the contract frozen for the job, never against rows that can still change.
