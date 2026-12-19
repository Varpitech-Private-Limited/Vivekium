# V-HINT acceptance check, 2026-12-12

Phase 4 step 10: each criterion of [V_HINT_ANALYSIS.md](../../spec/V_HINT_ANALYSIS.md)
section 15 against a test or a recorded check. Code read at `59e3fb7b`, with the
two assertions added to `test_vhint_core.py` in this change. Updated 2026-12-14
(branch `feat/vhint-gaps`): criteria 5 and 8 built, tests added for 1, 2, 11,
12, 15, 16 and 18 (`test_vhint_acceptance.py` unless named). Tests run in CI;
nothing here was tried by a signed-in person on production.

**Result: not complete.** "Met" means a test asserts it.

| # | Criterion (short) | State | Evidence or gap |
|---|---|---|---|
| 1 | Fixed order for each of five job grades | Met | `test_each_job_grade_reads_in_the_fixed_order_in_words`: one generated report per grade, read from the route, its PDF headings in the section 3 order; screen order in `report.test.tsx` |
| 2 | No number as a grade anywhere | Partly | API report and list (`_no_numbers`), screen (`report.test.tsx`), generated text (`text_rules.check_text`, `assert_writable`), the PDFs (`test_no_grade_is_printed_as_a_number`, and per grade above), the request email (`test_the_employer_asks_with_the_undertaking_once`). Employer-visible logs are not swept |
| 3 | Word limits fail validation | Met | `test_a_text_over_the_limit_is_a_defect_and_never_truncated`, `test_a_draft_that_never_fits_writes_nothing` |
| 4 | Five outcomes, each with status and description | Met | `assert_writable` refuses any other count; `test_lock_then_generate_then_decide` |
| 5 | Edit, replace or attach KPIs; attachment deleted | Met | `test_a_kpi_file_is_condensed_into_the_outcomes_then_deleted_at_the_lock`: the file reaches the suggestion, the five carry `kpi`, the lock deletes the object, the closure purge lists it until then; upload checks in `test_direct_uploads.py`; the control in `job-panel.test.tsx` |
| 6 | Lock; later change needs a version and reason | Met | Refusal without a reason and success with one, `test_lock_then_generate_then_decide`; database lock guard in migration `0140` |
| 7 | Three to five short questions, no edit control | Met | `check_probes` (3 to 5, 20 words); `report.test.tsx` finds no input or button |
| 8 | Proofs | Met | `test_a_proof_adds_the_note_and_changes_no_grade`: a project read before the assessment gives "Consistent with the candidate's account."; none gives nothing; every grade word is the same |
| 9 | Facts compared in words; blank says so | Met | `test_facts_compare_in_words` |
| 10 | Decision saved separately; against needs a reason | Met | `test_lock_then_generate_then_decide` |
| 11 | Consent tick before assessment; withdrawal at once; employer sees the choice | Met | The separate optional tick on the consent screen: `assessment-consent-screen.test.tsx`; withdrawal and the employer panel: `test_vhint_trust.py` |
| 12 | Day 8 or closure; others view-only with request and undertaking | Met | Window and refusals: `test_vhint_trust.py`; undertaking tick: `report-access-panel.test.tsx`; the request route: `test_the_employer_asks_with_the_undertaking_once` (refused without the undertaking, sent once, view-only) |
| 13 | BGV section, days 0, 3, 6, 7, 8 and notices | Met | `test_vhint_trust.py`; section last in the PDF (`test_vhint_pdf.py`) |
| 14 | Removal after the window | Met | BGV rows: `test_vhint_trust.py`; analyses and decisions: the closure-removal assertion added here |
| 15 | A report is never reused | Met | `test_a_new_job_starts_again_and_the_earlier_report_still_opens`: the same candidate on a second locked job gets no analysis until that job's own assessment |
| 16 | Banned-word lint on templates, emails, generated text | Partly | `test_banned_words_lint.py` (a CI step) covers the email modules, the V-HINT and BGV modules and frontend copy; generated V-HINT text is refused at generation. Not covered: emails a model writes from `prompts/email_*.txt`, whose examples use "verified" |
| 17 | Chart, meters and tiles readable at 400 px, light and dark | Not checked | Needs the running page and a person or browser check |
| 18 | Earlier reports and ViHi reports still open | Met | `test_a_new_job_starts_again_and_the_earlier_report_still_opens`: the earlier report route answers the same before and after a V-HINT Analysis. No ViHi code remains to test |

`test_vhint_trust.py` needs a database; CI runs it.

## Still to do for step 10

Criterion 17 needs a browser check at 400 px in light and dark. Criterion 2
leaves employer-visible logs unswept, and criterion 16 leaves model-written
emails unlinted. The per-grade samples the owner is to supply are still
pending (V-42).
