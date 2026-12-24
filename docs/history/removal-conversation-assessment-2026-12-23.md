# Replaced: the assessment as a conversation (2026-12-23, W-89 to W-91, W-93)

Provenance only, never instructions.

**What it was.** From 2026-09-25 an assessment was one conversation, served one question at a time.

- **How many:** one question for each skill, never below 10 (8 for a CXO), so 8 to 15. The mix by count was prose 0.7, coding 0.2, objective 0.1.
- **Six formats:** evidence-based, short answer, multiple choice with one or several answers, fill in the blank, coding. Typed answers were graded by a model against a stored rubric.
- **A clock per question:** 180 seconds for prose, 60 for objective, 100 for a follow-up, 1,200 for code. No question could be skipped, marked or reopened.
- **Follow-ups:** thin answers were followed up, and an answer that said nothing was asked again.
- **Spoken answers** of up to three minutes, transcribed on the server with the clock paused. S-33 (a chat box with a microphone) and A-33 (Whisper small) were decided for it and never built.
- **Preparation:** the page polled `/conversations/links/{id}/preparation`. Questions were written wholly per candidate, with no bank.
- **Coding** was planned for computing roles, first with a sandbox, hidden tests and a 70/30 score, then without one (S-20). It was never offered on production because the sandbox stayed off.
- **Projects** held an assessment back on technical jobs only (S-30).
- **The consent** covered the download of the report. The recording had its own choice in the portal. Its versions were consent `2026-12-21.2` and terms `2026-12-22`, replaced on 2026-12-24 by `2026-12-24.1` and `2026-12-24`; rows written earlier keep theirs.

**Why it went.** Owner, 2026-12-23: one paper of 30 questions on one 60 minute clock, for every candidate and every kind of job, with no typed interview, spoken answer or AI follow-up.

**What replaced it.** [../spec/ASSESSMENT_FLOW.md](../spec/ASSESSMENT_FLOW.md), [../spec/ASSESSMENT_QUESTION_FORMATS.md](../spec/ASSESSMENT_QUESTION_FORMATS.md) and [../spec/CODING_ASSESSMENT.md](../spec/CODING_ASSESSMENT.md).

**What was kept.** The engine that finishes an assessment already started (`services/assessment_conversation/`, `services/coding_assessment/`, the prose methods of `miti/items.py`), its tables and its settings, until the last one finishes (W-91). The question writers were deleted: `services/assessment_questions/`, and `generation.py`, `composition.py` and `coding_generation.py` of `services/assessment_formats/`, with their prompts. `backend/tests/test_old_question_writer_removed.py` keeps them gone.

**How to retrieve.** `git show 09ed0dce:docs/spec/ASSESSMENT_FLOW.md`, `git show 09ed0dce:docs/spec/ASSESSMENT_QUESTION_FORMATS.md`, `git show 09ed0dce:docs/spec/CODING_ASSESSMENT.md`, `git show 09ed0dce:backend/app/services/assessment_questions/budget.py`.
