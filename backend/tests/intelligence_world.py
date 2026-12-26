"""A company on the real test database for the intelligence tests. Not a test module.

Every write commits and every read opens its own connection, so an assertion is
about committed state. Reads run under the tenant's RLS scope, as in a request.
"""
from __future__ import annotations

import asyncio
import json
import uuid
from datetime import date, datetime, timedelta, timezone
from types import SimpleNamespace
from typing import Any, Awaitable, Callable

from sqlalchemy import text

from app.core.db import tenant_scope
from app.models.candidate import Candidate, JobCandidateLink, PipelineStatusEntry
from app.models.enums import JobStatus, LinkSource, Role
from app.models.job import Job
from app.services import intelligence_engine as engine
from app.services import intelligence_requisitions as requisitions
from tests.dashboard_world import sessions
from tests.support.tenant_cleanup import purge_tenants_sql

#: Noon in Asia/Kolkata on the day every formula test is "today".
NOW = datetime(2026, 12, 21, 6, 30, tzinfo=timezone.utc)


def at(day: str, hour: int = 12, minute: int = 0) -> datetime:
    """A local (Asia/Kolkata) moment, as the UTC the database stores."""
    moment = datetime.fromisoformat(day).replace(hour=hour, minute=minute, tzinfo=timezone.utc)
    return moment - timedelta(hours=5, minutes=30)


def run(work: Awaitable[Any]) -> Any:
    return asyncio.run(work)  # type: ignore[arg-type]


async def _in(tenant_id: uuid.UUID | None, work: Callable[[Any], Awaitable[Any]]) -> Any:
    """One committed transaction: the tenant's own scope, or the bypass for None."""
    factory = sessions()
    try:
        async with factory() as session, session.begin():
            if tenant_id is None:
                await session.execute(text("SELECT set_config('app.bypass_rls', 'on', true)"))
                return await work(session)
            async with tenant_scope(session, tenant_id):
                return await work(session)
    finally:
        await factory.kw["bind"].dispose()


_MADE: list["Company"] = []


def drop_companies() -> None:
    """Remove every company a test made; the shared database outlives this module."""
    while _MADE:
        company = _MADE.pop()
        for statement in (
            "DELETE FROM approval_requests WHERE tenant_id = :t", "DELETE FROM job_assignments WHERE tenant_id = :t",
            "DELETE FROM jobs WHERE tenant_id = :t", purge_tenants_sql("id = :t"),
        ):
            company.sql(statement)


class Company:
    def __init__(self, role: Role = Role.client) -> None:
        self.id = uuid.uuid4()
        _MADE.append(self)
        self.sql(
            "INSERT INTO tenants (id, name, domain, spf_dkim_status) VALUES (:t, :n, :d, 'pending')",
            n=f"Intelligence {self.id.hex[:8]}", d=f"{self.id.hex[:12]}.test",
        )
        self.owner = self.person(role, "Olive Owner")

    # ── plumbing ─────────────────────────────────────────────────────────────
    def scoped(self, work: Callable[[Any], Awaitable[Any]]) -> Any:
        return run(_in(self.id, work))

    def bypass(self, work: Callable[[Any], Awaitable[Any]]) -> Any:
        return run(_in(None, work))

    def sql(self, statement: str, **params: Any) -> list[Any]:
        async def _work(session: Any) -> list[Any]:
            values = {k: str(v) if isinstance(v, uuid.UUID) else v for k, v in params.items()}
            if ":t" in statement:
                values["t"] = str(self.id)
            result = await session.execute(text(statement), values)
            return list(result.mappings()) if result.returns_rows else []

        return self.bypass(_work)

    def one(self, statement: str, **params: Any) -> Any:
        rows = self.sql(statement, **params)
        assert len(rows) == 1, rows
        return next(iter(rows[0].values()))

    # ── people and jobs ──────────────────────────────────────────────────────
    def person(self, role: Role, name: str, department_id: uuid.UUID | None = None) -> SimpleNamespace:
        user = uuid.uuid4()
        self.sql(
            "INSERT INTO users (id, tenant_id, email, full_name, role, status, department_id) "
            "VALUES (:u, :t, :e, :n, :r, 'active', :d)",
            u=user, e=f"{user.hex}@intel.test", n=name, r=role.value, d=department_id,
        )
        return SimpleNamespace(user_id=user, tenant_id=self.id, role=role, name=name)

    def job(
        self, title: str = "Engineer", *, approved: str | None = "2026-11-01", positions: int | None = 1,
        department: str | None = "Engineering", level: str | None = "Managerial", location: str | None = "Chennai",
        legacy: bool = False, department_id: uuid.UUID | None = None, **stated: Any,
    ) -> uuid.UUID:
        """A job; with `approved`, published then, through the real approval path."""
        job_id = uuid.uuid4()

        async def _work(session: Any) -> None:
            session.add(Job(
                id=job_id, tenant_id=self.id, title=title, jd_json={}, jd_markdown="# Role\nBuild things",
                department=department, department_id=department_id, experience_min_years=2, experience_max_years=5,
                status=JobStatus.ratified if approved else JobStatus.draft, created_at=at("2026-10-01"),
                ratified_at=at(approved) if approved else None, lifecycle_state="PUBLISHED" if approved else "DRAFT",
            ))
            await session.flush()
            await session.execute(
                text("INSERT INTO job_vhint_settings (id, tenant_id, job_id, job_grade, work_location, pay_min_inr) "
                     "VALUES (gen_random_uuid(), :t, :j, :g, :l, 1000000)"),
                {"t": str(self.id), "j": str(job_id), "g": level, "l": location},
            )
            columns = {"positions": positions, "legacy": legacy} | stated
            await session.execute(
                text(f"INSERT INTO job_requisitions (tenant_id, job_id, {', '.join(columns)}) "
                     f"VALUES (:t, :j, {', '.join(':' + c for c in columns)})"),
                {"t": str(self.id), "j": str(job_id), **columns},
            )
            if approved:
                await requisitions.approve(session, job_id, actor_user_id=self.owner.user_id)

        self.bypass(_work)
        return job_id

    def assign(self, job_id: uuid.UUID, person: SimpleNamespace, role: str, day: str = "2026-11-01") -> None:
        self.sql(
            "INSERT INTO job_assignments (tenant_id, job_id, user_id, assignment_role, assigned_at) "
            "VALUES (:t, :j, :u, :r, :a)", j=job_id, u=person.user_id, r=role, a=at(day),
        )

    # ── applications ─────────────────────────────────────────────────────────
    def candidate(self, name: str = "Asha Rao") -> uuid.UUID:
        candidate_id = uuid.uuid4()

        async def _work(session: Any) -> None:
            session.add(Candidate(id=candidate_id, tenant_id=self.id, full_name=name,
                                  email=f"{candidate_id.hex}@candidate.test"))

        self.bypass(_work)
        return candidate_id

    def application(
        self, job_id: uuid.UUID, created: str = "2026-11-05", *, candidate_id: uuid.UUID | None = None,
        history: list[tuple[str, datetime]] | None = None, sent: datetime | None = None,
        accepted: str | None = None, declined: str | None = None, joined: str | None = None, fill: bool = True,
        source_type: str = "applied", application_source: str = "direct",
    ) -> uuid.UUID:
        """An application with its stage history as given, and its offer."""
        candidate_id = candidate_id or self.candidate()
        link_id = uuid.uuid4()
        history = history or []

        async def _work(session: Any) -> None:
            session.add(JobCandidateLink(
                id=link_id, tenant_id=self.id, job_id=job_id, candidate_id=candidate_id, source=LinkSource.fresh,
                source_type=source_type, application_source=application_source,
                status=history[-1][0] if history else "applied", created_at=at(created), status_updated_at=at(created),
            ))
            await session.flush()
            for status, moment in history:
                session.add(PipelineStatusEntry(
                    tenant_id=self.id, job_candidate_link_id=link_id, status=status, at=moment))
            await session.flush()
            if sent or joined:
                await session.execute(
                    text("INSERT INTO application_offers (tenant_id, job_id, job_candidate_link_id, sent_at, "
                         "accepted_on, declined_on, joined_on) VALUES (:t, :j, :l, :s, :a, :d, :o)"),
                    {"t": str(self.id), "j": str(job_id), "l": str(link_id), "s": sent, "a": _day(accepted),
                     "d": _day(declined), "o": _day(joined)},
                )
            if joined and fill:
                await requisitions.fill_slot(session, job_id=job_id, link_id=link_id)

        self.bypass(_work)
        return link_id

    def action(
        self, job_id: uuid.UUID, link_id: uuid.UUID, owner: SimpleNamespace | None, *, started: datetime,
        due: datetime | None = None, ended: datetime | None = None, outcome: str | None = None,
        action_type: str = "profile_review", role: str = "recruiter", chain: uuid.UUID | None = None,
    ) -> None:
        self.sql(
            "INSERT INTO workflow_actions (tenant_id, job_id, job_candidate_link_id, chain_id, action_type, "
            "owner_role, owner_user_id, started_at, due_at, ended_at, outcome) "
            "VALUES (:t, :j, :l, :c, :a, :r, :u, :s, :d, :e, :o)",
            j=job_id, l=link_id, c=chain or uuid.uuid4(), a=action_type, r=role,
            u=owner.user_id if owner else None, s=started, d=due, e=ended, o=outcome,
        )

    # ── configuration ────────────────────────────────────────────────────────
    def configure(self, kind: str, start: str = "2020-01-01", end: str | None = None, **values: Any) -> uuid.UUID:
        from app.services import intelligence_config

        return self.scoped(lambda session: intelligence_config.add(
            session, tenant_id=self.id, user_id=self.owner.user_id, kind=kind, values=values,
            effective_from=date.fromisoformat(start), effective_to=_day(end),
        ))

    def spend(self, job_id: uuid.UUID | None, amount: float, day: str = "2026-11-10", *, kind: str = "actual",
              category: str = "agency_fee", link_id: uuid.UUID | None = None, method: str | None = None,
              channel: str | None = None) -> None:
        self.sql(
            "INSERT INTO recruitment_expenses (tenant_id, kind, category, amount, currency, tax_basis, spent_on, "
            "job_id, job_candidate_link_id, allocation_method, channel) "
            "VALUES (:t, :k, :c, :a, 'INR', 'exclusive', :d, :j, :l, :m, :ch)",
            k=kind, c=category, a=amount, d=date.fromisoformat(day), j=job_id, l=link_id, m=method, ch=channel,
        )

    def analysis(self, job_id: uuid.UUID, link_id: uuid.UUID, phrase: str, *, join: str | None = None,
                 stay: str | None = None, earlier: bool = False) -> None:
        """`earlier` is the shape stored before report version 4.0."""
        content = {
            "parameters": {key: {"grade": "High"} for key in "ABCD"},
            "join_stay": {"join": {"grade": join}, "stay": {"grade": stay}},
        } if earlier else {
            "parameters": [{"grade": "Matching"}] * 4,
            "joining": {"likelihood": join}, "stay": {"likelihood": stay},
        }
        self.sql(
            "INSERT INTO vhint_analyses (id, tenant_id, job_id, job_candidate_link_id, settings_version, "
            "overall_phrase, recommendation, content_json) "
            "VALUES (gen_random_uuid(), :t, :j, :l, 1, :p, 'Hold', CAST(:c AS jsonb))",
            j=job_id, l=link_id, p=phrase, c=json.dumps(content),
        )

    # ── reading ──────────────────────────────────────────────────────────────
    def cards(self, user: Any = None, now: datetime = NOW, **filters: Any) -> dict[str, dict[str, Any]]:
        chosen = _filters(filters)
        answer = self.scoped(lambda s: engine.overview(s, user or self.owner, chosen, now=now))
        return {m["id"]: m for section in answer["sections"] for m in section["metrics"]}

    def detail(self, metric_id: str, user: Any = None, now: datetime = NOW, segment_by: str | None = None,
               **filters: Any) -> dict[str, Any]:
        chosen = _filters(filters)
        return self.scoped(lambda s: engine.detail(
            s, user or self.owner, metric_id, chosen, segment_by=segment_by, now=now))


def _day(value: str | None) -> date | None:
    return date.fromisoformat(value) if value else None


def _filters(values: dict[str, Any]) -> engine.Filters:
    return engine.Filters(**{
        key: _day(value) if key in ("since", "until") else value for key, value in values.items()
    })
