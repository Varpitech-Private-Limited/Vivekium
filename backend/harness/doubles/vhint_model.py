"""A scripted model for the V-HINT prompts (`services/vhint/prose`, Agent D,
and the two set-up suggestions). It answers from what it was sent, inside every
rule, and keeps each request so a test can read what a model was told.

`spoil(kind, attempt, reply)` may change a draft: that is how a test makes one
break a rule. Agent D's kinds are the part keys and "summary".
"""
from __future__ import annotations

import itertools
import json
from collections import Counter
from collections.abc import Callable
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
        self, *, grade: str = "High", spoil: Callable[[str, int, dict], Any] | None = None,
    ) -> None:
        #: The grade word every sub-parameter is given.
        self.grade = grade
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
        if payload.get("task") == "part":
            return payload["part"]["key"], self._part(payload)
        if payload.get("task") == "summary":
            return "summary", self._summary()
        if "joining" in payload or "stay" in payload:
            return "join_stay", {
                key: {"remark": self._prose(spec.REMARKS_MIN_WORDS + 5),
                      "questions": self._probes()}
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

    def _source(self, payload: dict, item: dict) -> str:
        """The questions prepared for the item, else the first answered one."""
        if item["linked"]:
            return ", ".join(item["linked"])
        answered = [q["ref"] for q in payload["questions"] if q["answer"] != "No answer was given."]
        return answered[0] if answered else ""

    def _part(self, payload: dict) -> dict:
        key = payload["part"]["key"]
        results = key == "performance_outcomes"
        return {
            "items": [
                {"key": item["key"], "grade": self.grade, "proof": "Shown",
                 "source": f"Resume, {self._source(payload, item)}".rstrip(", "),
                 "remark": self._prose(spec.REMARKS_MIN_WORDS + 5), "reason": None,
                 "reached": "Reached" if results else None, "area": "delivery" if results else None}
                for item in payload["part"]["items"]
            ],
            "remark": self._prose(spec.REMARKS_MIN_WORDS + 5),
            "quote": None,
            "questions": self._probes(),
            "resume_claims": [{"claim": self._sentence(), "answers": self._sentence(), "result": "Supported"}]
            if key == "job_requirements" else [],
            "after_joining": {"grade": self.grade, "proof": "Only stated", "source": "Q1",
                              "remark": self._prose(spec.REMARKS_MIN_WORDS + 5), "reason": None}
            if results else None,
        }

    def _summary(self) -> dict:
        return {
            "remark": self._prose(spec.REMARKS_MIN_WORDS + 5),
            "strengths": [self._sentence() for _ in range(3)],
            "confirm": self._probes()[:2],
            "first_90_days": [
                {"period": period, "support": self._sentence(), "agree": self._sentence()}
                for period in ("First 30 days", "Days 31 to 60", "Days 61 to 90", "By day 90")
            ],
            "conversation_remark": self._prose(spec.REMARKS_MIN_WORDS + 5),
            "clarity": {"grade": "High", "remark": self._prose(spec.REMARKS_MIN_WORDS + 5)},
        }
