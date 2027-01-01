"""The V-HINT Analysis vocabulary, in one place (docs/spec/V_HINT_ANALYSIS.md).

Every client-facing word the V-HINT code writes is a constant here or in
`services/rating.py` (the grade, phrase and next-round words). The migration
`0140_vhint_core_data_model` carries the same tuples in its CHECK constraints;
`tests/test_vhint_core.py` pins the two together.
"""
from __future__ import annotations

REPORT_VERSION = "5.0"

#: What every report says at its head, whenever it was written (the Version 14
#: sample). `reading.load` puts it on each report it returns.
REPORT_HEADER: dict[str, str] = {
    "title": "V-HINT Analysis",
    "company": "Vivekium",
    "legal_name": "Varpitech Private Limited",
    "confidentiality": "Employer view, confidential",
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

#: Final Build Document section 10: the team's choices. Not shortlisted always
#: gives a reason. A 5.0 analysis makes no recommendation (item 5).
DECISION_SHORTLIST = "Shortlist"
DECISION_HOLD = "Hold"
DECISION_NOT_SHORTLISTED = "Not shortlisted"
DECISIONS: tuple[str, ...] = (DECISION_SHORTLIST, DECISION_HOLD, DECISION_NOT_SHORTLISTED)
NO_RECOMMENDATION = "Not given"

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
PROBE_MAX_WORDS = 35
