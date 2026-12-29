"""The candidate's structured profile form — the 40 validation aspects, moved
out of the per-job assessment conversation and onto the candidate's own profile
(client decision, 2026-07-27).

Why this exists
---------------
The 40 validation questions are the same question-and-answer data for a given
candidate regardless of which job they apply to, so asking them inside every
job's assessment conversation re-asked identical questions once per application.
They now live on the candidate profile as an advanced form, filled in once and
editable at any time, and every application snapshots the answers.

This module is the single source of truth for that form. It is a FIXED Python
constant — never LLM-generated, never client-editable — exactly as
`services/pfi_bank.py` is for the behavioural bank. The wording, numbering,
option lists and section order mirror the supplied candidate questionnaire.

Numbering note: the source questionnaire numbers its items 1 and 20-39, with
the education table occupying 2-19 and no item 36. `display_no` preserves the
questionnaire's own numbers so a candidate reading the form sees what they were
given; `key` is the stable machine name and is what everything else keys on.
"""
from __future__ import annotations

from typing import Any, Literal

from app.services import application_validation
from app.services.recruiter_columns import RESUME_EXPECTED_PAY_KEY

FieldType = Literal[
    "text", "textarea", "date", "radio", "checkbox_group", "checkbox", "education_table"
]


class FormField:
    """One answerable item on the profile form."""

    __slots__ = ("key", "label", "type", "display_no", "hint", "options", "required", "rows", "columns")

    def __init__(
        self,
        key: str,
        label: str,
        type: FieldType = "text",
        *,
        display_no: int | None = None,
        hint: str | None = None,
        options: tuple[str, ...] = (),
        required: bool = False,
        rows: tuple[tuple[str, str], ...] = (),
        columns: tuple[tuple[str, str], ...] = (),
    ) -> None:
        self.key = key
        self.label = label
        self.type = type
        self.display_no = display_no
        self.hint = hint
        self.options = options
        self.required = required
        self.rows = rows
        self.columns = columns

    def as_dict(self) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "key": self.key,
            "label": self.label,
            "type": self.type,
            "required": self.required,
        }
        if self.display_no is not None:
            payload["display_no"] = self.display_no
        if self.hint:
            payload["hint"] = self.hint
        if self.options:
            payload["options"] = list(self.options)
        if self.rows:
            payload["rows"] = [{"key": k, "label": v} for k, v in self.rows]
        if self.columns:
            payload["columns"] = [{"key": k, "label": v} for k, v in self.columns]
        return payload


class FormSection:
    __slots__ = ("key", "title", "description", "fields")

    def __init__(self, key: str, title: str, fields: list[FormField], description: str | None = None) -> None:
        self.key = key
        self.title = title
        self.description = description
        self.fields = fields

    def as_dict(self) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "key": self.key,
            "title": self.title,
            "fields": [f.as_dict() for f in self.fields],
        }
        if self.description:
            payload["description"] = self.description
        return payload


FORM_INSTRUCTIONS: tuple[str, ...] = (
    "All sections are mandatory unless marked Optional.",
    "Mention NA if any field is not applicable.",
    "Date format: DD / MM / YYYY.",
    "CTC format: Annual, in Indian Rupees.",
)

EDUCATION_ROWS: tuple[tuple[str, str], ...] = (
    ("class_x", "Class X"),
    ("class_xii", "Intermediate (Class XII)"),
    ("graduation", "Graduation"),
    ("post_graduation", "Post Graduation"),
    ("others", "Others"),
    ("certifications", "Certification(s)"),
    ("diploma", "Diploma / Vocational"),
)

EDUCATION_COLUMNS: tuple[tuple[str, str], ...] = (
    ("course", "Course / Specialisation"),
    ("year_of_passing", "Year of Passing"),
    ("institute", "Institute, Location"),
    ("score", "Score / Grade / CGPA"),
)

_YES_NO = ("Yes", "No")


FORM_SECTIONS: list[FormSection] = [
    FormSection(
        "personal",
        "Personal Details",
        [
            FormField("current_city", "Current City of Residence", display_no=1, required=True),
        ],
    ),
    FormSection(
        "education",
        "Educational Qualifications",
        [
            FormField(
                "education",
                "Education",
                "education_table",
                hint="Complete all rows that apply and leave the rest blank.",
                rows=EDUCATION_ROWS,
                columns=EDUCATION_COLUMNS,
            ),
        ],
        description="Complete all fields and leave blank if not applicable.",
    ),
    FormSection(
        "experience",
        "Work Experience",
        [
            FormField(
                "total_experience",
                "Total Years of Experience",
                display_no=20,
                hint="For example: 3 Years 4 Months, or Fresher.",
                required=True,
            ),
            FormField("last_company_name", "Last / Current Company Name", display_no=21),
            FormField("last_company_location", "Last / Current Company Location", display_no=22),
            FormField("last_designation", "Last / Current Designation or Job Title", display_no=23),
            FormField("date_of_joining", "Date of Joining at Last / Current Company", "date", display_no=24),
            FormField("date_of_leaving", "Date of Leaving / Last Working Day", "date", display_no=25,
                      hint="Leave blank if you are currently employed."),
            FormField("currently_employed", "I am currently employed", "checkbox"),
        ],
    ),
    FormSection(
        "compensation",
        "Compensation & Availability",
        [
            FormField("current_ctc", "Current CTC", display_no=26, required=True,
                      hint="Annual fixed compensation in Indian rupees, for example 4,00,000."),
            FormField("expected_ctc", "Expected CTC", display_no=27, required=True,
                      hint="Annual, in Indian rupees."),
            FormField("notice_period", "Notice period", "radio", display_no=28, required=True,
                      options=application_validation.NOTICE_PERIOD_OPTIONS),
            FormField("joining_date", "Earliest joining date", "date", required=True),
            FormField("shift_preference", "Shift Preference", "checkbox_group", display_no=29,
                      options=("Day Shift", "Night Shift", "Rotational Shift", "As per Requirement")),
            FormField("work_mode", "Preferred Work Mode", "checkbox_group", display_no=30,
                      options=("Work from Office (WFO)", "Work from Home (WFH)",
                               "Hybrid (combination of WFO and WFH)", "As per Requirement")),
            FormField("job_seeking_status", "Current Job-Seeking Status", "checkbox_group", display_no=31,
                      options=("Actively Looking for a New Role", "Open to the Right Opportunity",
                               "Not Currently Looking, Applying Speculatively")),
            FormField("bgv_consent", "Willingness to Undergo Background Verification (BGV)", "radio",
                      display_no=32,
                      hint="A BGV check may be conducted by the employer prior to onboarding.",
                      options=("Yes, I consent to a Background Verification check", "No")),
        ],
    ),
    FormSection(
        "documents",
        "Document readiness",
        [
            # Owner 2026-12-21: one tick per document held, the names stored
            # (never a level). The V-HINT facts read PAN, Aadhaar and PF/UAN
            # from these ticks.
            FormField(application_validation.DOCUMENTS_KEY, "Documents you have", "checkbox_group",
                      display_no=33, options=application_validation.DOCUMENTS),
            FormField("resignation_acceptance",
                      "Can you submit your resignation letter acceptance copy or email upon issuing the offer letter?",
                      "radio", display_no=38, options=_YES_NO),
        ],
    ),
    FormSection(
        "resume",
        "Curriculum Vitae (CV) / Resume",
        [
            FormField("cv_updated_recently", "I confirm that my main resume is updated within the last 30 days",
                      "checkbox", display_no=39),
        ],
        description="Your main resume is managed above and is reused every time you apply.",
    ),
    FormSection(
        "declaration",
        "Candidate Declaration",
        [
            FormField(
                "declaration_accepted",
                "I confirm that all information provided is accurate, complete, and true to the best of my "
                "knowledge, and I consent to my profile being shared with prospective employers for job matching.",
                "checkbox",
                required=True,
            ),
            FormField("declaration_full_name", "Full Name", required=True),
        ],
    ),
]


def form_definition() -> dict[str, Any]:
    """The whole form as a JSON-serializable definition for the portal UI."""
    return {
        "instructions": list(FORM_INSTRUCTIONS),
        "sections": [section.as_dict() for section in FORM_SECTIONS],
    }


ALL_FIELDS: dict[str, FormField] = {
    field.key: field for section in FORM_SECTIONS for field in section.fields
}

REQUIRED_FIELD_KEYS: tuple[str, ...] = tuple(
    key for key, field in ALL_FIELDS.items() if field.required
)

#: Every key the form may legitimately store. Anything else submitted is dropped
#: rather than persisted, so a stale or hostile client cannot grow the blob.
ALLOWED_KEYS: frozenset[str] = frozenset(ALL_FIELDS)


def _clean_education(value: Any) -> dict[str, dict[str, str]]:
    if not isinstance(value, dict):
        return {}
    row_keys = {key for key, _ in EDUCATION_ROWS}
    column_keys = {key for key, _ in EDUCATION_COLUMNS}
    cleaned: dict[str, dict[str, str]] = {}
    for row_key, row in value.items():
        if row_key not in row_keys or not isinstance(row, dict):
            continue
        cells = {
            column: str(row[column]).strip()[:255]
            for column in column_keys
            if isinstance(row.get(column), (str, int, float)) and str(row[column]).strip()
        }
        if cells:
            cleaned[row_key] = cells
    return cleaned


def clean_answers(raw: Any) -> dict[str, Any]:
    """Normalise a submitted form payload into what we are willing to store.

    Unknown keys are dropped, scalars are coerced and length-capped, and
    checkbox groups keep only options the form actually offers. This runs before
    persistence so `candidates.profile_form_json` always matches the definition
    above — the report and the matching pipeline read it directly.
    """
    if not isinstance(raw, dict):
        return {}
    cleaned: dict[str, Any] = {}
    for key, value in raw.items():
        field = ALL_FIELDS.get(key)
        if field is None:
            continue
        if field.type == "education_table":
            education = _clean_education(value)
            if education:
                cleaned[key] = education
        elif field.type == "checkbox":
            cleaned[key] = bool(value)
        elif field.type == "checkbox_group":
            if isinstance(value, list):
                chosen = [str(item) for item in value if str(item) in field.options]
                # An empty document list is an answer (none held), so it is
                # kept; for the other groups an empty list is no answer.
                if chosen or key == application_validation.DOCUMENTS_KEY:
                    cleaned[key] = chosen
        elif field.type == "radio":
            text = str(value).strip() if value is not None else ""
            if text in field.options:
                cleaned[key] = text
        else:
            text = str(value).strip() if value is not None else ""
            if text:
                cleaned[key] = text[:2000]
    return cleaned


def missing_required(answers: dict[str, Any]) -> list[str]:
    """Required keys the candidate has not answered yet."""
    missing: list[str] = []
    for key in REQUIRED_FIELD_KEYS:
        value = answers.get(key)
        if value in (None, "", [], {}) or value is False:
            missing.append(key)
    return missing


def is_complete(answers: dict[str, Any] | None) -> bool:
    return bool(answers) and not missing_required(answers)


def searchable_text(answers: dict[str, Any] | None) -> str:
    """Flatten the form into one string for keyword relevance ranking.

    Only free-text and selected-option values contribute; booleans and the
    declaration are noise for matching purposes.
    """
    if not answers:
        return ""
    parts: list[str] = []
    for key, value in answers.items():
        if key.startswith("declaration") or key == application_validation.DOCUMENTS_KEY:
            continue
        if isinstance(value, str):
            parts.append(value)
        elif isinstance(value, list):
            parts.extend(str(item) for item in value)
        elif isinstance(value, dict):  # education table
            for row in value.values():
                if isinstance(row, dict):
                    parts.extend(str(cell) for cell in row.values())
    return " ".join(part for part in parts if part).strip()


def _format_answer(field: FormField, value: Any) -> str | None:
    """Render one stored value as the plain text a recruiter reads.

    Mirrors `clean_answers`'s type handling in reverse: a checkbox becomes
    Yes/No, a checkbox group joins its chosen options, an education row
    becomes one readable line per qualification filled in.
    """
    if value in (None, "", [], {}):
        return None
    if field.type == "checkbox":
        return "Yes" if value else "No"
    if field.type == "checkbox_group":
        return ", ".join(str(item) for item in value) if isinstance(value, list) else None
    if field.type == "education_table":
        if not isinstance(value, dict):
            return None
        row_labels = dict(EDUCATION_ROWS)
        lines = []
        for row_key, row in value.items():
            if not isinstance(row, dict) or not row:
                continue
            cells = ", ".join(f"{key}: {cell}" for key, cell in row.items() if cell)
            if cells:
                lines.append(f"{row_labels.get(row_key, row_key)}: {cells}")
        return "\n".join(lines) or None
    return str(value)


def profile_form_answers(answers: dict[str, Any] | None) -> list[dict[str, Any]]:
    """The full 38-item profile questionnaire as (question, answer) pairs.

    Grouped by the form's own sections and ordered the same way the form is,
    so it reads as the candidate's actual questionnaire rather than a bag of
    fields. An unanswered field still appears, with a null answer, for the
    same reason `application_validation.validation_answers` never hides a
    missing value: "never asked" and "left blank" must look identical here,
    because only one of them is the candidate's doing.

    Keys are prefixed `profile:` because this list is always shown alongside
    `application_validation.VALIDATION_FIELDS`, and the profile facts
    (`current_ctc`, `expected_ctc`, `notice_period`, `joining_date`,
    `documents_available`) appear in both: the application carries a snapshot
    of them taken at apply time (owner 2026-12-21). An
    unprefixed key would duplicate a React list key and silently overwrite a
    dict entry keyed by field key; the prefix keeps the two questionnaires'
    answers distinct without renaming the underlying form field.
    """
    values = answers if isinstance(answers, dict) else {}
    out: list[dict[str, Any]] = []
    for section in FORM_SECTIONS:
        for field in section.fields:
            out.append(
                {
                    "key": f"profile:{field.key}",
                    "question": field.label,
                    "answer": _format_answer(field, values.get(field.key)),
                    "group": section.title,
                }
            )
    return out


#: Education rows, highest first, for the one line a candidate's profile shows.
_EDUCATION_HIGHEST_FIRST: tuple[str, ...] = (
    "post_graduation", "graduation", "diploma", "class_xii", "class_x", "others",
)


def _stated(value: Any) -> str | None:
    text = str(value).strip() if value is not None else ""
    return text or None


def _education_line(cells: Any) -> str | None:
    if not isinstance(cells, dict):
        return None
    parts = [_stated(cells.get(key)) for key in ("course", "institute", "year_of_passing")]
    return ", ".join(part for part in parts if part) or None


def profile_facts(application: Any, answers: Any, parsed_fields: Any) -> dict[str, str | None]:
    """Expected pay, notice period and education, as the company reads them.

    Build document 2026-12-27, item 9: read from the form first (the
    application's answers, then the profile form), then from the resume. None
    only when none of them states it, so a fact the candidate gave never reads
    "Not stated". The resume's expected pay is the one code read at parse time
    (`recruiter_columns.stated_expected_pay`, stored under
    `RESUME_EXPECTED_PAY_KEY`), never anything the extraction model returned:
    the model reads a redacted resume and has no pay field.
    """

    application = application if isinstance(application, dict) else {}
    answers = answers if isinstance(answers, dict) else {}
    parsed = parsed_fields if isinstance(parsed_fields, dict) else {}

    def form(key: str) -> str | None:
        return _stated(application.get(key)) or _stated(answers.get(key))

    education = answers.get("education") if isinstance(answers.get("education"), dict) else {}
    from_form = next(
        (line for row in _EDUCATION_HIGHEST_FIRST if (line := _education_line(education.get(row)))),
        None,
    )
    entries = [entry for entry in parsed.get("education") or [] if isinstance(entry, dict)]
    from_resume = next(
        (
            ", ".join(part for part in (_stated(e.get("degree")), _stated(e.get("institution"))) if part)
            for e in entries
            if _stated(e.get("degree"))
        ),
        None,
    )
    return {
        "expected_pay": form("expected_ctc") or _stated(parsed.get(RESUME_EXPECTED_PAY_KEY)),
        "notice_period": form("notice_period") or _stated(parsed.get("notice_period")),
        "education": from_form or from_resume,
    }


# Import-time integrity checks — these are a product contract.
assert len(ALL_FIELDS) == sum(len(section.fields) for section in FORM_SECTIONS), (
    "duplicate field key across profile-form sections"
)
assert "current_ctc" in ALL_FIELDS and "expected_ctc" in ALL_FIELDS
assert set(application_validation.PROFILE_FACT_KEYS) <= set(ALL_FIELDS), (
    "every profile fact the application snapshots must be asked on the profile"
)
