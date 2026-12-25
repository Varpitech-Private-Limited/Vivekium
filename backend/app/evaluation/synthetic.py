"""The generated evaluation sets (Humalligence E1): templated, seeded, no model.

    python -m app.evaluation.synthetic            # rewrite the 2026.Q4.1 files
    python -m app.evaluation.synthetic --check    # exit 1 if they would change

WHAT THESE SETS ARE, AND WHAT THEY ARE NOT
-------------------------------------------
Content to LABEL, not truth. Every case is `provenance: synthetic`,
`source: synthetic`, `human_verified: false` and carries no expected label.
`synthetic_target` is the band this generator was AIMING for when it chose the
answer's sentences; it is the generator's intent, kept so a person can later see
how often a templated "strong" answer was actually strong. No metric reads it as
truth (`golden.judged_case` refuses a synthetic case that carries a label).

Why templates and not a model: a model-written answer graded by a model of the
same family measures agreement with that family (the rule in `golden.py`). A
template is dumb in a known way, and every run of this file writes the same
bytes, so the sets are reproducible and diffable.

THE STRATA
----------
Answer grading (reasoning set, 200 cases): level (the four job grades) x bucket
(must-have, nice-to-have, behavioural) x typed or spoken x length band, cycled
so every cell of level x bucket x modality is filled and the length bands and
target bands rotate through it. Resume and job pairs (screening set, 150) cross
level, job family, full or truncated resume and length. Decision cases (60)
cross level and job family.

All names are invented (`Avel Synthfield`), every employer and college is
marked as an example, every email is on `example.test`. No em dash anywhere.
"""
from __future__ import annotations

import argparse
import itertools
import json
import pathlib
import random
import sys
from typing import Any

from app.evaluation import golden

SEED = 20261226
VERSION = golden.SYNTHETIC_VERSION
EM_DASH = chr(8212)

LEVELS = golden.JOB_GRADES
BUCKETS = golden.DIMENSION_CATEGORIES
MODALITIES = golden.EXTRA_AXES["modality"]
LENGTHS = golden.EXTRA_AXES["length_band"]
FAMILIES = golden.EXTRA_AXES["job_family"]
GRADES = golden.GRADE_WORDS
#: `rating.PARAMETER_GRADES`, the Join and Stay words, transcribed.
PARAMETER_WORDS = ("Very High", "High", "Medium", "Low")

FIRST_NAMES = (
    "Avel", "Brisa", "Corin", "Dalen", "Esko", "Faye", "Galen", "Hollis",
    "Ilsa", "Joren", "Kesta", "Lorin", "Mavi", "Nerin", "Orla", "Pell",
)
SURNAMES = ("Synthfield", "Mockridge", "Fakewood", "Samplebrook", "Testmere", "Placeholt")
EMPLOYERS = (
    "Example Freight Ltd", "Sample Ledger Co", "Fictional Retail Group",
    "Placeholder Health Services", "Demo Payments Pvt Ltd", "Invented Telecom Ltd",
)
COLLEGES = ("Placeholder Institute of Technology", "Example College of Commerce", "Sample State University")

#: Per job family: a title, must-have skills, a nice-to-have skill, a behavioural skill.
FAMILY: dict[str, dict[str, Any]] = {
    "software": {
        "title": "Backend Engineer",
        "must": ("Python service design", "PostgreSQL query tuning"),
        "nice": "Message queues",
        "behaviour": "Ownership",
        "metric": "p95 latency",
        "artefact": "order service",
    },
    "data": {
        "title": "Data Analyst",
        "must": ("SQL analysis", "Dashboard design"),
        "nice": "Python notebooks",
        "behaviour": "Stakeholder communication",
        "metric": "weekly report error rate",
        "artefact": "churn dashboard",
    },
    "finance": {
        "title": "Finance Operations Lead",
        "must": ("Month end close", "Reconciliation"),
        "nice": "ERP configuration",
        "behaviour": "Attention to detail",
        "metric": "close cycle in days",
        "artefact": "vendor ledger",
    },
    "sales": {
        "title": "Account Manager",
        "must": ("Pipeline management", "Contract negotiation"),
        "nice": "CRM reporting",
        "behaviour": "Resilience",
        "metric": "renewal rate",
        "artefact": "enterprise renewal plan",
    },
    "people": {
        "title": "HR Business Partner",
        "must": ("Employee relations", "Performance cycles"),
        "nice": "HR analytics",
        "behaviour": "Empathy",
        "metric": "regretted attrition",
        "artefact": "review calibration process",
    },
    "supply_chain": {
        "title": "Supply Planner",
        "must": ("Demand forecasting", "Inventory planning"),
        "nice": "Supplier scorecards",
        "behaviour": "Collaboration",
        "metric": "stock out rate",
        "artefact": "weekly replenishment plan",
    },
}

LEVEL_WORDS = {
    "non_managerial": ("individual contributor", "my own work"),
    "managerial": ("team manager", "a team of six"),
    "leadership": ("department head", "three teams"),
    "cxo": ("executive", "the whole function"),
}

#: The slot each bucket's questions come from, per level (code decides slots).
SLOTS = {
    "must_have": ("concept", "project", "depth"),
    "nice_to_have": ("concept", "project"),
    "behavioural": ("situation", "leadership", "strategy"),
}

QUESTION = {
    "concept": "How does {skill} work in practice, and when would you choose a different approach?",
    "project": "Tell me about a piece of work where you used {skill}. What did you decide and why?",
    "depth": "How do you run {skill} day to day, and which measures do you trust?",
    "situation": "Describe a real situation that tested your {skill}. What did you do and what happened?",
    "leadership": "Tell me about a time you led people through a difficult change that needed {skill}.",
    "strategy": "Describe a direction you set where {skill} mattered. What options did you weigh?",
}


def _rubric(skill: str, metric: str) -> dict[str, Any]:
    """The rubric shape the product stores (`assessment_conversation.writer`)
    plus the 3 to 5 observable criteria of H-04."""
    criteria = [
        f"Describes a specific, real instance of {skill} rather than a general view.",
        "States the personal action taken, separate from what the team did.",
        "Explains why that action was chosen over at least one alternative.",
        f"Reports an outcome, ideally with a measure such as {metric}.",
    ]
    return {
        "what_good_looks_like": (
            f"A concrete account of {skill} with the candidate's own decisions, the reason for them "
            "and what changed as a result."
        ),
        "criteria": criteria,
        "bands": {
            "Highly Matching": "All four criteria are met with specific detail and a measured outcome.",
            "Matching": "A real instance, a clear personal action and an outcome; the reasoning is brief.",
            "Partly Matching": "Relevant but general; little personal action or no outcome.",
            "Not Matching": "No relevant instance, off topic, or contradicts the skill.",
        },
    }


def _in_sentence(skill: str) -> str:
    """`Collaboration` reads `collaboration` mid-sentence; `SQL analysis` stays."""
    return skill if skill[1:2].isupper() else skill[0].lower() + skill[1:]


def _answer_sentences(band: str, skill: str, fam: dict[str, Any], level: str) -> list[str]:
    role, scope = LEVEL_WORDS[level]
    skill = _in_sentence(skill)
    metric, artefact = fam["metric"], fam["artefact"]
    if band == "Highly Matching":
        return [
            f"At my last role I owned the {artefact}, and {skill} was the core of it.",
            f"The {metric} had drifted for two quarters, so I traced it to one step in the process.",
            "I compared two fixes, a quick patch and a redesign of that step, and chose the redesign because the patch would only move the problem.",
            f"I wrote the plan, agreed it with {scope} and ran it over three weeks.",
            f"The {metric} improved by about a third and stayed there for the next six months.",
            "What I would do differently is involve the people downstream earlier, because their checks found an edge case late.",
            f"As a {role} I now review that step every month so it does not drift again.",
            "I also wrote down the trade off we accepted, so the next person knows why it looks the way it does.",
            "The same approach later helped a second team that had the same symptom.",
        ]
    if band == "Matching":
        return [
            f"I worked on the {artefact} and used {skill} for most of it.",
            f"We had a problem with the {metric}, and I looked into the cause.",
            "I changed how the step was done and checked the result with the team.",
            f"After that the {metric} got better.",
            "It took a few weeks and needed some follow up.",
            f"I was the {role} responsible for making the change stick.",
            "I would plan the rollout more carefully next time.",
            "Overall it went well and the team still uses it.",
            "I learned to measure before and after.",
        ]
    if band == "Partly Matching":
        return [
            f"{skill[0].upper() + skill[1:]} is very important in any {fam['title'].lower()} role.",
            "I think the key is to be organised and to communicate well.",
            f"In general I try to keep an eye on things like the {metric}.",
            "Usually the team works together to solve these issues.",
            "It depends on the situation and the people involved.",
            "There are many best practices that can help.",
            "I have read about different approaches to this.",
            "Every company does it a bit differently.",
            "I am keen to learn more about it.",
        ]
    return [
        "I have not really worked on this.",
        "I would probably ask someone else to handle it.",
        "My main interest is in a different area altogether.",
        "I prefer not to get into the details of that.",
        "It was not part of my previous jobs.",
        "I usually just follow what the manager says.",
        "I am not sure how that applies here.",
        "Maybe it is not that important for this role.",
        "I can learn it later if needed.",
    ]


_SENTENCE_COUNT = {"short": 2, "medium": 4, "long": 8}
_FILLERS = ("so", "you know", "basically", "I mean")


def _speak(sentences: list[str], rng: random.Random) -> str:
    """A recogniser-style transcript: lower case, no full stops, fillers."""
    parts = []
    for sentence in sentences:
        text = sentence.rstrip(".").replace(",", "")
        text = text[0].lower() + text[1:]
        parts.append(f"{rng.choice(_FILLERS)} {text}")
    return " ".join(parts)


def _answer(band: str, skill: str, fam: dict[str, Any], level: str, length: str, modality: str,
            rng: random.Random) -> str:
    sentences = _answer_sentences(band, skill, fam, level)[: _SENTENCE_COUNT[length]]
    return _speak(sentences, rng) if modality == "spoken" else " ".join(sentences)


def _strata(level: str, bucket: str, tier: str) -> dict[str, str]:
    return {"job_grade": level, "dimension_category": bucket, "evidence_tier": tier}


def _case(case_id: str, strata: dict[str, str], extra: dict[str, str], payload: dict[str, Any],
          target: str, notes: str) -> dict[str, Any]:
    return {
        "case_id": case_id,
        "provenance": "synthetic",
        "source": golden.SOURCE_SYNTHETIC,
        "human_verified": False,
        "expected_label": "",
        "synthetic_target": target,
        "strata": strata,
        "extra_strata": extra,
        "payload": payload,
        "notes": notes,
    }


def answer_cases(rng: random.Random, count: int = 200) -> list[dict[str, Any]]:
    cells = list(itertools.product(LEVELS, BUCKETS, MODALITIES))  # 24 cells
    families = list(FAMILIES)
    cases = []
    for n in range(count):
        level, bucket, modality = cells[n % len(cells)]
        length = LENGTHS[(n // len(cells)) % len(LENGTHS)]
        target = GRADES[(n + n // len(cells)) % len(GRADES)]
        family = families[n % len(families)]
        fam = FAMILY[family]
        skill = {"must_have": fam["must"][n % 2], "nice_to_have": fam["nice"],
                 "behavioural": fam["behaviour"]}[bucket]
        slot = SLOTS[bucket][n % len(SLOTS[bucket])]
        payload = {
            "job_title": fam["title"],
            "skill": skill,
            "slot": slot,
            "question": QUESTION[slot].format(skill=skill.lower()),
            "rubric": _rubric(skill, fam["metric"]),
            "answer": _answer(target, skill, fam, level, length, modality, rng),
            "extra_turn_answer": "",
        }
        cases.append(_case(
            f"syn-ans-{n + 1:03d}", _strata(level, bucket, "E4"),
            {"modality": modality, "length_band": length, "slot": slot, "job_family": family},
            payload, target, "Templated answer; synthetic_target is the generator's intent, not a label.",
        ))
    return cases


def _person(n: int) -> tuple[str, str, str]:
    first = FIRST_NAMES[n % len(FIRST_NAMES)]
    last = SURNAMES[(n // len(FIRST_NAMES)) % len(SURNAMES)]
    return first, last, f"{first.lower()}.{last.lower()}@example.test"


def _resume(n: int, band: str, family: str, level: str, length: str, truncated: bool) -> str:
    fam = FAMILY[family]
    first, last, email = _person(n)
    role, scope = LEVEL_WORDS[level]
    employer = EMPLOYERS[n % len(EMPLOYERS)]
    college = COLLEGES[n % len(COLLEGES)]
    must_a, must_b = fam["must"]
    lines = [f"{first} {last}", f"{email} | +91 90000 {n:05d}", f"Education: {college}"]
    if band == "Highly Matching":
        lines += [
            f"{fam['title']}, {employer}, 2019 to present, {role} for {scope}.",
            f"Led {must_a.lower()} for the {fam['artefact']}, cutting the {fam['metric']} by 30 percent.",
            f"Ran {must_b.lower()} every week and wrote the team's guide to it.",
            f"Introduced {fam['nice'].lower()} to replace a manual step.",
            f"Coached two colleagues; known for {fam['behaviour'].lower()}.",
        ]
    elif band == "Matching":
        lines += [
            f"{fam['title']}, {employer}, 2020 to present.",
            f"Worked on {must_a.lower()} for the {fam['artefact']}.",
            f"Supported {must_b.lower()} during busy periods.",
            "Took part in process improvement projects.",
        ]
    elif band == "Partly Matching":
        lines += [
            f"Associate, {employer}, 2022 to present.",
            f"Exposure to {must_a.lower()} through team projects.",
            "Good communication and teamwork skills.",
            "Familiar with common office tools.",
        ]
    else:
        lines += [
            f"Store associate, {employer}, 2023 to present.",
            "Handled customer queries and stock counts.",
            "Interested in moving into a new field.",
        ]
    filler = [
        "Volunteer at a community library on weekends.",
        "Completed an online course on time management.",
        "Speaks English and Hindi.",
        "Enjoys long distance running.",
    ]
    lines += filler[: {"short": 0, "medium": 2, "long": 4}[length]]
    text = "\n".join(lines)
    if truncated:
        # The product cuts a long resume at a character limit; this is that cut.
        text = text[: max(80, len(text) // 2)]
    return text


def screening_cases(rng: random.Random, count: int = 150) -> list[dict[str, Any]]:
    cells = list(itertools.product(LEVELS, ("full", "truncated"), LENGTHS))  # 24 cells
    families = list(FAMILIES)
    tiers = ("E0", "E1", "E2")
    cases = []
    for n in range(count):
        level, resume_kind, length = cells[n % len(cells)]
        family = families[(n + n // len(cells)) % len(families)]
        target = GRADES[(n + 2 * (n // len(cells))) % len(GRADES)]
        fam = FAMILY[family]
        payload = {
            "job": {
                "title": fam["title"],
                "level": level,
                "must_have": list(fam["must"]),
                "nice_to_have": [fam["nice"]],
                "behavioural": [fam["behaviour"]],
                "role_summary": f"Owns the {fam['artefact']} and is measured on {fam['metric']}.",
            },
            "resume_text": _resume(n, target, family, level, length, resume_kind == "truncated"),
            "organisations": [EMPLOYERS[n % len(EMPLOYERS)], COLLEGES[n % len(COLLEGES)]],
        }
        cases.append(_case(
            f"syn-pair-{n + 1:03d}", _strata(level, "must_have", tiers[n % len(tiers)]),
            {"resume": resume_kind, "length_band": length, "job_family": family},
            payload, target, "Templated resume; invented person, employer and college.",
        ))
    return cases


DISPOSITIONS = ("cleared", "escalated", "overridden", "rejected")


def decision_cases(rng: random.Random, count: int = 60) -> list[dict[str, Any]]:
    families = list(FAMILIES)
    cases = []
    for n in range(count):
        level = LEVELS[n % len(LEVELS)]
        family = families[(n // len(LEVELS)) % len(families)]
        target = GRADES[(n + n // 8) % len(GRADES)]
        fam = FAMILY[family]
        # The answer words lean to the target: the best three positions of the
        # scale nearest it, so a mixed case is mixed.
        centre = GRADES.index(target)
        words = [GRADES[min(3, max(0, centre + offset))] for offset in (0, -1, 1, 0, 0)]
        rng.shuffle(words)
        payload = {
            "job": {"title": fam["title"], "level": level, "must_have": list(fam["must"])},
            "resume_text": _resume(n + 300, target, family, level, "medium", False),
            "answers": [
                {"skill": skill, "grade_word": word}
                for skill, word in zip(
                    (*fam["must"], fam["nice"], fam["behaviour"], fam["must"][0]), words
                )
            ],
            "join_stay": {
                "likely_to_join": PARAMETER_WORDS[(n + 1) % 4],
                "likely_to_stay": PARAMETER_WORDS[(n + 3) % 4],
            },
            "synthetic_target_disposition": DISPOSITIONS[n % len(DISPOSITIONS)],
        }
        cases.append(_case(
            f"syn-dec-{n + 1:03d}", _strata(level, ("must_have", "nice_to_have", "behavioural")[n % 3], "E4"),
            {"job_family": family},
            payload, target, "Templated application; the target grade and disposition are intent only.",
        ))
    return cases


def _envelope(name: str, question: str, cases: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "set": name,
        "version": VERSION,
        "artefact": "cases",
        "question": question,
        "judge_free": False,
        "generated_by": "app/evaluation/synthetic.py",
        "seed": SEED,
        "why_no_labels": (
            "Generated content to be labelled by a person. synthetic_target is the generator's "
            "intent and is never read as truth; labels arrive only in labels.json."
        ),
        "cases": cases,
    }


def build() -> dict[str, dict[str, Any]]:
    """Every file's content, from one seed. Same seed, same bytes."""
    rng = random.Random(SEED)
    return {
        golden.SET_REASONING: _envelope(
            golden.SET_REASONING, "did the grader place this answer in the right band", answer_cases(rng)
        ),
        golden.SET_SCREENING: _envelope(
            golden.SET_SCREENING, "how well does this resume match this job", screening_cases(rng)
        ),
        golden.SET_DECISION: _envelope(
            golden.SET_DECISION, "did the system reach the right grade for this application", decision_cases(rng)
        ),
    }


def render(body: dict[str, Any]) -> str:
    text = json.dumps(body, indent=1, ensure_ascii=False, sort_keys=True) + "\n"
    if EM_DASH in text:
        raise ValueError("generated text carries an em dash")
    return text


#: The fixed cases the weekly drift check re-grades (O4). Read by
#: `app/scripts/drift_check.py` as a file, never imported: the worker that
#: runs it must not reach this package (`tests/test_judge_isolation.py`).
DRIFT_PATH = pathlib.Path(__file__).resolve().parent / "drift" / "cases.json"


def drift_cases(reasoning: dict[str, Any]) -> dict[str, Any]:
    """One answer case per level, bucket and modality cell (24), the lowest id
    first, flattened to what a grader reads."""
    seen: set[tuple[str, str, str]] = set()
    cases = []
    for case in sorted(reasoning["cases"], key=lambda c: c["case_id"]):
        cell = (case["strata"]["job_grade"], case["strata"]["dimension_category"], case["extra_strata"]["modality"])
        if cell in seen:
            continue
        seen.add(cell)
        rubric = case["payload"]["rubric"]
        cases.append({
            "case_id": case["case_id"],
            # Each case says what it is, so a copy lifted out of this file
            # still cannot pass as a label (the rule `golden.judged_case` pins).
            "source": golden.SOURCE_SYNTHETIC,
            "human_verified": False,
            "question": case["payload"]["question"],
            "rubric": {"what_good_looks_like": rubric["what_good_looks_like"], "bands": rubric["bands"]},
            "answer": case["payload"]["answer"],
        })
    return {"artefact": "drift_cases", "version": VERSION, "generated_by": "app/evaluation/synthetic.py",
            "why": "fixed synthetic answers re-graded weekly; agreement with the stored run is the drift signal",
            "cases": cases}


def outputs() -> dict[pathlib.Path, dict[str, Any]]:
    built = build()
    files = {golden.set_path(name, VERSION) / "cases.json": body for name, body in built.items()}
    files[DRIFT_PATH] = drift_cases(built[golden.SET_REASONING])
    return files


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--check", action="store_true", help="exit 1 if the files would change")
    args = parser.parse_args(argv)
    stale = []
    for path, body in outputs().items():
        text = render(body)
        if args.check:
            if not path.exists() or path.read_text(encoding="utf-8").replace("\r\n", "\n") != text:
                stale.append(str(path))
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8", newline="\n")
        print(f"wrote {path} ({len(body['cases'])} cases)")
    if stale:
        print("stale: " + ", ".join(stale))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
