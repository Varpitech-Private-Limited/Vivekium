# Conversation notes

**Status:** current in code from 2026-12-28 (owner, build document section 5, "Fair checks, without a camera", and section 1 items 6 and 10), released that day ([evidence](../verification/FINAL_BUILD_RELEASE_2026-12-28.md)). The file keeps its name because the register links to it. What it replaced: [../history/removal-proctoring-warnings-2026-12-28.md](../history/removal-proctoring-warnings-2026-12-28.md); the second-voice check (W-129): [../history/removal-second-voice-2026-12-28.md](../history/removal-second-voice-2026-12-28.md). Earlier: released W-106 on 2026-12-25 ([evidence](../verification/AI_INTERVIEW_RELEASE_2026-12-25.md)): no camera, no recording, no device pause.

Current behaviour in one paragraph: the notes record facts only, in Google Chrome on a desktop or laptop or Safari on a Mac: how many times and for how many seconds the candidate left the screen, paste attempts and a second device. Spoken and typed words are not told apart, and no note judges how or how fast an answer was written (owner, 2027-01-01: [../history/removal-server-speech-2027-01-01.md](../history/removal-server-speech-2027-01-01.md)). A note never warns the candidate, never ends the conversation and never changes a grade. There is no camera and no recording; the microphone is used only for spoken answers, which the candidate's own browser turns into text; no sound reaches Vivekium.

## The principles, and where each one is enforced

| # | Principle | Enforced by |
|---|---|---|
| P1 | No new media is stored | A new interview records no video and stores no audio (W-106). `backend/tests/test_proctoring_no_media.py` fails the build on a media write. |
| P2 | No person acts during a live session | No live route and no staff write on a running session. |
| P3 | A note never moves a grade or a ranking | Nothing under `services/proctoring/` is imported by any scorer, by Miti, by Siddhi, by the dashboard or by any ranking query (`backend/tests/test_proctoring_scoring_isolation.py`). The conduct penalty for a confirmed abuse or prompt injection is computed in grading from the conversation's own labels (`assessment_messages.answer_label`), not from the notes ([V_HINT_ANALYSIS.md](V_HINT_ANALYSIS.md) section 5). |
| P4 | A consented session is required | `services/proctoring/gate.require_active` runs before the interview starts and before every answer. It refuses only a session that is over: completed, abandoned, a technical failure, or one ended by its monitoring before 2026-12-28. Nothing ends a session for a note. |
| P5 | The candidate is told what is noted | The consent screen ("What we note during the conversation") renders the server's `candidate_rules` (`GET /proctoring/config`): "We note if you leave the screen or paste text." and "Please answer on one device." No camera request anywhere; the system check asks for the microphone only (`frontend/lib/proctoring/system-check.ts`). |
| P6 | No internal terms and no verdict in what a client reads | `services/proctoring/phrasing.py` is a lookup table; `FORBIDDEN_WORDS` holds build document section 8's words (score, index, prediction, percentage match, proctoring, integrity, select, reject, hire, proceed) and the verdict words (cheated, suspicious, failed, warning, violation). `tests/test_proctoring_phrasing.py`, `tests/test_proctoring_report.py` and `tests/test_conversation_notes_sweep.py` sweep every sentence. |
| P7 | Never state or imply cheating | A note says what happened, never what it means. |

## Architecture

```
browser
  lockdown (full screen, keyboard lock, blocked shortcuts and events,
            focus tracking)
  -> POST /api/v2/proctoring/sessions/{id}/events     (batched JSON, no media)
  -> POST /api/v2/proctoring/sessions/{id}/heartbeat  (with the page's id)

backend
  services/proctoring/ingestion.py  stores every event as a note, the merge
                                    window, heartbeat gaps, a second device
  services/proctoring/report.py     writes the notes once, after the session
```

## What is noted

`services/proctoring/catalog.py` is the vocabulary. There is no consequence path: every row stores `path` `C` and no warning.

| Fact | Identifier | Sent by | Sentence |
|---|---|---|---|
| Away from the screen | `WINDOW_FOCUS_LOST`, `FULLSCREEN_EXITED` | browser | "Left the conversation screen three times, for forty-seven seconds in total." A focus loss under `proctoring_focus_loss_ignore_under_seconds` (2) is stored and not shown; leaving again within `proctoring_attempt_merge_seconds` (5) is the same act and adds only its seconds. |
| Paste attempts | `BLOCKED_ACTION_ATTEMPTED` with action `paste` or `drop` | browser | "Tried to paste text into an answer twice." Every refused action is stored; a refused copy, cut, right click or print is not shown. |
| A second device | `MULTIPLE_DISPLAYS_DETECTED` | browser | "A second screen was connected to the computer." |
| | `SECOND_DEVICE_DETECTED` | server | "The conversation was open on a second device or in a second browser window at the same time." Noted once per session when a page heartbeats again after another page took over within `proctoring_heartbeat_gap_seconds` (30); a page simply reopened is not noted. |
| A gap | `MONITORING_INTERRUPTED`, `INTEGRITY_CHECK_WARNING` | server, browser | "The page stopped reporting for one minute, so that stretch was not checked." Sets `monitoring_was_incomplete`. |
| Not shown | `ABUSIVE_INPUT`, `PROMPT_INJECTION_ATTEMPT` | server (the turn engine) | Recorded for the conversation's own record; the grade note of the V-HINT Analysis states the conduct penalty. |

The candidate sees no warning and no count: the indicator says "Conversation notes on", and leaving fullscreen shows one screen ("You left the conversation screen, and this is noted.") with a button back; the clock keeps running behind it.

## Lockdown

- JavaScript fullscreen is asked for, and `navigator.keyboard.lock()` is called where the browser has it.
- Copy, cut, paste, drop, right click and every Ctrl, Alt and Meta shortcut the page can intercept are refused; arrows, Backspace, Delete and Shift work. A refused shortcut is not noted.
- Words the browser's speech recognition adds to the answer box are written by the page itself, raise no paste event and are never noted; a real paste still is (`assessment-conversation.test.tsx`, "the lockdown beside the mic").
- A web page cannot block Alt+Tab, the Windows key or Ctrl+Alt+Del in every case. No screen claims it can.

### Safari on a Mac

**Status:** current in code, **not tested on a real Mac**. What follows is read from the code and from the browsers' own documents ([../verification/VOICE_BROWSER_RESEARCH_2027-01-01.md](../verification/VOICE_BROWSER_RESEARCH_2027-01-01.md)); the real check is [../verification/VOICE_MIC_TEST_SHEET.md](../verification/VOICE_MIC_TEST_SHEET.md).

| Rule | On Safari |
|---|---|
| Full screen, and noting that it was left | Asked for and noted as in Chrome (the standard names exist from Safari 16.4) |
| Keyboard lock (`navigator.keyboard.lock`) | **Cannot be enforced.** Safari does not have it, so Escape leaves full screen at once. Leaving is still noted |
| Cmd+Tab, Cmd+Space, Mission Control, Spaces and Stage Manager | **Cannot be blocked** in any browser on a Mac. The focus loss they cause is noted |
| Cmd+Q, Cmd+W, Cmd+T, Cmd+N and the three finger swipe | **Cannot be relied on.** Safari may act on them before the page sees them. Leaving the page is noted by its heartbeat |
| A second screen (`window.screen.isExtended`) | **Cannot be seen.** Safari does not have it, so no "second screen" fact comes from a Mac with Safari. A second browser or computer is still noted by the server |
| Copy, cut, paste, drop, right click, selection | The same page events as in Chrome |
| Dictation by macOS (the microphone key) | **Cannot be told apart** from typing, and need not be: speaking is allowed |

Safari asks about speech recognition apart from the microphone. The system check raises that question before full screen, by starting one recognition and ending it as soon as it listens, and only when the candidate ticked the voice consent on that page. After a reload the question can still come at the first press of the mic; if it then takes the page out of focus or out of full screen, it is noted as leaving the screen. Step 6 of the test sheet checks this on a Mac.

The mic turns off when the page is hidden, when full screen is left and when another window takes the focus.

## The pause record

`assessment_pauses` and `services/assessment_conversation/pauses.py` are the one implementation. One reason is written today: `generation` (the next question is being written, [ASSESSMENT_FLOW.md](ASSESSMENT_FLOW.md) section 3). `warning`, `device_loss` and `transcription` are never opened again; their old rows stay.

## Thresholds

`backend/app/core/config.py` holds every `proctoring_*` setting; `services/proctoring/config.py` reads them once and serves the browser subset (`CLIENT_FIELDS`). `frontend/lib/proctoring/server-contract.test.ts` pins the browser's event list and fields to the Python ones.

## The notes

Generated once by `pickready.generate_proctoring_report`, ordered when the
assessment ends (submitted, out of time or terminated), or by the nightly
`pickready.reconcile_proctoring_sessions` sweep when that was lost. The V-HINT
Analysis of a monitored session waits for it and includes it (W-95,
`services/vhint/gate.py`), so a missing one is repaired by the sweep and never
shown as an empty section.
Stored on `proctoring_reports.report_content` as WORDS: counts and seconds are
spelled out ("three times, for forty-seven seconds in total"), and the only
digits are clock times in the date line and the activity log. Only the facts
of the section above are shown; the closing line is "Identity: to be checked
by the employer at the first meeting." followed by "These notes are facts
only. They never change a grade and never end the conversation." A stored
event under an identifier the catalog no longer has (the camera, face,
identity, device-pause, typing, pointer and AI-text identifiers of sessions
before, the second-voice identifiers dropped by W-129, and the whole-answer
ones dropped on 2027-01-01) is skipped, never an error. Notes already stored
are never rewritten, so an older one still shows its "Answer patterns" line. Where it sits in the
report: [V_HINT_ANALYSIS.md](V_HINT_ANALYSIS.md) section 3.
`GET /proctoring/links/{id}/report` calls
`job_assessment_retention.require_readable` after the tenant check and before
loading, so a closed job answers 410 exactly as the V-HINT Analysis does. The
candidate menu item "Conversation notes" opens them
(`frontend/components/candidate-dashboard/conversation-notes.tsx`), and is
offered only once that application's assessment is finished.

**Why there is no report is stated, not implied (2026-11-01).**
The proctoring state (`{state, message}`, words only) is
built by `report.load_state` from the session and report rows, never from the
absence of events. The states: `no_session` (no monitoring session exists),
`in_progress` (the session has not ended), `generating` (ended, report not
there yet), `failed` (ended more than `proctoring_report_overdue_minutes` ago
and still no report; the nightly sweep is retrying), `partially_unavailable`
(report exists with `monitoring_was_incomplete`), `no_events` (report exists,
nothing noted) and `ready` (no message). A renderer
shows the message instead of a clean-looking blank, and above a partial report.
`failed` is a time-based reading: there is no durable failure row, so a session
with a permanently unreportable cause stays `failed` until it leaves the
sweep's window.

`pickready.reconcile_proctoring_sessions` has these jobs: close
an active session whose conversation completed (re-dispatch the report); abandon a silent session (its report is ordered
AFTER the commit with `dispatch_after_commit`, so the task cannot read the
session as still active); and re-dispatch the report of any ENDED session that
has none after the overdue interval, within the last seven days and at most two
hundred per run. `report.generate` inserts with `ON CONFLICT DO NOTHING` on the
session's unique key, so a late report, a retried delivery and a concurrent
sweep write one row. A report moves no grade or ranking (P3).

## Retention

The platform has no time-based candidate-data purge; personal data is deleted
by cascade with the candidate or the application, and the proctoring tables
cascade the same way. `proctoring_event_retention_days` is 0 by default,
meaning "the platform's policy"; a positive value enables the nightly
`pickready.purge_proctoring_events`. Choosing a number is an owner decision
and this implementation does not invent one.

## Stored recordings

A new interview records nothing (W-106), and video is removed entirely (owner, 2026-12-28): no session recording stored for an earlier assessment plays or downloads, and no list or report shows one. The hourly `pickready.purge_assessment_media` deletes every recording whose media is not yet deleted, with no retention wait (`assessment_media_retention.due_recordings`). Each deletion is HEAD-confirmed; the row survives with `media_deleted_at` stamped and one `assessment_media_purged` audit row (ids only) is written per recording; a deletion that does not confirm is retried on the next run. Closing or archiving a job still schedules the task. Candidate erasure and company deletion delete media through the same module.

## What is honest about the limits

Detection runs on the candidate's machine, so every note the browser sends (leaving the screen, a refused paste, the page's own check, the heartbeat) is **browser-reported, not server-proven** (FE-07). A candidate who controls their own browser can keep the heartbeat flowing and never send an event; the server would then see a quiet session. The heartbeat, the self-check and server-side counting raise the effort for a determined technical candidate; they do not stop one. What the server does know on its own: the clock (it is server-authoritative and the interview ends at the deadline), heartbeat gaps, answer timing and draft cadence, and the conversation itself. No server-side detection exists beyond that, and none is claimed.

Wording follows from this. A session with no notes reads "Nothing was noted during this conversation.", never "clean": the absence of a note is not evidence of good conduct. A gap is stated as a gap. A hiring decision must not rest on the absence of notes.

## Explicitly not built

A camera, a recording, any analysis of picture or sound (the second-voice check is dropped, W-129), AI-overlay detection, screen-mirroring detection, remote-desktop detection, ID-document verification, a human review queue. **Differences from the resume** (build document section 5) are not noted here: no source compares the conversation with the resume yet, and the notes have no placeholder for it (decided, pending).
