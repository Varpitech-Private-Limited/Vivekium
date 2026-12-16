"""The code and the live infrastructure agree on names (TEST-11).

The suite records background work rather than running it, so a queue the code
sends to, a schedule left disabled or an alarm that watches a vendor the
product no longer uses would all pass every other test. This parses
`infra/production` and `infra/modules` as text, as `test_schedule_parity.py`
does: a plan needs an AWS account and this must hold in CI without one.

Not covered here, and owed: every `Settings` field required in production has
an environment entry on the function that needs it, and every SSM path
`secrets_bootstrap` reads exists. Add those when the settings carry a
"required in production" mark that a test can read.
"""
from __future__ import annotations

import pathlib
import re

from app.workers.registry import Queue

REPO = pathlib.Path(__file__).resolve().parents[2]
INFRA = REPO / "infra"


def _tf(folder: pathlib.Path) -> str:
    return "\n".join(p.read_text(encoding="utf-8") for p in sorted(folder.glob("*.tf")))


def test_every_queue_the_code_sends_to_exists_in_infra() -> None:
    declared = set(re.findall(r'^\s*"([\w-]+)"\s*=\s*\{\s*visibility_timeout_seconds', _tf(INFRA / "modules" / "queues"), re.M))
    assert declared, "no queues parsed: a parser that matches nothing passes by vacuum"
    assert {q.value for q in Queue} == declared


def test_production_nightly_schedules_are_enabled() -> None:
    block = re.search(r'module "schedules" \{(.*?)\n\}', _tf(INFRA / "production"), re.S)
    assert block, "infra/production: the schedules module moved or was removed"
    assert re.search(r"^\s*enabled\s*=\s*true\s*$", block.group(1), re.M), (
        "the nightly sweeps are disabled in production: the module default is false"
    )


def test_model_vendor_alarm_watches_the_routers_own_lines_not_bedrock() -> None:
    observability = _tf(INFRA / "modules" / "observability")
    router = (REPO / "backend" / "app" / "services" / "llm_router.py").read_text(encoding="utf-8")
    tokens = re.findall(r'"(llm_router\.[a-z_]+)"', observability)
    assert tokens, "no router tokens in the observability module"
    for token in tokens:
        assert f'"{token}' in router, f"{token} is no longer logged by the router"
    assert "AWS/Bedrock" not in observability, "A-32: Bedrock is withdrawn; its alarm can never fire"
