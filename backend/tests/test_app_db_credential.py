"""The application's database credential is its own, and only one thing escalates.

THE OUTAGE THIS FILE EXISTS FOR (2026-09-11)
---------------------------------------------
`DATABASE_URL` held a hand-composed copy of the RDS MASTER credential.
`manage_master_user_password = true` hands that password to Secrets Manager to
ROTATE on a schedule, and seven days after the pilot instance was created AWS
rotated it. The copy went stale and every database connection in the product
failed at once: the API, the health probe, and therefore sign-in. No deploy, no
code change, no warning.

The RDS module had documented the correct design in its header from the
first day -- the application uses a least-privileged role, the master exists to
create that role and to run migrations -- and the role had never been created.

Two properties keep it fixed, and both are asserted here rather than described:

  1. The migration job, and nothing that serves a request, can escalate to the
     object owner. `POSTGRES_MIGRATION_ROLE` is read in exactly one place and
     set on exactly one container.
  2. Composing the rotated DSN carries the database's identity across verbatim.
     A rebuild-from-parts would be a second place that knows what the database
     is called, and it is the one that would be forgotten.

A THIRD THING THIS FILE PINS, AND IT IS THE SUBTLEST
-----------------------------------------------------
asyncpg's default `prefer` SSL mode retries a refused connection WITHOUT TLS.
That is why the outage's traceback said `no pg_hba.conf entry ... no
encryption`, which reads as a networking fault, while the database's own log
said `password authentication failed` one line earlier. A deployed DSN carries
`ssl=require` so the fallback cannot happen and the error names its own cause.
"""
from __future__ import annotations

import ast
import pathlib
import re
from urllib.parse import unquote, urlsplit

import pytest

from app.scripts import provision_app_db_role as provision

BACKEND = pathlib.Path(__file__).resolve().parents[1]
ENV_PY = BACKEND / "alembic" / "env.py"


# ── Composing the rotated DSN ────────────────────────────────────────────────


def test_the_rotated_dsn_keeps_the_database_it_was_pointing_at() -> None:
    """Host, port, database and every query parameter carry across untouched."""
    before = (
        "postgresql+asyncpg://readypick_admin:old%2Apass@"
        "readypick-pilot.example.rds.amazonaws.com:5432/readypick?ssl=require"
    )
    after = provision._compose_dsn(before, "pickready_app", "new-password")

    old, new = urlsplit(before), urlsplit(after)
    assert (new.scheme, new.hostname, new.port, new.path, new.query) == (
        old.scheme,
        old.hostname,
        old.port,
        old.path,
        old.query,
    )
    assert new.username == "pickready_app"
    assert new.password == "new-password"


def test_the_ssl_parameter_survives_rotation() -> None:
    """The one query parameter whose loss is invisible until it matters.

    Without `ssl=require` asyncpg falls back to an unencrypted connection when
    the TLS attempt fails, so a rotation that dropped it would move the product
    onto plaintext silently, and RDS would answer with a pg_hba error that
    names encryption rather than the credential.
    """
    rotated = provision._compose_dsn(
        "postgresql+asyncpg://owner:pw@db.internal:5432/readypick?ssl=require",
        "pickready_app",
        "x",
    )
    assert "ssl=require" in rotated


def test_a_password_needing_encoding_is_encoded() -> None:
    dsn = provision._compose_dsn(
        "postgresql+asyncpg://owner:pw@db.internal:5432/readypick",
        "pickready_app",
        "a/b@c:d?e",
    )
    assert "a/b@c:d?e" not in dsn
    # `urlsplit` does not decode, which is the point: the character that would
    # have ended the userinfo early is encoded in the string the driver reads,
    # and the host is still the host rather than whatever followed the `@`.
    assert unquote(urlsplit(dsn).password) == "a/b@c:d?e"
    assert urlsplit(dsn).hostname == "db.internal"


def test_a_dsn_with_no_host_is_refused_rather_than_half_composed() -> None:
    with pytest.raises(provision.ProvisioningRefused):
        provision._compose_dsn("postgresql+asyncpg:///readypick", "pickready_app", "x")


def test_the_generated_password_is_url_safe_and_long() -> None:
    """URL-safe by construction, because a DSN is a URL and a stray percent in
    one has already cost this product a migration run (see env.py's `%%`)."""
    for _ in range(20):
        password = provision._new_password()
        assert len(password) >= 40
        assert re.fullmatch(r"[A-Za-z0-9_-]+", password), password


# ── The grants ───────────────────────────────────────────────────────────────


def test_the_audit_log_revoke_comes_after_the_blanket_grant() -> None:
    """Order is the whole rule. `GRANT ... ON ALL TABLES` includes audit_log,
    so a revoke placed before it is a revoke that is immediately undone."""
    statements = provision._CANONICAL_GRANTS
    blanket = next(
        index
        for index, statement in enumerate(statements)
        if "ON ALL TABLES IN SCHEMA public" in statement
    )
    revoke = next(
        index
        for index, statement in enumerate(statements)
        if statement.startswith("REVOKE UPDATE, DELETE ON audit_log")
    )
    assert revoke > blanket, (
        "the audit_log revoke runs before the blanket grant re-adds what it "
        "takes away, so the append-only property is not enforced at all"
    )


def test_the_owner_role_must_be_named_before_anything_is_provisioned(
    monkeypatch,
) -> None:
    """No default, and no guess.

    The owner role is the one whose membership lets migrations run DDL. A
    default would pick a role for an environment nobody configured, and the
    plausible default is the RDS master -- which is exactly the role this whole
    change exists to stop depending on.
    """
    from app.core import config as config_module

    monkeypatch.setattr(
        config_module.get_settings(), "postgres_migration_role", "", raising=False
    )
    with pytest.raises(provision.ProvisioningRefused):
        provision._owner_role()


def test_the_owner_is_read_from_the_catalogue_not_from_configuration() -> None:
    """Which role owns the schema is a fact about the database.

    Trusting configuration for it would let a mistyped value reassign objects to
    a role that owns nothing, which succeeds and leaves migrations unable to run.
    """
    assert "pg_class" in provision._OWNER_PROBE
    assert "relowner" in provision._OWNER_PROBE


def test_the_role_name_must_be_a_plain_identifier(monkeypatch) -> None:
    """A role name is interpolated into DDL. It is validated, never quoted and
    hoped, and the refusal names the setting."""
    from app.core import config as config_module

    monkeypatch.setattr(
        config_module.get_settings(),
        "postgres_rls_app_role",
        'app"; DROP',
        raising=False,
    )
    with pytest.raises(provision.ProvisioningRefused):
        provision._app_role()


# ── The escalation lives in one place ────────────────────────────────────────


def test_migrations_set_role_before_anything_else_runs() -> None:
    """Read out of the source: `env.py` cannot be imported without an Alembic
    run context, the same reason `test_alembic_dsn_escaping` reads it this way.

    The ORDER is the assertion. A `SET ROLE` issued after `run_migrations()`
    would be a no-op with a comment explaining why it was important.
    """
    body = ast.parse(ENV_PY.read_text(encoding="utf-8"))
    function = next(
        node
        for node in ast.walk(body)
        if isinstance(node, ast.FunctionDef) and node.name == "_do_run_migrations"
    )

    def first_line_containing(fragment: str) -> int:
        return min(
            node.lineno
            for node in ast.walk(function)
            if isinstance(node, ast.Constant)
            and isinstance(node.value, str)
            and fragment in node.value
        )

    set_role_line = first_line_containing("SET ROLE")
    bypass_line = first_line_containing("app.bypass_rls")
    run_line = min(
        node.lineno
        for node in ast.walk(function)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr == "run_migrations"
    )
    assert set_role_line < bypass_line < run_line


#: The two modules under `app/` that may name the owner role, each for a stated
#: reason. `provision_app_db_role` is the script that CREATES that role, so it
#: necessarily names it; it runs as a one-off command on the migrate task
#: definition, the same container the variable is set on, and is reachable from
#: no route. `config` declares the setting. `alembic/env.py` is the third
#: reader and is outside `app/` entirely.
MIGRATION_ROLE_READERS = {"app/core/config.py", "app/scripts/provision_app_db_role.py"}


def test_only_the_migration_path_names_the_migration_role() -> None:
    """The escalation is reachable from the migration path and nowhere else.

    A route, a service or a worker that read this setting could `SET ROLE` to
    the object owner, which is the whole thing the split prevents. Swept over
    the tree rather than checked at a call site, and pinned as an exact set so
    a third reader is a test change somebody has to justify rather than an
    import somebody adds.
    """
    readers = {
        path.relative_to(BACKEND).as_posix()
        for path in (BACKEND / "app").rglob("*.py")
        if "postgres_migration_role" in path.read_text(encoding="utf-8")
    }
    assert readers == MIGRATION_ROLE_READERS, (
        "the set of modules naming POSTGRES_MIGRATION_ROLE changed.\n"
        f"  added:   {sorted(readers - MIGRATION_ROLE_READERS)}\n"
        f"  removed: {sorted(MIGRATION_ROLE_READERS - readers)}"
    )


def test_no_route_service_or_worker_names_the_migration_role() -> None:
    """The same rule stated where it is sharpest, so the exemption above cannot
    be widened into the surfaces that actually serve traffic."""
    offenders = [
        path.relative_to(BACKEND).as_posix()
        for directory in ("api", "services", "workers")
        for path in (BACKEND / "app" / directory).rglob("*.py")
        if "postgres_migration_role" in path.read_text(encoding="utf-8")
    ]
    assert offenders == [], (
        f"{offenders} can escalate to the object owner. Only the migration "
        "path may, and it is not reachable from a request."
    )


def test_the_jwt_guard_fires_only_for_declared_signers() -> None:
    """The Settings validator half, in both directions."""
    import pytest as _pytest

    from app.core.config import Settings

    # A non-signer (no declaration) boots without the key in production.
    assert Settings(environment="production", jwt_secret="").is_production
    # A declared signer without its key refuses, which is the original
    # guarantee, held where it is true.
    with _pytest.raises(Exception):
        Settings(environment="production", jwt_secret="", require_jwt_secret=True)
    # A declared signer WITH its key boots.
    assert Settings(
        environment="production",
        jwt_secret="k" * 64,
        require_jwt_secret=True,
    ).is_production
