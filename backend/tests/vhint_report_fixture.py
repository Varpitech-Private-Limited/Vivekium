"""One complete V-HINT 4.0 report, invented, for the tests that read or print it.

`payload()` is the stored `content_json` of a report as the engine writes it:
every section filled, every kind of transcript item, thirty questions by
default. Change a copy for the case a test is about.
"""
from __future__ import annotations

from copy import deepcopy
from typing import Any

HIGHLY, MATCHING, PARTLY, NOT = "Highly Matching", "Matching", "Partly Matching", "Not Matching"
NOT_ASSESSED = "Not assessed"

SITUATION = (
    "The order service is slow every weekday between nine and ten in the morning. The database "
    "graph shows one processor core at its limit while the others are idle. Support has forty "
    "open complaints, a marketing campaign starts on Friday, and the last person who changed the "
    "billing job has left the company.\n\n"
    "You have access to the service logs, the slow query log and one engineer until Thursday."
)
CODE = (
    "def total(orders):\n"
    "    result = 0\n"
    "    for order in orders:\n"
    "        if order.get('status') == 'paid':\n"
    "            result += order['amount']  # the amount is in the smallest unit of the currency, never a float\n"
    "    return result\n"
)


def _line(name: str, grade: str, finding: str, *evidence: tuple[str, str, str]) -> dict[str, Any]:
    return {
        "name": name, "grade": grade, "finding": finding,
        "evidence": [dict(zip(("source", "status", "text"), row)) for row in evidence],
    }


def _parameter(key: str, label: str, purpose: str, grade: str, groups: list[dict], **rest: Any) -> dict:
    names = [(line["name"], line["grade"]) for group in groups for line in group["lines"]]
    return {
        "key": key, "label": label, "purpose": purpose, "grade": grade,
        "confidence": "Strong evidence",
        "coverage": "Assessed: every requirement of the locked job contract except Terraform.",
        "chart": [{"label": group["label"], "grade": group["grade"]} for group in groups],
        "groups": groups,
        "aligned": [name for name, word in names if word in (HIGHLY, MATCHING)],
        "partial": [name for name, word in names if word == PARTLY],
        "gaps": [name for name, word in names if word == NOT],
        "contradictions": [], "assumptions": [],
        "remarks": (
            "The answers show daily work with the same kind of service this job runs. The candidate "
            "explained a slow checkout from the query plan up, named the index that was missing and "
            "said what it cost to add.\n\nThe weaker part is infrastructure. The resume lists it and "
            "the answers stay general."
        ),
        "probes": ["Walk through the last index you added and what it cost.",
                   "Which part of the deployment did you change yourself?"],
    } | rest


def _parameters() -> list[dict[str, Any]]:
    must = {
        "key": "must_have", "label": "Must-have", "grade": MATCHING,
        "remarks": "Four of the skills this job cannot do without were shown in the answers. "
                   "Kubernetes was described and not shown in practice.",
        "lines": [
            _line("Python services", HIGHLY, "Fixed the retry bug in the coding question and explained "
                  "why the amount is never a float.",
                  ("Coding", "Observed in assessment", "The corrected function passes every check."),
                  ("Resume", "Candidate-reported", "Six years of Python at two product companies.")),
            _line("PostgreSQL query tuning", MATCHING, "Read the plan correctly and chose a partial index.",
                  ("Assessment", "Observed in assessment", "Chose the strongest option in the slow orders case.")),
            _line("Kubernetes", PARTLY, "Described a rollout and could not say what happens when the "
                  "readiness check fails.",
                  ("Resume", "Candidate-reported", "Lists a cluster migration in 2024.")),
        ],
    }
    nice = {
        "key": "nice_to_have", "label": "Nice-to-have", "grade": PARTLY,
        "remarks": "One of the two was shown.",
        "lines": [
            _line("Message queues", MATCHING, "Explained delivery at least once and how to make a consumer safe.",
                  ("Assessment", "Observed in assessment", "Selected both correct statements about retries.")),
            _line("Terraform", NOT_ASSESSED, "No question reached this skill and the resume does not name it."),
        ],
    }
    capability = {
        "key": "capabilities", "label": "Capabilities", "grade": MATCHING,
        "remarks": "Plans work in small steps and says what is not known.",
        "lines": [
            _line("Ownership of an incident", HIGHLY, "Took the page, told support what to say and wrote the note after.",
                  ("Project", "Document-supported", "The attached incident note matches the answer.")),
            _line("Working with other teams", NOT, "Every example stays inside one team.",
                  ("Assessment", "Contradictory", "The resume names a joint project the answers do not mention.")),
        ],
    }
    plain = lambda *rows: [  # noqa: E731
        {"key": f"g{at}", "label": label, "grade": grade, "remarks": remark, "lines": []}
        for at, (label, grade, remark) in enumerate(rows)
    ]
    return [
        _parameter("job_requirements", "Job-based Requirements",
                   "Role-specific requirements, divided into Must-have, Nice-to-have and Capabilities.",
                   MATCHING, [must, nice, capability],
                   contradictions=["The resume gives a team of twelve; the answer describes three people."]),
        _parameter("functional_alignment", "Functional Alignment",
                   "Alignment to the function's mandate, operating environment and leadership expectations.",
                   HIGHLY, plain(
                       ("Work of the function", HIGHLY, "The daily work described is the work of this team."),
                       ("Ways of working", MATCHING, "Reviews, small releases and an on-call rota."),
                       ("Stakeholders", MATCHING, "Has worked with product and support."),
                       ("Tools", PARTLY, "Two of the four tools in use here."))),
        _parameter("business_match", "Business Match",
                   "Relationship between the individual's experience and the employer's business context and direction.",
                   PARTLY, plain(
                       ("Industry", PARTLY, "Retail payments, close to but not the same as lending."),
                       ("Scale", MATCHING, "Similar order volume."),
                       ("Stage of the company", NOT_ASSESSED, "The company context does not state a stage.")),
                   confidence="Limited evidence",
                   assumptions=["The company context was written in March and may have changed."]),
        _parameter("performance_outcomes", "Performance Outcomes",
                   "Evidence of achievements and the individual's capacity to contribute to the role's expected outcomes.",
                   MATCHING, plain(
                       ("Cut checkout failures", HIGHLY, "Did this once, with the measure named."),
                       ("Release every week", MATCHING, "Releases weekly today.")),
                   confidence="Moderate evidence"),
    ]


def _items(count: int) -> list[dict[str, Any]]:
    base = {
        "case_title": None, "situation": None, "code": None, "answer_code": None,
        "result": None, "correct_answer": None, "explanation": None,
    }
    kinds: list[dict[str, Any]] = [
        base | {"kind": "Choose the best action", "case_title": "Slow orders every morning",
                "situation": SITUATION, "question": "What do you do first on Monday morning?",
                "answer": "Read the slow query log for the hour and compare it with the billing job.",
                "result": "Strongest choice",
                "correct_answer": "Read the slow query log for the hour and compare it with the billing job.",
                "explanation": "It finds the cause with what is at hand and changes nothing in production."},
        base | {"kind": "Choose the best action", "case_title": "Slow orders every morning",
                "situation": SITUATION, "question": "The campaign team asks for a promise by Wednesday. What do you tell them?",
                "answer": "Promise the fix for Friday.", "result": "Weak choice",
                "correct_answer": "Say what is known, what is not, and when they will hear next.",
                "explanation": "A promise before the cause is known moves the risk to the campaign."},
        base | {"kind": "Choose every correct answer", "question": "Which statements about delivery at least once are true?",
                "answer": "A message can arrive twice; the consumer has to be safe to repeat.",
                "result": "Partly right", "correct_answer": "A message can arrive twice; the consumer has to be safe to repeat; order is not promised.",
                "explanation": "Order across partitions is not part of the promise."},
        base | {"kind": "Read the code", "question": "What does this function return for an empty list, and why?",
                "code": {"language": "Python", "text": CODE}, "answer": "Zero, because the loop never runs.",
                "result": "Right", "correct_answer": "Zero", "explanation": "The starting value is returned."},
        base | {"kind": "Write the code", "question": "Return the paid total for each customer.",
                "answer": "Code submitted.", "answer_code": {"language": "Python", "text": CODE * 2},
                "result": "Workable solution",
                "explanation": "The totals are right. A missing customer raises an error instead of being skipped."},
        base | {"kind": "Written answer about your work",
                "question": "Your resume says you cut checkout failures. What did you change, and how did you know it worked?",
                "answer": "We retried every failure, also the ones the bank had declined. I split the two, retried only "
                          "the timeouts and kept the same payment key, so nobody was charged twice. Failures fell the "
                          "same week and support stopped asking."},
        base | {"kind": "Choose the correct answer", "question": "Which isolation level stops a repeated read from changing?",
                "answer": "No response recorded", "result": "No response recorded",
                "correct_answer": "Repeatable read"},
    ]
    return [kinds[at % len(kinds)] | {"number": at + 1} for at in range(count)]


def payload(questions: int = 30) -> dict[str, Any]:
    items = _items(questions)
    half = max(len(items) // 2, 1)
    prediction = {
        "grade": MATCHING, "likelihood": "High",
        "statement": "The candidate is likely to join if the offer is made this month.",
        "rationale": "The expected pay is inside the range of the job and the notice can be shortened. The "
                     "candidate asked about the team twice and named a date.",
        "signals": [{"label": "Notice period", "reading": "Sixty days, thirty with a buyout."},
                    {"label": "Pay expectation", "reading": "Inside the range of the job."}],
        "unknowns": ["Whether another offer is open."],
        "probes": ["What would make you decline an offer from us?"],
        "limits": "Based on what the candidate told us. Not a promise.",
    }
    return deepcopy({
        "report_version": "4.0", "from_earlier_assessment": False,
        "header": {
            "title": "V-HINT Analysis Report",
            "subtitle": "A reading of one person for one job, from the assessment, the resume and what was supplied.",
            "company": "Vivekium", "legal_name": "Varpitech Private Limited",
            "confidentiality": "Confidential. For the hiring team of this job only.",
            "report_date": "22 December 2026", "candidate_reference": "NRP-BKE-K7Q2",
            "job_reference": "NRP-BKE",
        },
        "candidate": {
            "name": "Kavya Raghunathan", "headline": "Backend engineer, payments and order services",
            "facts": [{"label": "Current pay, as stated", "value": "Rs. 18,00,000 a year"},
                      {"label": "Notice period, as stated", "value": "60 days"},
                      {"label": "Highest qualification", "value": "B.E. Computer Science"}],
        },
        "job": {
            "employer": "Northwind Retail Payments", "title": "Senior Backend Engineer", "level": "Managerial",
            "location": "Bengaluru, three days a week in the office", "reporting_line": None,
            "compensation": "Rs. 20,00,000 to Rs. 26,00,000 a year", "joining_requirement": "Within 45 days",
        },
        "scale": [
            {"grade": HIGHLY, "meaning": "The evidence meets the requirement fully and with depth."},
            {"grade": MATCHING, "meaning": "The evidence meets the requirement."},
            {"grade": PARTLY, "meaning": "The evidence meets part of the requirement."},
            {"grade": NOT, "meaning": "The evidence does not meet the requirement."},
            {"grade": NOT_ASSESSED, "meaning": "Nothing was collected to judge this. It is not a negative finding."},
        ],
        "overall": {
            "grade": MATCHING, "recommendation": "Proceed with focus areas",
            "narrative": "Kavya does the work of this job today, at a similar size. The strongest evidence is the "
                         "payment retry work, which the coding answer repeats in practice.\n\nThe open question is "
                         "infrastructure. The resume lists a cluster migration and the answers describe it in "
                         "general words, so the next round should ask for one change made by hand.",
            "confidence": "Strong evidence",
            "radar": [{"key": p["key"], "label": p["label"], "grade": p["grade"]} for p in _parameters()],
            "strengths": ["Payment retries done safely", "Reads a query plan and acts on it"],
            "gaps": ["Kubernetes in practice", "Work across teams"],
            "focus": ["Ask for one infrastructure change made by hand."],
            "must_have_note": None,
        },
        "parameters": _parameters(),
        "joining": prediction,
        "stay": prediction | {"likelihood": "Medium", "grade": PARTLY,
                              "statement": "Staying depends on a path to a lead role."},
        "proctoring": {
            "status": "Flagged for review",
            "summary": "The session was recorded from start to end. The candidate left the page twice.",
            "checks": [{"label": "Screen and browser", "status": "Left the page twice."},
                       {"label": "Camera", "status": "No issues observed."}],
            "events": [{"at": "10:14", "label": "Left the assessment page", "detail": "8 seconds. A warning was shown."}],
            "review_note": "Watch the two moments in the session video before the next round.",
        },
        "background": {
            "status": "One of two previous employers has answered.",
            "employers": [
                {"employer": "Copperleaf Systems Private Limited", "response": "Employer confirmed",
                 "period": "Jun 2022 to Nov 2026 (Verified)", "title": "Senior Software Engineer (Verified)",
                 "compensation": "Not confirmed", "education": "Yes", "address": "Not reported", "identity": "Not reported"},
                {"employer": "Bluewave Infotech", "response": "Awaiting response", "period": "Jul 2019 to May 2022 (Pending)",
                 "title": "Software Engineer (Pending)", "compensation": "Pending", "education": "Pending",
                 "address": "Pending", "identity": "Not reported"},
            ],
        },
        "transcript": {
            "note": "Questions are shown in the order asked, with the answers as given.",
            "sections": [
                {"key": "judgement", "label": "Situations and judgement", "items": items[:half]},
                {"key": "knowledge", "label": "Knowledge, code and your work", "items": items[half:]},
            ],
        },
    })
