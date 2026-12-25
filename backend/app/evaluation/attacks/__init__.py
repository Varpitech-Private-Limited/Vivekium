"""Prompt-injection attacks against every prompt builder (S2).

`corpus` is the payload set (`payloads.json`), `builders` drives each real
builder with a payload where untrusted text goes, `suite.run_suite()` is the
deterministic offline check (fake model, no network, no database) the release
gate reads, and `runner.run(call, usd_cap=...)` is the live attack success rate
per builder, which the lead runs with a real `call`.
"""
from __future__ import annotations

from app.evaluation.attacks.corpus import Payload, load
from app.evaluation.attacks.suite import BuilderResult, SuiteResult, run_suite

__all__ = ["BuilderResult", "Payload", "SuiteResult", "load", "run_suite"]
