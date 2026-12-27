# Replaced: the fixed 25 or 15 question interview (2026-12-28, Final Build Document)

Provenance only, never instructions.

**What it was.** From 2026-12-25 (W-106) the interview asked exactly 25 main questions (Entry Level, Junior) or 15 (Managerial, Leadership, CXO) on one 60 minute clock. Code laid out a slot plan (`slots.plan_for`: concept, project, situation; or project, depth, strategy, leadership), gave each repeat an angle, prepared about half the positions and two reserves at invite and wrote the rest one ahead. Each main question had at most one extra turn: a fixed "Could you explain that in more detail?" under 15 words, or a redirect. Settings `LIVE_ANGLE_FROM_EVIDENCE` (point a live slot at the thinnest must-have) and `CONTENT_AWARE_PROBE` (ask a missing rubric criterion's probe) were off by default. The paper's coding review and syntax check (`services/assessment_paper/`, prompt `coding_paper_review`, task `coding_quality_review`) were kept to drain reviews completed papers owed.

**Why it went.** The Final Build Document (owner, 2026-12-28) section 4: in an interview read in part, the same two projects came up again and again and other needs were left out. There is no fixed number of questions now; every sub-parameter must have enough answers, controlled in code by three gates. Section 5: nobody is asked to write or recall code.

**What replaced it.** [../architecture/AI_INTERVIEW_DESIGN.md](../architecture/AI_INTERVIEW_DESIGN.md) sections 1 to 4 and [../spec/ASSESSMENT_FLOW.md](../spec/ASSESSMENT_FLOW.md) sections 2 to 6: the coverage ledger (`assessment_conversation/coverage.py`), the resume study and the conversation agent (`agent.py`), the question set writer (`writer.write_set`), the 90 minute clock with extra time. Sweep: `backend/tests/test_code_writing_removed.py`.

**Before the change:** `git show 099ff60b:backend/app/services/assessment_conversation/slots.py`, `git show 099ff60b:backend/app/services/assessment_conversation/probe.py`, `git show 099ff60b:backend/app/services/assessment_paper/coding_review.py`.
