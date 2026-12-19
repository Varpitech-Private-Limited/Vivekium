# Vivekium

Multi-tenant recruitment and hiring-intelligence platform for Varpitech Private Limited. Candidates apply, are ranked against the role, sit one proctored, server-timed AI assessment, and come out the other side as a **V-HINT Analysis** a recruiter can act on, graded in words and never in numbers.

Next.js 16 frontend, FastAPI backend, Firebase identity, PostgreSQL with pgvector under row-level security, AWS Lambda and on-demand Fargate for every slow path, fully containerised, deployed to AWS.

| | |
|---|---|
| **All documentation** | [docs/README.md](docs/README.md), the index |
| What the product does | [docs/product/PRD.md](docs/product/PRD.md) |
| How it is built | [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) |
| Rules a change must not break (humans and agents) | [CLAUDE.md](CLAUDE.md), [AGENTS.md](AGENTS.md), [docs/engineering/](docs/engineering/) |
| Decisions, owed changes, open questions | [docs/decisions/](docs/decisions/) |
| Run it, test it | [CONTRIBUTING.md](CONTRIBUTING.md) |
| Deploy it | [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) |
| Design system | [DESIGN.md](DESIGN.md), [PRODUCT.md](PRODUCT.md) |

---

## What it does

**Four portals, one platform.** The Provider Portal (`/admin`) is the Vivekium owner console. The Company Workspace (`/org`) is where a customer runs its hiring. The Candidate Portal (`/portal`) is where applicants live. The Business Development Portal (`/bd`) is where the Vivekium sales team works leads.

**The hiring flow.** A customer completes its Company Profile and saves a job as a draft with one Markdown JD. Sutra drafts the job's **Skills** (Must-have, Nice-to-have, Behavioural, at most five each) from the JD; the team edits and saves them; the Final Job Posting is previewed and the job is published. The first genuine application freezes the JD and Skills into the snapshot every candidate is assessed against. The job SWOT is internal hiring intelligence. Yukti reads each resume against the saved Skills and ranks every applicant; the recruiter selects who is invited to the assessment. (An HR approval step before publish is decided and not yet built: [docs/decisions/REGISTER.md](docs/decisions/REGISTER.md).)

**The assessment.** One proctored conversation per candidate: one question per skill (never fewer than the grade's floor), mostly prose, with multiple choice, fill-in-the-blank and, for coding roles, a code question. The server keeps the time, every item is asked in a fixed order, a spoken answer is transcribed and kept as text only. Miti grades every skill from the answers and is the sole grading authority.

**The output.** A V-HINT Analysis (*Evidence-Based Role Intelligence & Suitability Mapping*) with a fixed section order, number-free charts (the kite chart, meters and tiles), and a citation chokepoint that withholds an uncited statement and routes the report to a person. It is insert-only in the database. Grades are words only (decided, pending build, V-17 and V-18): the overall phrase is Highly Matching, Matching, Partly Matching or Not Matching, and each parameter is Very High, High, Medium or Low. No number reaches a client, with no exception.

**Project Evidence Intelligence.** Candidates may submit projects (files or a public repository). The platform derives structured evidence and deletes the originals.

---

## Architecture

| Layer | Technology |
|---|---|
| Frontend | Next.js 16, React 18, TypeScript, Tailwind, shadcn/ui |
| Backend | FastAPI, Python 3.12, Pydantic v2, async SQLAlchemy |
| Database | PostgreSQL with pgvector (Aurora Serverless v2 in production, version 17 everywhere), row-level security per tenant |
| Shared state | DynamoDB (`core/kv.py`): rate limiting, auth sessions, the proctoring counter, background run status, caches |
| AI | One vendor, three endpoints: `gpt-6.1-terra` (judge and write), `gpt-6-luna` (extract and classify), `voyage-4` (embeddings), routed through `services/llm_router` with per-task timeouts, budgets and a circuit breaker |
| Auth | Firebase Authentication (Google or email and password) plus session cookies backed by a server-side session record |
| Payments | Razorpay Orders for the plans; the price list comes from the billing API |
| Email | Google Workspace SMTP relay with Amazon SES as failover, company mailboxes by OAuth (`noreply@vivekium.com` for security codes, `contact@vivekium.com` for other platform mail and as the recorded fallback) |
| Object storage | Private S3 buckets, content-addressed, served through authenticated routes |
| Deployment | AWS in Mumbai: CloudFront, Lambda, one on-demand Fargate task, Aurora PostgreSQL, DynamoDB, SQS, S3, ECR; Terraform in [infra/production/](infra/production/) |

One Python image runs the api, worker, worker-long, migrate and webhooks functions and the on-demand media task; one Node image runs the web function. Background work is dispatched to SQS, never Celery. The frontend proxies `/api/*` to the backend through a same-origin route handler, which keeps auth cookies `SameSite=Strict`.

Two rules shape most of the code. **Every tenant-scoped query goes through the RLS-aware session**, because the Postgres policy is the boundary. **Permissions are data, never a role branch**: `require_capability(...)`.

---

## Local development

```bash
cp .env.example .env
docker compose -f infra/docker-compose.yml up --build
docker compose -f infra/docker-compose.yml exec backend alembic upgrade head
```

Frontend on http://localhost:3000, API docs on http://localhost:8000/docs. Detail, including the Firebase web config and seeded accounts: [CONTRIBUTING.md](CONTRIBUTING.md).

## Tests

```bash
./scripts/test.sh                        # backend, needs Docker and `python` on PATH
cd frontend && npx vitest run            # frontend unit tests
cd frontend && npx tsc --noEmit && npm run lint
```

The script brings up `docker-compose.test.yml` (Postgres, Redis and MinIO on non-default ports), recreates the database, flushes the cache, migrates, and runs pytest. The suite runs with no model credentials set, deliberately. Every skip is declared in [docs/operations/SKIPS.md](docs/operations/SKIPS.md) and enforced by a test.

## Deployment

One environment, production, in AWS account `646145579297`, `ap-south-1`, composed by `infra/production/`. A merge to `main` runs `.github/workflows/release.yml`: build once, plan, snapshot, migrate, smoke test, move `live`, and undo by itself if the site test fails. No standing server, no load balancer. How to release and roll back: [docs/operations/DEPLOY_AWS.md](docs/operations/DEPLOY_AWS.md); what runs where: [docs/operations/INFRA_TOPOLOGY.md](docs/operations/INFRA_TOPOLOGY.md).

## Security

- **Secrets** are SecureString parameters under `/vivekium/production/`, read at cold start, never baked into an image and never committed. The database is reached with IAM sign-in, not a password.
- **Tenant isolation** is a Postgres row-level-security policy on every tenant-scoped table.
- **Credentials** are Firebase's; the application stores no password. Company registration, password reset and change use a server-side security code. No CAPTCHA challenge is drawn and no proof is checked (A-24).
- **Candidate uploads are untrusted input.** Resumes and projects are validated and never executed; archives are inspected before extraction.
- **No number reaches a client.** Scores exist internally and become words server-side.
