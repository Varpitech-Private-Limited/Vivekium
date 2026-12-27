"""A scripted model for the V-HINT prompts (`services/vhint/prose` and the two
set-up suggestions). It answers from what it was sent, inside every rule, and
keeps each request so a test can read what a model was told.

`spoil(kind, attempt, reply)` may change a draft: that is how a test makes one
break a rule. `areas` maps a skill to its working areas; a skill it does not
name bears on nothing.
"""
from __future__ import annotations

import itertools
import json
from collections import Counter
from collections.abc import Callable, Mapping
from typing import Any

from app.services.vhint import join_stay, spec

#: Five complete agreed results, as the company confirms them (with targets).
OUTCOMES = [
    {"text": measure, "definition": f"How well this job delivers: {measure.lower()}.",
     "how_checked": "Read from the team's monthly report.", "result_type": kind,
     "target": target, "importance": "High"}
    for measure, kind, target in (
        ("Nightly pipelines finished on time", "Time", "Every night by six"),
        ("Repeat incidents cut", "Number", "Fewer each quarter"),
        ("On-call rota handed over", "Date", "By the end of the first quarter"),
        ("Month-end close kept on schedule", "Time", "On the third working day"),
        ("Junior engineers coached to work alone", "Quality level", "Each one works alone"),
    )
]
_SUGGESTED = ("text", "definition", "how_checked", "result_type", "importance")

_HOW = ("Careful", "Early", "Direct", "Patient", "Thorough", "Practical", "Open", "Steady")
_WHAT = ("review", "handover", "estimate", "message", "decision", "check", "plan", "record")
_DID = ("reached", "helped", "protected", "steadied", "informed")
_WHO = ("lenders", "support", "newcomers", "finance", "operators", "customers", "auditors")


class Model:
    def __init__(
        self, *, areas: Mapping[str, Mapping[str, str]] | None = None, outcome: str | None = None,
        spoil: Callable[[str, int, dict], Any] | None = None,
    ) -> None:
        self.areas = areas
        self.outcome = outcome
        self.spoil = spoil
        self.calls: Counter[str] = Counter()
        self.requests: list[tuple[str, dict]] = []
        #: Never started again: no two sections of one report may share a sentence.
        self._words = itertools.cycle(itertools.product(_WHO, _DID, _WHAT, _HOW))

    def _sentence(self) -> str:
        who, did, what, how = next(self._words)
        return f"{how} {what} {did} {who} in that situation before the missed deadline did any harm."

    def _prose(self, words: int) -> str:
        text = self._sentence()
        while len(text.split()) < words:
            text += " " + self._sentence()
        return text

    def _probes(self) -> list[str]:
        asked = (next(self._words) for _ in range(spec.PROBE_MIN))
        return [f"When a {how.lower()} {what} last {did} {who}, what did you change?"
                for who, did, what, how in asked]

    def _points(self, payload: dict, *standings: str) -> list[dict]:
        ids = [p["id"] for block in payload["parameters"] for s in standings for p in block[s]]
        return [{"from": ids[:2], "text": self._sentence()}] if ids else []

    def told(self, kind: str) -> list[dict]:
        return [payload for name, payload in self.requests if name == kind]

    async def __call__(self, task_type, messages, *args, **kwargs) -> str:
        return self.answer(messages)

    def answer(self, messages) -> str:
        payload = json.loads(messages[1]["content"])
        kind, reply = self._answer(payload, messages[0]["content"])
        self.calls[kind] += 1
        self.requests.append((kind, payload))
        if self.spoil is not None:
            reply = self.spoil(kind, self.calls[kind], reply) or reply
        return json.dumps(reply)

    def _answer(self, payload: dict, system: str) -> tuple[str, dict]:
        if "questions" in payload:
            return "tag", self._tags(payload)
        if "parameter" in payload:
            return payload["parameter"]["label"], self._parameter(payload)
        if "overall" in payload:
            return "overall", {
                "narrative": self._prose(spec.REMARKS_MIN_WORDS + 5),
                "strengths": self._points(payload, "aligned"),
                "gaps": self._points(payload, "partial", "gaps"),
                "focus": [self._sentence()],
            }
        if "joining" in payload or "stay" in payload:
            return "join_stay", {
                key: {"statement": self._sentence(),
                      "rationale": self._prose(spec.REMARKS_MIN_WORDS + 5),
                      "probes": self._probes()}
                for key in ("joining", "stay") if key in payload
            }
        if "six things" in system:
            return "role_offer", {"role_offer": {
                key: {"level": "Offered", "example": "Named in the description."}
                for key in join_stay.DRIVER_KEYS
            }}
        if "level of one job" in system:
            return "level", {"level": "Managerial"}
        return "outcomes", {
            "results": [
                {("measure" if key == "text" else key): o[key] for key in _SUGGESTED}
                for o in OUTCOMES
            ],
            "capabilities": ["Teamwork"],
        }

    def _tags(self, payload: dict) -> dict:
        def area(parameter: dict, question: dict) -> str:
            if self.areas is None:
                return next(iter(parameter["areas"]))
            return self.areas.get(question["skill"], {}).get(parameter["key"], "none")

        chosen = {
            p["key"]: {q["id"]: area(p, q) for q in payload["questions"]}
            for p in payload["parameters"]
        }
        outcome = self.outcome or (payload["outcomes"] or [{"id": "none"}])[0]["id"]
        return chosen | {"outcomes": {q["id"]: outcome for q in payload["questions"]}}

    def _parameter(self, payload: dict) -> dict:
        lines = [line for group in payload["groups"] for line in group["lines"]]
        return {
            "lines": {
                line["id"]: {"finding": self._sentence(), "points": {
                    place: self._sentence()
                    for place in dict.fromkeys(e["counts_as"] for e in line["assessment"])
                    if place != "not reviewed"
                }}
                for line in lines
            },
            "groups": {g["key"]: self._prose(spec.GROUP_MIN_WORDS) for g in payload["groups"]},
            "remarks": self._prose(spec.REMARKS_MIN_WORDS + 5),
            "contradictions": [
                {"line": line["id"], "text": "Two readings differ: " + self._sentence()}
                for line in lines if line["may_contradict"]
            ],
            "assumptions": [],
            "probes": self._probes(),
        }
