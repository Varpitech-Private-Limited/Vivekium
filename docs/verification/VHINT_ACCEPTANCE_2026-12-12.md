# V-HINT acceptance check, 2026-12-12

Phase 4 step 10: each criterion of [V_HINT_ANALYSIS.md](../spec/V_HINT_ANALYSIS.md)
section 15 against a test or a recorded check. Code read at `59e3fb7b`, with the
two assertions added to `test_vhint_core.py` in this change. Tests run in CI;
nothing here was tried by a signed-in person on production.

**Result: not complete.** "Met" means a test asserts it.

| # | Criterion (short) | State | Evidence or gap |
|---|---|---|---|
| 1 | Fixed order for each of five job grades | Partly | Order asserted in `report.test.tsx` and `test_vhint_pdf.py`; the end-to-end run uses one grade. No run per grade |
| 2 | No number as a grade anywhere | Partly | API report and list (`_no_numbers`), screen (`report.test.tsx`), generated text (`text_rules.check_text`, `assert_writable`). No test reads the PDF, email or employer logs for numbers |
| 3 | Word limits fail validation | Met | `test_a_text_over_the_limit_is_a_defect_and_never_truncated`, `test_a_draft_that_never_fits_writes_nothing` |
| 4 | Five outcomes, each with status and description | Met | `assert_writable` refuses any other count; `test_lock_then_generate_then_decide` |
| 5 | Edit, replace or attach KPIs; attachment deleted | Not built | Outcomes can be edited and replaced in the settings. There is no attachment upload |
| 6 | Lock; later change needs a version and reason | Met | Refusal without a reason and success with one, `test_lock_then_generate_then_decide`; database lock guard in migration `0140` |
| 7 | Three to five short questions, no edit control | Met | `check_probes` (3 to 5, 20 words); `report.test.tsx` finds no input or button |
| 8 | Proofs | Not built | Generation always writes "not attached" (`generation.py`), so the "nothing shown" half holds; nothing can be attached |
| 9 | Facts compared in words; blank says so | Met | `test_facts_compare_in_words` |
| 10 | Decision saved separately; against needs a reason | Met | `test_lock_then_generate_then_decide` |
| 11 | Consent tick before assessment; withdrawal at once; employer sees the choice | Partly | Withdrawal and the employer panel: `test_vhint_trust.py`. No test names the tick on the consent screen |
| 12 | Day 8 or closure; others view-only with request and undertaking | Partly | Window and refusals: `test_vhint_trust.py`; undertaking tick: `report-access-panel.test.tsx`. The `POST /links/{id}/request` route has no backend test |
| 13 | BGV section, days 0, 3, 6, 7, 8 and notices | Met | `test_vhint_trust.py`; section last in the PDF (`test_vhint_pdf.py`) |
| 14 | Removal after the window | Met | BGV rows: `test_vhint_trust.py`; analyses and decisions: the closure-removal assertion added here |
| 15 | A report is never reused | Partly | One report per application (`uq_functional_report_link`); no V-HINT test opens a second job |
| 16 | Banned-word lint on templates, emails, generated text | Partly | Generated V-HINT text refuses the words in `text_rules._BANNED`; templates and emails have no such lint |
| 17 | Chart, meters and tiles readable at 400 px, light and dark | Not checked | Needs the running page and a person or browser check |
| 18 | Earlier reports and ViHi reports still open | Not checked | The earlier report routes remain (`api/assessment_reports.py`); no test is named for it |

`test_vhint_trust.py` needs a database; CI runs it.

## Still to do for step 10

Build 5 and 8 (proof and KPI attachment), add the missing tests for 1, 2, 11,
12, 15, 16 and 18, and check 17 in a browser. The per-grade samples the owner
is to supply are still pending (V-42).
