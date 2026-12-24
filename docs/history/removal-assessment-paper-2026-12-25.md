# Replaced: the assessment paper with coding questions and the session recording (2026-12-25 under W-106)

Provenance only, never instructions.

**What it was.** From 2026-12-24 the assessment was one paper of 30 questions on one 60 minute clock (W-89).

- **The paper:** Entry Level and Junior 15 conceptual and 15 case study (13 and 2 coding for an IT job); Managerial, Leadership and CXO 10 conceptual and 20 case study. Conceptual questions had one or several correct options; a case was one question or a linked set of up to four. A submitted answer was final and only a question marked for later reopened. Points were fixed by code, a coding question counted five.
- **The question bank** (W-90): conceptual questions and shared cases reused inside one company, retired after a number of uses; every answer key checked by a second model call.
- **Coding** (S-20): two questions on early IT papers, a Monaco editor, a syntax check in seven languages and an AI review; the code was never run.
- **The session recording** (V-31, V-49): the browser recorded WebM segments from the camera and microphone, a Fargate task joined them into one compressed MP4 in S3, and a recruiter watched it from memory and could download it.
- **The device pause** (P-32): a lost camera or microphone paused the clock for up to two minutes, at most twice, then ended the session.
- **The documents:** `docs/architecture/ASSESSMENT_PAPER_DESIGN.md` (the chain of gates, the paper API, evaluation cycles, the report 4.0 shape, the hosts), `docs/spec/ASSESSMENT_PAPER_CHECKLIST.md` (the owner's checklist of the 2026-12-24 release with each line's proof), `docs/spec/ASSESSMENT_QUESTION_FORMATS.md`, `docs/spec/CODING_ASSESSMENT.md` and `docs/spec/SESSION_RECORDING.md`.

**Why it went.** The owner approved the AI interview specification on 2026-12-24 (W-106): one text chat interview of 25 or 15 main questions, voice streamed to text with no audio stored, no camera, no recording, no coding and no multiple choice.

**What replaced it.** [../spec/ASSESSMENT_FLOW.md](../spec/ASSESSMENT_FLOW.md), [../spec/PROCTORING.md](../spec/PROCTORING.md), [../spec/V_HINT_ANALYSIS.md](../spec/V_HINT_ANALYSIS.md) and the design [../architecture/AI_INTERVIEW_DESIGN.md](../architecture/AI_INTERVIEW_DESIGN.md).

**Where the parts that stay current now live.**

| Was in | Now |
|---|---|
| `ASSESSMENT_PAPER_DESIGN.md` section 1, the chain and its gates | [../spec/ASSESSMENT_FLOW.md](../spec/ASSESSMENT_FLOW.md) section 1 |
| `ASSESSMENT_PAPER_DESIGN.md` section 3, evaluation cycles | [../architecture/ESD.md](../architecture/ESD.md), readiness and cycles |
| `ASSESSMENT_PAPER_DESIGN.md` section 4, the report 4.0 shape | [../spec/V_HINT_ANALYSIS.md](../spec/V_HINT_ANALYSIS.md) section 13 and `backend/app/schemas/vhint_report.py` |
| `ASSESSMENT_PAPER_DESIGN.md` section 5, the hosts | [../architecture/sign-in-across-hosts.md](../architecture/sign-in-across-hosts.md) |
| `ASSESSMENT_PAPER_CHECKLIST.md` sections B to G | Register rows W-92 to W-99 and the documents they name |
| `SESSION_RECORDING.md`, playback of a video already stored | [../spec/PROCTORING.md](../spec/PROCTORING.md), stored recordings |

**The container task.** Video processing was the one task started as an on-demand Fargate task (`workers/container.py`, `entrypoints/ecs_task.py`, the `MEDIA_TASK` setting, the `container=True` registry flag, `infra/modules/media_task`, the `worker-long` `ecs:RunTask` grant and the runbook for a refused start in `docs/spec/BACKGROUND_WORK.md` section 10.8). It was removed with the recording; every task now runs in a worker function. Before the removal: `git show d4681bd7:backend/app/workers/container.py`.

**What was kept.** Playback, download and removal at job closure of videos stored before W-106; reports already written open unchanged; no table or column is dropped in this release (`question_bank_items`, `assessment_cases`, `voice_answers` and `video_recordings` stay, register Pending change 2).

**How to retrieve.** `git show 68409fc3:docs/architecture/ASSESSMENT_PAPER_DESIGN.md`, `git show 68409fc3:docs/spec/ASSESSMENT_PAPER_CHECKLIST.md`, `git show 68409fc3:docs/spec/ASSESSMENT_QUESTION_FORMATS.md`, `git show 68409fc3:docs/spec/CODING_ASSESSMENT.md`, `git show 68409fc3:docs/spec/SESSION_RECORDING.md`.
