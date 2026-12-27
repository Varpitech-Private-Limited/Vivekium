"""FastAPI application entrypoint.

Routers live one-module-per-PRD-section under app/api (claude.md §2):
auth, admin (super-admin console), companies, jobs, candidates, matching,
verification, dashboard, portal (candidate portal).
"""
from contextlib import asynccontextmanager

import structlog
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from app.api import ai_feedback
from app.api import assessment_extra_time
from app.api import health as health_api
from app.api import leadership as leadership_api
from app.api import (
    bgv,
    cal_events,
    assessment_conversation,
    assessment_reports,
    assessment_voice,
    admin,
    auth,
    bd,
    billing,
    candidates,
    companies,
    company_onboarding,
    conversations,
    dashboard,
    mailboxes,
    emails,
    employer_pages,
    intelligence,
    job_access,
    job_setup,
    job_status,
    jobs,
    matching,
    pipeline,
    portal,
    proctoring,
    provider,
    report_access,
    search,
    ses_events,
    support,
    telemetry,
    uploads,
    vhint,
    videos,
    voice_relay,
)
from app.core.config import get_settings
from app.core.logging import RequestIdMiddleware, configure_logging
from app.core.origin_check import OriginCheckMiddleware
from app.services.bgv_workflow import BGVIncomplete
from app.services.observability import trace

# Before anything logs. structlog was previously running unconfigured, beside
# the stdlib rather than through it; `configure_logging` is the one place that
# is settled. See app/core/logging.py.
configure_logging()

log = structlog.get_logger()


@asynccontextmanager
async def lifespan(app: FastAPI):
    log.info("startup", environment=get_settings().environment)
    # Warm the engine + session factory once at boot rather than on the first
    # request, so the very first page load does not pay for pool construction.
    from app.core.db import get_session_factory

    get_session_factory()
    yield
    # Close the cache's connection pool BEFORE disposing the engine, so the
    # loop is torn down with nothing still awaiting a socket on it. On Windows
    # an open one is fatal: `ProactorEventLoop.close()` waits on outstanding
    # overlapped I/O, which hung `TestClient.__exit__` and the whole suite. It is a
    # module-level client now that `tenant_cache` delegates to it, so the RBAC
    # read on the last request before a deploy leaves a live socket on this
    # loop. Closed BEFORE the engine for the same ordering reason, and the
    # close itself is guarded inside `cache.close`.
    from app.core import cache

    await cache.close()
    from app.core.db import get_engine
    await get_engine().dispose()


# THE INTERACTIVE DOCS ARE OFF ON ANY DEPLOYMENT A BROWSER CAN REACH.
#
# `/docs`, `/redoc` and `/openapi.json` were served unconditionally, so the full
# API surface of a multi-tenant hiring platform, every route, every schema and
# every field name, was published to anyone who typed the URL. That is not a
# vulnerability by itself, since each route still authorizes, but it hands an
# attacker the map for free and it is a one-line thing to stop.
#
# GATED ON `serves_over_https`, NOT ON `is_production`, AND THAT DISTINCTION IS
# THE WHOLE POINT. `is_production` was `environment == "production"` until A-22, and the
# old pilot deployment that served real users set `ENVIRONMENT=pilot`. Gating on
# `is_production` would therefore have left the docs exposed on the live site
# while reading, in the diff, as though it had closed them.
#
# This repository has already been bitten by exactly that: `serves_over_https`
# exists because the auth cookie's `Secure` flag was tied to `is_production`,
# so pilot and staging issued cookies without it over genuine HTTPS origins.
# The property means "a browser reaches this deployment over TLS", which is the
# same question being asked here, so the two now agree by construction rather
# than by somebody remembering.
_settings = get_settings()
_docs_enabled = not _settings.serves_over_https

app = FastAPI(
    title="Vivekium API",
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/docs" if _docs_enabled else None,
    redoc_url="/redoc" if _docs_enabled else None,
    # `/openapi.json` DELIBERATELY STAYS OPEN: the schema names routes, and every
    # one of them still authorizes, whereas `/docs` additionally hands over a
    # point-and-click client for them.
)

# ── Middleware ───────────────────────────────────────────────────────────────
# Starlette wraps in reverse order of registration: the LAST one added is the
# outermost. Registration order below is therefore the Origin check (innermost),
# then CORS, then GZip, then the perf timer, then the request id (outermost).
#
# The request id goes on LAST, and that placement is the point: it binds the
# contextvar before anything downstream can log, so a line written by the perf
# timer, by CORS, or by a handler all carry the same id. The perf timer is
# consequently no longer the outermost middleware; what it stops measuring is
# one dict copy and a uuid4, which is not the latency anybody is chasing.

# CSRF defence for the cookies shared by every *.vivekium.com host (V-51).
app.add_middleware(OriginCheckMiddleware)

# The business site (CORS_ALLOWED_ORIGINS) calls the API on the product host
# with credentials; the product host itself is same-origin (V-51).
app.add_middleware(
    CORSMiddleware,
    allow_origins=get_settings().trusted_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    # Browsers otherwise re-run the OPTIONS preflight before EVERY cross-origin
    # request. A dashboard firing eight calls paid eight extra round trips; with
    # this the browser caches the preflight for 10 minutes.
    max_age=600,
    # Diagnostics headers must be readable by the browser's network panel.
    # `X-Request-Id` is here for the same reason: the browser has to be able to
    # read the id back to quote it in a bug report.
    expose_headers=["Server-Timing", "X-Query-Count", "X-Request-Id"],
)

# JSON list payloads (the candidate table, the jobs board, the customers list)
# compress roughly 5:1. Below 1 KB compression costs more than it saves.
app.add_middleware(GZipMiddleware, minimum_size=1000)

# Per-request timing + SQL query count (see app/core/instrumentation.py).
#
# GATED ON AN EXPLICIT OPT-IN, NOT ON `is_production`, AND THE REASON IS THAT
# THE OLD GATE WAS OPEN ON THE LIVE SITE. This read `if not
# get_settings().is_production`, `is_production` was `environment ==
# "production"`, and the old pilot deployment that served real users ran
# `ENVIRONMENT=pilot`. So the middleware was installed in production while
# `instrumentation.py` stated in its own docstring that it could not be:
# `Server-Timing` carrying a SQL duration on every response, and
# `X-Debug-SQL: 1` accepted from an anonymous caller.
#
# This is the third defect from that one root cause, after the unsigned
# Razorpay webhook and the exposed API docs, so it is deliberately NOT fixed by
# reaching for another derived property. `serves_over_https` would be wrong
# here as well, because it is true of staging where these diagnostics are
# wanted. See `Settings.expose_request_diagnostics`.
if get_settings().expose_request_diagnostics:
    from app.core.instrumentation import install_query_counter, timing_middleware

    install_query_counter()
    app.add_middleware(BaseHTTPMiddleware, dispatch=timing_middleware)

# Pending model-call trace rows finish before a response's last byte, so a
# Lambda invocation never freezes with one half written (spend would be lost).
app.add_middleware(trace.TraceDrainMiddleware)

# Outermost. Registered after the conditional block above so the id is bound
# first in every environment, production included, where the timer is absent.
app.add_middleware(RequestIdMiddleware)


class RelayOnlyMiddleware:
    """VOICE_RELAY_ONLY: the voice-relay function runs this app with no database,
    bucket, model or queue grant, so it serves only the relay's own routes and
    `/api/health` (its readiness and release check); every other path is 404."""

    def __init__(self, app, prefix: str) -> None:
        self.app = app
        self.prefix = prefix.rstrip("/") + "/"

    async def __call__(self, scope, receive, send) -> None:
        path = scope.get("path", "")
        if scope["type"] == "http" and path != "/api/health" and not path.startswith(self.prefix):
            await JSONResponse({"detail": "Not Found"}, status_code=404)(scope, receive, send)
            return
        await self.app(scope, receive, send)


if get_settings().voice_relay_only:
    app.add_middleware(RelayOnlyMiddleware, prefix=get_settings().voice_relay_path)

API_PREFIX = "/api/v1"

@app.exception_handler(BGVIncomplete)
async def _bgv_incomplete(_: Request, exc: BGVIncomplete) -> JSONResponse:
    """The offer gate refuses from inside `apply_transition`, which every stage
    route calls, so the 409 is said once here rather than in each of them."""
    return JSONResponse(status_code=409, content={"detail": exc.message})


app.include_router(auth.router, prefix=f"{API_PREFIX}/auth", tags=["auth"])
app.include_router(admin.router, prefix=f"{API_PREFIX}/admin", tags=["admin"])
app.include_router(companies.router, prefix=f"{API_PREFIX}/companies", tags=["companies"])
app.include_router(jobs.router, prefix=f"{API_PREFIX}/jobs", tags=["jobs"])
app.include_router(job_access.router, prefix=API_PREFIX, tags=["job-access"])
app.include_router(job_status.router, prefix=f"{API_PREFIX}/job-status", tags=["job-status"])
app.include_router(candidates.router, prefix=f"{API_PREFIX}/candidates", tags=["candidates"])
app.include_router(matching.router, prefix=f"{API_PREFIX}/matching", tags=["matching"])
app.include_router(dashboard.router, prefix=f"{API_PREFIX}/dashboard", tags=["dashboard"])
app.include_router(portal.router, prefix=f"{API_PREFIX}/portal", tags=["portal"])
app.include_router(telemetry.router, prefix=f"{API_PREFIX}/telemetry", tags=["telemetry"])
app.include_router(emails.router, prefix=f"{API_PREFIX}/emails", tags=["emails"])
# The SES delivery-event webhook (register I-60). Its URL keeps the old
# sender-feature prefix because the SNS subscription posts to it; the sender
# feature itself was removed on 2026-12-16 (W-45).
app.include_router(ses_events.router, prefix=API_PREFIX, tags=["ses-events"])
# Product demo bookings, signed by Cal.com.
app.include_router(cal_events.router, prefix=API_PREFIX, tags=["cal-events"])
# Company mailboxes: OAuth to Google Workspace / Microsoft 365 (I-20, 2026-12-14).
app.include_router(mailboxes.router, prefix=f"{API_PREFIX}/mailboxes", tags=["mailboxes"])
# The company workspace header search (W-71).
app.include_router(search.router, prefix=f"{API_PREFIX}/search", tags=["search"])
app.include_router(pipeline.router, prefix=f"{API_PREFIX}/pipeline", tags=["pipeline"])
app.include_router(provider.router, prefix=f"{API_PREFIX}/provider", tags=["provider"])
# Business Development Portal, the fourth portal (/bd in the UI and the API).
app.include_router(bd.router, prefix=f"{API_PREFIX}/bd", tags=["bd"])
# Credits, credit-pack purchases and the ledger. Mounted at one path only
# (no /api/v2 alias): it is new in this release, so there is no v1 client to keep working
# and a second prefix would just be a second URL. Razorpay's webhook is not
# served here: the webhook receiver function takes it (task 3.10).
app.include_router(billing.router, prefix=f"{API_PREFIX}/billing", tags=["billing"])
# Company self-registration (owner spec 2026-09-29, section 5): the first
# Company Super Admin registers, verifies the mailbox, buys the first credit
# pack and sets a password. Public by design, one path only.
app.include_router(
    company_onboarding.router,
    prefix=f"{API_PREFIX}/company-onboarding",
    tags=["company-onboarding"],
)
# In-product customer support (2026-09-10), which replaced a deleted
# third-party sync (claude.md, 2026-09-10). Two routers, two audiences,
# one write path: `router` is the customer's
# own threads under the org audience, `provider_router` is Vivekium's queue
# across every customer and mounts under /provider beside the customer list,
# because that is where this product's Provider API lives. Mounted at one
# prefix only, no /api/v2 alias: the feature is new in this release, so there
# is no v1 client to keep working and a second URL for one surface is a second
# thing to keep in step.
app.include_router(support.router, prefix=f"{API_PREFIX}/support", tags=["support"])
# Background verification. ONE router, two audiences: `/bgv/me` runs on the
# candidate session and everything else is behind require_capability on the
# tenant session, so neither audience can reach the other's routes.
app.include_router(bgv.router, prefix=f"{API_PREFIX}/bgv", tags=["bgv"])
app.include_router(leadership_api.router, prefix=f"{API_PREFIX}/leadership", tags=["leadership"])
# Native conversations (recruiter to candidate, and the BGV threads with an
# employer's HR contact). REST only: screens poll the message list.
app.include_router(
    conversations.router, prefix=f"{API_PREFIX}/conversations", tags=["conversations"]
)
# The candidate's own side, on the CANDIDATE audience. Two routers under one
# prefix rather than one router with a branch inside it: the recruiter's routes
# run on a session whose tenant Postgres is enforcing, and a candidate has no
# tenant to enforce. One handler serving both would be one function with two
# security models, and the weaker one would be invisible in the code.
app.include_router(
    conversations.candidate_router,
    prefix=f"{API_PREFIX}/conversations",
    tags=["conversations"],
)
app.include_router(
    support.provider_router,
    prefix=f"{API_PREFIX}/provider/support",
    tags=["provider-support"],
)
# The Intelligence Dashboard (owner 2026-12-21): one dashboard, seven sections.
app.include_router(
    intelligence.router, prefix=f"{API_PREFIX}/intelligence", tags=["intelligence"]
)
# PUBLIC employer pages (2026-09-05 add-features spec). Unauthenticated by
# design, like GET /jobs/public/{id}; mounted at one path only, new in this
# release with no v1/v2 split to honour.
app.include_router(
    employer_pages.router, prefix=f"{API_PREFIX}/employers", tags=["employers"]
)
# Client-portal video access (2026-09-05 dashboard/Executive Profile/video
# spec, sections 15-19): metadata plus the audited preview/download URLs.
# Mounted at one path only, new in this release with no v1/v2 split to honour.
app.include_router(videos.router, prefix=f"{API_PREFIX}/videos", tags=["videos"])
# The V-HINT access panel, its BGV section and the candidate's download
# consent (Phase 4 steps 5 and 6).
app.include_router(
    report_access.router, prefix="/api/v2/report-access", tags=["report-access"]
)
# Signed upload links (rebuild phase 3, task 3.7): files go straight to storage.
app.include_router(uploads.router, prefix=f"{API_PREFIX}/uploads", tags=["uploads"])
# The V-HINT Analysis, its PDF, its citations and the recruiter's transcript
# (PLAN-p5 WP5-F). Moved out of `api/assessments.py`, which is gone, under the
# SAME prefix, so every URL a report link in an inbox carries is unchanged.
app.include_router(
    assessment_reports.router, prefix="/api/v2/assessments", tags=["assessments-v2"]
)
# Job setup (Vivekium release): the setup checklist, the posting preview and
# the Skills step, under the `assessments` prefix those URLs always had.
app.include_router(job_setup.router, prefix="/api/v2/assessments", tags=["assessments-v2"])
app.include_router(vhint.router, prefix="/api/v2/vhint", tags=["vhint-v2"])
# AI feedback (W-41): the company side beside the Analysis, the developers'
# export in the owner console.
app.include_router(ai_feedback.router, prefix="/api/v2/vhint", tags=["vhint-v2"])
app.include_router(ai_feedback.admin_router, prefix=f"{API_PREFIX}/admin", tags=["admin"])
# The candidate's interview (W-106) and its streaming voice routes.
app.include_router(
    assessment_conversation.router, prefix="/api/v2/assessments", tags=["assessments-v2"]
)
# Spoken answers through the Sarvam relay (AI_INTERVIEW_DESIGN 7.1): the audio
# chunks with the assessment routes, the events stream at its own path, which
# CloudFront sends to the voice-relay function.
app.include_router(voice_relay.router, prefix="/api/v2/assessments", tags=["assessments-v2"])
app.include_router(
    voice_relay.relay_router, prefix=get_settings().voice_relay_path, tags=["voice-relay"]
)
app.include_router(
    assessment_voice.router, prefix="/api/v2/assessments", tags=["assessments-v2"]
)
# Proctoring (proctoring-spec-doc.md). Mounted beside the assessment it
# monitors, under v2 only: it is new in this release and has no v1 client.
app.include_router(proctoring.router, prefix="/api/v2/proctoring", tags=["proctoring-v2"])

# ── /api/v2 aliases (2026-07-27 build spec) ──────────────────────────────────
# The spec names its new routes under /api/v2 (e.g. GET /api/v2/jobs/{job_id},
# PATCH /api/v2/companies/me/profile). The established contract is v1 and
# claude.md says to evolve additively rather than replace it, so the SAME
# router objects are mounted under both prefixes. One set of handlers, one set
# of permission checks — there is no second implementation to drift, and a v1
# client keeps working untouched.
app.include_router(jobs.router, prefix="/api/v2/jobs", tags=["jobs-v2"])
app.include_router(companies.router, prefix="/api/v2/companies", tags=["companies-v2"])
app.include_router(matching.router, prefix="/api/v2/matching", tags=["matching-v2"])
app.include_router(emails.router, prefix="/api/v2/emails", tags=["emails-v2"])
app.include_router(pipeline.router, prefix="/api/v2/pipeline", tags=["pipeline-v2"])
app.include_router(assessment_extra_time.router, prefix="/api/v2/pipeline", tags=["pipeline-v2"])
# The Provider Portal spec names its routes under /api/v2/provider. Same
# router object as the v1 mount above — one implementation, two prefixes.
app.include_router(provider.router, prefix="/api/v2/provider", tags=["provider-v2"])
app.include_router(bd.router, prefix="/api/v2/bd", tags=["bd-v2"])
# `/api/health`: the release smoke test, served through CloudFront's `/api/*`.
app.include_router(health_api.router, tags=["health"])


@app.get("/health/live")
async def health_live() -> dict:
    """LIVENESS. Is this process able to serve? No dependency is touched.

    WHY THIS EXISTS, AND WHY IT IS NOT A WEAKER `/health`.
    ------------------------------------------------------
    `/health` below is a READINESS probe: it fails when Redis or the database
    is unreachable, and the reasoning for that is sound and is written out in
    `app/api/health.py`. A task with no Redis answers every assessment turn
    with a 503, and promoting it on a deploy would ship a broken release.

    The mistake was using that one endpoint to answer a SECOND question it is
    wrong for. The ALB target group polls it every thirty seconds with
    `unhealthy_threshold = 3`, and ECS replaces a task that fails its load
    balancer check. Redis is a single shared ElastiCache, so an outage there
    does not make ONE task unhealthy, it makes EVERY task unhealthy at once:

      * the target group empties, so the ALB answers 503 for the whole
        product, including jobs, candidates, billing and reports, all of
        which would otherwise have kept working;
      * ECS then kills the tasks, and the replacements fail the same check
        because Redis is still down, so it becomes a restart loop that also
        throws away every warm connection pool;
      * and there is nothing to route around TO, because the dependency is
        shared. Removing the tasks buys nothing and costs everything.

    A degraded assessment surface is strictly better than that.

    SO THE DEPLOY GATE IS NOT LOST, IT MOVED. The release smoke test
    (`release.yml`) probes `/api/health` (the deep one) on the new version and
    STOPS THE RELEASE when it is not 200. The property the authors of `/health` cared about,
    that a release with a broken dependency does not ship, still holds. What
    no longer holds is that a dependency blip can take the running product
    down with it.

    Nothing here may grow a dependency. The moment this touches the database,
    Redis, or anything over a socket, it stops being a liveness probe and the
    restart loop above comes back.
    """
    return {"status": "ok"}


@app.get("/health")
async def health() -> dict:
    """READINESS, and the deploy gate. Fails when a dependency is unreachable.

    NOT the ALB target group's ongoing health check any more; `/health/live`
    above is, and that docstring explains why. This one is what
    the release smoke test probes on the new version, which is where a release
    with a broken dependency is now stopped.

    The probes live in `app/api/health.py`; read the module docstring there for
    why the broker is checked alongside the database. In short: an unreachable
    Redis does not raise on publish, it HANGS, so a task with a broken broker
    accepts requests and stops partway through them with no error anywhere. A
    database-only probe promotes that task.
    """
    from app.api.health import probe_dependencies

    return await probe_dependencies()
