"""The V-HINT Analysis vocabulary, in one place (docs/spec/V_HINT_ANALYSIS.md).

Every client-facing word the V-HINT code writes is a constant here or in
`services/rating.py` (the grade, phrase and next-round words). The migration
`0140_vhint_core_data_model` carries the same tuples in its CHECK constraints;
`tests/test_vhint_core.py` pins the two together.
"""
from __future__ import annotations

REPORT_VERSION = "4.0"

#: What every report says at its head, whenever it was written (the owner's
#: specification, row 1). `reading.load` puts it on each report it returns.
REPORT_HEADER: dict[str, str] = {
    "title": "V-HINT Analysis Report",
    "subtitle": "V-HINT Analysis · Candidate Intelligence Report",
    "company": "Vivekium",
    "legal_name": "Varpitech Private Limited",
    "confidentiality": "CONFIDENTIAL · EMPLOYER VIEW",
}

#: V-04: the five job levels, in order (owner walkthrough, 2026-12-21). The
#: code and the API call the field `job_grade`; every screen calls it the job
#: level.
JOB_GRADES: tuple[str, ...] = ("Entry Level", "Junior", "Managerial", "Leadership", "CXO")

#: The names before 2026-12-21, mapped by meaning (migration 0155). Only a
#: settings row locked before that date still stores one, flagged
#: `grade_names_legacy`; `models.vhint.JobVHintSettings.job_grade` reads it
#: through this map. "Junior" is in both vocabularies with different meanings,
#: which is why the flag, not the value, says which one a row uses.
LEGACY_JOB_GRADES: dict[str, str] = {
    "Junior": "Entry Level",
    "Mid": "Junior",
    "Senior": "Managerial",
    "Leadership": "Leadership",
    "CXO": "CXO",
}

#: The assessment budget grade (`jobs.assessment_grade`, question counts) a
#: job level implies. Derived on every level write; nobody picks it.
ASSESSMENT_GRADE_FOR_LEVEL: dict[str, str] = {
    "Entry Level": "non_managerial",
    "Junior": "non_managerial",
    "Managerial": "managerial",
    "Leadership": "leadership",
    "CXO": "cxo",
}

#: Section 4: parameters in their fixed order (V-03).
PARAMETERS: tuple[tuple[str, str], ...] = (
    ("A", "Job-based requirements"),
    ("B", "Functional alignment"),
    ("C", "Business match"),
    ("D", "Performance outcomes"),
)
PARAMETER_KEYS: tuple[str, ...] = tuple(key for key, _ in PARAMETERS)
PARAMETER_LABELS: dict[str, str] = dict(PARAMETERS)

#: Shown where nothing was graded. Inventing a grade would be a silent fallback.
NOT_ASSESSED = "Not assessed"

#: V-38: the emphasis table, adopted for the first release.
EMPHASIS: dict[str, dict[str, str]] = {
    "Entry Level": {"A": "Highest", "B": "Moderate", "C": "Lower", "D": "Moderate"},
    "Junior": {"A": "Highest", "B": "Highest", "C": "Lower", "D": "Moderate"},
    "Managerial": {"A": "Moderate", "B": "Highest", "C": "Moderate", "D": "Highest"},
    "Leadership": {"A": "Lower", "B": "Moderate", "C": "Highest", "D": "Highest"},
    "CXO": {"A": "Lower", "B": "Moderate", "C": "Highest", "D": "Highest"},
}

#: V-06: the job's expected outcomes.
OUTCOME_COUNT = 5
OUTCOME_SOURCES: tuple[str, ...] = ("ai", "edited", "kpi")
OUTCOME_MAX_WORDS = 30

#: V-07: the questions each part asks for.
PROBE_MIN = 3
PROBE_MAX = 5
#: Section 10: "a short reason of about 25 words at most".
DECISION_REASON_WORD_LIMIT = 25
CHANGE_REASON_WORD_LIMIT = 60

#: Section 10: the hiring manager's choices.
DECISION_PROCEED = "Proceed to next round"
DECISION_HOLD = "Hold"
DECISION_DO_NOT_PROCEED = "Do not proceed"
DECISION_REFER = "Refer to the functional head"
DECISIONS: tuple[str, ...] = (
    DECISION_PROCEED, DECISION_HOLD, DECISION_DO_NOT_PROCEED, DECISION_REFER,
)

#: Section 9: the job's work mode choices.
WORK_MODES: tuple[str, ...] = ("Work from office", "Work from home", "Hybrid")

#: Section 3, header: lock status words.
LOCKED = "Locked"
NOT_LOCKED = "Not locked"

# ── The report, version 4.0 (design section 4, W-94) ─────────────────────────

MUST_HAVE = "must_have"
JOB_REQUIREMENTS = "job_requirements"
FUNCTIONAL_ALIGNMENT = "functional_alignment"
BUSINESS_MATCH = "business_match"
PERFORMANCE_OUTCOMES = "performance_outcomes"

#: (key, label, purpose), in the one order the report has.
REPORT_PARAMETERS: tuple[tuple[str, str, str], ...] = (
    (JOB_REQUIREMENTS, "Job-based Requirements",
     "Role-specific requirements, divided into Must-have, Nice-to-have and Capabilities."),
    (FUNCTIONAL_ALIGNMENT, "Functional Alignment",
     "Alignment to the function's mandate, operating environment and leadership expectations."),
    (BUSINESS_MATCH, "Business Match",
     "Relationship between the individual's experience and the employer's business context and "
     "direction."),
    (PERFORMANCE_OUTCOMES, "Performance Outcomes",
     "Evidence of achievements and the individual's capacity to contribute to the role's "
     "expected outcomes."),
)
#: The row of the emphasis table (V-38) each parameter reads.
EMPHASIS_KEY: dict[str, str] = dict(
    zip((key for key, *_ in REPORT_PARAMETERS), PARAMETER_KEYS)
)

#: (contract bucket, group key, group label).
REQUIREMENT_GROUPS: tuple[tuple[str, str, str], ...] = (
    (MUST_HAVE, "must_have", "Must-have"),
    ("nice_to_have", "nice_to_have", "Nice-to-have"),
    ("behavioural", "capabilities", "Capabilities"),
)

#: The working areas of the other three, as the owner's reference names them,
#: with the meaning the tagging call is given.
AXES: dict[str, tuple[tuple[str, str], ...]] = {
    FUNCTIONAL_ALIGNMENT: (
        ("functional_depth", "Functional depth"),
        ("leadership", "Leadership"),
        ("execution", "Execution"),
        ("stakeholder_influence", "Stakeholder influence"),
    ),
    BUSINESS_MATCH: (
        ("sector_context", "Sector context"),
        ("business_model", "Business model"),
        ("growth_stage", "Growth stage"),
        ("strategic_agenda", "Strategic agenda"),
    ),
    PERFORMANCE_OUTCOMES: (
        ("business_impact", "Business impact"),
        ("delivery", "Delivery"),
        ("scale", "Scale"),
        ("sustainability", "Sustainability"),
    ),
}
AXIS_MEANING: dict[str, str] = {
    "functional_depth": "knowing the function's own methods and using them correctly",
    "leadership": "directing, developing or holding other people to account",
    "execution": "planning, sequencing and finishing work under real limits",
    "stakeholder_influence": "bringing colleagues, customers or partners to a decision",
    "sector_context": "the customers, rules and conditions of this employer's sector",
    "business_model": "how this employer earns, spends and serves",
    "growth_stage": "working at this employer's size, pace and maturity",
    "strategic_agenda": "the priorities this employer has set for the role",
    "business_impact": "the effect of a choice on money, customers, risk or quality",
    "delivery": "getting a committed result out on time",
    "scale": "what still works when volume, teams or complexity grow",
    "sustainability": "results that hold after the first delivery",
}
OUTCOMES_GROUP = "expected_outcomes"
OUTCOMES_LABEL = "Expected outcomes"

#: What each parameter's remarks open on. They are written side by side, so this
#: is what keeps four sections from starting with the same sentence.
OPENS_ON: dict[str, str] = {
    JOB_REQUIREMENTS: "the skill that decides whether this person can do the work",
    FUNCTIONAL_ALIGNMENT: "how this person would work with the people around the role",
    BUSINESS_MATCH: "what this person sees or misses about the employer's business",
    PERFORMANCE_OUTCOMES: "the result this person would most likely deliver, or miss",
}
#: The questions a parameter without evidence asks for, one set each.
OPEN_PROBES: dict[str, tuple[str, ...]] = {
    JOB_REQUIREMENTS: (
        "Tell us about a recent piece of work that needed the main skill of this role. What did you do yourself?",
        "Which part of this role would be new to you, and how would you close that gap?",
        "What do you check before you call this kind of work finished?",
    ),
    FUNCTIONAL_ALIGNMENT: (
        "How was your last team organised, and what was yours to decide?",
        "Describe a time a colleague outside your function disagreed with your plan. What happened next?",
        "What would you want to learn about how our function works before changing anything?",
    ),
    BUSINESS_MATCH: (
        "Which business you have worked in was most like ours, and where does the likeness end?",
        "What about our customers or our market would change the way you normally work?",
        "Tell us about a priority you had to drop because the business needed something else.",
    ),
    PERFORMANCE_OUTCOMES: (
        "What result are you known for in your last role, and what was your part in it?",
        "How did people know the result was real, and who could confirm it?",
        "What happened to that result after you moved on to other work?",
    ),
}

#: What the analysis weighs at each level (design section 4): technical depth
#: for the first two, judgement and direction above them.
LEVEL_FOCUS: dict[str, str] = {
    "Entry Level": "correct technical understanding, care in the basics, and learning from a mistake",
    "Junior": "technical depth in the daily work, sound choices without close help, and knowing when to ask",
    "Managerial": "judgement: what to delegate, what to do first, planning, and results through a team",
    "Leadership": "design at scale: people, structure, and trade-offs that reach across teams",
    "CXO": "direction: where to put capital, which risk to carry, the market, and governance",
}
#: The level a report reads a job at when nobody set one, from the assessment
#: budget grade frozen with the skills. The report says so.
LEVEL_FOR_ASSESSMENT_GRADE: dict[str, str] = {
    "non_managerial": "Junior",
    "managerial": "Managerial",
    "leadership": "Leadership",
    "cxo": "CXO",
}

#: Lengths, in words. Each parameter's remarks, the overall narrative and each
#: rationale carry at least 75 real words (owner, W-94); the maximums keep a
#: rich report from being a padded one.
REMARKS_MIN_WORDS = 75
REMARKS_MAX_WORDS = 260
FINDING_MIN_WORDS = 12
FINDING_MAX_WORDS = 60
CONSEQUENCE_MIN_WORDS = 6
CONSEQUENCE_MAX_WORDS = 40
GROUP_MIN_WORDS = 15
GROUP_MAX_WORDS = 90
POINT_MAX_WORDS = 40
POINTS_MAX = 5
STATEMENT_MAX_WORDS = 40
PROBE_MAX_WORDS = 35
ASSUMPTIONS_MAX = 3
