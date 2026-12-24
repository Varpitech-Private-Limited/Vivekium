"""The proctoring event vocabulary and the consequence path of each entry.

THREE PATHS (proctoring-spec-doc.md section 4.0), decided HERE and only here:

    A   immediate termination. Monitoring itself stopped and did not come
        back. Nothing seen by a camera or heard by a microphone is on this
        path (P-32), and no candidate behaviour is (W-106).
    B   a malpractice attempt (P-33, 2026-11-30): the shared counter of
        three. Only the five browser-detected acts are on it, and one act
        counts once (`ingestion`, the merge window). The first three are
        warnings and nothing on this path pauses or ends an exam (owner,
        2026-12-21): every attempt is recorded for the hiring team.
    C   logged only. Never a warning, never a termination.

THE DEVICE PAUSE IS GONE (W-106). There is no camera, and a lost microphone
only hides the mic button. Path `P` stays a value stored on events of sessions
from before, so their reports still read; no catalog entry takes it now, and
every camera and microphone identifier is a server-only Path C entry that
nothing emits.

WHO EMITS WHAT
--------------
The browser emits what only the browser can see: detections, focus, permission
changes, its own integrity. The server derives what only the server can know:
whether an identity mismatch is the second consecutive one, whether a second
voice was heard in two consecutive chunks, whether a heartbeat gap opened,
whether an answer was typed unusually against the candidate's own baseline.
`client_emittable` says which; an event a client sends under a server-derived
type is refused at ingestion rather than trusted.

THREE IDENTIFIERS ARE ADDITIONS TO THE SPECIFICATION'S CATALOG, each for a
rule the specification states in prose without naming an event:

    MONITORING_INTERRUPTED   section 9's heartbeat gap, which "appears in the
                             report"
    INTEGRITY_CHECK_FAILED   section 9's integrity self-check, "failure =
                             event, and after 60 seconds = Path A"
    IDENTITY_CHECK_MISMATCH  one of section 3.3's two consecutive mismatches,
                             recorded so the report can say how the
                             termination was reached
    CAMERA_STREAM_FAILED     section 4.1's stream failure; a pause since
                             2026-09-24

Added for the AI interview (W-106):

    ABUSIVE_INPUT                a confirmed abusive answer (server only)
    PROMPT_INJECTION_ATTEMPT     a confirmed attempt to manipulate the AI, or
                                 to get scores, rubric or instructions
                                 (server only)
    KEYBOARD_SHORTCUT_BLOCKED    the page refused a Ctrl, Alt or Meta shortcut

Each is recorded and never ends the session. The two conduct events lower the
result through grading's own reading of the answer labels, never through this
package (`tests/test_proctoring_scoring_isolation.py`).

These identifiers are INTERNAL. None of them reaches a recruiter; the report
speaks in `phrasing.py`'s sentences.
"""
from __future__ import annotations

from dataclasses import dataclass

__all__ = [
    "PATH_A",
    "PATH_B",
    "PATH_C",
    "PATH_P",
    "EventSpec",
    "CATALOG",
    "spec_for",
    "is_known",
    "CLIENT_EMITTABLE",
    "TERMINATING",
    "WARNING_EVENTS",
    "LOGGED_ONLY",
    "DEVICE_RECOVERED",
    "DEVICE_REASONS",
    "ATTEMPT_BLOCKED_ACTIONS",
    "CONDUCT_EVENTS",
    "RECRUITER_CONTINUED",
    "RECRUITER_STOPPED",
    "HOLD_ENDED_AT_CLOSURE",
    "GROUP_SCREEN",
    "GROUP_CAMERA",
    "GROUP_AUDIO",
    "GROUP_ANSWERS",
    "GROUP_SYSTEM",
    "CLIENT_RATE_LIMIT_PER_MINUTE",
]

PATH_A = "A"
PATH_B = "B"
PATH_C = "C"
#: Stored on events of sessions before W-106; no catalog entry takes it.
PATH_P = "P"

#: Report findings groups (section 7.2). Every event belongs to exactly one.
GROUP_SCREEN = "screen_browser"
GROUP_CAMERA = "camera"
GROUP_AUDIO = "audio"
GROUP_ANSWERS = "answer_patterns"
#: Monitoring interruptions and quality notes. Rendered in the summary and
#: the activity log rather than under a findings heading of their own.
GROUP_SYSTEM = "system"


@dataclass(frozen=True)
class EventSpec:
    """One catalog entry."""

    event_type: str
    path: str
    group: str
    client_emittable: bool

    @property
    def terminates(self) -> bool:
        return self.path == PATH_A

    @property
    def warns(self) -> bool:
        return self.path == PATH_B


_ENTRIES: tuple[EventSpec, ...] = (
    # ── Path A: immediate termination. Monitoring itself stopped. ───────────
    EventSpec("INTEGRITY_CHECK_FAILED", PATH_A, GROUP_SYSTEM, client_emittable=True),
    # The two ends of the device pause removed by W-106. Nothing writes them;
    # they stay Path A so a session that ended this way still reads as a
    # technical failure (`ingestion._ALWAYS_TECHNICAL`).
    EventSpec("DEVICE_PAUSE_LIMIT_EXCEEDED", PATH_A, GROUP_SYSTEM, client_emittable=False),
    EventSpec("DEVICE_RECOVERY_TIMED_OUT", PATH_A, GROUP_SYSTEM, client_emittable=False),
    # ── Path B: the five malpractice attempts (P-33) ─────────────────────────
    # Leaving full screen; switching tab or leaving the window; trying to copy
    # or paste (blocked; `ingestion.classify` keeps only clipboard and drop
    # attempts here); typing implausibly fast; answering in a very short time
    # after a long gap. The last two are derived by the server from the answer
    # field's timings (`behaviour.py`) and never from a spoken answer.
    EventSpec("FULLSCREEN_EXITED", PATH_B, GROUP_SCREEN, client_emittable=True),
    EventSpec("WINDOW_FOCUS_LOST", PATH_B, GROUP_SCREEN, client_emittable=True),
    EventSpec("BLOCKED_ACTION_ATTEMPTED", PATH_B, GROUP_SCREEN, client_emittable=True),
    EventSpec("FAST_TEXT_ENTRY", PATH_B, GROUP_ANSWERS, client_emittable=False),
    EventSpec("QUICK_ANSWER_AFTER_GAP", PATH_B, GROUP_ANSWERS, client_emittable=False),
    # ── Path C: logged only ──────────────────────────────────────────────────
    # The AI interview's conduct events (W-106): confirmed by the server,
    # recorded, never a warning and never an end.
    EventSpec("ABUSIVE_INPUT", PATH_C, GROUP_ANSWERS, client_emittable=False),
    EventSpec("PROMPT_INJECTION_ATTEMPT", PATH_C, GROUP_ANSWERS, client_emittable=False),
    # A Ctrl, Alt or Meta shortcut the page refused. Recorded, never an attempt.
    EventSpec("KEYBOARD_SHORTCUT_BLOCKED", PATH_C, GROUP_SCREEN, client_emittable=True),
    # Camera and microphone losses (the device pause until W-106). Nothing
    # emits them; they stay so the reports of sessions from before still read.
    EventSpec("CAMERA_PERMISSION_LOST", PATH_C, GROUP_CAMERA, client_emittable=False),
    EventSpec("MIC_PERMISSION_LOST", PATH_C, GROUP_AUDIO, client_emittable=False),
    EventSpec("CAMERA_STREAM_FAILED", PATH_C, GROUP_CAMERA, client_emittable=False),
    EventSpec("MIC_STREAM_FAILED", PATH_C, GROUP_AUDIO, client_emittable=False),
    # Camera and sound observations (P-32): nothing produces them any more.
    # The identifiers stay so a session recorded before still reads.
    EventSpec("DEVICE_DETECTED_PHONE", PATH_C, GROUP_CAMERA, client_emittable=False),
    EventSpec("DEVICE_DETECTED_LAPTOP", PATH_C, GROUP_CAMERA, client_emittable=False),
    EventSpec("DEVICE_DETECTED_SCREEN", PATH_C, GROUP_CAMERA, client_emittable=False),
    EventSpec("SECOND_PERSON_DETECTED", PATH_C, GROUP_CAMERA, client_emittable=False),
    EventSpec("SECOND_VOICE_DETECTED", PATH_C, GROUP_AUDIO, client_emittable=False),
    EventSpec("FACE_ABSENT_BRIEF", PATH_C, GROUP_CAMERA, client_emittable=False),
    EventSpec("FACE_ABSENT_MODERATE", PATH_C, GROUP_CAMERA, client_emittable=False),
    EventSpec("FACE_ABSENT_EXTENDED", PATH_C, GROUP_CAMERA, client_emittable=False),
    EventSpec("CAMERA_OBSTRUCTED", PATH_C, GROUP_CAMERA, client_emittable=False),
    EventSpec("IDENTITY_MISMATCH", PATH_C, GROUP_CAMERA, client_emittable=False),
    EventSpec("IDENTITY_CHECK_MISMATCH", PATH_C, GROUP_CAMERA, client_emittable=False),
    EventSpec("LOW_LIGHT", PATH_C, GROUP_CAMERA, client_emittable=False),
    # A connected second screen is not one of the five attempts.
    EventSpec("MULTIPLE_DISPLAYS_DETECTED", PATH_C, GROUP_SCREEN, client_emittable=True),
    EventSpec("UNIFORM_TEXT_ENTRY", PATH_C, GROUP_ANSWERS, client_emittable=False),
    EventSpec("LOW_TYPED_RATIO", PATH_C, GROUP_ANSWERS, client_emittable=False),
    EventSpec("MOUSE_BEHAVIOR_DEVIATION", PATH_C, GROUP_ANSWERS, client_emittable=False),
    EventSpec("AI_TEXT_SIGNAL", PATH_C, GROUP_ANSWERS, client_emittable=False),
    EventSpec("SESSION_QUALITY_DEGRADED", PATH_C, GROUP_SYSTEM, client_emittable=True),
    EventSpec("MONITORING_INTERRUPTED", PATH_C, GROUP_SYSTEM, client_emittable=False),
    # Coding text that came with no typing timings (`behaviour.py`): a gap in
    # the monitoring, so it is stated with the other gaps and never a finding.
    EventSpec("TYPING_TIMINGS_MISSING", PATH_C, GROUP_SYSTEM, client_emittable=False),
    EventSpec("INTEGRITY_CHECK_WARNING", PATH_C, GROUP_SYSTEM, client_emittable=True),
    EventSpec("CAMERA_STREAM_INTERRUPTED", PATH_C, GROUP_CAMERA, client_emittable=False),
    EventSpec("MIC_STREAM_INTERRUPTED", PATH_C, GROUP_AUDIO, client_emittable=False),
    # Closed a device pause before W-106; kept for the reports of then.
    EventSpec("DEVICE_RECOVERED", PATH_C, GROUP_SYSTEM, client_emittable=False),
    EventSpec("SPEECH_DURING_NON_AUDIO_QUESTION", PATH_C, GROUP_AUDIO, client_emittable=False),
    EventSpec("SUSTAINED_HIGH_SOUND_LEVEL", PATH_C, GROUP_AUDIO, client_emittable=False),
    # HISTORICAL: the recruiter's decision on an exam held after the third
    # attempt. The hold was removed on 2026-12-21; nothing writes these, and
    # they stay so the reports of sessions from before still read.
    EventSpec("RECRUITER_CONTINUED", PATH_C, GROUP_SYSTEM, client_emittable=False),
    EventSpec("RECRUITER_STOPPED", PATH_C, GROUP_SYSTEM, client_emittable=False),
    EventSpec("HOLD_ENDED_AT_CLOSURE", PATH_C, GROUP_SYSTEM, client_emittable=False),
)

CATALOG: dict[str, EventSpec] = {entry.event_type: entry for entry in _ENTRIES}

CLIENT_EMITTABLE: frozenset[str] = frozenset(
    entry.event_type for entry in _ENTRIES if entry.client_emittable
)
TERMINATING: frozenset[str] = frozenset(e.event_type for e in _ENTRIES if e.terminates)
WARNING_EVENTS: frozenset[str] = frozenset(e.event_type for e in _ENTRIES if e.warns)
LOGGED_ONLY: frozenset[str] = frozenset(e.event_type for e in _ENTRIES if e.path == PATH_C)

DEVICE_RECOVERED = "DEVICE_RECOVERED"
#: The four acts the browser itself reports as an attempt; the fifth and the
#: typing rule are server-derived. A blocked action counts only when it is one
#: of these (copy, cut, paste or a drop); a refused right-click does not.
ATTEMPT_BLOCKED_ACTIONS: frozenset[str] = frozenset({"copy", "cut", "paste", "drop"})
RECRUITER_CONTINUED = "RECRUITER_CONTINUED"
RECRUITER_STOPPED = "RECRUITER_STOPPED"
HOLD_ENDED_AT_CLOSURE = "HOLD_ENDED_AT_CLOSURE"

#: The two ways the removed device pause ended a session.
DEVICE_REASONS: frozenset[str] = frozenset(
    {"DEVICE_PAUSE_LIMIT_EXCEEDED", "DEVICE_RECOVERY_TIMED_OUT"}
)
#: The conduct events grading lowers a result for (from the answer labels).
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
if any(entry.path == PATH_P for entry in _ENTRIES) or not CONDUCT_EVENTS <= (
    LOGGED_ONLY - CLIENT_EMITTABLE
):
    raise ImportError(  # pragma: no cover - an import-time contract
        "nothing pauses, and the conduct events are server-only and logged only"
    )
