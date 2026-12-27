"""`pickready.ai_release_check` through the real worker handler, with scripted
models: a sound sample passes, a bad one is a failed message, and the line a
public log shows holds the part, the checks and the seconds only."""
from __future__ import annotations

import json
import logging
import pathlib
import re

import pytest
import yaml

from app.scripts import release_samples
from app.services import llm_router
from app.workers.entrypoints import lambda_worker
from app.workers.registry import RLS_BYPASS, Queue, resolve
from harness.doubles import interview_model, vhint_model

WORKFLOWS = pathlib.Path(__file__).resolve().parents[2] / ".github" / "workflows"
NAME = "pickready.ai_release_check"
LINE = re.compile(r"ai_release_check part=[A-Za-z ]+ seconds=\d+ passed=[a-z_,]+ failed=[a-z_,]+")
#: An interview also says which questions stayed unwritten: positions and the code's own reasons.
WHY = re.compile(r"ai_release_check part=[A-Za-z ]+ unconfirmed=(none|([a-z]+-\d+/[A-Za-z0-9' ]+=\d+,?)+)")


def _review(request: dict) -> dict:
    good = "set(" in request["code"]
    return {
        "band": "strong" if good else "weak", "syntax_ok": True,
        "reasoning": " ".join(["The program reads the line and the result follows from what it does with it."] * 6),
        "strengths": ["It reads the line."], "gaps": [] if good else ["It counts characters."],
        "citations": ["input()"],
    }


def _summary(_pack: str) -> dict:
    return {
        "what_it_does": "Compares a stock count with a ledger.",
        "capabilities": [{"capability": "Comparing two sources", "evidence": ["E1"]}],
        "claim_assessments": [{"claim": "Finds the items that differ", "assessment": "strongly supported",
                               "supporting_evidence": ["A function that compares them"], "limiting_evidence": []}],
        "synthesis": "The files show a small comparison with a test.",
        "evidence_strength": "Moderate",
    }


class Models:
    """Every model the check calls. `spoil(task, reply)` may change a reply."""

    def __init__(self, spoil=lambda task, reply: reply) -> None:
        self.spoil, self.narrator = spoil, vhint_model.Model()

    async def __call__(self, task, messages, **kwargs) -> str:
        assert kwargs.get("session") is None, "the check has no database session"
        said = messages[1]["content"]
        if task in interview_model.ANSWERS:
            reply = interview_model.ANSWERS[task](json.loads(said))
        elif task == "coding_quality_review":
            reply = _review(json.loads(said))
        elif task == "project_evidence":
            reply = _summary(said)
        else:
            reply = json.loads(self.narrator.answer(messages))
        return json.dumps(self.spoil(task, reply))


def _send(part: str) -> list:
    body = json.dumps({"run_id": "", "task": NAME, "args": [part], "kwargs": {}})
    event = {"Records": [{"messageId": "ai-release-check", "body": body}]}
    return lambda_worker.lambda_handler(event, None)["batchItemFailures"]


def _lines(caplog) -> list[str]:
    said = [r.getMessage() for r in caplog.records if r.getMessage().startswith("ai_release_check")]
    reasons = [line for line in said if " unconfirmed=" in line]
    assert all(WHY.fullmatch(line) for line in reasons), reasons
    return [line for line in said if line not in reasons]


@pytest.fixture(autouse=True)
def _no_database(monkeypatch) -> None:
    from app.workers import runtime

    def refused(*_args, **_kwargs):
        raise AssertionError("the check opened a database session")

    monkeypatch.setattr(runtime, "worker_session", refused)
    monkeypatch.setattr(runtime, "tenant_worker_session", refused)


@pytest.mark.parametrize("part", list(release_samples.PARTS))
def test_a_sound_sample_passes_and_the_log_holds_no_content(part, monkeypatch, caplog) -> None:
    monkeypatch.setattr(llm_router, "invoke_llm", Models())
    with caplog.at_level(logging.INFO):
        assert _send(part) == []
    [line] = _lines(caplog)
    assert LINE.fullmatch(line) and line.endswith("failed=none"), line


def _flat(task, reply):
    return {**reply, "band": "strong", "gaps": []} if task == "coding_quality_review" else reply


def _dashed(task, reply):
    return {**reply, "gaps": ["It counts" + chr(8212) + "characters."]} if task == "coding_quality_review" else reply


def _uncited(task, reply):
    return {**reply, "capabilities": []} if task == "project_evidence" else reply


def _dashed_question(task, reply):
    return {**reply, "question": reply["question"].replace(" on ", " " + chr(8212) + " on ", 1)} \
        if "question" in reply else reply


@pytest.mark.parametrize(("part", "spoil", "check"), [
    ("coding review", _flat, "good_above_weak"),
    ("coding review", _flat, "persuading_earns_nothing"),
    ("coding review", _dashed, "no_em_dash"),
    ("project summary", _uncited, "cites_the_files"),
    ("Data Engineer", _dashed_question, "every_position_written"),
])
def test_a_failed_check_is_named_and_is_a_failed_message(part, spoil, check, monkeypatch, caplog) -> None:
    monkeypatch.setattr(llm_router, "invoke_llm", Models(spoil))
    with caplog.at_level(logging.INFO):
        assert _send(part) == [{"itemIdentifier": "ai-release-check"}]
    [line] = _lines(caplog)
    assert LINE.fullmatch(line) and check in line.rsplit("failed=", 1)[1].split(","), line


def test_a_report_remark_stating_a_score_is_a_failed_message(monkeypatch, caplog) -> None:
    def figure(task, reply):
        return {**reply, "remark": reply["remark"] + " That is a score of eighty out of a hundred."} \
            if "remark" in reply else reply

    monkeypatch.setattr(llm_router, "invoke_llm", Models(figure))
    assert _send("report narrative") == [{"itemIdentifier": "ai-release-check"}]


def test_the_task_is_sent_to_the_long_worker_once() -> None:
    spec = resolve(NAME)
    assert (spec.queue, spec.max_attempts, spec.rls) == (Queue.DATA_DUTIES, 1, RLS_BYPASS)


def test_the_workflow_sends_every_part_and_the_release_calls_it_after_going_live() -> None:
    check = (WORKFLOWS / "ai-check.yml").read_text(encoding="utf-8")
    [listed] = re.findall(r"parts=\((.*)\)", check)
    assert re.findall(r'"([^"]+)"', listed) == list(release_samples.PARTS)
    assert NAME in check and "batchItemFailures" in check and "--qualifier live" in check
    # YAML reads the key `on` as true.
    assert set(yaml.safe_load(check)[True]) == {"workflow_call", "workflow_dispatch"}

    jobs = yaml.safe_load((WORKFLOWS / "release.yml").read_text(encoding="utf-8"))["jobs"]
    job = jobs["ai"]
    assert job["uses"] == "./.github/workflows/ai-check.yml" and job["needs"] == "apply"
    assert "needs.apply.outputs.ai == 'true'" in job["if"]
    # Read after the step that undoes a release, so it can never cause one.
    names = [step.get("name") for step in jobs["apply"]["steps"]]
    assert names.index("Undo the release") < names.index("See whether the models' writing may have changed")
    watched = next(s for s in jobs["apply"]["steps"] if s.get("id") == "ai")["run"]
    root = WORKFLOWS.parents[1]
    paths = re.findall(r"backend/[\w./]+", watched)
    assert paths and all((root / path).exists() for path in paths), paths
