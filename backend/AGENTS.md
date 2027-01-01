# backend/AGENTS.md

Scope: `backend/` (FastAPI, SQLAlchemy async, Alembic, tests, harness). Root [AGENTS.md](../AGENTS.md) applies first; this adds the domain pointers.

- Rules: [backend](../docs/engineering/backend.md), [database](../docs/engineering/database.md), [security](../docs/engineering/security.md), [AI runtime](../docs/engineering/ai-runtime.md), [testing](../docs/engineering/testing.md).
- Run: `./scripts/test.sh` from the repository root (Docker; fresh database). One module while developing. Never two suites on one database.
- Never edit an applied migration; the head is in [database](../docs/engineering/database.md).
- `backend/harness/` is never imported by `backend/app/`.
- Decided but unbuilt work is in the Pending changes table of the [decisions register](../docs/decisions/REGISTER.md). Do not describe it as working.
