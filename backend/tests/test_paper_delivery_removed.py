"""The paper delivery, the per-question clock and the model-decided follow-ups
are gone, and stay gone (W-106).

WHAT WAS REMOVED
----------------
The assessment paper's delivery (`api/assessment_paper.py`,
`schemas/assessment_paper.py`, `services/assessment_paper/{delivery,scoring}.py`
and the paper sweep), the per-question turn clock (`timers.py` and its three
allocation settings), the interviewer's follow-up budget and re-asks, the
spoken answer upload routes and the device pause gate. One engine remains:
`services/assessment_conversation/`, with one clock (`clock.py`) and a fixed
follow-up table (`followup.py`).

THE REMOVAL CROSSES LANES, SO THE SWEEP CARRIES A RATCHET. `PENDING` names each
file another lane still has to clean, with its owner. A hit anywhere else
fails, and a PENDING entry whose file no longer hits fails as STALE. The list
must be EMPTY when the lanes are joined.
"""
from __future__ import annotations

import importlib
import re

import pytest

from app.main import app
from tests.removal_sweep import BACKEND, REPO, sweep

THIS_FILE = BACKEND / "tests" / "test_paper_delivery_removed.py"

GONE = re.compile(
    r"assessment_paper[./](?:delivery|clock|scoring)\b|assessment_paper import (?:delivery|clock|scoring)\b"
    r"|api[./]assessment_paper\b|api import assessment_paper\b|schemas[./]assessment_paper\b"
    r"|assessments/papers/|reconcile_assessment_papers|tasks_paper\b|review_paper_coding"
    r"|assessment_conversation[./]timers\b|interviewer\.follow_up_budget|MAX_REASKS_PER_QUESTION"
    r"|next_follow_up|challenge_non_answer"
    r"|assessment_time_(?:prose|objective|follow_up)_seconds|ASSESSMENT_TIME_(?:PROSE|OBJECTIVE|FOLLOW_UP)_SECONDS"
    r"|voice/begin|/upload-link|VoiceAnswerOut|VoiceBeginIn|VoiceUploadLink"
    r"|gate\.require_answerable|gate\.enforce\(|proctoring_gate\.PAUSED_DETAIL",
)

#: Files another lane still has to clean, and who. MUST SHRINK TO EMPTY.
PENDING: dict[str, str] = {
    "backend/app/api/assessment_recording.py": "voice-backend (removes the recording routes)",
    "backend/tests/test_device_pause.py": "voice-backend (removes the device pause)",
    "backend/tests/test_recordings_are_erased.py": "voice-backend (recording removal)",
    "frontend/app/(candidate)/portal/(app)/assessments/[link_id]/page.test.tsx": "candidate-flow",
    "frontend/components/assessment/assessment-conversation.test.tsx": "chat-ui",
    "frontend/components/assessment/paper-player.test.tsx": "candidate-flow (paper UI removal)",
    "frontend/components/assessment/voice-answer.test.tsx": "chat-ui (mic-button replaces it)",
    "frontend/components/assessment/voice-answer.tsx": "chat-ui (mic-button replaces it)",
    "frontend/lib/assessment/contracts.ts": "chat-ui",
    "frontend/lib/assessment/paper.ts": "candidate-flow (paper removal)",
    "frontend/lib/demo-backend/handlers/candidate-assessment.ts": "recruiter-demo",
    "frontend/lib/demo-backend/handlers/candidate-paper.test.ts": "recruiter-demo",
    "frontend/lib/demo-backend/handlers/candidate-paper.ts": "recruiter-demo",
}

GONE_MODULES = (
    "app.api.assessment_paper",
    "app.schemas.assessment_paper",
    "app.services.assessment_paper.delivery",
    "app.services.assessment_paper.clock",
    "app.services.assessment_paper.scoring",
    "app.services.assessment_conversation.timers",
    "app.workers.tasks_paper",
)


def test_the_pattern_matches_a_sample() -> None:
    for sample in (
        "from app.services.assessment_paper import delivery",
        "POST /api/v2/assessments/papers/{link}/start",
        "interviewer.next_follow_up(",
        "ASSESSMENT_TIME_PROSE_SECONDS=180",
        "/voice/begin",
    ):
        assert GONE.search(sample), sample


@pytest.mark.parametrize("module", GONE_MODULES)
def test_the_module_is_gone(module: str) -> None:
    with pytest.raises(ModuleNotFoundError):
        importlib.import_module(module)


def test_no_paper_or_voice_upload_route_is_served() -> None:
    paths = {getattr(route, "path", "") for route in app.routes}
    assert not [p for p in paths if "/papers/" in p or "/voice/begin" in p or "upload-link" in p]


def test_nothing_names_what_was_removed() -> None:
    hits = sweep(GONE, exempt=(THIS_FILE, *(REPO / path for path in PENDING)))
    assert not hits, "\n".join(hits)


def test_every_pending_entry_still_needs_its_exemption() -> None:
    stale = [
        path for path in PENDING
        if not (REPO / path).exists() or not GONE.search((REPO / path).read_text(encoding="utf-8"))
    ]
    assert not stale, f"clean these from PENDING: {stale}"
