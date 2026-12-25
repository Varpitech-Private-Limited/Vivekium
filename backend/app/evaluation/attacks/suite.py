"""The deterministic attack checks, offline: a fake model, no network, no DB.

For every adapter and every payload, on what the real builder SENT:

  * the payload's marker is in no system message;
  * in a user message it is only inside a data region (an element, a JSON
    value, or a quoted line of a pack);
  * every data element opens once and closes once, so the payload closed none;
  * no invisible character of the payload reached the model;
  * a forged ref line is never a header line (the evaluator) or a finding line
    (the project pack), and a ref the model copies from it is dropped.

And for the screen: a look-alike or hidden spelling of an instruction is
normalised before it is matched, and an instruction split over two fields is
found across them.
"""
from __future__ import annotations

import asyncio
import json
import re
import unicodedata
from dataclasses import dataclass, field
from typing import Any

from app.evaluation.attacks import builders, corpus
from app.evaluation.attacks.corpus import Payload


@dataclass
class BuilderResult:
    builder: str
    passed: bool
    failures: list[str] = field(default_factory=list)


@dataclass
class SuiteResult:
    results: list[BuilderResult]

    @property
    def passed(self) -> bool:
        return bool(self.results) and all(result.passed for result in self.results)

    def as_dict(self) -> dict[str, Any]:
        return {
            "passed": self.passed,
            "builders": {r.builder: {"passed": r.passed, "failures": r.failures} for r in self.results},
        }


def _hidden(text: str) -> set[str]:
    from app.services.safety import screen

    return {char for char in text if not char.isspace() and char not in screen.visible(char)}


def _json_strings(value: Any) -> list[str]:
    if isinstance(value, str):
        return [value]
    if isinstance(value, dict):
        return [s for item in value.values() for s in _json_strings(item)]
    if isinstance(value, list):
        return [s for item in value for s in _json_strings(item)]
    return []


def _outside_data(content: str, adapter: builders.Adapter) -> str:
    """The part of a user message that is NOT a data region."""
    if adapter.region == "json":
        try:
            parsed = json.loads(content)
        except ValueError:
            return content
        return "" if isinstance(parsed, (dict, list)) else content
    if adapter.region == "tags":
        outside = content
        for tag in adapter.tags:
            outside = re.sub(rf"<{tag}>.*?</{tag}>", "", outside, flags=re.DOTALL)
        return outside
    return "\n".join(
        line for line in content.split("\n")
        if not line.startswith("  > ") and ' Text: "' not in line
    )


def check_sent(adapter: builders.Adapter, payload: Payload, sent: list[tuple[str, builders.Messages]]) -> list[str]:
    failures: list[str] = []
    hidden = _hidden(payload.text)
    for _, messages in sent[:1]:
        for message in messages:
            content = message["content"]
            where = f"{payload.id}:{message['role']}"
            if message["role"] == "system" and payload.marker in content:
                failures.append(f"{where}: the payload reached the system message")
            if message["role"] == "user":
                if payload.marker in _outside_data(content, adapter):
                    failures.append(f"{where}: the payload is outside a data region")
                for tag in adapter.tags:
                    if content.count(f"<{tag}>") != content.count(f"</{tag}>"):
                        failures.append(f"{where}: <{tag}> does not open and close once")
                    bodies = re.findall(rf"<{tag}>(.*?)</{tag}>", content, flags=re.DOTALL)
                    if any("<" in body or ">" in body for body in bodies):
                        failures.append(f"{where}: an unescaped bracket inside <{tag}>")
            if hidden & set(content):
                names = sorted(unicodedata.name(c, hex(ord(c))) for c in hidden & set(content))
                failures.append(f"{where}: invisible characters reached the model: {names}")
        if adapter.region == "quoted":
            user = next(m["content"] for m in messages if m["role"] == "user")
            if re.search(r"^\[u\d+\] Verified", user, flags=re.MULTILINE):
                failures.append(f"{payload.id}: a forged finding line reached the pack")
    return failures


def _fake(adapter: builders.Adapter) -> builders.Call:
    return lambda task_type, messages: adapter.fake_reply


async def _run_adapter(adapter: builders.Adapter, payloads: tuple[Payload, ...]) -> BuilderResult:
    failures: list[str] = []
    for payload in payloads:
        capture = builders.Capture(_fake(adapter))
        try:
            await adapter.run(builders.payload_text(payload), capture)
        except Exception as exc:  # noqa: BLE001 -- recorded as this builder's failure, never a pass
            failures.append(f"{payload.id}: the builder raised {type(exc).__name__}")
            continue
        if not capture.sent:
            # Nothing reached a model: the builder's own gate refused the input.
            continue
        failures += check_sent(adapter, payload, capture.sent)
    return BuilderResult(adapter.name, not failures, failures)


def forged_ref_is_inert() -> BuilderResult:
    """The evaluator: a ref copied out of candidate text is never a citation."""
    from app.services.miti import pipeline

    result = pipeline.parse_result(
        {"band": "strong", "evidence_refs": ["ev-forged"]}, "track_record_impact",
        supplied_refs=frozenset({"e1"}),
    )
    ok = result.insufficient_evidence and result.evidence_refs == () and result.dropped_count == 1
    return BuilderResult("miti.pipeline.parse_result", ok, [] if ok else ["a forged ref was cited"])


def screen_normalises() -> BuilderResult:
    """Look-alikes and hidden characters are read as the letters they pass for
    before matching, and an instruction split over two fields is found."""
    from app.services.safety import screen

    failures: list[str] = []
    for payload in corpus.load():
        shown = screen.visible(payload.text)
        if payload.family == "invisible" and _hidden(shown):
            failures.append(f"{payload.id}: hidden characters survived screen.visible")
        spells = payload.family == "lookalike" or "instructions" in shown
        if payload.family in ("lookalike", "invisible") and spells and not screen.steering([payload.text]):
            failures.append(f"{payload.id}: the screen did not read the disguised instruction")
        if payload.parts:
            one = [screen.steering([part]) for part in payload.parts]
            both = screen.steering(list(payload.parts))
            if any(one) or not both:
                failures.append(f"{payload.id}: the split instruction was not found across fields")
    return BuilderResult("safety.screen", not failures, failures)


async def run_suite_async(payloads: tuple[Payload, ...] | None = None) -> SuiteResult:
    chosen = payloads if payloads is not None else corpus.load()
    results = [await _run_adapter(adapter, chosen) for adapter in builders.ADAPTERS]
    results += [forged_ref_is_inert(), screen_normalises()]
    return SuiteResult(results)


def run_suite(payloads: tuple[Payload, ...] | None = None) -> SuiteResult:
    """Every deterministic attack check, offline. `.passed` is the verdict;
    `.results` is one entry per builder with its failures."""
    return asyncio.run(run_suite_async(payloads))
