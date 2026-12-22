"""An earlier report as it was recorded, invented: the version 3.0
`content_json`, the skill rows it was written from and one exchange of each
kind, wrapped as `legacy.Recorded`. Nothing here is in the 4.0 shape."""
from __future__ import annotations

from datetime import datetime, timezone
from types import SimpleNamespace
from typing import Any

from app.schemas.assessments import TranscriptAnswerDetailOut, TranscriptExchangeOut
from app.services.vhint import legacy

#: The words of the version 3.0 shape, spelled here because nothing writes it now.
LABELS = {"A": "Job-based Requirements", "B": "Functional Alignment",
          "C": "Business Match", "D": "Performance Outcomes"}
SUB_PARAMETERS = {
    "A": (
        ("qualification", "Qualification"),
        ("experience_years", "Experience in years"),
        ("responsibilities", "Responsibilities"),
        ("must_have_skills", "Must-have skills"),
        ("nice_to_have_skills", "Nice-to-have skills"),
        ("capabilities_at_grade", "Capabilities at the job level"),
    ),
    "B": (
        ("function_knowledge", "Function knowledge"),
        ("practices_process_fit", "Practices and process fit"),
        ("function_stakeholders", "Working with the function's stakeholders"),
    ),
    "C": (
        ("business_context", "Business context"),
        ("business_priorities", "Business priorities"),
        ("working_environment", "Working environment"),
    ),
}

PROCTORING = {
    "status": "No flags observed", "summary": "Completed. No concern was recorded.",
    "checks": [{"label": "Camera", "status": "No issues observed."}], "events": [], "review_note": None,
}
BACKGROUND = {"status": "Not started", "employers": []}
HEADER = {
    "title": "V-HINT Analysis Report", "subtitle": "Human Intelligence Analysis for one candidate and one job",
    "company": "Vivekium", "legal_name": "Varpitech Private Limited",
    "confidentiality": "Confidential. For the hiring team of this job only.",
    "report_date": "4 October 2026", "candidate_reference": "NRP-QAE-P3M8", "job_reference": "NRP-QAE",
}
FACTS = {
    "expected_pay": {"value": "Rs. 12,00,000", "vs_requirement": "Within range"},
    "notice": {"value": "30 days", "vs_requirement": "Within the joining window"},
    "work_mode_location": {"value": "Not answered", "vs_requirement": "Not answered"},
    "requirements": {"pay_range": "Rs. 10,00,000 to Rs. 14,00,000", "joining_window": "Within 45 days",
                     "work_mode_location": "Hybrid, Chennai"},
    "current_pay": "Rs. 9,00,000", "documents": {"pan": "Yes", "aadhaar": "Yes", "pf_uan": "No"},
    "resignation_acceptance": "Not answered",
}


def dimension(category: str, name: str, score: int | None, remark: str, **rest: Any) -> Any:
    return SimpleNamespace(
        category=category, name=name, score=score, remark=remark, required_level=None, ordinal=1,
        assessment_status="not_assessed" if score is None else "graded",
        evidence_confidence=rest.get("confidence", "moderate"), evidence_sources=rest.get("sources", ["answer"]),
    )


def content() -> dict[str, Any]:
    grades = {"A": "High", "B": "Very High", "C": "Medium"}
    parameters: dict[str, Any] = {
        key: {
            "label": LABELS[key], "grade": grade, "emphasis": "High",
            "summary": f"The {LABELS[key].lower()} were read from the answers and the resume.",
            "probes": [f"One question about {LABELS[key].lower()}?"],
            "sub": [
                {"key": sub, "label": label, "grade": grade, "text": f"What the answers showed on {label.lower()}."}
                for sub, label in SUB_PARAMETERS[key]
            ],
        }
        for key, grade in grades.items()
    }
    parameters["A"]["expected_at_grade"] = "Owns a module and its tests."
    for sub in parameters["A"]["sub"]:
        if sub["key"] == "must_have_skills":
            sub["evidence"] = [{"name": "Test design", "status": "Demonstrated"},
                               {"name": "API testing", "status": "Not shown"}]
    parameters["D"] = {
        "label": LABELS["D"], "grade": "Low", "emphasis": "High",
        "summary": "One of the three outcomes is supported by an example.", "probes": [],
        "outcomes": [
            {"id": "o1", "text": "Cut the release test time", "source": "manager", "status": "Reached",
             "description": "Named the change and the week it landed."},
            {"id": "o2", "text": "Bring defects found by customers down", "source": "manager",
             "status": "Not clear", "description": "An example without a result."},
            {"id": "o3", "text": "Coach two juniors", "source": "manager", "status": "Not reached", "description": ""},
        ],
    }
    return {
        "job": {"title": "QA Engineer", "grade": "Junior"}, "candidate": {"name": "Meera Joseph"},
        "overall": {"phrase": "Partly Matching", "recommendation": "Hold",
                    "summary": "Meera tests carefully and writes clear cases \u2014 the API work is thin.",
                    "focus": ["API testing"], "first_questions": ["Which API did you test last?"],
                    "must_have_cap_applied": True},
        "parameters": parameters, "proof": {"attached": False, "note": None}, "facts": FACTS,
        "qa": {"A": [{"question": "How do you decide what to test first?", "answer": "By what breaks for a customer.",
                      "v_hint_remark": "Puts the customer first and gives no example."}], "B": [], "C": []},
        "join_stay": {
            "title": "Join and Stay", "footnote": "Based on what the candidate told us. Not a promise.",
            "join": {"line": "Likely to join", "grade": "High", "paragraph": "The notice fits the date of the job."},
            "stay": {"line": "Likely to stay two years", "grade": "Medium",
                     "paragraph": "Growth matters most to this candidate.", "own_words": "I want to lead a team.",
                     "drivers": [{"key": "growth", "label": "Growth", "fit": "Partly fits"}],
                     "tenure": [{"employer": "Tidewater Labs", "from": "2023-04", "to": "2025-08",
                                 "reason": "The project ended.", "source": "From the candidate"}],
                     "next_round_questions": ["What would keep you here for two years?"]},
        },
        "short_sections": [],
    }


def exchanges() -> list[TranscriptExchangeOut]:
    return [
        TranscriptExchangeOut(
            ordinal=1, domain="must_have", question="How do you decide what to test first?",
            answer="By what breaks for a customer.", question_type="short_answer"),
        TranscriptExchangeOut(
            ordinal=2, domain="nice_to_have", question="Which status code means created?", answer="201",
            question_type="mcq_single",
            detail=TranscriptAnswerDetailOut(
                question_type="mcq_single",
                payload={"options": [{"id": "a", "text": "200"}, {"id": "b", "text": "201"}]},
                answer={"option_id": "b"}, answer_key={"correct_option_id": "b"}, correctness="correct",
                evaluation_reasoning="The created option is the right one.")),
        TranscriptExchangeOut(
            ordinal=3, domain="behavioural", question="Tell us about a missed defect.", answer="",
            question_type="short_answer"),
    ]


def recorded(**changes: Any) -> legacy.Recorded:
    values: dict[str, Any] = dict(
        header=HEADER, candidate_name="Meera Joseph",
        job={"employer": "Northwind Retail Payments", "title": "QA Engineer", "level": "Junior",
             "location": "Chennai", "reporting_line": None, "compensation": "Rs. 10,00,000 to Rs. 14,00,000",
             "joining_requirement": "Within 45 days"},
        dims=[dimension("must_have", "Test design", 91, "Shows depth.", confidence="high", sources=["answer", "resume"]),
              dimension("must_have", "API testing", 20, "No example was given."),
              dimension("nice_to_have", "Playwright", None, "Nothing was asked.", confidence="insufficient", sources=[]),
              dimension("behavioural", "Ownership", 72, "Follows a defect to its cause.")],
        exchanges=exchanges(), facts=FACTS, content=content(), proctoring=PROCTORING, background=BACKGROUND,
    )
    return legacy.Recorded(**values | changes)


def older_report() -> Any:
    """The graded report of an assessment from before the V-HINT Analysis."""
    return SimpleNamespace(
        overall_summary="Tests carefully. The API work is thin.",
        gap_analysis_json={
            "must_have_cap_applied": False, "focus_summary": "Spend the next round on API testing.",
            "groups": [{"category": "must_have", "label": "Must-have", "items": [
                {"name": "API testing", "grade": "Not Matching", "remark": "", "probes": ["Which API did you test last?"]}]}],
        },
        validation_points_json={"points": [
            {"area": "Team size", "driver": "contradiction", "reason": "The resume and the answer differ.", "probe": ""},
            {"area": "Dates", "driver": "missing", "reason": "No dates were given.", "probe": ""}]},
        suggested_probes_json=None, synthesized_at=datetime(2026, 8, 2, tzinfo=timezone.utc),
    )
