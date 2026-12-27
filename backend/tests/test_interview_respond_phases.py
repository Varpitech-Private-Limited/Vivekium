"""An answer is taken in two phases, and the classifier runs between them with
no lock, transaction or connection held (REL-D12).

Phase one claims the turn, so of five requests answering one turn exactly one
is judged (one set of classifier calls) and written; the others are a 409 with
no model call. While the classifier reads, this request holds no lock on the
conversation row: another connection takes it within a short lock timeout.
"""
from __future__ import annotations

import asyncio
from concurrent.futures import ThreadPoolExecutor

import pytest
from sqlalchemy import text

from app.core import kv
from app.core.db import superadmin_scope
from app.services import answer_classification
from app.services.assessment_conversation import turns
from tests import conversation_world as cw
from tests import interview_world as iw
from tests.test_interview_engine import _answers, candidate, world  # noqa: F401  (fixtures)


@pytest.fixture(autouse=True)
def _coverage_agent(monkeypatch):
    """The conversation agent, scripted (`interview_world.script_agent`)."""
    return iw.script_agent(monkeypatch)


async def test_five_answers_for_one_turn_are_judged_once_and_written_once(
    candidate, world, monkeypatch  # noqa: F811
) -> None:
    judged: list[str] = []
    row_free: list[bool] = []

    async def _classify(*, session, question, answer, transcript, flag=None):
        assert session is None, "the classifier is handed no session"
        judged.append(answer)
        factory = cw.sessions()
        async with factory() as s, s.begin(), superadmin_scope(s):
            # Times out if this request still held the row lock across this
            # call. The others' phase one holds it only for moments.
            await s.execute(text("SET LOCAL lock_timeout = '3s'"))
            await s.execute(
                text("SELECT id FROM assessment_conversations WHERE id = :c FOR UPDATE"),
                {"c": str(world.conversation)},
            )
            row_free.append(True)
        # Long enough for the other four to arrive while the claim is held.
        await asyncio.sleep(1)
        return answer_classification.Classification(
            label="substantive", confidence="high", reason="scripted",
            needs_rechallenge=False, scorable=True,
        )

    monkeypatch.setattr(answer_classification, "classify", _classify)
    with iw.client(candidate) as http:
        tab = iw.Tab(http, world)
        iw.ok(tab.start())
        seq = tab.view["turn_seq"]
        with ThreadPoolExecutor(max_workers=5) as pool:
            answers = list(pool.map(lambda _: tab.respond(iw.FULL, turn_seq=seq), range(5)))
    assert sorted(a.status_code for a in answers) == [200, 409, 409, 409, 409], [a.text for a in answers]
    assert len(judged) == 1 and row_free == [True]
    assert len(await _answers(world)) == 1
    # The claim was given back.
    assert await kv.get(f"interview_answer:{world.conversation}", str(seq)) is None


async def test_with_no_store_for_the_claim_the_answer_is_refused_unjudged(
    candidate, world, monkeypatch  # noqa: F811
) -> None:
    judged: list[str] = []

    async def _classify(**kwargs):
        judged.append(kwargs["answer"])
        raise AssertionError("judged without a claim")

    async def _down(*args, **kwargs):
        raise kv.KvUnavailable("down")

    monkeypatch.setattr(answer_classification, "classify", _classify)
    with iw.client(candidate) as http:
        tab = iw.Tab(http, world)
        iw.ok(tab.start())
        monkeypatch.setattr(turns.kv, "set_if_absent", _down)
        refused = tab.respond(iw.FULL)
    assert refused.status_code == 503
    assert refused.json()["detail"] == turns.CLAIM_UNAVAILABLE_DETAIL
    assert judged == [] and await _answers(world) == []


async def test_the_classifier_is_attributed_to_the_conversations_company(
    candidate, world, monkeypatch  # noqa: F811
) -> None:
    """A candidate route runs under superadmin_scope, so no tenant_scope says
    whose spend the classifier is; the route says it (review M1)."""
    from app.core.db import current_tenant_id

    seen: list[object] = []

    async def _classify(*, session, question, answer, transcript, flag=None):
        seen.append(current_tenant_id())
        return answer_classification.Classification(
            label="substantive", confidence="high", reason="scripted",
            needs_rechallenge=False, scorable=True,
        )

    monkeypatch.setattr(answer_classification, "classify", _classify)
    with iw.client(candidate) as http:
        tab = iw.Tab(http, world)
        iw.ok(tab.start())
        iw.ok(tab.respond(iw.FULL, turn_seq=tab.view["turn_seq"]))
    assert seen and set(seen) == {world.tenant}
