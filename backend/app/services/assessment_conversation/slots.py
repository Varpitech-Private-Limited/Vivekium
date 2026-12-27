"""The kinds of question, the job level and the rubric's slot (Final Build
Document sections 4 and 5).

There is no fixed number of questions and no slot plan: what is asked, and
when, follows the coverage ledger (`coverage`). What stays here is small:

* the four kinds of question a writer may prepare, with the time a candidate
  has for each (section 5);
* the slot a question's hidden rubric is written for (`Slot`): a rubric
  describes answers of one kind about one skill, so it is reused for every
  candidate on the job (`writer._rubric`);
* the job level and the depth of proof that is good for it.
"""
from __future__ import annotations

import unicodedata
from dataclasses import dataclass
from typing import Any

from app.services.vhint import spec

# ── The kinds of question (section 5) ────────────────────────────────────────

PAST_EXPERIENCE, WORK_SITUATION, BUSINESS, CODE_READING = "past_experience", "work_situation", "business", "code_reading"
KINDS = (PAST_EXPERIENCE, WORK_SITUATION, BUSINESS, CODE_READING)
FOLLOW_UP = "follow_up"

#: Seconds to think, to speak and to type, per kind (section 5). A code
#: reading question is a work situation.
TIMING: dict[str, dict[str, int]] = {
    PAST_EXPERIENCE: {"think": 30, "speak": 120, "type": 180},
    WORK_SITUATION: {"think": 60, "speak": 180, "type": 270},
    CODE_READING: {"think": 60, "speak": 180, "type": 270},
    BUSINESS: {"think": 90, "speak": 240, "type": 360},
    FOLLOW_UP: {"think": 15, "speak": 90, "type": 135},
}

# ── The rubric's slot ────────────────────────────────────────────────────────

CONCEPT, PROJECT, SITUATION = "concept", "project", "situation"
DEPTH, STRATEGY, LEADERSHIP = "depth", "strategy", "leadership"
SLOT_TYPES = (CONCEPT, PROJECT, SITUATION, DEPTH, STRATEGY, LEADERSHIP)
#: The rubric slot a question of each kind is graded with.
RUBRIC_SLOT: dict[str, str] = {
    PAST_EXPERIENCE: PROJECT, WORK_SITUATION: SITUATION, BUSINESS: STRATEGY, CODE_READING: CONCEPT,
}

EARLY_LEVELS = frozenset({"Entry Level", "Junior"})
#: Levels that answer one real business situation from this job (section 5).
BUSINESS_LEVELS = frozenset({"Managerial", "Leadership", "CXO"})
#: Levels never shown code (section 5).
NO_CODE_LEVELS = frozenset({"Leadership", "CXO"})

#: What good proof looks like at each level (section 5).
DEPTH_BY_LEVEL: dict[str, str] = {
    "Entry Level": "Understands the basics, learns, and explains one thing done personally",
    "Junior": "Has done the work and knows how it was checked",
    "Managerial": "Got results through a team or in a specialised area, and handled a problem",
    "Leadership": "Led a function, managed money and people, and worked across departments",
    "CXO": "Linked decisions to business results, the board or CEO, risk and the future plan",
}


@dataclass(frozen=True)
class Slot:
    """What one question's hidden rubric is written for: its kind and the skill
    it is graded under. `position` is the question's ordinal."""

    position: int
    slot: str
    skill_name: str
    competency_id: str
    phase: str = "prepared"
    angle: str = ""

    def as_json(self) -> dict[str, Any]:
        return {"position": self.position, "slot": self.slot, "skill": self.skill_name,
                "competency_id": self.competency_id, "phase": self.phase, "angle": self.angle}

    @classmethod
    def from_json(cls, row: dict[str, Any]) -> "Slot":
        return cls(int(row["position"]), row["slot"], row["skill"], str(row["competency_id"]), row["phase"],
                   str(row.get("angle") or ""))


def skill_key(name: str) -> str:
    """The same skill on two jobs, however it was typed and in any script."""
    kept = (c if c in "+#." or unicodedata.category(c)[0] in "LMN" else " " for c in name.casefold())
    return " ".join("".join(kept).split())[:255]


def level_of(job_level: str | None, grade: str) -> tuple[str, bool]:
    """The interview's level, and whether it was inferred from the contract's
    grade because the job has no level saved."""
    if job_level in spec.JOB_GRADES:
        return job_level, False
    inferred = {"managerial": "Managerial", "leadership": "Leadership", "cxo": "CXO"}
    return inferred.get(grade, "Junior"), True
