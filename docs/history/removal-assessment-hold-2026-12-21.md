# Removal: the recruiter's hold and the consent checklist (2026-12-21, W-57, W-58)

Provenance only, never instructions.

**What it was.** From 2026-11-30 (P-33, migration `0142_proctoring_attempts_hold`) the third browser-detected malpractice attempt opened a `recruiter_decision` pause: the candidate's clock stopped and a waiting screen showed until a recruiter pressed Continue or Stop on the job page's "Assessments waiting for your decision" card (`GET /proctoring/jobs/{job_id}/held`, `POST /proctoring/links/{link_id}/hold`, `DECIDE_PROFILE`). The recruiter was emailed (`pickready.notify_proctoring_hold`, template `proctoring_hold_for_recruiter`), and the hourly sweep ended an undecided hold when its job closed. Before the assessment the candidate ticked each of five Stage B consent items and an optional download tick.

**Why it went.** Walkthrough of 2026-12-21, line 104: assessments are never paused; every candidate finishes, and the warnings, the attempts and the recording go to the hiring team anyway. Line 1246: one tick on the Terms of Service and Privacy Policy instead of a checklist.

**What replaced it.** All three attempts are warnings and later ones are recorded; nothing on Path B pauses or ends an assessment. One agreement, recorded with the terms and privacy versions, which also records the download consent. Migration `0155_assess_preparation_no_hold` closed every open hold.

**What was kept.** The `recruiter_decision` value in the pause CHECK, the outcome `terminated_warnings`, and the event types `RECRUITER_CONTINUED`, `RECRUITER_STOPPED`, `HOLD_ENDED_AT_CLOSURE`, so sessions and consents from before still read. Retired consent keys are listed in `consent_catalog.RETIRED_KEYS`; their acts stay in `candidate_consent_events`.

**How to retrieve.** The last commit holding the code is `d4d57a33`: `backend/app/services/proctoring/hold.py`, `frontend/components/proctoring/held-assessments-card.tsx`, `frontend/components/proctoring/hold-overlay.tsx`.
