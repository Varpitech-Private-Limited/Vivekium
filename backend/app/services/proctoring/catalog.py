"""The Conversation notes vocabulary: what is noted, and who may send it.

ONLY FACTS ARE NOTED (owner, 2026-12-28, build document section 5, "Fair
checks, without a camera"): times and seconds away from the screen, paste
attempts, a second device, a whole answer appearing at once and a second
voice. A note never changes a grade and never ends the conversation, so there
is no consequence path any more: no warning, no counter, no termination. Fast
typing is fine and is not noted.

NO CAMERA. Nothing here is seen by a camera; the camera, face, identity and
device-pause identifiers of sessions before are not in this catalog. A row an
older session stored under one of them is skipped by the report
(`report._fold`), never shown and never an error.

WHO SENDS WHAT
--------------
The browser sends what only the browser can see: leaving the screen, a paste
it refused, a second screen, its own checks stopping, another voice its
speech capture heard. The server derives what only the server can know: a
second device (two pages heartbeating for one session at once), a whole answer
appearing at once (from the answer field's timings), a heartbeat gap, and the
interviewer's two conduct records. `client_emittable` says which; an event a
client sends under a server identifier is refused at ingestion.

These identifiers are INTERNAL. None reaches a client; the notes speak in
`phrasing.py`'s sentences.
"""
from __future__ import annotations

from dataclasses import dataclass

__all__ = [
    "PATH_NOTED",
    "EventSpec",
    "CATALOG",
    "spec_for",
    "is_known",
    "CLIENT_EMITTABLE",
    "AWAY",
    "PASTE_ACTIONS",
    "CONDUCT_EVENTS",
    "GROUP_SCREEN",
    "GROUP_AUDIO",
    "GROUP_ANSWERS",
    "GROUP_SYSTEM",
    "GROUP_NOT_SHOWN",
    "CLIENT_RATE_LIMIT_PER_MINUTE",
]

#: The value every new row stores in `proctoring_events.path`: noted only.
#: The column also holds "A", "B" and "P" on rows of sessions before
#: 2026-12-28, when an event could warn or end a session; nothing reads them.
PATH_NOTED = "C"

#: The notes groups. Each event belongs to exactly one.
GROUP_SCREEN = "screen_browser"
GROUP_AUDIO = "audio"
GROUP_ANSWERS = "answer_patterns"
#: Gaps in what could be checked: stated so the notes never read as complete
#: for a stretch nothing was checked.
GROUP_SYSTEM = "system"
#: Recorded for the conversation's own record and never shown in the notes:
#: the interviewer's conduct records (`CONDUCT_EVENTS`).
GROUP_NOT_SHOWN = "not_shown"


@dataclass(frozen=True)
class EventSpec:
    """One catalog entry."""

    event_type: str
    group: str
    client_emittable: bool


_ENTRIES: tuple[EventSpec, ...] = (
    # Away from the screen: switching tab or window, or leaving full screen.
    EventSpec("WINDOW_FOCUS_LOST", GROUP_SCREEN, client_emittable=True),
    EventSpec("FULLSCREEN_EXITED", GROUP_SCREEN, client_emittable=True),
    # A refused clipboard or drop action. Only paste and drop are noted
    # (`PASTE_ACTIONS`); a refused copy or right-click is not a fact asked for.
    EventSpec("BLOCKED_ACTION_ATTEMPTED", GROUP_SCREEN, client_emittable=True),
    # A second device: a second screen connected, or the conversation open in
    # two places at once (`ingestion.heartbeat`).
    EventSpec("MULTIPLE_DISPLAYS_DETECTED", GROUP_SCREEN, client_emittable=True),
    EventSpec("SECOND_DEVICE_DETECTED", GROUP_SCREEN, client_emittable=False),
    # Another voice, heard by the browser's speech capture.
    EventSpec("SECOND_VOICE_HEARD", GROUP_AUDIO, client_emittable=True),
    # A whole answer appeared at once (`behaviour.evaluate`).
    EventSpec("WHOLE_ANSWER_AT_ONCE", GROUP_ANSWERS, client_emittable=False),
    # Gaps: the page's own checks stopped and recovered, or the heartbeat
    # stopped for a while.
    EventSpec("INTEGRITY_CHECK_WARNING", GROUP_SYSTEM, client_emittable=True),
    EventSpec("MONITORING_INTERRUPTED", GROUP_SYSTEM, client_emittable=False),
    # The interviewer's conduct records (W-106), written by the turn engine.
    EventSpec("ABUSIVE_INPUT", GROUP_NOT_SHOWN, client_emittable=False),
    EventSpec("PROMPT_INJECTION_ATTEMPT", GROUP_NOT_SHOWN, client_emittable=False),
)

CATALOG: dict[str, EventSpec] = {entry.event_type: entry for entry in _ENTRIES}

CLIENT_EMITTABLE: frozenset[str] = frozenset(
    entry.event_type for entry in _ENTRIES if entry.client_emittable
)

#: The two identifiers that mean "away from the screen". Switching tab also
#: leaves full screen, so one act can arrive as both (`ingestion`, the merge
#: window).
AWAY: frozenset[str] = frozenset({"WINDOW_FOCUS_LOST", "FULLSCREEN_EXITED"})
#: The refused actions that are a paste attempt.
PASTE_ACTIONS: frozenset[str] = frozenset({"paste", "drop"})
#: Written by `assessment_conversation.turns` (VIOLATION_EVENTS).
CONDUCT_EVENTS: frozenset[str] = frozenset({"ABUSIVE_INPUT", "PROMPT_INJECTION_ATTEMPT"})

#: Abuse ceiling on client-emitted events per session per minute. A browser
#: emitting more than this is broken or hostile; the surplus is refused with
#: a 429 rather than stored. Not a threshold about candidate behaviour, so
#: it lives with the vocabulary rather than in Settings.
CLIENT_RATE_LIMIT_PER_MINUTE = 600


def spec_for(event_type: str) -> EventSpec:
    """The catalog entry, or a KeyError naming the unknown identifier."""
    return CATALOG[event_type]


def is_known(event_type: str) -> bool:
    return event_type in CATALOG


if len(CATALOG) != len(_ENTRIES):  # pragma: no cover - an import-time contract
    raise ImportError("proctoring catalog has a duplicated event type")
if not CONDUCT_EVENTS <= {e.event_type for e in _ENTRIES if e.group == GROUP_NOT_SHOWN} - CLIENT_EMITTABLE:
    raise ImportError(  # pragma: no cover - an import-time contract
        "the conduct events are server-only and never shown"
    )
