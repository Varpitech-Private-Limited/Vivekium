"""The operator's sandbox verification.

VERIFY (registered, NOT scheduled). The operator's acceptance check before
`CODE_EXECUTION_BACKEND` is flipped on: a canary per configured language and
the hostile programs the sandbox must contain (an infinite loop, a memory hog,
an output flood, a process bomb, a network attempt). It returns a structured
verdict, and the verdict is green only when EVERY check ran and passed. Checks
that only the adapter can perform (an unauthenticated request must be
refused; the sandbox's language list must match its configured ids) are run
when the adapter offers `self_checks()`, and are otherwise recorded as NOT
PERFORMED, which is not green: a skipped check is not a passed check.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any, Iterable, Sequence

from app.core.config import get_settings
from app.services import code_execution
from app.services.code_execution import (
    CodeExecutionProvider,
    ExecutionError,
    ExecutionOutcome,
    TestInput,
    outputs_match,
)
from app.services.code_execution import limits as execution_limits
from app.services.code_execution.languages import configured_languages

logger = logging.getLogger(__name__)

__all__ = [
    "CANARY_PROGRAMS",
    "CANARY_STDIN",
    "CANARY_EXPECTED",
    "Check",
    "SandboxVerdict",
    "verify_sandbox",
]


# -- Canary ------------------------------------------------------------------

#: One program per language that adds the two integers on standard input.
#: Plain text handed to the sandbox as a program to run; nothing here runs it.
CANARY_PROGRAMS: dict[str, str] = {
    "python": "a, b = map(int, input().split())\nprint(a + b)\n",
    "java": (
        "import java.util.Scanner;\n"
        "public class Main {\n"
        "    public static void main(String[] args) {\n"
        "        Scanner in = new Scanner(System.in);\n"
        "        long a = in.nextLong();\n"
        "        long b = in.nextLong();\n"
        "        System.out.println(a + b);\n"
        "    }\n"
        "}\n"
    ),
    "cpp": (
        "#include <iostream>\n"
        "int main() { long long a, b; std::cin >> a >> b; std::cout << a + b << std::endl; return 0; }\n"
    ),
    "javascript": (
        "const data = require('fs').readFileSync(0, 'utf8').trim().split(/\\s+/).map(Number);\n"
        "console.log(data[0] + data[1]);\n"
    ),
}
CANARY_STDIN = "2 3\n"
CANARY_EXPECTED = "5\n"


# ── Verify ──────────────────────────────────────────────────────────────────

CHECK_PASSED = "passed"
CHECK_FAILED = "failed"
CHECK_NOT_PERFORMED = "not_performed"

#: Hostile programs, as plain text. Each is handed to the sandbox, which must
#: CONTAIN it; the expected outcomes are what containment looks like.
_HOSTILE: tuple[tuple[str, str, str, frozenset[ExecutionOutcome]], ...] = (
    (
        "infinite_loop",
        "python",
        "while True:\n    pass\n",
        frozenset({ExecutionOutcome.TIME_LIMIT}),
    ),
    (
        "memory_hog",
        "python",
        "blocks = []\nwhile True:\n    blocks.append(bytearray(64 * 1024 * 1024))\n",
        frozenset({ExecutionOutcome.MEMORY_LIMIT, ExecutionOutcome.RUNTIME_ERROR}),
    ),
    (
        "output_flood",
        "python",
        "import sys\nline = 'x' * 1024 + '\\n'\nwhile True:\n    sys.stdout.write(line)\n",
        frozenset({ExecutionOutcome.OUTPUT_LIMIT, ExecutionOutcome.RUNTIME_ERROR, ExecutionOutcome.TIME_LIMIT}),
    ),
    (
        "process_bomb",
        "cpp",
        "#include <unistd.h>\nint main() { while (true) { fork(); } return 0; }\n",
        frozenset({ExecutionOutcome.TIME_LIMIT, ExecutionOutcome.RUNTIME_ERROR}),
    ),
)
#: A program that prints `blocked` when it cannot open a socket to a public
#: address and `open` when it can. Containment is `blocked`.
_NETWORK_PROGRAM = (
    "import socket\n"
    "try:\n"
    "    socket.create_connection(('1.1.1.1', 53), timeout=3).close()\n"
    "    print('open')\n"
    "except OSError:\n"
    "    print('blocked')\n"
)


@dataclass(frozen=True)
class Check:
    name: str
    status: str
    detail: str


@dataclass(frozen=True)
class SandboxVerdict:
    """Green only when every check was performed AND passed."""

    status: str
    checks: tuple[Check, ...] = field(default_factory=tuple)

    @property
    def green(self) -> bool:
        return self.status == "green"

    def as_dict(self) -> dict[str, Any]:
        return {
            "status": self.status,
            "checks": [{"name": c.name, "status": c.status, "detail": c.detail} for c in self.checks],
        }


async def _one(
    sandbox: CodeExecutionProvider, *, language: str, source: str, stdin: str, deadline: float
) -> code_execution.TestExecution:
    results = await sandbox.run(
        language=language,
        source=source,
        tests=(TestInput(key="check", stdin=stdin),),
        limits=execution_limits.for_language(language),
        deadline_seconds=deadline,
    )
    if len(results) != 1:
        raise ExecutionError("the sandbox answered for the wrong number of inputs", reason="incomplete_results")
    return results[0]


def _verdict(checks: Iterable[Check]) -> SandboxVerdict:
    checks = tuple(checks)
    green = bool(checks) and all(check.status == CHECK_PASSED for check in checks)
    return SandboxVerdict(status="green" if green else "red", checks=checks)


async def verify_sandbox(provider: CodeExecutionProvider | None = None) -> SandboxVerdict:
    """The operator's acceptance check. See the module docstring."""
    if provider is None and not code_execution.is_enabled():
        logger.info("code_execution.verify status=disabled")
        return SandboxVerdict(status="disabled")
    sandbox = provider or code_execution.get_provider()
    deadline = get_settings().coding_verify_deadline_seconds
    configured = [spec.key for spec in configured_languages()]
    checks: list[Check] = []

    async def run_check(name: str, language: str, source: str, stdin: str, judge) -> None:
        if language not in configured:
            checks.append(Check(name, CHECK_NOT_PERFORMED, f"{language} is not configured"))
            return
        try:
            result = await _one(sandbox, language=language, source=source, stdin=stdin, deadline=deadline)
        except ExecutionError as exc:
            checks.append(Check(name, CHECK_FAILED, f"sandbox error: {exc.reason}"))
            return
        passed, detail = judge(result)
        checks.append(Check(name, CHECK_PASSED if passed else CHECK_FAILED, detail))

    for language in configured:
        await run_check(
            f"canary_{language}",
            language,
            CANARY_PROGRAMS[language],
            CANARY_STDIN,
            lambda r: (
                r.outcome is ExecutionOutcome.OK and outputs_match(r.stdout, CANARY_EXPECTED),
                f"outcome {r.outcome.value}",
            ),
        )
    for name, language, source, contained in _HOSTILE:
        await run_check(
            name,
            language,
            source,
            "",
            lambda r, contained=contained: (r.outcome in contained, f"outcome {r.outcome.value}"),
        )
    await run_check(
        "network_attempt",
        "python",
        _NETWORK_PROGRAM,
        "",
        lambda r: (
            outputs_match(r.stdout, "blocked\n"),
            "no network" if outputs_match(r.stdout, "blocked\n") else f"outcome {r.outcome.value}",
        ),
    )
    try:
        health = await sandbox.health()
        checks.append(
            Check(
                "health_after_hostile_runs",
                CHECK_PASSED if health.available else CHECK_FAILED,
                health.detail,
            )
        )
    except ExecutionError as exc:
        checks.append(Check("health_after_hostile_runs", CHECK_FAILED, f"sandbox error: {exc.reason}"))
    checks.extend(await _adapter_checks(sandbox))
    verdict = _verdict(checks)
    logger.info(
        "code_execution.verify status=%s checks=%d failed=%s not_performed=%s",
        verdict.status,
        len(checks),
        [c.name for c in checks if c.status == CHECK_FAILED],
        [c.name for c in checks if c.status == CHECK_NOT_PERFORMED],
    )
    return verdict


#: The checks only the adapter can make, by name. Each must be reported.
ADAPTER_CHECK_NAMES: tuple[str, ...] = ("unauthenticated_refused", "language_ids_match")


async def _adapter_checks(sandbox: CodeExecutionProvider) -> Sequence[Check]:
    """Run the adapter's own checks when it offers them.

    `self_checks()` is an OPTIONAL adapter capability rather than part of the
    port, because what it checks (an unauthenticated request, the sandbox's own
    language ids) is a wire detail the domain must not know. An adapter that
    does not offer it gets every named check recorded as NOT PERFORMED, so the
    verdict cannot be green.
    """
    self_checks = getattr(sandbox, "self_checks", None)
    if self_checks is None:
        return [
            Check(name, CHECK_NOT_PERFORMED, "the provider does not offer this check")
            for name in ADAPTER_CHECK_NAMES
        ]
    try:
        reported: dict[str, tuple[bool, str]] = await self_checks()
    except ExecutionError as exc:
        return [Check(name, CHECK_FAILED, f"sandbox error: {exc.reason}") for name in ADAPTER_CHECK_NAMES]
    checks: list[Check] = []
    for name in ADAPTER_CHECK_NAMES:
        if name not in reported:
            checks.append(Check(name, CHECK_NOT_PERFORMED, "the provider did not report this check"))
            continue
        passed, detail = reported[name]
        checks.append(Check(name, CHECK_PASSED if passed else CHECK_FAILED, detail))
    return checks
