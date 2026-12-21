"""Read latency and query growth on synthetic tenants, against the test stack.

    python -m harness.bench [--samples 40] [--json out.json] [--label before]

Two companies are built through `harness.world`: a small one (3 jobs, 3
applicants on its busiest job) and a large one (40 jobs, 60 applicants). Every
route is asked the same question of both, with a real signed token and no
dependency override, through the whole middleware stack. Two answers come out:

* does the QUERY COUNT move with the row count (an N+1), which is exact and
  decides the exit code;
* p50, p95 and p99 of the warm request at the large size, which are a
  measurement of THIS machine: comparable before and after a change here, never
  a claim about production. The first request of each route is reported apart,
  as `cold`.

It refuses any database that is not the local test stack. `check_query_budget`
asks the same growth question of a running service over its own rows; this one
needs no service and no existing data.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import statistics
import sys
import time
import uuid
from typing import Any

os.environ["EXPOSE_REQUEST_DIAGNOSTICS"] = "true"

import httpx  # noqa: E402 -- the setting above is read when the app is built
import sqlalchemy as sa  # noqa: E402
from sqlalchemy.engine import make_url  # noqa: E402

from app.core.config import get_settings  # noqa: E402
from app.core.db import superadmin_scope  # noqa: E402
from app.core.security import audience_for_role, create_access_token  # noqa: E402
from harness import world as worlds  # noqa: E402

SMALL = {"jobs": 3, "pool": 3}
LARGE = {"jobs": 40, "pool": 60}

#: (name, who asks, path). `{job}` is the busiest job.
READS: tuple[tuple[str, str, str], ...] = (
    ("me", "owner", "/api/v1/auth/me"),
    ("jobs", "owner", "/api/v1/jobs"),
    ("jobs, one team member", "recruiter", "/api/v1/jobs"),
    ("job", "owner", "/api/v1/jobs/{job}"),
    ("job, one team member", "recruiter", "/api/v1/jobs/{job}"),
    ("job candidates", "owner", "/api/v1/jobs/{job}/candidates?page_size=50"),
    ("job candidates, one team member", "recruiter", "/api/v1/jobs/{job}/candidates?page_size=50"),
    ("job pipeline", "owner", "/api/v1/pipeline/jobs/{job}/candidate-pipeline"),
    ("job team", "owner", "/api/v1/jobs/{job}/team"),
    ("job people picker", "owner", "/api/v1/jobs/{job}/team/candidates"),
    ("job skills", "owner", "/api/v2/assessments/jobs/{job}/skills"),
    ("job setup", "owner", "/api/v2/assessments/jobs/{job}/setup"),
    ("job analyses", "owner", "/api/v2/vhint/jobs/{job}/analyses"),
    ("approvals", "owner", "/api/v1/approvals"),
    ("dashboard summary", "owner", "/api/v1/dashboard/summary"),
    ("dashboard candidates", "owner", "/api/v1/dashboard/candidates"),
    ("intelligence overview", "owner", "/api/v1/intelligence/overview"),
    ("intelligence alerts", "owner", "/api/v1/intelligence/alerts"),
    ("intelligence filters", "owner", "/api/v1/intelligence/filters"),
    ("staff", "owner", "/api/v1/companies/me/staff"),
    ("departments", "owner", "/api/v1/companies/departments"),
    ("emails", "owner", "/api/v1/emails"),
    ("search", "owner", "/api/v1/search?q=Engineer"),
    ("billing overview", "owner", "/api/v1/billing/overview"),
    ("portal jobs", "candidate", "/api/v1/portal/jobs"),
    ("portal applications", "candidate", "/api/v1/portal/applications"),
    ("portal updates", "candidate", "/api/v1/portal/updates"),
)


def _refuse_anything_but_the_test_stack() -> None:
    url = make_url(get_settings().database_url)
    if url.host not in ("127.0.0.1", "localhost") or not (url.database or "").startswith("readypick_test"):
        raise SystemExit(f"bench: refused, {url.host}/{url.database} is not the local test database")


async def _company(sessions: Any, size: dict[str, int]) -> worlds.World:
    """One customer of this size. Its first applicant applied to every job, and
    its recruiter is on every job's team."""
    built = await worlds.build("ranked_pool", {"pool.size": size["pool"]}, sessions=sessions)
    tenant, profile = built.id("tenant"), built.id("pool_candidate_0_profile")
    async with sessions() as session, session.begin():
        async with superadmin_scope(session):
            await worlds._seed_staff(session, built, key="recruiter", tenant=tenant, role="recruiter")
            jobs = [built.id("job")]
            for index in range(1, size["jobs"]):
                job = await worlds._seed_job(
                    session, built, key=f"job_{index}", tenant=tenant,
                    created_by=None, title=f"Platform Engineer {index}",
                )
                jobs.append(job)
                await worlds._seed_staff(session, built, key=f"staff_{index}", tenant=tenant, role="interview_manager")
                await worlds._seed_link(
                    session, built, key=f"extra_link_{index}", tenant=tenant, job=job,
                    candidate=built.id("pool_candidate_0"), profile=profile,
                )
            for job in jobs:
                await session.execute(
                    sa.text(
                        "INSERT INTO job_assignments (id, tenant_id, job_id, user_id, assignment_role, active, "
                        "permissions_json) VALUES (:id, :t, :j, :u, 'recruiter', true, '{}'::jsonb)"
                    ),
                    {"id": str(uuid.uuid4()), "t": str(tenant), "j": str(job), "u": str(built.id("recruiter"))},
                )
    async with sessions() as session, session.begin():
        async with superadmin_scope(session):
            owner = (
                await session.execute(
                    sa.text("SELECT id FROM users WHERE tenant_id = :t AND role = 'client' LIMIT 1"), {"t": str(tenant)}
                )
            ).scalar_one()
            await session.execute(sa.text("ANALYZE"))
    built.ids["owner"] = owner
    return built


def _headers(built: worlds.World, who: str) -> dict[str, str]:
    role = {"owner": "client", "recruiter": "recruiter", "candidate": "candidate"}[who]
    user = built.id("candidate_user") if who == "candidate" else built.id(who)
    tenant = None if who == "candidate" else built.id("tenant")
    token = create_access_token(user, role, tenant, audience=audience_for_role(role))
    return {"Authorization": f"Bearer {token}"}


async def _ask(client: httpx.AsyncClient, built: worlds.World, who: str, path: str) -> dict[str, Any]:
    started = time.perf_counter()
    response = await client.get(path.format(job=built.id("job")), headers=_headers(built, who))
    elapsed = (time.perf_counter() - started) * 1000
    timing = response.headers.get("server-timing", "")
    return {
        "status": response.status_code,
        "ms": elapsed,
        "queries": int(response.headers.get("x-query-count", -1)),
        "sql_ms": float(timing.rsplit("dur=", 1)[-1]) if "sql;dur=" in timing else 0.0,
        "bytes": len(response.content),
    }


def _percentile(values: list[float], q: float) -> float:
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, round(q * (len(ordered) - 1)))]


async def run(samples: int) -> dict[str, Any]:
    _refuse_anything_but_the_test_stack()
    from app.main import app
    from app.core.db import get_engine

    sessions = worlds.session_factory()
    small, large = await _company(sessions, SMALL), await _company(sessions, LARGE)
    results: dict[str, Any] = {}
    try:
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://localhost", timeout=60.0
        ) as client:
            for name, who, path in READS:
                cold = await _ask(client, large, who, path)
                warm = [await _ask(client, large, who, path) for _ in range(samples)]
                await _ask(client, small, who, path)
                few = await _ask(client, small, who, path)
                times = [item["ms"] for item in warm]
                results[name] = {
                    "status": sorted({cold["status"], few["status"], *(item["status"] for item in warm)}),
                    "queries_small": few["queries"],
                    "queries_large": warm[-1]["queries"],
                    "cold_ms": round(cold["ms"], 1),
                    "p50_ms": round(statistics.median(times), 1),
                    "p95_ms": round(_percentile(times, 0.95), 1),
                    "p99_ms": round(_percentile(times, 0.99), 1),
                    "sql_p50_ms": round(statistics.median(item["sql_ms"] for item in warm), 1),
                    "kb": round(warm[-1]["bytes"] / 1024, 1),
                }
    finally:
        await worlds.teardown(small, sessions=sessions)
        await worlds.teardown(large, sessions=sessions)
        await get_engine().dispose()
    return results


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--samples", type=int, default=40)
    parser.add_argument("--json", help="also write the results here")
    args = parser.parse_args()
    results = asyncio.run(run(args.samples))
    print(f"{'route':<34}{'status':<8}{'queries':<10}{'cold':>8}{'p50':>8}{'p95':>8}{'p99':>8}{'sql50':>8}{'KB':>8}")
    failed = []
    for name, row in results.items():
        grows = row["queries_large"] > row["queries_small"]
        print(
            f"{name:<34}{','.join(map(str, row['status'])):<8}"
            f"{str(row['queries_small']) + '>' + str(row['queries_large']):<10}"
            f"{row['cold_ms']:>8}{row['p50_ms']:>8}{row['p95_ms']:>8}{row['p99_ms']:>8}{row['sql_p50_ms']:>8}{row['kb']:>8}"
            f"{'  GROWS' if grows else ''}"
        )
        if grows or row["status"] != [200]:
            failed.append(name)
    if args.json:
        with open(args.json, "w", encoding="utf-8") as handle:
            json.dump({"samples": args.samples, "routes": results}, handle, indent=1)
    if failed:
        print("FAIL: " + ", ".join(failed))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
