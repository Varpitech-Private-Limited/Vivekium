# Assessment paper, readiness, projects and V-HINT report 4.0: release of 2026-12-24

**Status:** measurement. Rows W-89 to W-99 of [the register](../decisions/REGISTER.md). The sections follow the groups of [the owner's checklist](../history/removal-assessment-paper-2026-12-25.md). An empty evidence line means nothing is recorded for that group.

**Merge, release run and CI run:** PR 193 (merge `7516a5e1`) and PR 194 (merge `f193695a`, the 24 December dates), released by run 51414320651 ("Apply and promote" passed on its rerun, 2026-12-24 about 01:55 IST). Full CI on the same tree: run 51377958643, 38 of 38 jobs, and PR 193's own run, 40 of 40. Later the same night: PR 195 (a test that failed by chance), PR 196 (the AI check names the code's reasons), PR 197 (`MAX_ROUNDS` 5 to 8) and PR 198 (alarms and runbook), each with its full CI green and released (PR 198: run 51480131437).

**What the release carries**, read from the code:

- **Migrations** `0166_evaluation_cycles`, `0167_project_record` and `0168_vhint_report_4`. `0165_assessment_paper` went out with [the release of 2026-12-23](STAFF_HOST_AND_CANDIDATES_RELEASE_2026-12-23.md).
- **Terraform:** one nightly schedule (`pickready.reconcile_assessment_papers`) and one lifecycle rule on the uploads bucket (`project-intake/`, 30 days).
- **Settings:** the defaults in `core/config.py` serve; no new secret.
- **Text:** the effective date of the Terms and `assessment_terms_version` are both 2026-12-24; `assessment_consent_version` is `2026-12-24.1`.

## A. The assessment paper

**Evidence:** the AI check with the production models, run 51472922941 (2026-12-24 06:01 IST): Data Engineer (junior, IT) 158 s, Production Chemist (junior, outside IT) 220 s and Finance Manager (managerial) 199 s pass every check: `exact_counts`, `must_have_covered`, `both_answer_kinds`, `code_reading`, `every_question_sound`, `no_repeats`, `length_is_no_clue`, `place_is_no_clue`, `fits_the_hour`, `second_reader_agreed`, `no_project_named`, `no_em_dash`; no question unconfirmed. The coding review passes all five of its checks. Before PR 197 two of four live runs left a junior paper short (two questions refused as "the wording gives the answer away" after five rounds, with most of the 480 s unused); one later run of the check lost two parts to a client read timeout of 900 s while the papers themselves take under 260 s. No real candidate has taken a paper on production.

## B. Evaluation readiness

**Evidence:** CI only: `tests/test_evaluation_readiness.py`, `tests/test_workflow_gates.py` (the creation gate is gone) and the golden journey. Not exercised by a real company on production.

## C. Candidate projects

**Evidence:** the AI check's project summary passes `says_what_it_does`, `cites_the_files` and `weighs_the_claim` with the production model. Hostile archive and fetch rules: CI (`tests/test_project_hostile_files.py`) and the security review of 2026-12-24, which found nothing exploitable. No real upload on production.

## D. V-HINT Analysis report

**Evidence:** the AI check's report narrative passes `narrative_written`, `strength_and_gap_named` and `no_figure` with the production model. Layout, labels, transcript and PDF: CI (`tests/test_vhint_report_4.py`, `tests/test_vhint_pdf.py`) and the demo walk. No report has been written for a real candidate on production.

## E. Login and administration site

**Evidence:** requests to the live hosts, 2026-12-24 about 02:00 IST: `vivekium.com/admin`, `/bd` and `/staff/login` answer 404, as do the same paths on `app.` and `demo.`; `admin.vivekium.com/` sends to `/login` (200) and carries `X-Robots-Tag: noindex, nofollow`; `admin.vivekium.com/company/login` answers 404; `app.vivekium.com/login` sends to `vivekium.com/login`. `app.vivekium.com/org` and `demo.vivekium.com/org` answer 307 to `/org/jobs`. The Terms page reads "Effective date: 24 December 2026". No staff sign-in was made.

## F. Candidates page

**Evidence:** CI and the demo walk at 1440 and 360 px. Not looked at signed in on production.

## G. Demo

**Evidence:** CI walk of the build in 16 parts, run 51377958643: every part passed with 0 faults ([DEMO_WALK_2026-12-23.md](DEMO_WALK_2026-12-23.md)). The same walk against the deployed `https://demo.vivekium.com` on 2026-12-24 (`frontend/scripts/demo-walk.mjs`, Edge, 1440 px): `cand-john` 63 pages, 608 presses, 0 faults; `p-owner` 160 pages, 5,108 presses, 0 faults; the three whole papers (`paper-junior-it`, `paper-junior-office`, `paper-senior`) 12 pages, 163 presses, 0 faults. The other sample people were walked on the build only.

## H. Finishing

**Evidence:** after the release, three alarms watch the new background work (`vivekium-assessment-task-failed`, `vivekium-papers-not-swept`, `vivekium-ai-check-failed`; PR 198) and `docs/operations/ASSESSMENT_RUNBOOK.md` says how to tell each failure apart and how to roll back.

## Not checked live

- A signed-in session of a real company, candidate or staff member: no account was used, and none was created on production.
- A real paper taken, a real recording, a real report and its PDF on production.
- A real project upload or GitHub read on production.
- The deployed demo as the sample people other than `cand-john` and `p-owner`, and at 360 px.

## Rollback

`rollback.yml` moves the `live` alias back, but the earlier version cannot serve a paper that has started. Once one has, fix forward ([DEPLOY_AWS.md](../operations/DEPLOY_AWS.md)).
