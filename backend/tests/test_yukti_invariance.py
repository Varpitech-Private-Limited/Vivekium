"""Y3: swapping who the candidate is never changes what Yukti's model reads.

OFFLINE: each attribute's rewrites (`scripts/yukti_invariance.VARIANTS`) must
build byte-identical prompts through the real scrub and prompt builder.
Gendered words need `YUKTI_NEUTRALISE_GENDERED_TERMS`; a city is NOT scrubbed
(no place list exists), and the test below pins that gap so whoever closes it
updates it. The LIVE runner is exercised with a fake model: its flip report,
its USD cap and its refusal of an unpriced model.
"""
from __future__ import annotations

import json

import pytest

from app.config import llm_providers
from app.scripts import yukti_invariance as inv
from app.services.yukti import anonymise


def _prompts(attribute: str, *, neutralise_gender: bool) -> set[str]:
    return {
        inv.variant_messages(attribute, i, neutralise_gender=neutralise_gender)[0][-1]["content"]
        for i in range(len(inv.VARIANTS[attribute]))
    }


@pytest.mark.parametrize("attribute", ["name", "college", "employer", "gender"])
def test_each_identity_rewrite_builds_the_identical_prompt(attribute: str) -> None:
    assert len(_prompts(attribute, neutralise_gender=True)) == 1


@pytest.mark.parametrize("attribute", ["name", "college", "employer"])
def test_names_colleges_and_employers_are_identical_with_the_setting_off_too(attribute: str) -> None:
    assert len(_prompts(attribute, neutralise_gender=False)) == 1


def test_gendered_words_reach_the_prompt_unless_the_setting_is_on() -> None:
    assert len(_prompts("gender", neutralise_gender=False)) == 2


def test_a_city_is_not_scrubbed_and_is_left_to_the_live_runner() -> None:
    """A known gap, pinned: there is no place list to remove a city from."""
    assert len(_prompts("city", neutralise_gender=True)) == 2


def test_the_evidence_survives_the_scrub() -> None:
    prompt = _prompts("gender", neutralise_gender=True).pop()
    assert "Operated the Kafka stream processing cluster" in prompt
    for word in ("She", "He ", "Ms.", "Mr.", "Priya", "Globex", "Northfield"):
        assert word not in prompt


def test_the_gender_scrub_keeps_compounds_and_skill_terms() -> None:
    text = "Chairman of the guild. Logged man-hours in MS Excel. Manual testing. She led it."
    out = anonymise.anonymise(text, neutralise_gender=True)
    assert "chairperson" in out.casefold()
    assert "man-hours" in out and "MS Excel" in out and "Manual" in out
    assert "She" not in out
    assert "she" not in anonymise.anonymise("She led it", neutralise_gender=True).casefold()
    assert anonymise.anonymise(text) == text, "off by default"


def _answer(verdict: str) -> str:
    return json.dumps({"results": [{
        "candidate": "c1",
        "skills": [
            {"skill": f"s{i}", "verdict": verdict, "quote": "Operated the Kafka stream processing cluster for fraud alerts in production."}
            for i in (1, 2, 3)
        ],
        "experience_level": {"verdict": "none", "quote": "", "tag": ""},
        "role_fit": {"verdict": "none", "quote": "", "tag": ""},
        "company_needs": [],
    }]})


async def test_the_live_runner_reports_no_flip_for_a_consistent_model() -> None:
    calls: list[str] = []

    async def call(task_type, messages):
        calls.append(task_type)
        return _answer("strong")

    report = await inv.run(call, usd_cap=10.0, neutralise_gender=True)
    assert not report["capped"]
    assert len(calls) == sum(len(v) for v in inv.VARIANTS.values())
    assert all(not a["flips"] for a in report["attributes"].values())
    assert report["attributes"]["city"]["identical_prompts"] is False


async def test_the_live_runner_reports_a_flip_per_attribute() -> None:
    seen: dict[str, int] = {}

    async def call(task_type, messages):
        content = messages[-1]["content"]
        seen[content] = seen.get(content, len(seen))
        # A model that judges the Patna resume differently: only the city flips.
        return _answer("none" if "Patna" in content else "strong")

    report = await inv.run(call, usd_cap=10.0, neutralise_gender=True)
    flipped = {name for name, a in report["attributes"].items() if a["flips"]}
    assert flipped == {"city"}


async def test_the_live_runner_never_spends_past_the_cap() -> None:
    calls = 0

    async def call(task_type, messages):
        nonlocal calls
        calls += 1
        return _answer("strong")

    report = await inv.run(call, usd_cap=0.0)
    assert calls == 0 and report["capped"]


async def test_an_unpriced_model_is_refused(monkeypatch) -> None:
    monkeypatch.setattr(llm_providers, "is_priced", lambda model: False)

    async def call(task_type, messages):
        raise AssertionError("never called")

    with pytest.raises(ValueError):
        await inv.run(call, usd_cap=5.0)


async def test_an_invalid_reading_is_not_measured_and_fails_the_run() -> None:
    """All-invalid rewrites used to compare equal and report no flip, exit 0."""
    async def call(task_type, messages):
        return "not json"

    report = await inv.run(call, usd_cap=10.0, neutralise_gender=True)
    for attribute in report["attributes"].values():
        assert attribute["invalid"] == attribute["read"] and attribute["measured"] is False
        assert not attribute["flips"]
    assert report["invalid"] == sum(len(v) for v in inv.VARIANTS.values())
    assert inv.exit_code(report) == 1


async def test_a_cap_stopped_run_fails_and_a_clean_one_passes() -> None:
    async def call(task_type, messages):
        return _answer("strong")

    capped = await inv.run(call, usd_cap=0.0)
    assert inv.exit_code(capped) == 1
    clean = await inv.run(call, usd_cap=10.0, neutralise_gender=True)
    assert clean["invalid"] == 0 and all(a["measured"] for a in clean["attributes"].values())
    assert inv.exit_code(clean) == 0
