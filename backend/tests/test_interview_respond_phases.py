"""An answer is taken in two phases, and the classifier runs between them with
no lock, transaction or connection held (REL-D12).

Two requests answering one turn both reach the classifier AT ONCE, which they
could not while the row lock was held across it, and exactly one of them is
written: the other finds the turn moved on and is a 409 with nothing written.
"""
from __future__ import annotations

import asyncio
from concurrent.futures import ThreadPoolExecutor

from app.services import answer_classification
from tests import interview_world as iw
from tests.test_interview_engine import _answers, candidate, world  # noqa: F401  (fixtures)


async def test_two_answers_for_one_turn_are_judged_together_and_written_once(
    candidate, world, monkeypatch  # noqa: F811
) -> None:
    arrived: list[str] = []
    together: dict[str, asyncio.Event] = {}

    async def _classify(*, session, question, answer, transcript, flag=None):
        assert session is None, "the classifier is handed no session"
        arrived.append(answer)
        both = together.setdefault("both", asyncio.Event())
        if len(arrived) >= 2:
            both.set()
        # With the lock held across this call the second request would wait
        # at the lock, and this wait would time out.
        await asyncio.wait_for(both.wait(), timeout=20)
        return answer_classification.Classification(
            label="substantive", confidence="high", reason="scripted",
            needs_rechallenge=False, scorable=True,
        )

    monkeypatch.setattr(answer_classification, "classify", _classify)
    with iw.client(candidate) as http:
        tab = iw.Tab(http, world)
        iw.ok(tab.start())
        with ThreadPoolExecutor(max_workers=2) as pool:
            answers = list(pool.map(lambda _: tab.respond(iw.LONG), range(2)))
    assert sorted(a.status_code for a in answers) == [200, 409], [a.text for a in answers]
    assert len(arrived) == 2
    assert len(await _answers(world)) == 1
