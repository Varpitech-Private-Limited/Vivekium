"""Job set-up, build document 2026-12-27 sections 1 (items 11, 15), 2, 3 and 7.

Pure: no database. The routes, the lock, publish and readiness are proven in
`test_job_setup_agreed_results_db.py`.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.services import jd_generation, llm_router
from app.services.vhint import generation, job_settings, spec
from app.services.vhint.text_rules import EM_DASH

APP = Path(__file__).resolve().parents[1] / "app"


# ── Section 2: five levels, a definition beside each, a suggestion ──────────


def test_every_level_has_its_definition_and_no_examples_or_years() -> None:
    assert tuple(job_settings.LEVEL_DEFINITIONS) == spec.JOB_GRADES
    for definition in job_settings.LEVEL_DEFINITIONS.values():
        assert not re.search(r"\d|\byears?\b|e\.g\.|for example|such as", definition, re.I)
        assert EM_DASH not in definition


@pytest.mark.parametrize(
    ("title", "duties", "reporting_to", "level"),
    [
        ("Graduate Trainee", "", "", "Entry Level"),
        ("Accounts Executive", "Post invoices and reconcile the ledger.", "Finance Manager", "Junior"),
        ("Engineer", "Lead a team of 6 engineers and plan their work.", "", "Managerial"),
        ("Finance Manager", "", "", "Managerial"),
        ("Operations Lead", "Own the P&L of the southern region.", "", "Leadership"),
        ("Vice President, Sales", "", "", "Leadership"),
        ("Head of Finance", "Responsible for the complete function.", "Board of Directors", "CXO"),
        ("Chief Financial Officer", "", "", "CXO"),
        ("Unnamed role", "", "Managing Director", "Leadership"),
        ("Unnamed role", "", "Team Lead", "Junior"),
    ],
)
def test_the_rules_suggest_a_level_from_duties_and_reporting_line(
    title: str, duties: str, reporting_to: str, level: str
) -> None:
    assert job_settings.suggest_level(title=title, duties=duties, reporting_to=reporting_to) == level


def test_the_rules_say_nothing_when_they_cannot_decide() -> None:
    assert job_settings.suggest_level(title="Wizard", duties="Make things.", reporting_to="") is None


def test_a_lower_chosen_level_is_named_in_the_report() -> None:
    note = job_settings.assessed_level_note
    assert note("Junior", "Managerial") == "Assessed at Junior level"
    assert note("Managerial", "Managerial") is None
    assert note("Leadership", "Managerial") is None
    assert note("Junior", None) is None


async def test_the_model_suggests_a_level_only_when_asked(monkeypatch) -> None:
    sent: list = []

    async def fake(task_type, messages, *args, **kwargs):
        sent.append(messages)
        return json.dumps({"level": "Managerial"})

    monkeypatch.setattr(llm_router, "invoke_llm", fake)
    level = await job_settings.ask_model_for_level(
        None, title="Wizard", duties="Make things.", reporting_to="Founder"
    )
    assert level == "Managerial" and len(sent) == 1
    assert "never by years of experience" in sent[0][0]["content"]


# ── Section 3: the five agreed results ───────────────────────────────────────


def _result(n: int, **extra: str) -> dict[str, str]:
    return {
        "text": f"Invoices settled on time {n}", "definition": "Paid by the due date.",
        "how_checked": "From the ledger.", "result_type": "Time", "target": "Within the month",
        "importance": "High",
    } | extra


def test_at_most_five_agreed_results() -> None:
    with pytest.raises(job_settings.SettingsRefused, match="at most 5"):
        job_settings.clean_outcomes([_result(n) for n in range(6)])


def test_a_result_written_before_the_new_fields_reads_back_unchanged() -> None:
    old = [{"text": "Keep month-end close on schedule", "source": "ai"}]
    assert job_settings.clean_outcomes(old) == [
        {"id": "o1", "text": "Keep month-end close on schedule", "source": "ai"}
    ]


def test_each_result_needs_a_checkable_result_type() -> None:
    with pytest.raises(job_settings.SettingsRefused, match="result type"):
        job_settings.clean_outcomes([_result(1, result_type="Effort")])


def test_five_complete_results_are_needed_to_confirm() -> None:
    complete = job_settings.clean_outcomes([_result(n) for n in range(5)])
    assert job_settings.incomplete_results(complete) == []
    no_target = job_settings.clean_outcomes([_result(n) for n in range(4)] + [_result(9, target="")])
    assert job_settings.incomplete_results(no_target) == ['the target of "Invoices settled on time 9"']
    assert job_settings.incomplete_results(complete[:4]) == ["exactly 5 agreed results"]


def test_names_ratings_and_comments_leave_the_appraisal_sheet() -> None:
    sheet = "\n".join([
        "Employee Name\tKRA\tTarget\tWeightage\tRating\tManager Comments",
        "Ravi Kumar\tCollections closed on time\tWithin 30 days\tHigh\t4\tGood work by Ravi",
        "Ravi Kumar\tAudit points closed\tAll by March\tMedium\t3\tNeeds care",
        "Name: Ravi Kumar",
        "Reviewer: Meena Iyer",
        "Overall rating: 4",
        "KRA Name | Target",
        "Vendor payments accurate | No errors",
    ])
    cleaned = job_settings.clean_sheet_text(sheet)
    for gone in ("Ravi", "Meena", "Good work", "Needs care", "Rating", "4"):
        assert gone not in cleaned, gone
    for kept in ("Collections closed on time", "Within 30 days", "High", "Vendor payments accurate"):
        assert kept in cleaned, kept


def test_a_later_header_row_with_names_is_read_as_a_header() -> None:
    sheet = "\n".join([
        "KRA\tTarget",
        "Collections closed on time\tWithin 30 days",
        "Employee Name\tKRA\tTarget\tFinal Rating",
        "Ravi Kumar\tAudit points closed\tAll by March\t4",
    ])
    cleaned = job_settings.clean_sheet_text(sheet)
    assert "Ravi" not in cleaned and "\t4" not in cleaned and "| 4" not in cleaned
    assert "Audit points closed | All by March" in cleaned


def test_quoted_cells_with_commas_stay_one_cell() -> None:
    sheet = 'Employee Name,KRA,Target,Comments\n"Kumar, Ravi","Audits, all closed",By March,"Good, keep it up"'
    cleaned = job_settings.clean_sheet_text(sheet)
    assert cleaned.splitlines()[-1] == "Audits, all closed | By March"
    assert "Kumar" not in cleaned and "keep it up" not in cleaned


def test_mixed_delimiters_start_a_new_table_and_ragged_rows_are_dropped() -> None:
    sheet = "\n".join([
        "KPI;Target",
        "Invoices on time;Each month",
        "| Name | KPI | Remarks |",
        "| Meena Iyer | Vendor payments accurate | Superb |",
        "| Meena Iyer | Shifted | columns | here |",
    ])
    cleaned = job_settings.clean_sheet_text(sheet)
    assert "Invoices on time | Each month" in cleaned
    assert "Vendor payments accurate" in cleaned
    for gone in ("Meena", "Superb", "Shifted"):
        assert gone not in cleaned, gone


def test_a_data_row_saying_score_never_reopens_a_dropped_column() -> None:
    sheet = "\n".join([
        "Employee Name\tKRA\tTarget",
        "Ravi Kumar\tImprove customer feedback score\tTarget above last year",
        "Meena Iyer\tFaster refunds\tTarget within a week",
    ])
    cleaned = job_settings.clean_sheet_text(sheet)
    assert "Ravi" not in cleaned and "Meena" not in cleaned
    assert "Improve customer feedback score | Target above last year" in cleaned


def test_a_later_header_only_adds_dropped_columns() -> None:
    sheet = "\n".join([
        "Employee Name\tKRA\tTarget\tWeightage",
        "Ravi Kumar\tAudits closed\tBy March\tHigh",
        "KRA\tTarget\tWeightage\tRating",
        "Meena Iyer\tRefunds fast\tIn a week\t4",
    ])
    cleaned = job_settings.clean_sheet_text(sheet)
    assert "Ravi" not in cleaned and "Meena" not in cleaned
    assert "Refunds fast | In a week" in cleaned and "| 4" not in cleaned


@pytest.mark.parametrize("line", ["Comments: a, b, c", "Employee name: Kumar, Ravi", "Rating: 4"])
def test_a_line_labelled_with_a_person_or_a_rating_is_dropped_whole(line: str) -> None:
    kept = "The first KRA is collections closed on time"
    assert job_settings.clean_sheet_text(f"{kept}\n{line}") == kept


def test_free_text_is_kept_only_when_it_names_a_measure() -> None:
    """Fail closed: prose survives only on a positive sign that it states a
    measure, and never with a personal word in it."""
    named = "Target: collections, audits and refunds closed on time"
    assert job_settings.clean_sheet_text(named) == ""  # delimited, under no header
    assert job_settings.clean_sheet_text("Our KPI is refunds closed within the week") == (
        "Our KPI is refunds closed within the week"
    )
    assert job_settings.clean_sheet_text("Refunds closed within the week") == ""
    assert job_settings.clean_sheet_text("Ravi's KPI rating was strong") == ""


# The allowlist: only measured columns, only free text with no personal word.


def test_a_colon_inside_a_header_cell_still_opens_the_table() -> None:
    sheet = "Name: | KRA: | Target: | Comments:\nRavi Kumar | Collections closed | In 30 days | Good"
    assert job_settings.clean_sheet_text(sheet) == (
        "KRA: | Target:\nCollections closed | In 30 days"
    )


def test_a_comma_space_table_keeps_only_measured_columns() -> None:
    sheet = "Name, KRA, Target, Rating\nRavi Kumar, Collections closed, In 30 days, 4"
    cleaned = job_settings.clean_sheet_text(sheet)
    assert cleaned == "KRA | Target\nCollections closed | In 30 days"


def test_an_unknown_rating_label_is_dropped_with_its_column() -> None:
    sheet = "KRA\tQ1 Target\tQ1 Rating\tQ2 Score\nCollections closed\tIn 30 days\t4\t5"
    assert job_settings.clean_sheet_text(sheet) == (
        "KRA | Q1 Target\nCollections closed | In 30 days"
    )


def test_personal_prose_is_dropped_whole() -> None:
    assert job_settings.clean_sheet_text("Employee name, Ravi Kumar, Rating 4") == ""


def test_a_pipe_table_keeps_only_kra_and_target() -> None:
    sheet = "\n".join([
        "Name | KRA | Target | Rating | Comments",
        "Ravi Kumar | Collections closed | In 30 days | 4 | Great work",
    ])
    assert job_settings.clean_sheet_text(sheet) == (
        "KRA | Target\nCollections closed | In 30 days"
    )


def test_rows_under_no_recognised_header_are_dropped() -> None:
    sheet = "Person\tArea\tMark\nRavi Kumar\tCollections\t4"
    assert job_settings.clean_sheet_text(sheet) == ""


@pytest.mark.parametrize(
    ("label", "measure"),
    [
        ("Q1 Target", True), ("2026 Target", True), ("Key KPI", True), ("KRA Name", True),
        ("KRA Description", True), ("Weightage (%)", True), ("Target (days)", True),
        ("Key Result Area", True), ("Employee Target", False), ("Result", False),
        ("Results", False), ("Target achieved", False), ("Manager Goals", False),
        ("Target (as rated)", False),
    ],
)
def test_measure_labels_take_only_closed_qualifiers(label: str, measure: bool) -> None:
    assert job_settings._is_measure(label) is measure


def test_a_later_header_only_removes_columns() -> None:
    sheet = "\n".join([
        "KRA\tTarget\tWeightage",
        "Collections closed\tIn 30 days\tHigh",
        "Name\tTarget\tRating",
        "Ravi Kumar\tIn a week\t4",
    ])
    cleaned = job_settings.clean_sheet_text(sheet)
    assert "Ravi" not in cleaned and "| 4" not in cleaned
    assert cleaned.splitlines()[-1] == "In a week"


def test_a_word_appraisal_sheet_keeps_only_measures(tmp_path) -> None:
    """A real .docx through the isolated reader, then the sanitizer."""
    import docx  # noqa: PLC0415

    from app.services.projects import reading  # noqa: PLC0415

    document = docx.Document()
    document.add_paragraph("Appraisal for Ravi Kumar, rated by Meena Iyer")
    document.add_paragraph("Each KRA carries a target set by the company")
    table = document.add_table(rows=3, cols=5)
    for row, values in zip(table.rows, [
        ("Name", "KRA", "Target", "Rating", "Comments"),
        ("Ravi Kumar", "Collections closed, on time", "Within 30 days", "4", "Great work"),
        ("Ravi Kumar", "Audit points closed", "All by March", "3", "Needs care"),
    ]):
        for cell, value in zip(row.cells, values):
            cell.text = value
    path = tmp_path / "appraisal.docx"
    document.save(path)
    text = reading.read_document(path.read_bytes(), "appraisal.docx", part="sheet")["text"]
    cleaned = job_settings.clean_sheet_text(text)
    assert cleaned.splitlines() == [
        "Each KRA carries a target set by the company",
        "KRA | Target",
        "Collections closed, on time | Within 30 days",
        "Audit points closed | All by March",
    ]


async def test_suggested_results_are_results_not_duties_and_carry_no_target(monkeypatch) -> None:
    """Item 15: a duty is sent back, and a target the model writes anyway is dropped."""
    replies = iter([
        {"results": [
            {"measure": "Manage the month-end close", "definition": "Close the books.",
             "how_checked": "From the ledger.", "result_type": "Time", "importance": "High"},
        ] * 5, "capabilities": []},
        {"results": [
            {"measure": f"Month-end close finished on schedule {word}",
             "definition": "Books closed when due.", "how_checked": "From the ledger.",
             "result_type": "Time", "importance": "High", "target": "Day three"}
            for word in ("one", "two", "three", "four", "five")
        ], "capabilities": ["Teamwork"]},
    ])
    sent: list = []

    async def fake(task_type, messages, *args, **kwargs):
        sent.append(messages)
        return json.dumps(next(replies))

    monkeypatch.setattr(llm_router, "invoke_llm", fake)
    job = SimpleNamespace(title="Accountant", jd_markdown="Close the books.")
    suggested = await generation.suggest_outcomes(None, job=job, job_grade="Junior")
    assert len(sent) == 2, "the duties were sent back once"
    assert "not a duty" in sent[1][-1]["content"]
    assert [r["text"] for r in suggested.results][0] == "Month-end close finished on schedule one"
    assert all("target" not in r for r in suggested.results)
    assert suggested.capabilities == ["Teamwork"]
    assert "never a duty" in sent[0][0]["content"]


def test_the_outcomes_prompt_says_results_not_duties() -> None:
    text = (APP / "prompts" / "vhint_outcomes.txt").read_text(encoding="utf-8")
    assert text.startswith("# version: 4")
    assert "Never write a target" in text


# ── Section 7: the grade meanings agreed before publishing ───────────────────


def test_the_grade_meanings_are_the_five_grades_in_words() -> None:
    assert [grade for grade, _ in job_settings.GRADE_MEANINGS] == [
        "Very High", "High", "Medium", "Low", "Not enough information",
    ]
    view = job_settings.as_view(None)
    assert view["grade_meanings"][4]["meaning"].endswith("This is not a negative finding")
    assert not view["grades_agreed"] and not view["results_confirmed"]


# ── Item 11: private inputs never reach the public description ──────────────


PRIVATE = "Our board wants this hire to replace the current vendor quietly."


def test_a_repeated_private_sentence_is_found() -> None:
    public = f"About the role. {PRIVATE.upper()} You will build APIs."
    assert jd_generation.private_sentences(public, [PRIVATE]) == [PRIVATE]
    assert jd_generation.private_sentences("You will build APIs.", [PRIVATE]) == []
    # A short private phrase is too common to call a copy.
    assert jd_generation.private_sentences("Build APIs.", ["Build APIs."]) == []


async def test_the_public_prompt_never_carries_private_input(monkeypatch) -> None:
    sent: list = []

    async def fake(task_type, messages, *args, **kwargs):
        sent.append(messages)
        return json.dumps({
            "description": "We are hiring a Backend Engineer to build our services. " * 4,
            "role": "A hands on role building and running services for the platform.",
            "responsibilities": ["Build services in Python.", "Run them in production."],
            "accountabilities": ["The reliability of the services.", "The quality of designs."],
        })

    monkeypatch.setattr(llm_router, "invoke_llm", fake)
    brief = {"title": "Backend Engineer", "skills": ["Python"], "duties": "Build services.",
             "experience_min_years": 2, "experience_max_years": 5, "private_brief": PRIVATE}
    out = await jd_generation.generate_jd_document(brief, [PRIVATE])
    assert out["generated_by_ai"] is True
    assert all(PRIVATE not in json.dumps(messages) for messages in sent)
    assert "Build services." in sent[0][1]["content"]


async def test_a_draft_repeating_private_input_is_refused(monkeypatch) -> None:
    async def leaky(task_type, messages, *args, **kwargs):
        return json.dumps({
            "description": f"We are hiring a Backend Engineer. {PRIVATE} " * 3,
            "role": "A hands on role building and running services for the platform.",
            "responsibilities": ["Build services in Python.", "Run them in production."],
            "accountabilities": ["The reliability of the services.", "The quality of designs."],
        })

    monkeypatch.setattr(llm_router, "invoke_llm", leaky)
    brief = {"title": "Backend Engineer", "skills": ["Python"],
             "experience_min_years": 2, "experience_max_years": 5}
    # The model is sent back and then replaced by the template: nothing private is published.
    out = await jd_generation.generate_jd_document(brief, [PRIVATE])
    assert PRIVATE not in out["jd_markdown"] and out["generated_by_ai"] is False
    # Typed into a public field by the hiring team, it is refused outright.
    with pytest.raises(jd_generation.PrivateInputInPublicText):
        await jd_generation.generate_jd_document(brief | {"skills": [PRIVATE]}, [PRIVATE])


# ── Candidates never see the agreed results ──────────────────────────────────


def test_no_candidate_facing_route_reads_the_agreed_results() -> None:
    """A module that serves candidates (it authenticates one) never reads the
    job's settings view or its outcomes."""
    pattern = re.compile(r"outcomes_json|job_settings\.as_view|agreed_results|results_confirmed")
    offending, scanned = [], 0
    for path in (APP / "api").rglob("*.py"):
        text = path.read_text(encoding="utf-8")
        if "get_current_candidate" not in text:
            continue
        scanned += 1
        if pattern.search(text):
            offending.append(path.name)
    assert scanned >= 3, "the sweep read no candidate module"
    assert offending == []
    # Positive control: the employer's settings route does read them.
    assert pattern.search((APP / "api" / "vhint.py").read_text(encoding="utf-8"))
