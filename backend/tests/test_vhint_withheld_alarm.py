"""The alarm on a withheld V-HINT statement counts the line Siddhi actually writes.

PLAN-p5 P5-D8: an uncited statement no longer fails the scoring task; it is
withheld, the report is flagged, and `prism.statement_withheld_for_review` is
logged at ERROR "which a CloudWatch metric filter and alarm watch". That second
half is Terraform, and a metric filter over a log line is exactly the kind of
coupling that breaks in silence: rename the token and the filter matches
nothing, the metric reads zero, and the alarm reports a healthy system.

So both halves are read here and compared, and the filter is checked against
the log group the scoring task writes to (the scoring queue's worker).
"""
from __future__ import annotations

import re
from pathlib import Path

_REPO = Path(__file__).resolve().parents[2]
_NEW_SCORING_TF = _REPO / "infra" / "modules" / "observability" / "scoring.tf"


def test_the_filter_reads_the_log_group_the_scoring_task_writes_to() -> None:
    """The new deployment: scoring runs in the worker that consumes the scoring
    queue (rebuild 3.5), and the alarm reads exactly that worker's log group."""
    from app.workers import registry

    assert registry.resolve("pickready.run_functional_assessment").queue is registry.Queue.SCORING
    scoring = _NEW_SCORING_TF.read_text(encoding="utf-8")
    assert '"prism.statement_withheld_for_review"' in scoring.replace("\\", "")
    assert re.search(r"log_group_name\s*=\s*var\.scoring_log_group_name\b", scoring)
    production = (_REPO / "infra" / "production" / "main.tf").read_text(encoding="utf-8")
    assert re.search(
        r'scoring_log_group_name\s*=\s*"/aws/lambda/\$\{module\.functions\.functions'
        r'\[module\.functions\.queue_consumers\["scoring"\]\]\.name\}"',
        production,
    )
