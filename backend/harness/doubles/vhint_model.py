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

OUTCOMES = [
    {"text": "Keep the nightly pipelines on time"},
    {"text": "Cut the repeat incidents"},
    {"text": "Hand over the on-call rota"},
    {"text": "Keep month-end close on schedule"},
    {"text": "Coach the junior engineers"},
]

_HOW = ("careful", "early", "direct", "patient", "thorough", "practical", "open", "steady")
_WHAT = ("review", "handover", "estimate", "message", "decision", "check", "plan", "record")
_WHO = ("the lenders", "the support team", "a new colleague", "the finance lead", "the night shift")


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
        self._words = itertools.product(_WHO, _HOW, _WHAT)

    def _sentence(self) -> str:
        who, how, what = next(self._words)
        return f"The work shows a {how} {what} that reached {who} before the deadline did any harm."

    def _prose(self, words: int) -> str:
        text = self._sentence()
        while len(text.split()) < words:
            text += " " + self._sentence()
        return text

    def _probes(self) -> list[str]:
        return [f"Which {what} did you change last, and why?" for what in _WHAT[:spec.PROBE_MIN]]

    def told(self, kind: str) -> list[dict]:
        return [payload for name, payload in self.requests if name == kind]

    async def __call__(self, task_type, messages, *args, **kwargs) -> str:
        return self.answer(messages)

    def answer(self, messages) -> str:
        self._words = itertools.product(_WHO, _HOW, _WHAT)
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
                "strengths": [self._sentence()], "gaps": [self._sentence()],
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
        return "outcomes", {"outcomes": [o["text"] for o in OUTCOMES]}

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
                line["id"]: {"finding": self._sentence(), "consequence": self._sentence()}
                for line in lines
            },
            "groups": {g["key"]: self._prose(spec.GROUP_MIN_WORDS) for g in payload["groups"]},
            "remarks": self._prose(spec.REMARKS_MIN_WORDS + 5),
            "contradictions": [
                {"line": line["id"], "text": "The resume claims this and the answers do not show it."}
                for line in lines if line["may_contradict"]
            ],
            "assumptions": [],
            "probes": self._probes(),
        }
