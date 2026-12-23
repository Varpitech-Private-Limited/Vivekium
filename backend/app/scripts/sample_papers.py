"""Write sample assessment papers with the REAL models and print the checks.

    python -m app.scripts.sample_papers --out DIR [--role "Finance Manager"]

An operator's quality check (docs/spec/HARNESS.md): the same writer, blind
checker, rounds and rules a candidate's paper goes through
(`assessment_paper.generation.fill`), for ten roles over the five levels. It
needs the model keys, costs real calls, and reads and writes no database: the
jobs, resumes and projects below are invented.

It writes one JSON file a role, WITH the keys, for a person to read. The printed
checks say a paper is sound by the rules; only a person can say it is good.
Exit code 1 when any paper is incomplete or fails a check.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import pathlib
import time
import uuid
from dataclasses import dataclass

from app.services.assessment_contract import AssessmentContract, ContractSkill
from app.services.assessment_paper import blueprint as bp
from app.services.assessment_paper import generation, verify, writing
from app.services.assessment_paper.inputs import PaperInputs, PersonalContext, personal_context


@dataclass(frozen=True)
class Role:
    title: str
    level: str
    is_it: bool
    summary: str
    outcome: str
    leaders: str
    must: tuple[str, ...]
    nice: tuple[str, ...]
    behavioural: tuple[str, ...]
    resume: str
    #: (name, what it was). The name must never reach a question.
    project: tuple[str, str]


ROLES = (
    Role("Software Engineer", "Entry Level", True,
         "Builds and fixes services in Python for an online pharmacy.",
         "Ship small, tested changes every week.", "People who say early when something is wrong.",
         ("Python", "SQL", "Git"), ("REST APIs",), ("Ownership", "Clear communication"),
         "Computer science graduate. Six month internship on a food delivery backend.",
         ("Tiffin Tracker", "A web app that shows a mess's daily menu and counts orders.")),
    Role("Data Engineer", "Junior", True,
         "Runs the daily pipelines behind a lender's risk reports.",
         "Risk reports land before the morning meeting.", "Engineers who find the cause, not the symptom.",
         ("SQL", "Python", "Data modelling"), ("Airflow",), ("Attention to detail", "Prioritisation"),
         "Two years on reporting pipelines at a retail bank. Moved nightly jobs to a scheduler.",
         ("LedgerLens", "Compares card settlements with the ledger and lists the breaks.")),
    Role("HR Executive", "Entry Level", False,
         "Runs hiring coordination and joining for a hospital group.",
         "Every joiner is ready to work on day one.", "People who keep confidences.",
         ("Recruitment coordination", "Labour law basics"), ("HR software",), ("Discretion", "Empathy"),
         "MBA in HR. Internship arranging campus interviews.",
         ("Campus Connect", "A study of why offers were declined at one college.")),
    Role("Production Chemist", "Junior", False,
         "Runs tablet batches in a regulated plant.",
         "No batch rejected for a documentation error.", "People who stop the line when a limit is missed.",
         ("Good manufacturing practice", "Batch documentation"), ("Process validation",), ("Integrity", "Calm under pressure"),
         "B.Pharm. Eighteen months in granulation and compression.",
         ("CoatRight", "Reduced coating defects on one tablet by changing the spray rate.")),
    Role("Civil Site Engineer", "Junior", False,
         "Runs daily execution on a residential tower.",
         "Each floor cycle finished on its planned date.", "Engineers who never hide a site problem.",
         ("Reinforced concrete work", "Quantity estimation", "Site safety"), ("AutoCAD",), ("Coordination", "Accountability"),
         "Diploma and B.E. Civil. Two years on a flyover package.",
         ("Kaveri Flyover", "Supervised the pile caps and the pier concreting.")),
    Role("Finance Manager", "Managerial", False,
         "Owns the monthly close and cash planning for a manufacturer.",
         "Books closed by the third working day.", "Managers who build a team that does not need them.",
         ("Financial reporting", "Working capital management", "Internal controls"), ("ERP systems",),
         ("Delegation", "Judgement"),
         "Chartered Accountant. Nine years, the last three leading a team of five.",
         ("CashBridge", "A weekly cash forecast shared with the plant heads.")),
    Role("Nursing Ward Manager", "Managerial", False,
         "Leads a forty bed medical ward across three shifts.",
         "Fewer medication errors and lower staff turnover.", "Leaders who protect patients first.",
         ("Patient safety", "Staff rostering"), ("Clinical audit",), ("Delegation", "Conflict handling"),
         "Registered nurse for eleven years, charge nurse for four.",
         ("SafeRounds", "An hourly round checklist that cut falls on one ward.")),
    Role("Sales Director", "Leadership", False,
         "Leads four regional teams selling industrial equipment.",
         "Grow the northern region without cutting price.", "Leaders who trade the quarter for the year when needed.",
         ("Sales strategy", "Channel management", "Forecasting"), ("Key account planning",),
         ("People development", "Cross team influence"),
         "Seventeen years in industrial sales, six leading more than one region.",
         ("North Star Dealers", "Rebuilt a dealer network after two large exits.")),
    Role("Head of Engineering", "Leadership", True,
         "Leads six product teams and the platform they share.",
         "Halve customer facing incidents while the product keeps shipping.", "Leaders who design teams, not heroics.",
         ("System design at scale", "Organisation design"), ("Cloud cost management",),
         ("Hiring and growing leaders", "Decision making"),
         "Fifteen years, the last five leading eighty engineers.",
         ("Monolith Exit", "Split one large payments application into owned services.")),
    Role("Chief Legal and Risk Officer", "CXO", False,
         "Owns law, compliance and enterprise risk for a listed lender.",
         "A regulator's review closed without a penalty.", "A voice the board trusts when the news is bad.",
         ("Corporate governance", "Regulatory strategy"), ("Capital markets law",), ("Board judgement", "Integrity"),
         "Twenty two years, general counsel of two listed companies.",
         ("Clearwater Merger", "Led the regulatory approvals for a merger of two lenders.")),
)


def _inputs(role: Role) -> tuple[PaperInputs, PersonalContext]:
    skills = tuple(
        ContractSkill(
            id=uuid.uuid4(), name=name, bucket=bucket, priority=rank,
            evidence_line=f"Has applied {name.lower()} to real work and can explain the result.",
        )
        for bucket, names in (("must_have", role.must), ("nice_to_have", role.nice), ("behavioural", role.behavioural))
        for rank, name in enumerate(names, start=1)
    )
    contract = AssessmentContract(
        job_id=uuid.uuid4(), version=1, locked=True, skills=skills, role_summary=role.summary,
        digest="sample", grade="sample", locked_at=None,
    )
    inputs = PaperInputs(
        contract=contract, title=role.title, level=role.level, level_inferred=False, is_it=role.is_it,
        role_family=bp.skill_key(role.title), job_description=role.summary, outcomes=(role.outcome,),
        leadership=({"from": "Company leadership", "text": role.leaders},),
    )
    name, about = role.project
    personal = personal_context(
        parsed={}, resume_text=role.resume, passages=(role.resume,), project_evidence=f"{name}: {about}",
        project_names=(name,), degraded=(),
    )
    return inputs, personal


async def write_paper(role: Role) -> dict:
    """One role's paper, its checks, and what the rounds had to redo."""
    inputs, personal = _inputs(role)
    blueprint = bp.blueprint_for(role.level, is_it=role.is_it)
    slots = bp.plan(blueprint, inputs.contract.skills)
    draft = generation.Draft(units=verify.units_of(slots))
    started = time.monotonic()

    async def _nothing_to_keep() -> None:
        return None

    await generation.fill(None, draft, inputs, personal, [], after_round=_nothing_to_keep)
    paper = writing.sealed(draft.units, draft.filled)
    return {
        "role": role.title, "level": role.level,
        "checks": verify.checks(blueprint, slots, paper, project_names=personal.project_names),
        "rounds": draft.rounds, "seconds": round(time.monotonic() - started),
        "reading_minutes": round(verify.minutes(draft.filled)),
        "missing": [unit.key for unit in draft.missing], "redone": draft.degraded, "paper": paper,
        # The code's own reason each unconfirmed question was last refused for.
        "why_missing": {unit.key: draft.revisions[unit.key].reason if unit.key in draft.revisions
                        else "not written yet" for unit in draft.missing},
    }


async def run(roles: tuple[Role, ...], out: pathlib.Path) -> bool:
    out.mkdir(parents=True, exist_ok=True)
    sound = True
    for role in roles:
        result = await write_paper(role)
        name = bp.skill_key(f"{role.level} {role.title}").replace(" ", "-")
        (out / f"{name}.json").write_text(json.dumps(result, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
        failed = [check for check, passed in result["checks"].items() if not passed]
        sound = sound and not failed
        print(f"{'PASS' if not failed else 'FAIL'}  {role.level}, {role.title}")
        print(f"      rounds {result['rounds']}, {result['seconds']} s to write, about {result['reading_minutes']} minutes to answer")
        print(f"      refused and redone: {len(result['redone'])}")
        for check in failed:
            print(f"      failed: {check}")
        if result["missing"]:
            print(f"      missing: {', '.join(result['missing'])}")
    return sound


def main() -> int:
    parser = argparse.ArgumentParser(description="Write sample assessment papers with the real models.")
    parser.add_argument("--out", type=pathlib.Path, required=True, help="where the papers, with their keys, are written")
    parser.add_argument("--role", choices=[role.title for role in ROLES], help="one role only")
    args = parser.parse_args()
    roles = tuple(role for role in ROLES if args.role in (None, role.title))
    return 0 if asyncio.run(run(roles, args.out)) else 1


if __name__ == "__main__":
    raise SystemExit(main())
