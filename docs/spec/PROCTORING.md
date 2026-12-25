# Proctoring

**Status:** current. The W-106 changes were released on 2026-12-25 ([evidence](../verification/AI_INTERVIEW_RELEASE_2026-12-25.md)): no camera, no recording, no device pause, keyboard lock, shortcut blocking, the conduct events. **Reviewed:** 2026-12-25 against the owner's AI interview specification of 2026-12-24 and [../architecture/AI_INTERVIEW_DESIGN.md](../architecture/AI_INTERVIEW_DESIGN.md). Implemented 2026-09-02 from the owner's proctoring specification v1.0 (owner: Manju, Hanulisa Technologies LLP); made browser-only on 2026-12-11 (register P-33). This file records where each rule is enforced.

Current behaviour in one paragraph: proctoring is browser integrity, on desktop Chrome or Edge only. There is no camera and no recording; the microphone is used only for voice answers, which are streamed to text and never stored. Each browser-detected malpractice is one of three warned attempts; nothing a candidate does ends the interview (owner 2026-12-21, register W-57, and W-106), and every attempt goes to the hiring team. Losing the microphone only disables the mic button. Every paused second is a row the server wrote in `assessment_pauses`.

## The seven principles, and where each one is enforced

| # | Principle | Enforced by |
|---|---|---|
| P1 | No new media is stored; the PROCTORING module stores none | A new interview records no video and stores no audio (W-106). Videos stored before W-106 stay on ONE table, `video_recordings`, encrypted at rest, retrievable only by an authorized hiring-team member inside the tenant, and reachable by candidate erasure and the job-closure purge. `backend/tests/test_proctoring_no_media.py` fails the build on a media write, on a bucket name or object key crossing an API boundary, and on a scorer reaching the media package. |
| P2 | No person acts during a live session | There is no live proctor route and no staff write on a running session. `tests/test_assessment_hold_removed.py` keeps the removed hold routes gone. |
| P3 | Proctoring events never move a grade or a ranking (narrowed by W-106) | Nothing under `services/proctoring/` is imported by any scorer, by Miti, by Siddhi, by the dashboard or by any ranking query. `backend/tests/test_proctoring_scoring_isolation.py` asserts the import graph. Tab, fullscreen and clipboard events change no grade. The one conduct rule that does, the penalty for a confirmed abuse or prompt injection, is computed in grading from the conversation's own labels (`assessment_messages.answer_label`), not from proctoring ([V_HINT_ANALYSIS.md](V_HINT_ANALYSIS.md) section 5). The report is a section of the V-HINT Analysis, for information. A concern is shown and never holds the Analysis or its PDF (W-95). |
| P4 | Proctoring is mandatory | `services/proctoring/gate` runs before the interview starts and before every answer. There is no enable flag and no role bypass. The earlier optional screen-capture consent component was removed because it contradicted this principle and P1. |
| P5 | The candidate is always informed | The rules screen renders the server's `candidate_rules` (`GET /proctoring/config`, composed by `phrasing.candidate_rules` from the same numbers the pipeline applies; no fallback text when they cannot load). They say there is no camera and no recording, and never claim the page can block keys it cannot. The consent is the one tick of [ASSESSMENT_FLOW.md](ASSESSMENT_FLOW.md) section 8; `proctoring_sessions.consented_at` is NOT NULL. |
| P6 | Recruiter-facing language has zero internal terminology | `services/proctoring/phrasing.py` is a lookup table; `tests/test_proctoring_report.py` sweeps every generated sentence for the forbidden words. |
| P7 | Never state or imply certainty of cheating | The phrasing library describes what was detected, never what it means, and adds context sentences where a finding could be misread. |

## Architecture

```
browser
  lockdown (full screen, keyboard lock, blocked shortcuts and events,
            focus tracking)
  behavioural capture (keystroke and pointer TIMINGS of typed answers,
                       never characters)
  -> POST /api/v2/proctoring/sessions/{id}/events     (batched JSON, no media)
  -> POST /api/v2/proctoring/sessions/{id}/heartbeat

backend
  services/proctoring/ingestion.py  classifies, counts attempts (authoritative,
                                    short-lived store), ends sessions
  services/proctoring/behaviour.py  judges typing when an answer is submitted
  services/proctoring/report.py     writes the report once, after the session
```

The system check asks three things: a supported browser (desktop Chrome or Edge; phones and other browsers are refused before consent, in plain words), full screen, and the microphone, which is optional (without one the mic button is hidden and typing works).

## Lockdown

- JavaScript fullscreen is required, and `navigator.keyboard.lock()` is called where the browser has it.
- Copy, cut, paste, drop, right click and every Ctrl, Alt and Meta shortcut the page can intercept are blocked; arrows, Backspace, Delete and Shift work. A blocked shortcut is recorded as `KEYBOARD_SHORTCUT_BLOCKED` (Path C).
- What cannot be blocked is recorded: fullscreen exit, tab switch, window blur. Each is warned with "Other tabs or windows are not allowed." and the candidate returns to fullscreen to continue.
- A web page cannot block Alt+Tab, the Windows key or Ctrl+Alt+Del in every case. No screen claims it can.

## Consequence paths

`services/proctoring/catalog.py` is the vocabulary. Each event type has a path: A ends the session (the monitoring was defeated), B takes one of the three attempts, C is recorded only. `ABUSIVE_INPUT` and `PROMPT_INJECTION_ATTEMPT` are written by the server alone when the interview confirms a violation (Path C: recorded, warned in the chat, never ending the session; [ASSESSMENT_FLOW.md](ASSESSMENT_FLOW.md) section 4). The camera and microphone events of earlier sessions became Path C and server only, and the camera and sound identifiers remain, so old reports still render; nothing in a new interview emits them.

## The three attempts (P-33)

The Path B events: `FULLSCREEN_EXITED`, `WINDOW_FOCUS_LOST` (a tab or window switch; the server ignores a loss under two seconds), `BLOCKED_ACTION_ATTEMPTED` (copy, cut, paste or drop; all blocked), `FAST_TEXT_ENTRY` and `QUICK_ANSWER_AFTER_GAP`. There is no per-job setting.

Fairness rules (engineering choices, not owner statements):

- One act counts once: a Path B event within `proctoring_attempt_merge_seconds` (5) of the counted one, or in the same batch, is recorded and not counted. Other blocked keys are recorded only.
- Typing is judged on typed answers, which send timings and never characters. An answer sent with `input` voice or mixed never reaches the fast typing or quick answer rules. Text that arrives without its timings is recorded as `TYPING_TIMINGS_MISSING` (Path C): a gap in the record, not a finding.
- `FAST_TEXT_ENTRY` has two limits, and passing either is an attempt. The first is the candidate's own pace: 3.5 times it, held for 10 seconds, once two typed answers have set that pace. The second is a pace no hand can keep, and it needs no earlier answer: more than 25 keys a second, held for five seconds. Exactly 25 is allowed.
- `QUICK_ANSWER_AFTER_GAP` is no keystroke for `quick_answer_gap_seconds` (90), then at least `quick_answer_min_chars` (100) within `quick_answer_max_seconds` (20). The numbers are starting points, not tuned on samples.

All three attempts show a warning that holds the clock until acknowledged; the third says it is the last. Every later attempt is recorded with `no_warning_left` and the assessment carries on. The store of the counter being unreachable answers 503 rather than silently counting nothing.

## No hold (owner, 2026-12-21)

Assessments are never paused for a decision (register W-57, replacing P-33's recruiter hold). The hold module, its waiting screen, the job page's "Assessments waiting for your decision" card, the Continue and Stop routes, the email and its task were removed. Migration `0155` closed every open `recruiter_decision` pause. The reason stays in the pause CHECK, and `RECRUITER_CONTINUED`, `RECRUITER_STOPPED` and `HOLD_ENDED_AT_CLOSURE` stay in the catalogue, only so sessions from before still read.

## No device pause (W-106)

There is no camera, and losing the microphone only disables the mic button: nothing pauses the interview for a device, and nothing opens a `device_loss` pause any more; rows written before W-106 stay and old reports read them. Earlier sessions show their camera and microphone events as they were recorded.

## One pause record for every reason the clock stops

`assessment_pauses` (migration 0125) and
`services/assessment_conversation/pauses.py` are the one implementation, with
two reasons written today: `generation` (the next question is being written,
[ASSESSMENT_FLOW.md](ASSESSMENT_FLOW.md) section 3) and `warning` (a Path B
warning opens one; `POST /proctoring/sessions/{id}/warnings/ack` closes it,
capped at `assessment_warning_pause_max_seconds`, 30). `device_loss` and
`transcription` are never opened again; their old rows stay. The interview
clock reads the union; overlaps count once. `expires_at` is a cap every reader applies; a
close may be scheduled and only ever brought forward; the partial UNIQUE index
`uq_assessment_pauses_open` allows one open row per reason. The module imports
nothing from proctoring. This replaces the client-reported `paused_ms`.

## Every blocked paste is on its own line

`BLOCKED_ACTION_ATTEMPTED` carries the refused action in `metadata.action`. Every attempt is its own row. The report itemises paste, copy or cut, drag and drop, and everything else, in that order; an unknown action is counted under "another blocked action", never dropped.

## Thresholds

`backend/app/core/config.py` holds every `proctoring_*` setting; `services/proctoring/config.py` reads them once and serves the browser subset (`CLIENT_FIELDS`). `frontend/lib/proctoring/server-contract.test.ts` pins the browser's event list and fields to the Python ones.

## The report (spec section 7)

Generated once by `pickready.generate_proctoring_report`, ordered when the
assessment ends (submitted, out of time or terminated), or by the nightly
`pickready.reconcile_proctoring_sessions` sweep when that was lost. The V-HINT
Analysis of a monitored session waits for it and includes it (W-95,
`services/vhint/gate.py`), so a missing one is repaired by the sweep and never
shown as an empty section.
Stored on `proctoring_reports.report_content` as WORDS: counts are spelled
out, durations are approximate ("about half a minute"), and the only digits
are clock times in the date line and the activity log. Where it sits in the
report: [V_HINT_ANALYSIS.md](V_HINT_ANALYSIS.md) section 3.
`GET /proctoring/links/{id}/report` calls
`job_assessment_retention.require_readable` after the tenant check and before
loading, so a closed job answers 410 exactly as the V-HINT Analysis does. A
termination closes the interview through the reconcile task and orders its grading.

**Why there is no report is stated, not implied (2026-11-01).**
The proctoring state (`{state, message}`, words only) is
built by `report.load_state` from the session and report rows, never from the
absence of events. The states: `no_session` (no monitoring session exists),
`in_progress` (the session has not ended), `generating` (ended, report not
there yet), `failed` (ended more than `proctoring_report_overdue_minutes` ago
and still no report; the nightly sweep is retrying), `partially_unavailable`
(report exists with `monitoring_was_incomplete`), `no_events` (report exists,
monitoring complete, nothing recorded) and `ready` (no message). A renderer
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

A new interview records nothing (W-106). A session recording stored for an earlier assessment (not a proctoring artifact) still plays and downloads, and is removed when its job closes (V-30). Closing the job schedules `pickready.purge_assessment_media`, and the nightly run is the check behind it. Archiving a job schedules the same task, which then deletes only the recordings of assessments that were never started. A recording stamped with `media_purge_due_at` before V-30 is also removed at that date, whichever is earlier; nothing stamps one now.

What a reviewer sees of a stored recording (`GET /videos/links/{link_id}`): the four dashboard words plus `video_stage`, a sentence saying what it means, and when it last changed. Preview needs the hiring team and `view_detailed_analysis`, download needs `download_reports`; both ask `services/report_access.sharing` on every request ([V_HINT_ANALYSIS.md](V_HINT_ANALYSIS.md) section 11); each minted URL writes an audit row; deleted media answers 409 with the deletion sentence; no bucket or key leaves the API. The preview URL lives 300 seconds and is served `Cache-Control: no-store`; the page plays the file from memory and releases it when the player closes, so no viewing copy outlives the browser session. A result with no recording shows none.

## What is honest about the limits

Detection runs on the candidate's machine, so every integrity signal (focus loss, full-screen exit, a blocked paste or copy, the integrity self-check, the heartbeat's flags) is **browser-reported, not server-proven** (FE-07). A candidate who controls their own browser can keep the heartbeat flowing and never send an event; the server would then see a quiet session. The heartbeat, the self-check and server-side counting raise the effort for a determined technical candidate; they do not stop one. What the server does know on its own: the clock (it is server-authoritative and the interview ends at the deadline), heartbeat gaps, answer timing and draft cadence, and the conversation itself. No server-side detection exists beyond that, and none is claimed.

Report wording follows from this. A session with no events reads "the candidate's browser reported no issues", never "no issues detected" or "clean": the absence of a report line is not evidence of good conduct. A session in which something was noted and nothing raised a concern counts the notes instead of denying them: "No concern was found. Two notes were recorded." A blocked copy or paste is named at the head of the summary when nothing weightier was found, never summed up as no issues. A monitoring gap is reported as a gap, never as a clean period. A hiring decision must not rest on the absence of events.

## Explicitly not built

A camera, a recording, any analysis of picture or sound, AI-overlay detection, screen-mirroring detection, remote-desktop detection, ID-document verification, a human review queue.
