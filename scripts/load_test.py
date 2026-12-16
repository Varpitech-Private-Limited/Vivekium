"""Small controlled load test of the live site (owner decision W-42, 2026-12-16).

About 25 simulated visitors for 15 minutes, read-only public pages only: no sign-in,
no writes, no paid AI work. Stop at any time with Ctrl+C or by creating the stop
file; the run also stops itself when more than 20 percent of the last minute's
requests fail. Prints one JSON summary at the end.

    backend/.venv/Scripts/python.exe scripts/load_test.py --users 25 --minutes 15
"""

from __future__ import annotations

import argparse
import asyncio
import json
import random
import statistics
import time
from pathlib import Path

import httpx

TARGETS = (
    "https://vivekium.com/",
    "https://app.vivekium.com/api/health",
    "https://app.vivekium.com/api/v1/billing/public/plans",  # touches the database
)
STOP_FILE = Path(__file__).with_name(".load_test_stop")


async def visitor(client: httpx.AsyncClient, deadline: float, log: list, stop: asyncio.Event) -> None:
    while time.monotonic() < deadline and not stop.is_set():
        url = random.choice(TARGETS)
        start = time.monotonic()
        try:
            status = (await client.get(url)).status_code
        except httpx.HTTPError as exc:
            status = type(exc).__name__
        log.append((time.monotonic(), url, status, time.monotonic() - start))
        await asyncio.sleep(random.uniform(1, 3))


async def guard(deadline: float, log: list, stop: asyncio.Event) -> None:
    while time.monotonic() < deadline and not stop.is_set():
        await asyncio.sleep(5)
        recent = [r for r in log if r[0] > time.monotonic() - 60]
        failed = [r for r in recent if not (isinstance(r[2], int) and r[2] < 500)]
        if STOP_FILE.exists():
            stop.set(); print("stop file found")
        elif len(recent) >= 50 and len(failed) / len(recent) > 0.2:
            stop.set(); print(f"stopping: {len(failed)}/{len(recent)} failed in the last minute")


def summary(log: list) -> dict:
    out = {"requests": len(log)}
    for url in TARGETS:
        rows = [r for r in log if r[1] == url]
        times = sorted(r[3] for r in rows)
        if not times:
            continue
        out[url] = {
            "requests": len(rows),
            "errors": sum(1 for r in rows if not (isinstance(r[2], int) and r[2] < 500)),
            "p50_s": round(statistics.median(times), 3),
            "p95_s": round(times[max(0, -(-len(times) * 95 // 100) - 1)], 3),
            "max_s": round(times[-1], 3),
        }
    return out


async def main(users: int, minutes: float) -> None:
    STOP_FILE.unlink(missing_ok=True)
    deadline = time.monotonic() + minutes * 60
    log: list = []
    stop = asyncio.Event()
    async with httpx.AsyncClient(timeout=60, headers={"User-Agent": "vivekium-load-test"}) as client:
        try:
            await asyncio.gather(guard(deadline, log, stop), *(visitor(client, deadline, log, stop) for _ in range(users)))
        except asyncio.CancelledError:
            pass
    print(json.dumps(summary(log), indent=2))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--users", type=int, default=25)
    p.add_argument("--minutes", type=float, default=15)
    a = p.parse_args()
    try:
        asyncio.run(main(a.users, a.minutes))
    except KeyboardInterrupt:
        print("stopped by Ctrl+C")
