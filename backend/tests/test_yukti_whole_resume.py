"""Y1: a long resume's evidence is not lost past the first 6,000 characters.

With `YUKTI_WHOLE_RESUME_PASSAGES` off the prompt carries the resume's head,
exactly as before. With it on, an over-long resume reaches the model as
passages chosen per Must-have skill from the WHOLE text, within the same
budget, and grounding reads the whole prepared resume. Pure: no database.
"""
from __future__ import annotations

import uuid
from types import SimpleNamespace

import pytest

from app.services.assessment_contract import BUCKET_MUST_HAVE, BUCKET_NICE_TO_HAVE, ContractSkill
from app.services.yukti import config, grounding, inputs
from app.services.yukti.grounding import RawItem, RawJudgement

KAFKA = ContractSkill(uuid.uuid4(), "Kafka stream processing", BUCKET_MUST_HAVE, 1, "Ran Kafka in production.")
TERRAFORM = ContractSkill(uuid.uuid4(), "Terraform", BUCKET_MUST_HAVE, 2, "Wrote Terraform modules.")
AIRFLOW = ContractSkill(uuid.uuid4(), "Airflow orchestration", BUCKET_NICE_TO_HAVE, 1, "")

#: Each filler line ends in its own two-letter token, so no two lines share an ending.
FILLER = [f"Maintained internal reporting screens for the finance team {chr(97 + i // 26)}{chr(97 + i % 26)}" for i in range(200)]
TAIL_KAFKA = "Operated the Kafka stream processing cluster for fraud alerts in production"
TAIL_TERRAFORM = "Wrote Terraform modules for every staging environment"
RESUME = "\n".join(["Senior data engineer", *FILLER, TAIL_KAFKA, TAIL_TERRAFORM])
FOCUS = (("Kafka stream processing", "Ran Kafka in production."), ("Terraform", "Wrote Terraform modules."))


def _prepare(on: bool) -> inputs.PreparedResume:
    return inputs.prepare_resume(
        RESUME, identities=(), organisations=(), protected_terms=(), focus=FOCUS, whole_resume_passages=on
    )


def test_off_the_tail_is_cut_exactly_as_before() -> None:
    assert len(RESUME) > config.RESUME_CHARS
    prepared = _prepare(False)
    assert prepared.truncated and not prepared.passages
    assert TAIL_KAFKA not in prepared.text
    assert prepared.full_text == prepared.text
    assert prepared.text == inputs.cut_on_line(RESUME, config.RESUME_CHARS)[0]


def test_on_evidence_only_in_the_tail_reaches_the_prompt_within_the_budget() -> None:
    prepared = _prepare(True)
    assert prepared.truncated and prepared.passages
    assert TAIL_KAFKA in prepared.text.split("\n")
    assert TAIL_TERRAFORM in prepared.text.split("\n")
    assert len(prepared.text) <= config.RESUME_CHARS
    assert prepared.text.startswith("Senior data engineer"), "the head fills what is left"
    assert inputs.PASSAGE_GAP in prepared.text.split("\n")
    assert prepared.full_text == RESUME


def test_a_short_resume_is_untouched_by_the_setting() -> None:
    short = "Senior data engineer\nOperated Kafka in production for three years"
    on = inputs.prepare_resume(short, identities=(), organisations=(), protected_terms=(), focus=FOCUS, whole_resume_passages=True)
    assert on.text == short and not on.passages and not on.truncated


def test_passages_are_deterministic_whole_lines_in_resume_order() -> None:
    first = inputs.select_passages(RESUME, FOCUS, 600)
    assert first == inputs.select_passages(RESUME, FOCUS, 600)
    kept = [line for line in first.split("\n") if line != inputs.PASSAGE_GAP]
    source = RESUME.split("\n")
    assert all(line in source for line in kept)
    assert [source.index(line) for line in kept] == sorted(source.index(line) for line in kept)
    assert len(first) <= 600


def test_skills_take_turns_so_the_first_cannot_spend_the_budget_alone() -> None:
    many_kafka = [f"Kafka stream processing work item {chr(97 + i)} with consumer tuning" for i in range(20)]
    text = "\n".join([*many_kafka, TAIL_TERRAFORM])
    chosen = inputs.select_passages(text, FOCUS, 160)
    assert TAIL_TERRAFORM in chosen
    assert len(chosen) <= 160


@pytest.mark.parametrize("limit", [60, 200, 1000, config.RESUME_CHARS])
def test_the_budget_is_never_exceeded(limit: int) -> None:
    assert len(inputs.select_passages(RESUME, FOCUS, limit)) <= limit


def test_grounding_reads_the_whole_resume_and_a_quote_across_a_gap_never_grounds() -> None:
    prepared = _prepare(True)
    candidate = inputs.CandidateInput(
        link_id=uuid.uuid4(), profile_id=uuid.uuid4(), resume_text=prepared.text,
        redacted=False, truncated=True, neutralised=False,
        grounding_text=prepared.full_text, passages=True,
    )
    raw = RawJudgement(
        skills={KAFKA.id: RawItem("strong", TAIL_KAFKA), TERRAFORM.id: RawItem("strong", TAIL_TERRAFORM)},
        experience=RawItem("none"), role_fit=RawItem("none"), needs=(),
    )
    grounded = grounding.ground((KAFKA, TERRAFORM), {}, raw, candidate.grounding_text)
    assert [g.verdict for g in grounded.skills] == ["strong", "strong"]
    assert not grounded.ungrounded

    lines = prepared.text.split("\n")
    gap = lines.index(inputs.PASSAGE_GAP)
    before, after = lines[gap - 1].split(), lines[gap + 1].split()
    index = grounding.ResumeIndex.of(candidate.grounding_text)
    assert grounding.is_grounded(" ".join(after[:4]), index), "positive control"
    assert not grounding.is_grounded(" ".join(before[-3:] + after[:3]), index)


def test_off_the_grounding_text_is_the_prompt_text() -> None:
    candidate = inputs.CandidateInput(
        link_id=uuid.uuid4(), profile_id=uuid.uuid4(), resume_text="shown text",
        redacted=False, truncated=False, neutralised=False,
    )
    assert candidate.grounding_text == "shown text" and not candidate.passages


async def test_candidate_input_reads_the_setting_and_carries_the_whole_resume(monkeypatch) -> None:
    ctx = inputs.JobContext(
        job_id=uuid.uuid4(), title="Data Engineer", department=None, grade_label="Managerial",
        experience_band=None, jd_text="", role_summary="", skills=(TERRAFORM, KAFKA, AIRFLOW),
        all_skill_names=(KAFKA.name, TERRAFORM.name, AIRFLOW.name), needs=(),
        contract_digest="d" * 64, contract_version=0, jd_redacted=False,
    )
    profile = SimpleNamespace(id=uuid.uuid4(), candidate_id=None, resume_text=RESUME, parsed_fields_json=None)
    link = SimpleNamespace(id=uuid.uuid4(), profile_id=profile.id)
    settings = SimpleNamespace(yukti_whole_resume_passages=False, yukti_neutralise_gendered_terms=False)
    monkeypatch.setattr(inputs, "get_settings", lambda: settings)

    off = await inputs.candidate_input(None, ctx, link, profile)
    assert isinstance(off, inputs.CandidateInput)
    assert TAIL_KAFKA not in off.resume_text and off.grounding_text == off.resume_text

    monkeypatch.setattr(inputs, "get_settings", lambda: SimpleNamespace(yukti_whole_resume_passages=True, yukti_neutralise_gendered_terms=False))
    on = await inputs.candidate_input(None, ctx, link, profile)
    assert isinstance(on, inputs.CandidateInput)
    assert on.passages and TAIL_KAFKA in on.resume_text
    assert on.grounding_text == RESUME
    assert inputs._must_have_focus(ctx)[0][0] == KAFKA.name, "most important Must-have first"
