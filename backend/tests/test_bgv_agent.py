"""The verification request to a previous employer is fixed, formal copy.

Owner, 2026-12-26: no model writes or personalises an email body. The request
used to be model-written behind a grounding gate; it is now one template, and
these tests pin what that template must carry. The dangerous failure for this
email is a WRONG FACT: an employer asked to confirm a date nobody claimed
answers "no", and a true claim is filed as a discrepancy. A template copies
each stated fact verbatim, so the test asserts every one is present and no
number the facts lack appears.
"""
from __future__ import annotations

import datetime
import pathlib
import re

from app.services import bgv_agent

BACKEND = pathlib.Path(__file__).resolve().parents[1]

FACTS = bgv_agent.FactBlock(
    candidate_name="Karthik Kumar",
    employer_name="Company A",
    designation="Java Developer",
    started_on=datetime.date(2019, 1, 7),
    ended_on=datetime.date(2021, 6, 30),
    hr_name="Asha R",
    recruiter_team="Recruitment team, Sarkar Corp",
)


def test_every_stated_fact_appears_verbatim() -> None:
    body = bgv_agent.deterministic_body(FACTS)
    start, end = FACTS.period()
    for fact in ("Karthik Kumar", "Company A", "Java Developer", "Asha R", start, end):
        assert fact in body, fact


def test_no_number_the_facts_lack() -> None:
    body = bgv_agent.deterministic_body(FACTS)
    allowed = set(re.findall(r"\d+", " ".join(FACTS.period())))
    assert set(re.findall(r"\d+", body)) <= allowed


def test_it_asks_rather_than_asserts() -> None:
    """The claim is unconfirmed: the email says the candidate STATED it."""
    body = bgv_agent.deterministic_body(FACTS)
    assert "has stated that" in body and "confirm" in body


def test_it_is_a_formal_letter() -> None:
    body = bgv_agent.deterministic_body(FACTS)
    assert body.startswith("Dear Asha R,\n\n")
    assert body.rstrip().endswith("Kind regards,\nRecruitment team, Sarkar Corp")
    assert "!" not in body and chr(8212) not in body
    for casual in ("Hi ", "Hello", "Hey", "Cheers", "Thanks!"):
        assert casual not in body, casual


def test_a_blank_hr_name_is_addressed_formally() -> None:
    import dataclasses

    body = bgv_agent.deterministic_body(dataclasses.replace(FACTS, hr_name="  "))
    assert body.startswith("Dear Sir or Madam,\n\n")


def test_the_form_link_sits_above_the_sign_off() -> None:
    body = bgv_agent.deterministic_body(FACTS, "Use the secure form:\nhttps://x.test/v/t")
    assert body.index("https://x.test/v/t") < body.index("Kind regards,")
    assert body.rstrip().endswith("Recruitment team, Sarkar Corp")


def test_the_subject_is_composed_and_names_both_parties() -> None:
    subject = bgv_agent.subject_for(FACTS)
    assert "Karthik Kumar" in subject and "Company A" in subject


def test_the_fact_block_has_no_free_form_escape_hatch() -> None:
    """The template has a slot for each field and nothing else, so a `context`
    or `notes` field would be text the email could carry unreviewed."""
    fields = set(bgv_agent.FactBlock.__dataclass_fields__)
    assert fields == {
        "candidate_name",
        "employer_name",
        "designation",
        "started_on",
        "ended_on",
        "hr_name",
        "recruiter_team",
    }


def test_the_module_calls_no_model() -> None:
    source = (BACKEND / "app" / "services" / "bgv_agent.py").read_text(encoding="utf-8")
    assert "llm_router" not in source and "invoke_llm" not in source
