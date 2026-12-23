# Replaced: V-HINT report 3.0 and its download rules (2026-12-23, W-94 to W-96)

Provenance only, never instructions.

**What it was.** The V-HINT Analysis from 2026-12-11.

- **Grades:** Very High, High, Medium and Low on four parameters lettered A to D with fixed sub-parameters (six, three and three), and five outcomes marked Reached, Not clear or Not reached. A kite chart, four-block meters and evidence pies.
- **Lengths:** at most 75 and 150 words (V-05), then from 2026-12-22 at least 675 for each section, 200 for a sub-parameter and 120 for an outcome (W-87), with a `short_sections` list for a text still short after the retries.
- **When:** only for a job with locked settings, beside the older Tatva report, which had its own screen, PDF and citations.
- **Downloads:** two files, the report and the questions and answers. They opened on day 8 or at job closure (V-13, V-21), after a separate choice by the candidate. A report flagged for a person stayed locked until somebody recorded a decision (gate G4, S-07).
- **Viewing** was allowed whatever the consent.
- **Video links** lived 3 hours to watch and 15 minutes to download; both live 300 seconds now.
- Background verification was the last section (V-12). Join and Stay was one section after the decision panel.

**Why it went.** The owner's Report Model specification and sample, version 12, and the owner's statements of 2026-12-23.

**What replaced it.** [../spec/V_HINT_ANALYSIS.md](../spec/V_HINT_ANALYSIS.md). Stored 3.0 analyses and older reports open in the new layout with their recorded findings (`services/vhint/legacy.py`).

**What was removed from code.** `services/report_pdf.py`, `services/siddhi/delivery.py` (the G4 gate on downloads), `functional-skills-report.tsx`, `report-citations.tsx`, `vhint/downloads.tsx`, `vhint/visuals.tsx`, and the demo's written 3.0 samples (`frontend/lib/demo-backend/content/`). `frontend/lib/old-reports-removed.test.ts` keeps the old screens gone.

**How to retrieve.** `git show 09ed0dce:docs/spec/V_HINT_ANALYSIS.md` (sections 3 to 9 and 11 to 14), `git show 09ed0dce:backend/app/services/siddhi/delivery.py`.
