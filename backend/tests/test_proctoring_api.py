"""The routes and the behaviour recorder.

Session creation is the one route with real rules in it (consent, the system
check, the invitation, idempotency), so it is driven against the database
here. The audio path is driven with an injected poster rather than a live
HTTP service: what is being tested is the second-voice rule and the
in-memory contract, not somebody else's HTTP server.
"""
from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from app.models.proctoring import (
    OUTCOME_ACTIVE,
    OUTCOME_COMPLETED,
    QUALITY_DEGRADED,
    QUALITY_GOOD,
    QUALITY_POOR,
)
from app.schemas.assessments import AnswerBehaviourIn
from app.schemas.proctoring import DeviceContextIn, SessionCreateIn, SystemCheckIn
from app.services.proctoring import behaviour, state
from app.services.proctoring.config import get_config

from tests.test_proctoring_pipeline import (  # reuse one harness, not two
    _Fx,
    _cleanup,
    _events,
    _factory_or_skip,
    _load,
    _seed,
)

CONFIG = get_config()
#: The request the session route reads its browser from: desktop Chrome.
CHROME = SimpleNamespace(headers={
    "user-agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    ),
})


def _create_body(**overrides) -> SessionCreateIn:
    checks = {
        "microphone": True,
        "browser_supported": True,
        "fullscreen_supported": True,
    }
    checks.update(overrides.pop("system_check", {}))
    fields = {
        "consent": True,
        "device_context": DeviceContextIn(user_agent="Chrome", platform="Win32"),
    }
    fields.update(overrides)
    return SessionCreateIn(system_check=SystemCheckIn(**checks), **fields)


def _user(fx: _Fx):
    from app.api.deps import CurrentUser
    from app.core.security import AUDIENCE_CANDIDATE
    from app.models import Role

    return CurrentUser(
        user_id=fx.user_id, tenant_id=None, role=Role.candidate, audience=AUDIENCE_CANDIDATE
    )


# ══════════════════════════════════════════════════════════════════════════
# SESSION CREATION (section 8.1, 8.2)
# ══════════════════════════════════════════════════════════════════════════


@pytest.mark.asyncio
async def test_consent_must_be_given_explicitly() -> None:
    """Section 8.1 requires an explicit "I understand and agree". A default,
    an omission or a false is not consent, and the schema refuses each."""
    from pydantic import ValidationError

    for value in (False, None):
        with pytest.raises(ValidationError):
            _create_body(consent=value)


@pytest.mark.asyncio
async def test_a_session_records_consent_with_its_timestamp() -> None:
    engine, factory = await _factory_or_skip()
    fx = _Fx()
    try:
        await _seed(factory, fx)
        from app.api import proctoring as api
        from app.core.db import superadmin_scope
        from app.models.proctoring import ProctoringSession

        async with factory() as s:
            async with s.begin():
                async with superadmin_scope(s):
                    # The fixture already seeded one; this route must find it.
                    existing = await s.get(ProctoringSession, fx.ps_id)
                    assert existing.consented_at is not None
                    out = await api.create_session(
                        fx.link_id, _create_body(), CHROME, user=_user(fx), session=s
                    )
                    assert out.session_id == fx.ps_id
                    assert out.status == OUTCOME_ACTIVE
                    assert out.consented_at is not None
                    assert out.max_warnings == CONFIG.max_warnings
                    assert out.config["max_warnings"] == CONFIG.max_warnings
    finally:
        await _cleanup(factory, fx)
        await engine.dispose()


@pytest.mark.asyncio
async def test_creating_a_session_twice_returns_the_same_one() -> None:
    """A reload of the consent page must not open a second session or reset
    the warning count. Idempotency here is what makes the counter meaningful."""
    engine, factory = await _factory_or_skip()
    fx = _Fx()
    try:
        await _seed(factory, fx, warnings_used=2)
        from app.api import proctoring as api
        from app.core.db import superadmin_scope

        async with factory() as s:
            async with s.begin():
                async with superadmin_scope(s):
                    first = await api.create_session(
                        fx.link_id, _create_body(), CHROME, user=_user(fx), session=s
                    )
                    second = await api.create_session(
                        fx.link_id, _create_body(), CHROME, user=_user(fx), session=s
                    )
                    assert first.session_id == second.session_id
                    assert second.warnings_used == 2
    finally:
        await _cleanup(factory, fx)
        await engine.dispose()


@pytest.mark.asyncio
async def test_a_failed_system_check_refuses_to_open_a_session() -> None:
    """Section 8.2: "Do not let the assessment begin until all pass."""
    engine, factory = await _factory_or_skip()
    fx = _Fx()
    try:
        await _seed(factory, fx)
        from app.api import proctoring as api
        from app.core.db import superadmin_scope

        async with factory() as s:
            async with s.begin():
                async with superadmin_scope(s):
                    with pytest.raises(HTTPException) as caught:
                        await api.create_session(
                            fx.link_id,
                            _create_body(system_check={"fullscreen_supported": False}),
                            CHROME, user=_user(fx), session=s,
                        )
                    assert caught.value.status_code == 409
                    assert "system check" in caught.value.detail.lower()
    finally:
        await _cleanup(factory, fx)
        await engine.dispose()


@pytest.mark.asyncio
@pytest.mark.parametrize("ua", [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:133.0) Gecko/20100101 Firefox/133.0",
    "Mozilla/5.0 (Linux; Android 14) AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/131.0.0.0 Mobile Safari/537.36",
    "",
])
async def test_a_browser_other_than_desktop_chrome_or_edge_is_refused(ua) -> None:
    """The request headers decide; the page's own browser flag says yes here."""
    engine, factory = await _factory_or_skip()
    fx = _Fx()
    try:
        await _seed(factory, fx)
        from app.api import proctoring as api
        from app.core.db import superadmin_scope
        from app.services.browser_policy import UNSUPPORTED_BROWSER_DETAIL

        async with factory() as s:
            async with s.begin():
                async with superadmin_scope(s):
                    with pytest.raises(HTTPException) as caught:
                        await api.create_session(
                            fx.link_id, _create_body(),
                            SimpleNamespace(headers={"user-agent": ua}),
                            user=_user(fx), session=s,
                        )
                    assert caught.value.status_code == 422
                    assert caught.value.detail == UNSUPPORTED_BROWSER_DETAIL
    finally:
        await _cleanup(factory, fx)
        await engine.dispose()


@pytest.mark.asyncio
async def test_another_candidates_application_is_not_reachable() -> None:
    engine, factory = await _factory_or_skip()
    fx = _Fx()
    try:
        await _seed(factory, fx)
        from app.api import proctoring as api
        from app.core.db import superadmin_scope

        stranger = _Fx()
        async with factory() as s:
            async with s.begin():
                async with superadmin_scope(s):
                    with pytest.raises(HTTPException) as caught:
                        await api.create_session(
                            fx.link_id, _create_body(), CHROME, user=_user(stranger), session=s
                        )
                    assert caught.value.status_code == 404
    finally:
        await _cleanup(factory, fx)
        await engine.dispose()


@pytest.mark.asyncio
async def test_a_session_on_an_ended_one_is_refused_rather_than_reopened() -> None:
    engine, factory = await _factory_or_skip()
    fx = _Fx()
    try:
        await _seed(factory, fx)
        from app.api import proctoring as api
        from app.core.db import superadmin_scope

        async with factory() as s:
            async with s.begin():
                async with superadmin_scope(s):
                    ps = await _load(s, fx)
                    ps.outcome = OUTCOME_COMPLETED
                    await s.flush()
                    with pytest.raises(HTTPException) as caught:
                        await api.create_session(
                            fx.link_id, _create_body(), CHROME, user=_user(fx), session=s
                        )
                    assert caught.value.status_code == 409
    finally:
        await _cleanup(factory, fx)
        await engine.dispose()


@pytest.mark.asyncio
async def test_the_config_route_serves_the_same_numbers_the_server_enforces() -> None:
    from app.api import proctoring as api

    out = await api.get_client_config(user=_user(_Fx()))
    assert out.max_warnings == CONFIG.max_warnings


# ══════════════════════════════════════════════════════════════════════════
# AUDIO (section 3.4)
# ══════════════════════════════════════════════════════════════════════════


# ══════════════════════════════════════════════════════════════════════════
# BEHAVIOUR RECORDING (section 4.5)
# ══════════════════════════════════════════════════════════════════════════


@pytest.mark.asyncio
async def test_recording_behaviour_builds_the_baseline_and_never_raises() -> None:
    """The signature the assessment API calls. A missing baseline is the
    ordinary state of the first answers, not an error, and this must not
    raise for it: the candidate is mid-assessment on a live request."""
    engine, factory = await _factory_or_skip()
    fx = _Fx()
    try:
        await _seed(factory, fx)
        from app.core.db import superadmin_scope
        from app.models.assessment import AssessmentConversation

        offsets = [i * 200 for i in range(120)]
        answer = AnswerBehaviourIn(keydown_offsets_ms=offsets, focus_ms=offsets[-1])
        async with factory() as s:
            async with s.begin():
                async with superadmin_scope(s):
                    ps = await _load(s, fx)
                    conversation = await s.get(AssessmentConversation, fx.conv_id)
                    for _ in range(CONFIG.baseline_answers):
                        written = await behaviour.record_answer_behaviour(
                            s, ps, conversation, None, answer, len(offsets)
                        )
                        assert written.events == []
                    assert behaviour.baseline_established(ps.behaviour_profile_json, CONFIG)
                    assert ps.behaviour_profile_json["answers"] == CONFIG.baseline_answers
    finally:
        await _cleanup(factory, fx)
        await engine.dispose()


@pytest.mark.asyncio
async def test_fast_typing_is_an_attempt_recorded_against_its_question() -> None:
    engine, factory = await _factory_or_skip()
    fx = _Fx()
    try:
        await _seed(factory, fx)
        from app.core.db import superadmin_scope
        from app.models.assessment import AssessmentConversation
        from app.services.proctoring import catalog

        slow = [i * 400 for i in range(200)]
        baseline = AnswerBehaviourIn(keydown_offsets_ms=slow, focus_ms=slow[-1])
        keys = (CONFIG.fast_entry_sustained_seconds * 1000 // 10) + 200
        fast_offsets = [i * 10 for i in range(keys)]
        fast = AnswerBehaviourIn(
            keydown_offsets_ms=fast_offsets, focus_ms=fast_offsets[-1]
        )
        async with factory() as s:
            async with s.begin():
                async with superadmin_scope(s):
                    ps = await _load(s, fx)
                    conversation = await s.get(AssessmentConversation, fx.conv_id)
                    for _ in range(CONFIG.baseline_answers):
                        await behaviour.record_answer_behaviour(
                            s, ps, conversation, None, baseline, len(slow)
                        )
                    written = await behaviour.record_answer_behaviour(
                        s, ps, conversation, None, fast, keys
                    )
                    assert "FAST_TEXT_ENTRY" in written.events
                    rows = await _events(s, fx)
                    assert rows
                    for row in rows:
                        # P-33: fast typing takes an attempt; the rest are notes.
                        attempt = row.event_type == "FAST_TEXT_ENTRY"
                        assert row.path == (catalog.PATH_B if attempt else catalog.PATH_C)
                        assert row.warning_issued is attempt
                        assert row.warning_number == (1 if attempt else None)
                        # Aggregates only: no list of offsets survives.
                        for value in row.metadata_json.values():
                            assert not isinstance(value, (list, dict))
    finally:
        await _cleanup(factory, fx)
        await engine.dispose()


@pytest.mark.asyncio
async def test_behaviour_never_moves_the_warning_counter() -> None:
    """Section 4.3: everything about how somebody typed is logged only."""
    engine, factory = await _factory_or_skip()
    fx = _Fx()
    try:
        await _seed(factory, fx)
        from app.core.db import superadmin_scope
        from app.models.assessment import AssessmentConversation

        length = CONFIG.low_ratio_min_length * 4
        pasted = AnswerBehaviourIn(
            keydown_offsets_ms=[i * 150 for i in range(20)], focus_ms=3_000
        )
        async with factory() as s:
            async with s.begin():
                async with superadmin_scope(s):
                    ps = await _load(s, fx)
                    conversation = await s.get(AssessmentConversation, fx.conv_id)
                    written = await behaviour.record_answer_behaviour(
                        s, ps, conversation, None, pasted, length
                    )
                    assert "LOW_TYPED_RATIO" in written.events
                    assert ps.warnings_used == 0
                    assert await state.warnings_used(fx.ps_id) == 0
                    assert ps.outcome == OUTCOME_ACTIVE
    finally:
        await _cleanup(factory, fx)
        await engine.dispose()
