"""Y2: an uncertain reading is read twice more and the majority kept.

Pure: the re-read is driven through `reread.settle` with the real grounding
and scoring, and the model doubled at the router boundary for the judge test.
"""
from __future__ import annotations

import json
import uuid

from app.services import llm_router
from app.services.assessment_contract import BUCKET_MUST_HAVE, ContractSkill
from app.services.yukti import config, grounding, inputs, judge, reread, scoring
from app.services.yukti.grounding import RawItem, RawJudgement

KAFKA = ContractSkill(uuid.uuid4(), "Kafka stream processing", BUCKET_MUST_HAVE, 1, "")
LINE = "Operated the Kafka stream processing cluster for fraud alerts"
RESUME = "Senior data engineer\n" + LINE
CTX = inputs.JobContext(
    job_id=uuid.uuid4(), title="Data Engineer", department=None, grade_label="Managerial",
    experience_band=None, jd_text="", role_summary="", skills=(KAFKA,),
    all_skill_names=(KAFKA.name,), needs=(), contract_digest="d" * 64,
    contract_version=1, jd_redacted=False,
)
CANDIDATE = inputs.CandidateInput(
    link_id=uuid.uuid4(), profile_id=uuid.uuid4(), resume_text=RESUME,
    redacted=False, truncated=False, neutralised=False,
)


def _raw(verdict: str, quote: str = LINE) -> RawJudgement:
    return RawJudgement(
        skills={KAFKA.id: RawItem(verdict, quote)},
        experience=RawItem("none"), role_fit=RawItem("none"), needs=(),
    )


def read(raw: RawJudgement):
    grounded = grounding.ground(CTX.skills, {}, raw, CANDIDATE.grounding_text)
    return grounded, scoring.outcome_from_judgement(
        CTX, CANDIDATE, grounded, {}, model_id="m", prompt_version="v"
    )


class Judge:
    def __init__(self, *results) -> None:
        self.results = list(results)
        self.calls = 0

    async def __call__(self):
        self.calls += 1
        return self.results.pop(0)


async def test_a_certain_reading_is_not_read_again() -> None:
    grounded, first = read(_raw("strong"))
    assert reread.triggers(grounded, first.pre_score) == []
    again = Judge()
    assert await reread.settle(first, grounded, judge=again, read=read) is first
    assert again.calls == 0
    assert "reread" not in first.provenance


async def test_a_must_have_read_as_some_is_read_twice_more_and_the_majority_wins() -> None:
    grounded, first = read(_raw("some"))
    assert reread.TRIGGER_MUST_HAVE_SOME in reread.triggers(grounded, first.pre_score)
    again = Judge(_raw("strong"), _raw("strong"))
    kept = await reread.settle(first, grounded, judge=again, read=read)
    assert again.calls == reread.REREADS == 2
    _, strong = read(_raw("strong"))
    assert kept.pre_score == strong.pre_score
    assert kept.provenance["reread"] == {
        "triggers": [reread.TRIGGER_MUST_HAVE_SOME], "failed": [], "outcome": reread.OUTCOME_MAJORITY,
    }


async def test_the_first_reading_stands_when_two_of_three_agree_with_it() -> None:
    grounded, first = read(_raw("some"))
    kept = await reread.settle(first, grounded, judge=Judge(_raw("strong"), _raw("some")), read=read)
    assert kept.pre_score == first.pre_score
    assert kept.provenance["reread"]["outcome"] == reread.OUTCOME_MAJORITY


async def test_a_dropped_quote_triggers_a_re_read() -> None:
    grounded, first = read(_raw("strong", quote="a passage that is not in the resume at all"))
    assert reread.TRIGGER_QUOTE_DROPPED in reread.triggers(grounded, first.pre_score)


def test_a_score_near_a_grade_floor_triggers_and_one_far_from_it_does_not() -> None:
    grounded, _ = read(_raw("strong"))
    assert reread.triggers(grounded, 74.0) == [reread.TRIGGER_NEAR_BOUNDARY]
    assert reread.triggers(grounded, 82.0) == []
    assert reread.triggers(grounded, None) == []


def test_three_different_readings_keep_the_middle_one() -> None:
    low, mid, high = (scoring.YuktiOutcome(uuid.uuid4(), None, config.STATUS_SCORED, s, None, (), {}) for s in (20.0, 50.0, 90.0))
    assert reread.choose([high, low, mid]) == (mid, reread.OUTCOME_MEDIAN)
    unscored = scoring.YuktiOutcome(uuid.uuid4(), None, config.STATUS_NOT_ASSESSED, None, "x", (), {})
    assert reread.choose([unscored, mid, high]) == (mid, reread.OUTCOME_MEDIAN)


async def test_a_failed_re_read_is_recorded_and_the_first_reading_kept() -> None:
    grounded, first = read(_raw("some"))
    failure = judge.JudgeFailure(config.FAILURE_MODEL_UNAVAILABLE)
    kept = await reread.settle(first, grounded, judge=Judge(failure, _raw("strong")), read=read)
    assert kept.pre_score == first.pre_score
    assert kept.provenance["reread"]["failed"] == [config.FAILURE_MODEL_UNAVAILABLE]
    assert kept.provenance["reread"]["outcome"] == reread.OUTCOME_FIRST_KEPT


async def test_each_re_read_is_its_own_call_with_one_resume(monkeypatch) -> None:
    prompts: list[dict] = []

    async def router(task_type, messages, response_format_json=False, session=None):
        payload = json.loads(messages[-1]["content"])
        prompts.append(payload)
        return json.dumps({"results": [{
            "candidate": "c1",
            "skills": [{"skill": "s1", "verdict": "strong", "quote": LINE}],
            "experience_level": {"verdict": "none", "quote": "", "tag": ""},
            "role_fit": {"verdict": "none", "quote": "", "tag": ""},
            "company_needs": [],
        }]})

    monkeypatch.setattr(llm_router, "chat_completion", router)
    grounded, first = read(_raw("some"))

    async def again():
        return (await judge.judge_batch(None, CTX, [CANDIDATE]))[CANDIDATE.link_id]

    await reread.settle(first, grounded, judge=again, read=read)
    assert len(prompts) == 2
    assert all(len(p["candidates"]) == 1 for p in prompts)


async def test_the_reread_provenance_holds_no_number() -> None:
    grounded, first = read(_raw("some"))
    kept = await reread.settle(first, grounded, judge=Judge(_raw("none"), _raw("strong")), read=read)

    def numbers(value, path=""):
        if isinstance(value, bool) or value is None or isinstance(value, str):
            return []
        if isinstance(value, (int, float)):
            return [path]
        items = value.items() if isinstance(value, dict) else enumerate(value)
        return [n for key, item in items for n in numbers(item, f"{path}.{key}")]

    assert numbers(dict(kept.provenance)) == [".contract_version"]
