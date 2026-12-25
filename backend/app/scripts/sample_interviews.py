"""Write sample interview questions with the REAL models and print the checks.

    python -m app.scripts.sample_interviews --out DIR [--role "Finance Manager"]

An operator's quality check (docs/spec/HARNESS.md): the same plan, writer and
style check a candidate's interview goes through
(`assessment_conversation.slots`, `writer`), for ten roles over the five
levels. Every position is written, prepared and live alike (a live one here
has no earlier answers), plus the two reserves. It needs the model keys, costs
real calls, and reads and writes no database: the jobs, resumes and projects
below are invented.

It writes one JSON file a role, WITH the hidden rubrics, for a person to read.
The printed checks say an interview is sound by the rules; only a person can
say it is good. Exit code 1 when any interview is incomplete or fails a check.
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
from app.services.assessment_conversation import generation, slots, style, writer
from app.services.assessment_conversation.inputs import InterviewInputs, PersonalContext, personal_context


@dataclass(frozen=True)
class Role:
    title: str
    level: str
    summary: str
    outcome: str
    leaders: str
    must: tuple[str, ...]
    nice: tuple[str, ...]
    behavioural: tuple[str, ...]
    resume: str
    #: (name, what it was).
    project: tuple[str, str]


ROLES = (
    Role("Software Engineer", "Entry Level",
         "Builds and fixes services in Python for an online pharmacy.",
         "Ship small, tested changes every week.", "People who say early when something is wrong.",
         ("Python", "SQL", "Git"), ("REST APIs",), ("Ownership", "Clear communication"),
         "Computer science graduate. Six month internship on a food delivery backend.",
         ("Tiffin Tracker", "A web app that shows a mess's daily menu and counts orders.")),
    Role("Data Engineer", "Junior",
         "Runs the daily pipelines behind a lender's risk reports.",
         "Risk reports land before the morning meeting.", "Engineers who find the cause, not the symptom.",
         ("SQL", "Python", "Data modelling"), ("Airflow",), ("Attention to detail", "Prioritisation"),
         "Two years on reporting pipelines at a retail bank. Moved nightly jobs to a scheduler.",
         ("LedgerLens", "Compares card settlements with the ledger and lists the breaks.")),
    Role("HR Executive", "Entry Level",
         "Runs hiring coordination and joining for a hospital group.",
         "Every joiner is ready to work on day one.", "People who keep confidences.",
         ("Recruitment coordination", "Labour law basics"), ("HR software",), ("Discretion", "Empathy"),
         "MBA in HR. Internship arranging campus interviews.",
         ("Campus Connect", "A study of why offers were declined at one college.")),
    Role("Production Chemist", "Junior",
         "Runs tablet batches in a regulated plant.",
         "No batch rejected for a documentation error.", "People who stop the line when a limit is missed.",
         ("Good manufacturing practice", "Batch documentation"), ("Process validation",), ("Integrity", "Calm under pressure"),
         "B.Pharm. Eighteen months in granulation and compression.",
         ("CoatRight", "Reduced coating defects on one tablet by changing the spray rate.")),
    Role("Civil Site Engineer", "Junior",
         "Runs daily execution on a residential tower.",
         "Each floor cycle finished on its planned date.", "Engineers who never hide a site problem.",
         ("Reinforced concrete work", "Quantity estimation", "Site safety"), ("AutoCAD",), ("Coordination", "Accountability"),
         "Diploma and B.E. Civil. Two years on a flyover package.",
         ("Kaveri Flyover", "Supervised the pile caps and the pier concreting.")),
    Role("Finance Manager", "Managerial",
         "Owns the monthly close and cash planning for a manufacturer.",
         "Books closed by the third working day.", "Managers who build a team that does not need them.",
         ("Financial reporting", "Working capital management", "Internal controls"), ("ERP systems",),
         ("Delegation", "Judgement"),
         "Chartered Accountant. Nine years, the last three leading a team of five.",
         ("CashBridge", "A weekly cash forecast shared with the plant heads.")),
    Role("Nursing Ward Manager", "Managerial",
         "Leads a forty bed medical ward across three shifts.",
         "Fewer medication errors and lower staff turnover.", "Leaders who protect patients first.",
         ("Patient safety", "Staff rostering"), ("Clinical audit",), ("Delegation", "Conflict handling"),
         "Registered nurse for eleven years, charge nurse for four.",
         ("SafeRounds", "An hourly round checklist that cut falls on one ward.")),
    Role("Sales Director", "Leadership",
         "Leads four regional teams selling industrial equipment.",
         "Grow the northern region without cutting price.", "Leaders who trade the quarter for the year when needed.",
         ("Sales strategy", "Channel management", "Forecasting"), ("Key account planning",),
         ("People development", "Cross team influence"),
         "Seventeen years in industrial sales, six leading more than one region.",
         ("North Star Dealers", "Rebuilt a dealer network after two large exits.")),
    Role("Head of Engineering", "Leadership",
         "Leads six product teams and the platform they share.",
         "Halve customer facing incidents while the product keeps shipping.", "Leaders who design teams, not heroics.",
         ("System design at scale", "Organisation design"), ("Cloud cost management",),
         ("Hiring and growing leaders", "Decision making"),
         "Fifteen years, the last five leading eighty engineers.",
         ("Monolith Exit", "Split one large payments application into owned services.")),
    Role("Chief Legal and Risk Officer", "CXO",
         "Owns law, compliance and enterprise risk for a listed lender.",
         "A regulator's review closed without a penalty.", "A voice the board trusts when the news is bad.",
         ("Corporate governance", "Regulatory strategy"), ("Capital markets law",), ("Board judgement", "Integrity"),
         "Twenty two years, general counsel of two listed companies.",
         ("Clearwater Merger", "Led the regulatory approvals for a merger of two lenders.")),
)


def _inputs(role: Role) -> tuple[InterviewInputs, PersonalContext]:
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
    inputs = InterviewInputs(
        contract=contract, title=role.title, level=role.level, level_inferred=False,
        job_description=role.summary, outcomes=(role.outcome,),
        leadership=({"from": "Company leadership", "text": role.leaders},),
    )
    name, about = role.project
    personal = personal_context(
        parsed={}, resume_text=role.resume, passages=(role.resume,), project_evidence=f"{name}: {about}", degraded=(),
    )
    return inputs, personal


async def write_interview(role: Role) -> dict:
    """One role's plan, every question with its rubric, and the checks."""
    inputs, personal = _inputs(role)
    claimed = personal.claimed(inputs.contract.skills)
    plan = slots.plan_for(inputs, role.level, claimed=claimed)
    wanted = [*plan, *slots.reserves_for(inputs, role.level, claimed=claimed)]
    started = time.monotonic()
    written: dict[int, dict] = {}
    why_missing: dict[str, str] = {}
    for slot in wanted:
        asked = [(q["question"], q["competency_id"], q["slot"]) for q in written.values()]
        result = await writer.write(
            None, slot, inputs, personal, avoid=[text for text, _, _ in asked],
            related=writer.nearby(slot, asked, []), attempts=generation.PREPARE_ATTEMPTS,
        )
        key = f"{'reserve' if slot.position in slots.RESERVE_ORDINALS else 'position'}-{slot.position}"
        if result.degraded:
            why_missing[key] = "; ".join(result.reasons) or "no question came back"
        else:
            written[slot.position] = {**slot.as_json(), **result.value}
    asked = [written[s.position]["question"] for s in plan if s.position in written]
    must = {str(s.id) for s in inputs.contract.skills if s.bucket == "must_have"}
    behavioural = {str(s.id) for s in inputs.contract.skills if s.bucket == "behavioural"}
    covered = {s.competency_id for s in plan}
    checks = {
        "exact_count": len(plan) == slots.total_for(role.level),
        "every_position_written": not why_missing,
        "every_must_have_asked": must <= covered,
        "behavioural_covered": behavioural <= covered,
        "style_clean": all(not style.defects(q, asked[:n]) for n, q in enumerate(asked)),
        "rubric_complete": all(not writer.defects(q, []) for q in written.values()),
    }
    return {
        "role": role.title, "level": role.level, "checks": checks,
        "seconds": round(time.monotonic() - started),
        "missing": sorted(why_missing), "why_missing": why_missing,
        "questions": [written[s.position] for s in wanted if s.position in written],
    }


async def run(roles: tuple[Role, ...], out: pathlib.Path) -> bool:
    out.mkdir(parents=True, exist_ok=True)
    sound = True
    for role in roles:
        result = await write_interview(role)
        name = slots.skill_key(f"{role.level} {role.title}").replace(" ", "-")
        (out / f"{name}.json").write_text(json.dumps(result, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
        failed = [check for check, passed in result["checks"].items() if not passed]
        sound = sound and not failed
        print(f"{'PASS' if not failed else 'FAIL'}  {role.level}, {role.title}")
        print(f"      {len(result['questions'])} questions written in {result['seconds']} s")
        for check in failed:
            print(f"      failed: {check}")
        if result["missing"]:
            print(f"      missing: {', '.join(result['missing'])}")
    return sound


def main() -> int:
    parser = argparse.ArgumentParser(description="Write sample interview questions with the real models.")
    parser.add_argument("--out", type=pathlib.Path, required=True, help="where the questions, with their rubrics, are written")
    parser.add_argument("--role", choices=[role.title for role in ROLES], help="one role only")
    args = parser.parse_args()
    roles = tuple(role for role in ROLES if args.role in (None, role.title))
    return 0 if asyncio.run(run(roles, args.out)) else 1


if __name__ == "__main__":
    raise SystemExit(main())
