# Replaced: V-HINT report 4.0 and its writing (2026-12-28, Final Build Document)

Provenance only, never instructions.

**What it was.** The V-HINT Analysis from 2026-12-24 (W-94 to W-96, W-106).

- **Grades:** Highly Matching, Matching, Partly Matching, Not Matching or Not assessed, computed in code from Miti's internal points by `vhint/grading.py`, with the overall weighted by the job level's emphasis (V-38). A Must-have not shown held the overall at Partly Matching, one not assessed at Matching. A recommendation (Proceed, Proceed with focus areas, Hold, Do not proceed) and a strength of evidence.
- **Conduct penalty (W-106):** each confirmed abuse or prompt injection lowered the overall one step, at most two, in Miti and in the report.
- **Writing:** one model call tagged each answer to a working area (`vhint_tagging`), one wrote each parameter (`vhint_writing`), one the opening page (`vhint_overall`); remarks 75 to 260 words; no figure allowed anywhere in prose.
- **Sections:** Joining Prediction, Stay Prediction, a Proctoring section with camera, face and tab checks, background verification read live, the transcript.
- **Failure:** a run that failed was ordered again 30 minutes later and nightly; only after six failures or seven days did the report read failed, so a failed report showed "being written" in the meantime.
- **Decisions:** Proceed to next round, Hold, Do not proceed, Refer to the functional head.

**Why it went.** The Final Build Document of 27 December 2026 and the Version 14 sample report, ordered built on 2026-12-28: items 1, 3 to 7 and 17, sections 7 and 8.

**What replaced it.** [../spec/V_HINT_ANALYSIS.md](../spec/V_HINT_ANALYSIS.md), report 5.0. Stored 4.0 and older reports open in the 5.0 layout with their recorded words renamed (`services/vhint/earlier.py`).

**What was removed from code.** `services/vhint/grading.py`, the prompts `vhint_tagging`, `vhint_writing` and `vhint_overall` and their output schemas, the conduct lowering in `miti/aggregation.py` and `rating.lower_score`/`lower_word`, the camera checks and Not assessed remarks of `vhint/sections.py`, the retry-after-30-minutes and six-failure bound of `vhint/gate.py`, and `tests/test_vhint_report_4.py` (replaced by `tests/test_vhint_report_5.py`). Git: the commits of branch `lane/grading-report-v14`.

**Removed from the screen and the PDF (branch `lane/report-ui`).** The 4.0 report view with its side navigator, evidence lists, aligned and gap lists, Joining and Stay Prediction sections and Proctoring and Session Integrity section; the 4.0 grade marks (`GradeChip`, `GradeMark`, `GradeBars`); the PDF's evidence, prediction, proctoring and paper transcript drawing; the candidate portal's download choice (item 17). The demo keeps its sample people's record in the 4.0 shape and reads it into 5.0 (`lib/demo-sim/analysis.ts`).
