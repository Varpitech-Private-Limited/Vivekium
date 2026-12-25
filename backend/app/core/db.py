"""Async SQLAlchemy engine/session factory with RLS tenant-variable support.

Every tenant-scoped request MUST run inside `tenant_scope(session, tenant_id)` —
the Postgres RLS policies key off `current_setting('app.tenant_id')`. App-level
filtering is defense in depth only; RLS is the real boundary (claude.md rule 1).

Super Admin cross-tenant reads use `superadmin_scope(session)`, which sets
`app.bypass_rls` for the dedicated bypass policies and must only be reached
through the audit-logged super-admin code path.
"""
import asyncio
import functools
import re
import uuid
from contextlib import asynccontextmanager, contextmanager
from contextvars import ContextVar
from typing import AsyncIterator, Iterator

from sqlalchemy import URL, event, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import get_settings

# A SQL role name can't be passed as a bind parameter to SET ROLE, so it is
# interpolated. It comes from trusted config, but we still hard-validate it as a
# plain identifier to make injection impossible even if config is misconfigured.
#
# Public because `alembic/env.py` interpolates a role name for exactly the same
# reason and must not carry a second copy of the rule: two identifier guards
# drift, and the one that drifts is the one nobody is looking at.
SQL_IDENTIFIER_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")

_engine = None
_session_factory: async_sessionmaker[AsyncSession] | None = None


def get_engine():
    """Process-wide async engine.

    Pool sizing matters more than it looks. SQLAlchemy's default is
    ``pool_size=5, max_overflow=10``; with a handful of concurrent browser tabs
    each firing several parallel calls, requests queue waiting for a connection
    and every one of them looks slow even though the SQL is instant. The sizes
    below are settings-driven so a small production instance can lower them.

    ``pool_recycle`` retires a connection before a managed Postgres (or a proxy)
    silently drops it; ``pool_pre_ping`` still catches the ones that die early.
    ``pool_use_lifo`` hands back the most recently used connection, which keeps
    the idle tail of the pool closeable instead of round-robining every socket.
    """
    global _engine
    if _engine is None:
        settings = get_settings()
        _engine = new_engine(
            pool_size=settings.db_pool_size,
            max_overflow=settings.db_max_overflow,
            pool_timeout=settings.db_pool_timeout_seconds,
            pool_recycle=settings.db_pool_recycle_seconds,
            pool_pre_ping=True,
            pool_use_lifo=True,
        )
    return _engine


def new_engine(**kwargs):
    """An engine on this environment's database. Every runtime engine is built
    here: a bare `settings.database_url` is localhost on the functions."""
    settings = get_settings()
    # Bound parameters carry names, emails and audit metadata; with this off,
    # every logged DBAPIError would print them to CloudWatch (SEC-D03).
    kwargs.setdefault("hide_parameters", True)
    engine = create_async_engine(_database_url(settings), **kwargs)
    if settings.db_iam_user:
        _sign_each_connection(engine, settings)
    return engine


def _database_url(settings) -> str:
    """The configured URL, or on the functions the IAM-auth address (no password)."""
    if not settings.db_iam_user:
        return settings.database_url
    if not settings.db_endpoint or not settings.db_name:
        raise RuntimeError("DB_IAM_USER is set but DB_ENDPOINT or DB_NAME is not")
    return URL.create(
        "postgresql+asyncpg",
        username=settings.db_iam_user,
        host=settings.db_endpoint,
        port=5432,
        database=settings.db_name,
        # verify-full against PGSSLROOTCERT, the RDS bundle in the image (certs/).
        query={"ssl": "verify-full"},
    ).render_as_string(hide_password=False)


@functools.cache
def _rds_client():
    """One RDS client per process (PERF-D01). Building a boto3 client costs
    50 to 150 ms of CPU; token signing itself is local and needs no network."""
    import boto3

    return boto3.client("rds")


def _sign_each_connection(engine, settings) -> None:
    """An IAM token lives 15 minutes, so each new connection gets its own."""
    client = _rds_client()

    @event.listens_for(engine.sync_engine, "do_connect")
    def _token(dialect, conn_rec, cargs, cparams):
        cparams["password"] = client.generate_db_auth_token(
            DBHostname=settings.db_endpoint, Port=5432, DBUsername=settings.db_iam_user
        )


def get_session_factory() -> async_sessionmaker[AsyncSession]:
    global _session_factory
    if _session_factory is None:
        _session_factory = async_sessionmaker(get_engine(), expire_on_commit=False)
    return _session_factory


async def get_session() -> AsyncIterator[AsyncSession]:
    """Raw session dependency with no tenant variable, for global tables only.

    Auth bootstrap uses ``get_identity_session``; tenant-scoped work must go
    through ``tenant_scope``. Only genuinely global tables belong here."""
    async with get_session_factory()() as session:
        yield session


async def get_identity_session() -> AsyncIterator[AsyncSession]:
    """RLS-bypassed session used only while resolving an identity.

    Login, refresh, ``/auth/me`` and the workspace chooser must read ``users``
    across tenants before (or while validating) a tenant context. Now that
    ``users`` and ``tenants`` are RLS protected, that structural exception is
    explicit here instead of leaving both tables globally readable.

    Business endpoints must never use this dependency: they already know their
    tenant and belong in ``tenant_scope``. Auth handlers still bind each issued
    token to exactly one user and tenant and audit context selection.
    """
    async with get_session_factory()() as session:
        async with superadmin_scope(session):
            yield session


def _app_role() -> str | None:
    """The non-superuser Postgres role tenant sessions run as, or None to skip.

    The RLS policies are only a real boundary when the *connection* role does not
    bypass RLS. In dev/docker (and some managed setups) the app connects as a
    superuser/owner role, which bypasses RLS entirely — making the WHERE-clause
    filtering the ONLY protection, exactly what claude.md rule 1 forbids. So we
    drop to `POSTGRES_RLS_APP_ROLE` (NOLOGIN, no BYPASSRLS) for the transaction
    via SET LOCAL ROLE; it auto-resets at COMMIT/ROLLBACK.
    """
    role = get_settings().postgres_rls_app_role
    if not role or not SQL_IDENTIFIER_RE.match(role):
        return None
    return role


#: The tenant the current task is working for, set by `tenant_scope` (and the
#: worker's tenant session) and read by the model layer to attribute a model
#: call's trace and spend. Attribution only: RLS is still the boundary.
_current_tenant: ContextVar[uuid.UUID | None] = ContextVar("current_tenant", default=None)


def current_tenant_id() -> uuid.UUID | None:
    return _current_tenant.get()


@contextmanager
def tenant_attribution(tenant_id: uuid.UUID | str | None) -> Iterator[None]:
    """Attribute model calls inside this block to `tenant_id`."""
    token = _current_tenant.set(uuid.UUID(str(tenant_id)) if tenant_id else None)
    try:
        yield
    finally:
        _current_tenant.reset(token)


@asynccontextmanager
async def tenant_scope(session: AsyncSession, tenant_id: uuid.UUID | str):
    """Set the RLS tenant variable for the current transaction (SET LOCAL) and
    drop privileges to the RLS-enforcing app role so the Postgres policy — not
    the app's WHERE clause — is the tenant boundary (claude.md rule 1)."""
    role = _app_role()
    if role is not None:
        # SET LOCAL ROLE is transaction-scoped; identifier is validated above.
        await session.execute(text(f'SET LOCAL ROLE "{role}"'))
    await session.execute(
        text("SELECT set_config('app.tenant_id', :tid, true)"), {"tid": str(tenant_id)}
    )
    with tenant_attribution(tenant_id):
        yield session


@asynccontextmanager
async def superadmin_scope(session: AsyncSession):
    """Cross-tenant access path (Super Admin owner console + public tokenized +
    candidate portal). Callers are responsible for writing the corresponding
    audit_log row where required (FR-11.3).

    We drop to the RLS-enforcing app role here too and grant the cross-tenant
    reach through the EXPLICIT `app.bypass_rls='on'` flag rather than relying on
    the connection being a superuser. That way the RLS policy is a real boundary
    on every path, and the only escape hatch is the flag the audited code sets."""
    role = _app_role()
    if role is not None:
        await session.execute(text(f'SET LOCAL ROLE "{role}"'))
    # Pin a sentinel tenant id so the RLS policies' `app.tenant_id::uuid` cast
    # never sees an empty string. Custom GUCs revert to '' (not NULL) after a
    # prior transaction on a pooled connection set them, and ''::uuid raises —
    # the classic placeholder-GUC gotcha. The sentinel is a valid uuid that no
    # real (uuid4) tenant can hold; `app.bypass_rls='on'` is what actually
    # grants the cross-tenant reach, this cast just stays well-defined.
    await session.execute(
        text("SELECT set_config('app.tenant_id', "
             "'00000000-0000-0000-0000-000000000000', true)")
    )
    await session.execute(text("SELECT set_config('app.bypass_rls', 'on', true)"))
    yield session


# -- No transaction across a model call (REL-D12) ------------------------------

_model_call_session: ContextVar[AsyncSession | None] = ContextVar(
    "model_call_session", default=None
)


@asynccontextmanager
async def commit_before_model_calls(session: AsyncSession):
    """Inside this block, every model call first COMMITS `session`'s open
    transaction (`end_transaction_for_model_call`, called by the model layer).

    The cluster ends any session idle in a transaction for 60 s, and a model
    call may take 120 s, so a run that kept its transaction open across one was
    killed part way. A run that opts in commits what it has done so far (its
    reads, and any write it made before the call, which therefore must stand on
    its own) and writes the model's answer in a fresh short transaction. The
    run's exclusivity must then come from a lease (`locks.lease`), never an xact
    lock, which this commit would release. Loaded objects survive: sessions here
    are `expire_on_commit=False`.
    """
    token = _model_call_session.set(session)
    try:
        yield session
    finally:
        _model_call_session.reset(token)


async def end_transaction_for_model_call() -> None:
    """Commit the opted-in session's open transaction, if there is one.

    Serialised per session: concurrent model calls (`asyncio.gather`) share the
    session through the context, and two commits at once would be refused."""
    session = _model_call_session.get()
    if session is None:
        return
    lock = session.info.setdefault("model_call_commit_lock", asyncio.Lock())
    async with lock:
        if session.in_transaction():
            await session.commit()
