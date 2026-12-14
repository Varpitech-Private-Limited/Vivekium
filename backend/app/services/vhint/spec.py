"""The V-HINT Analysis vocabulary, in one place (docs/spec/V_HINT_ANALYSIS.md).

Every client-facing word the V-HINT code writes is a constant here or in
`services/rating.py` (the grade, phrase and next-round words). The migration
`0140_vhint_core_data_model` carries the same tuples in its CHECK constraints;
`tests/test_vhint_core.py` pins the two together.
"""
from __future__ import annotations

REPORT_VERSION = "3.0"
REPORT_TYPE = "V-HINT"

#: V-04: the five job grades.
JOB_GRADES: tuple[str, ...] = ("Junior", "Mid", "Senior", "Leadership", "CXO")

#: Section 4: parameters in their fixed order (V-03).
PARAMETERS: tuple[tuple[str, str], ...] = (
    ("A", "Job-based requirements"),
    ("B", "Functional alignment"),
    ("C", "Business match"),
    ("D", "Performance outcomes"),
)
PARAMETER_KEYS: tuple[str, ...] = tuple(key for key, _ in PARAMETERS)
PARAMETER_LABELS: dict[str, str] = dict(PARAMETERS)

#: Section 4: sub-parameters of A to C. D has none (its five outcomes).
SUB_PARAMETERS: dict[str, tuple[tuple[str, str], ...]] = {
    "A": (
        ("qualification", "Qualification"),
        ("experience_years", "Experience in years"),
        ("responsibilities", "Responsibilities"),
        ("must_have_skills", "Must-have skills"),
        ("nice_to_have_skills", "Nice-to-have skills"),
        ("capabilities_at_grade", "Capabilities at the job grade"),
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
SUB_LABELS: dict[str, str] = {
    key: label for subs in SUB_PARAMETERS.values() for key, label in subs
}
SUB_PARENT: dict[str, str] = {
    key: parameter for parameter, subs in SUB_PARAMETERS.items() for key, _ in subs
}
MUST_HAVE_SUB = "must_have_skills"
NICE_TO_HAVE_SUB = "nice_to_have_skills"
#: The two sub-parameters with an evidence pie (section 4).
PIE_SUBS: frozenset[str] = frozenset({MUST_HAVE_SUB, NICE_TO_HAVE_SUB})
#: Sub-parameters a model may tag an assessed item to. Must-have and
#: Nice-to-have items are tagged by their own category, in code.
TAGGABLE_SUBS: tuple[str, ...] = tuple(
    key for key in SUB_LABELS if key not in PIE_SUBS
)

#: Shown where a sub-parameter has no graded evidence. Build choice: the spec
#: has no word for it, and inventing a grade would be a silent fallback.
NOT_ASSESSED = "Not assessed"

#: V-38: the emphasis table, adopted for the first release.
EMPHASIS: dict[str, dict[str, str]] = {
    "Junior": {"A": "Highest", "B": "Moderate", "C": "Lower", "D": "Moderate"},
    "Mid": {"A": "Highest", "B": "Highest", "C": "Lower", "D": "Moderate"},
    "Senior": {"A": "Moderate", "B": "Highest", "C": "Moderate", "D": "Highest"},
    "Leadership": {"A": "Lower", "B": "Moderate", "C": "Highest", "D": "Highest"},
    "CXO": {"A": "Lower", "B": "Moderate", "C": "Highest", "D": "Highest"},
}

#: V-06: the outcome statuses and their count.
OUTCOME_COUNT = 5
OUTCOME_REACHED = "Reached"
OUTCOME_NOT_CLEAR = "Not clear"
OUTCOME_NOT_REACHED = "Not reached"
OUTCOME_STATUSES: tuple[str, ...] = (OUTCOME_REACHED, OUTCOME_NOT_CLEAR, OUTCOME_NOT_REACHED)
OUTCOME_SOURCES: tuple[str, ...] = ("ai", "edited", "kpi")
OUTCOME_MAX_WORDS = 30

#: V-05 and V-07: text limits, validated on write.
SUB_WORD_LIMIT = 75
PARAM_WORD_LIMIT = 150
PROBE_MIN = 3
PROBE_MAX = 5
PROBE_WORD_LIMIT = 20
REMARK_WORD_LIMIT = 40
EXPECTED_AT_GRADE_WORD_LIMIT = 30
DESCRIPTION_WORD_LIMIT = 40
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

#: Section 7 and V-14 rule 7: the only words a proof note may use. Never
#: "verified", "authentic" or "genuine".
PROOF_NOTE = "Consistent with the candidate's account."

#: Section 3, header: lock status words.
LOCKED = "Locked"
NOT_LOCKED = "Not locked"
