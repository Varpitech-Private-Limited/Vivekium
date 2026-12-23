# Assessment paper, V-HINT report and platform changes: the owner's checklist

**Status:** decided 2026-12-23; built, release pending, except where a line says Open. Proofs checked against the code on 2026-12-23. **Source:** the owner's messages and answers of 2026-12-23, the V-HINT Report Model specification with its sample report, and the Evaluation Readiness and Project Intelligence brief. Where they disagree, the owner's own answers win, then the two V-HINT files, then the brief.

**Rule for this page:** a line is ticked only with evidence beside it: a test name, a release run or a live check. A line that cannot be finished stays open and says why.

**Reading a line:** Product and Demo name the tests that fail if the line breaks, or the file when there is no test. Demo files are under `frontend/lib/demo-backend/` unless a folder is named. Open says what is missing. No proof here is a live check, and the ticks follow the release.

## A. The assessment paper

- [ ] A1. 30 questions and one 60 minute clock for the whole paper. No time limit per question.
  - Product: `test_every_level_gets_its_exact_paper`, `test_the_clock_is_sixty_minutes_and_a_pause_moves_it`, `test_the_start_stamps_one_clock_and_a_second_start_returns_it`.
  - Demo: `handlers/candidate-paper.test.ts` "starts the clock once"; `paper-player.test.tsx` "leaves one question open for as long as the paper lasts" (the screen both use).
- [ ] A2. Entry Level and Junior IT jobs: 15 conceptual, 13 case study, 2 coding.
  - Product: `test_every_level_gets_its_exact_paper`, `test_only_an_early_it_job_has_coding`, `test_an_it_title_is_an_it_job`, `test_department_and_skills_settle_a_title_that_does_not`, `test_a_first_candidate_gets_a_whole_paper`.
  - Demo: `content/papers/papers.test.ts` "fit every job in the seed".
  - **Open:** the demo has its own rule for what an IT job is (`content/papers/index.ts`, `isComputing`). The product gives a Data Analyst two coding questions, the demo gives none, and the demo's test holds that difference in place.
- [ ] A3. Entry Level and Junior jobs outside IT: 15 conceptual, 15 case study.
  - Product: `test_every_level_gets_its_exact_paper`, `test_a_title_outside_it_is_not_an_it_job`.
  - Demo: `content/papers/papers.test.ts` "fit every job in the seed".
  - **Open:** the demo's Data Analyst, as in A2.
- [ ] A4. Managerial, Leadership and CXO, any field: 10 conceptual, 20 case study, no coding.
  - Product: `test_every_level_gets_its_exact_paper`, `test_only_an_early_it_job_has_coding`.
  - Demo: `content/papers/papers.test.ts` "fit every job in the seed".
- [ ] A5. Conceptual questions are a mix of single correct (radio buttons) and multiple correct (check boxes), and the screen says which.
  - Product: `test_every_level_gets_its_exact_paper`; `paper-player.test.tsx` "offers check boxes and says so when several answers are right".
  - Demo: the same screen.
  - **Open:** the product asks 5 multiple correct questions (4 above Junior); the demo's papers hold 2 to 4 and no demo test counts them.
- [ ] A6. For technical roles, conceptual questions include reading code: its output, its error, the idea behind it.
  - Product: `test_every_level_gets_its_exact_paper`, `test_a_code_question_must_show_code`. Six on an Entry Level or Junior IT paper; none above, by A22.
  - Demo: `content/papers/junior-software.ts`, `junior-frontend.ts`, `junior-mobile.ts`.
  - **Open:** the demo's IT papers hold 2 or 3 questions with code, not 6, and no demo test counts them.
- [ ] A7. Questions fit the real work of the role at its level, not years of experience: fundamentals for Entry Level and Junior; delegation, scale, design and people for the levels above. No rare trivia.
  - Product: `test_the_levels_are_the_job_form_s_own`, `test_the_prompt_s_own_good_example_passes_the_rules`, `test_a_situation_for_another_level_is_refused_by_a_reader_who_was_not_told`.
  - Demo: `content/papers/papers.test.ts` "ask a department's own questions, with the four levels behind every case".
  - **Open:** whether the questions are good rests on the prompts. Every test uses a scripted model, and no paper written by the real model is recorded in `docs/verification/`.
- [ ] A8. Case studies are single choice. Every option is sensible, and each carries a hidden level (strongest, acceptable, weak, harmful) and what it shows about the person.
  - Product: `test_an_unsound_question_is_refused_with_its_reason`, `test_the_points_of_a_case_choice`, `test_the_browser_is_sent_nothing_that_gives_an_answer_away`, `test_nothing_that_says_how_an_answer_is_judged_reaches_the_browser`.
  - Demo: `content/papers/papers.test.ts` "give every choice question four options, one key and a reason for each"; `handlers/candidate-paper.test.ts` "never sends a key, a level or a reason to the screen".
  - **Open:** the sense of the options from the real model, as in A7.
- [ ] A9. Case studies mix linked situations (several questions on one developing situation) and single ones.
  - Product: `test_every_level_gets_its_exact_paper`, `test_a_linked_case_opens_part_by_part_and_is_marked_whole`.
  - Demo: `content/papers/papers.test.ts` "keep linked parts together, in order".
- [ ] A10. Case studies draw on the resume, projects, job description, leadership and hiring inputs. They never name or ask about the candidate's own project.
  - Product: `test_the_second_candidate_shares_the_bank_and_gets_their_own_situations`, `test_the_company_s_words_never_pass_a_candidate_s_to_another`, `test_a_paper_is_written_from_the_cycle_its_application_was_matched_in`, `test_a_project_name_is_found_whatever_its_accents_or_hidden_characters`.
  - Demo: `content/papers/index.ts`, `paperFor`.
  - **Open:** the demo picks a fixed paper by title, department and level. Nothing in it comes from the resume, projects, job description or leadership inputs.
- [ ] A11. Every kind of role works, not only software: finance, pharma, management and others.
  - Product: `test_every_level_gets_its_exact_paper`, `test_a_title_outside_it_is_not_an_it_job`, `test_the_sample_script_writes_and_checks_a_paper_for_every_level`.
  - Demo: `content/papers/papers.test.ts` "ask about every requirement of every job, and about each must-have in a case or a coding question" (the sample jobs).
  - **Open:** no real model paper is on record for any field. In the demo a job a visitor creates in a field without a paper (pharma, nursing, civil engineering) gets the general operations or business paper.
- [ ] A12. Coding questions are fundamental. The candidate picks a language and types the code. A parser for that language checks the syntax, AI reviews it, and it is never run.
  - Product: `test_the_syntax_of_every_language_offered_is_checked`, `test_one_list_says_what_is_offered_written_for_and_checked`, `test_the_syntax_is_a_fact_for_the_reviewer_and_the_code_is_never_run`, `test_a_review_is_a_band_with_reasons_and_citations`, `test_the_reviewer_model_never_reads_a_comment`, `test_code_the_review_could_not_rely_on_is_read_by_a_person`; `paper-player.test.tsx` "gives code a language and an editor, and says it is reviewed and not run".
  - Demo: `content/papers/code-review.test.ts` "are the server's own, in its order" (the seven languages), "names what is there and what is missing", "finds an empty shell weak, however long it is and whatever its comments promise", "says a fault in the syntax and lowers nothing for it"; `demo-sim/paper-report.test.ts` "asks the hiring team to read code that speaks to its reviewer, and no other code". No model and no parser runs in the browser: the demo looks for the signs of each point the question asks for, and checks brackets, quotes and blocks.
- [ ] A13. A submitted answer is final. Only a question marked for later can be reopened. Inside a linked case each part is submitted before the next opens, and only the whole case can be marked for later.
  - Product: `test_a_submitted_answer_is_final_and_a_repeat_is_harmless`, `test_marked_questions_reopen_and_then_lead_to_the_review`, `test_a_linked_case_opens_part_by_part_and_is_marked_whole`, `test_a_double_click_and_two_tabs_write_one_answer`.
  - Demo: `handlers/candidate-paper.test.ts` "makes a submitted answer final, and takes the same call twice", "keeps a saved choice and comes back to a marked question", "marks a linked case as a whole and opens its parts in order", "shows a reopened question again after a reload, and then the next marked one".
- [ ] A14. At 60 minutes the server submits the paper, including choices saved on questions marked for later.
  - Product: `test_the_paper_is_submitted_at_time_out_with_the_browser_closed`, `test_the_sweep_moves_the_deadline_a_pause_moved`, `test_every_way_a_paper_ends_closes_it_once_and_grades_it_once`.
  - Demo: `handlers/candidate-paper.test.ts` "hands the paper in when the hour is over and keeps no later answer", "is closed by the server when the hour is over, although the candidate's page never asks again".
- [ ] A15. No minus marks. Multiple correct questions give part marks, and wrong ticks cancel right ones.
  - Product: `test_an_incorrect_selection_cancels_a_correct_one`, `test_a_partial_selection_earns_partial_credit`, `test_selecting_every_option_scores_zero`, `test_partial_credit_is_never_outside_the_unit_interval`, `test_the_candidate_submits_once_and_the_choices_are_scored`.
  - Demo: `content/papers/papers.test.ts` "takes wrong ticks off right ones and gives nothing for ticking everything".
- [ ] A16. Each coding question counts as 5 multiple choice questions.
  - Product: `test_a_skill_is_the_weighted_mean_of_its_points`, `test_the_coding_points_and_bands_are_the_agreed_ones`.
  - Demo: `content/papers/papers.test.ts` "counts a coding question as five multiple choice questions".
- [ ] A17. A second AI call answers each question without the answer key. A disagreement means the question is rewritten.
  - Product: `test_the_checker_is_never_sent_the_key`, `test_the_second_reader_is_sent_no_resume_no_job_and_no_key`, `test_a_question_the_checker_answers_differently_is_rewritten`, `test_a_reading_that_differs_from_the_key_is_not_a_confirmation`, `test_a_coding_example_the_reader_works_out_differently_is_refused`.
  - Demo: nothing to show: its papers are written in advance.
  - **Open:** how often the real models disagree has not been measured.
- [ ] A18. Question bank: shared inside one company for similar jobs at the same level. About 10 conceptual and 5 case questions come from it once it has filled (about 7 and 7 on a 10 and 20 paper).
  - Product: `test_the_bank_is_asked_for_the_owner_s_share_and_never_for_a_personal_one`, `test_the_second_candidate_shares_the_bank_and_gets_their_own_situations`, `test_the_bank_is_shared_only_inside_one_company_level_and_family`, `test_row_level_security_keeps_a_bank_inside_its_company`.
  - Demo: nothing to show: no screen names the bank.
- [ ] A19. Personal questions never enter the bank. A bank question retires after a set number of uses, or when nearly everybody gets it right or wrong.
  - Product: `test_a_personal_or_coding_question_is_refused_by_the_bank`, `test_the_last_use_of_an_item_goes_to_one_paper`, `test_an_item_that_tells_nobody_apart_is_retired`, `test_a_retired_item_is_never_served`.
  - Demo: nothing to show, as in A18.
- [ ] A20. A candidate never meets the same question twice.
  - Product: `test_one_person_never_meets_a_question_twice`, `test_two_papers_of_one_person_written_together_take_different_items`. Held inside one company; papers at two companies are not compared.
  - Demo: `content/papers/`.
  - **Open:** in the demo one person can meet the same question on the papers of two of their jobs: John 13, Devika 12, Riya 7, Isha 3, Neha 3. No demo test forbids it.
- [ ] A21. Typed interview answers, voice answers and AI follow-ups are removed. A candidate already midway finishes the old assessment; everybody else gets the new paper.
  - Product: `test_the_earlier_routes_can_no_longer_begin_an_assessment`, `test_a_started_conversation_stays_on_the_earlier_routes`, `test_an_older_invitation_nobody_started_becomes_a_paper`, `test_an_assessment_begun_before_the_paper_is_finished_and_graded`.
  - Demo: `handlers/candidate-paper.test.ts` "offers no earlier conversation to finish".
- [ ] A22. Each level sits a different kind of paper (founder, 2026-12-23). Entry Level and Junior are tested mostly on the technical thinking of their own department. Managerial, Leadership and CXO are tested mostly on strategic thinking.
  - Product: `test_every_level_gets_its_exact_paper` (each section carries its level's focus).
  - Demo: `content/papers/papers.test.ts` "ask a department's own questions, with the four levels behind every case".
  - **Open:** that the real model follows the focus, as in A7.
- [ ] A23. The paper is built to the standard of the established assessment publishers the founder named (Hogan, Korn Ferry, Gallup, Aon): a blueprint from job analysis, the same skills and weight for everybody on a job, situational judgement with graded options, checks on every answer key, and question statistics that retire weak questions. This is a design goal. No comparison is published, because none has been measured.
  - Product: `test_the_plan_is_the_same_for_every_candidate_on_a_job`, `test_no_id_order_place_or_length_finds_the_right_option_better_than_guessing`, `test_an_item_that_tells_nobody_apart_is_retired`.
  - Demo: `content/papers/papers.test.ts` "do not give the answer away by its place or its length".
  - Website: `website-copy.test.tsx` "names no assessment publisher, because nothing was compared with one", on every page.
  - **Open:** the standard itself is not measured.

## B. Evaluation readiness

- [ ] B1. Creating a job, publishing it, applying and seeing applicants never wait for leadership or hiring inputs.
  - Product: `test_publishing_never_waits_and_the_run_starts_with_the_last_input`, `test_applicants_are_visible_on_a_job_that_is_not_ready`, `test_a_job_is_created_published_and_applied_to_with_inputs_missing`.
  - Demo: `demo-sim/hiring.test.ts` "needs a description and saved skills, and nothing from a leader"; `handlers/evaluation-readiness.test.ts` "creates, publishes and takes an application while the inputs are missing".
- [ ] B2. Run AI Matching is refused by the server until company, leadership, hiring team, permission, JD and Skills inputs are complete.
  - Product: `test_a_new_job_lists_everything_it_lacks_and_the_run_is_refused`, `test_each_missing_input_stops_the_run_by_name`, `test_unlocked_settings_stop_the_run`, `test_a_leader_who_only_drafted_still_owes_the_input`, `test_a_hiring_manager_who_may_not_set_the_evaluation_does_not_count`.
  - Demo: `handlers/evaluation-readiness.test.ts` "lets an administrator complete what is missing, until matching runs", "asks for the approved framework where the company's policy does", "does not count a Hiring Manager who may not set the evaluation".
- [ ] B3. A checklist names each missing input, who owes it and a link to complete it. It is checked again on every click and shows when it was last checked.
  - Product: `ai-matching.test.tsx` "names what is missing, who owes it and where, and says why Run is not available", "checks again when asked and when an input on the page was saved", "shows the checklist the server refused with, and no failed run"; `test_the_job_says_when_an_invited_candidate_waits_for_a_run`.
  - Demo: the same screen; `handlers/evaluation-readiness.test.ts` "says when an invited candidate waits for a run, and the run takes them in".
- [ ] B4. When nobody holds a role, the company administrator completes that input, and the record shows who wrote it.
  - Product: `test_an_administrator_completes_an_empty_leaders_seat_and_the_record_says_so`, `test_an_administrator_locks_the_settings_of_a_job_with_no_hiring_manager`; `ai-matching.test.tsx` "says who completed an input on whose behalf".
  - Demo: `handlers/evaluation-readiness.test.ts` "keeps the empty role's form for administrators".
- [ ] B5. A successful run freezes one immutable, versioned snapshot. Questions, assessment, grading and report all use it.
  - Product: `test_a_complete_job_runs_once_and_freezes_one_cycle`, `test_the_database_refuses_to_rewrite_a_cycle`, `test_paper_grade_and_report_stay_in_the_cycle_the_person_was_matched_in`, `test_nobody_is_invited_before_a_matching_run_has_taken_them_in`, `test_an_application_no_run_has_matched_waits_for_the_company`.
  - Demo: `handlers/evaluation-readiness.test.ts` "has a job that is ready, with the cycle its last run froze", "keeps every cycle, and an earlier result on the inputs of its own" (the match and the report), "names everybody it did not invite, as the server does".
  - **Open:** in the demo the paper is chosen by the title and level the job has when the candidate opens it, not by those the cycle kept (`handlers/candidate-paper.ts`, `paperFor`). Once the assessment has started it stays.
- [ ] B6. Later changes never alter a snapshot. The job says its inputs changed and a new cycle can be started; old results stay with their own snapshot.
  - Product: `test_a_later_edit_never_touches_the_cycle_and_a_person_starts_the_next`, `test_a_later_cycle_never_changes_a_paper_already_written`, `test_a_later_cycle_does_not_throw_a_written_paper_away`.
  - Demo: `handlers/evaluation-readiness.test.ts` "names what changed after a run, and starts a new cycle only when asked", "keeps every cycle, and an earlier result on the inputs of its own".
- [ ] B7. Two people pressing Run at the same moment create one run.
  - Product: `test_two_people_pressing_run_at_once_start_one_run`.
  - Demo: nothing to show: one browser, one person.
- [ ] B8. Existing jobs, assessments and reports keep working.
  - Product: `test_evaluation_cycles_migration.py`, `test_a_person_no_cycle_holds_is_read_on_the_job_and_the_report_says_so`, `test_the_live_rows_stand_in_only_for_what_a_cycle_did_not_record`, `test_vhint_earlier_reports.py`.
  - Demo: nothing to show.
  - **Open:** not yet seen on production data.

## C. Candidate projects

- [ ] C1. Several projects per candidate, by public GitHub link or ZIP, for every kind of job.
  - Product: `test_add_list_and_delete_a_project`, `test_the_project_ceiling_is_enforced`, `test_no_project_code_asks_what_kind_of_job_it_is`, `test_only_a_zip_may_be_uploaded`.
  - Demo: `project-reading.test.ts` "reads a public repository at one commit and shows both sides what was found", "reads what a ZIP really holds, lists what it did not read, and forgets the file", "says why nothing could be read".
- [ ] C2. Private repositories: the candidate is told to upload a ZIP. A GitHub App is needed later and only the owner can create it.
  - Product: `test_a_private_or_missing_repository_is_told_to_upload_a_zip`.
  - Demo: `project-reading.test.ts` "calls a repository private when GitHub does, whatever its name".
  - **Open:** the GitHub App waits for the owner.
- [ ] C3. Real files are read, not only the README, with parsers for software and for other fields. An unsupported file is said to be unsupported.
  - Product: `test_every_format_has_a_reader_or_a_reason`, `test_every_readable_format_reads_a_real_file`, `test_software_is_read_as_code_with_its_place`, `test_finance_is_read_as_sheets_columns_and_formulas`, `test_mechanical_and_civil_design_give_names_and_say_metadata_only`, `test_a_file_that_is_not_read_says_why`.
  - Demo: `project-files.test.ts` "reads %s as the product does", held to what the backend's own readers find (`test_the_demo_holds_the_tables_of_the_readers`, `test_the_golden_files_hold_what_the_readers_find`).
  - **Open:** the demo lists a PDF inside a project as not read, see G1.
- [ ] C4. A durable record per project: commit or checksum, structure, technologies, evidence with file paths, contribution evidence kept apart, coverage and limits.
  - Product: `test_the_record_says_exactly_what_was_read_and_the_deletion_is_audited`, `test_a_repository_is_read_in_one_download_at_one_commit`, `test_the_history_is_compared_and_other_people_are_not_kept`, `test_every_unit_carries_provenance`.
  - Demo: `project-files.test.ts` "makes the product's record of them"; `project-reading.test.ts` "says what the history shows, for a shared repository and for a copy".
- [ ] C5. The temporary copy is deleted only after the record is saved and read back.
  - Product: `test_happy_path_persists_evidence_then_deletes_the_original`, `test_a_record_that_does_not_read_back_keeps_the_original`, `test_a_failed_deletion_is_recorded_and_retryable`.
  - Demo: `project-reading.test.ts` "reads what a ZIP really holds, lists what it did not read, and forgets the file". The file never leaves the visitor's browser.
- [ ] C6. The candidate sees each project's state, the reason for a failure, and can retry or remove it.
  - Product: `test_a_failed_project_is_retried_and_a_read_one_shows_what_was_understood`; `projects-section.test.tsx` "offers a retry only for retryable states", "shows what was understood, where it was found, and what was not read".
  - Demo: `project-reading.test.ts` "reads a failed project when it is retried, and lets any project be removed", "tries again when GitHub does not answer, says so, and reads it on Retry".
- [ ] C7. An optional prompt before the assessment: Add Projects or Continue Without Projects.
  - Product: the assessment `page.test.tsx` "offers the project choice once after the consent, before the paper is asked for", "does not ask a candidate who has a project".
  - Demo: the same page.
- [ ] C8. The assessment waits until every submitted project is read. No project never blocks and never lowers a grade.
  - Product: `test_every_job_waits_for_the_projects_and_then_prepares`, `test_a_project_read_while_the_paper_is_written_is_not_lost`, `test_a_reader_that_always_dies_ends_the_project_and_the_assessment_can_start`, `test_a_project_is_recorded_beside_the_answers_and_moves_no_grade`.
  - Demo: `handlers/candidate-paper.test.ts` "waits for a failed project until it is retried and read, then writes the paper".
- [ ] C9. Project evidence is used in AI matching, questions, grading and the report. In grading and the report it explains a grade and never lowers one.
  - Product: `test_matching_reads_the_projects_and_keeps_them_apart`, `test_grading_and_the_report_get_one_list`, `test_a_project_explains_the_report_and_never_moves_a_grade`; for the questions `test_a_paper_knows_only_the_projects_read_before_its_run_read_them`, `test_a_retry_after_a_project_was_read_writes_the_personal_parts_again`.
  - Demo: `project-reading.test.ts` "names the finding, its file and the history, and nothing for a skill it does not show", "lifts nothing when the history names only others, and still shows the finding" (matching); `demo-sim/report-agreement.test.ts` "stand beside a skill they show, and change no grade and no other word" (report).
  - **Open:** the demo's questions do not use a project, as in A10.

## D. V-HINT Analysis report

- [ ] D1. Sections in the owner's order: header, candidate, job brief, Overall Analysis, Job-based Requirements, Functional Alignment, Business Match, Performance Outcomes, Joining Prediction, Stay Prediction, Proctoring, Background Verification, transcript.
  - Product: `test_the_sections_follow_the_order_of_the_report`; `report.test.tsx` "keeps the owner's order, with the questions and answers last".
  - Demo: `pdf/vhint.test.ts` "holds the whole report in the server's order, under the server's file name".
- [ ] D2. No candidate photograph.
  - Product: `report.test.tsx` "keeps the owner's order, with the questions and answers last" (the screen holds no picture).
  - PDF: `test_every_section_has_its_radar_and_no_page_has_a_photograph`.
  - Demo: the same screen; `pdf/vhint.test.ts` "draws a radar for the whole and for each parameter, and holds no picture".
- [ ] D3. Highly Matching, Matching, Partly Matching or Not Matching on every section, every sub-section and every single skill. A Must-have skill that could not be assessed limits Job-based Requirements, and the overall grade, to Matching.
  - Product: `test_job_requirements_have_every_skill_and_miti_arithmetic`, `test_an_unassessed_must_have_holds_the_grade_at_matching`, `test_a_must_have_not_shown_caps_the_parameter_and_the_overall_and_says_so`, `test_one_skill_has_one_grade_wherever_it_is_named`; `report.test.tsx` "grades every section, every part and every single skill in a word".
  - Demo: `demo-sim/paper-report.test.ts` "leaves a skill that no question was about without a grade, and holds the overall at Matching for a must-have".
- [ ] D4. Words and charts only. No index, count or percentage.
  - Product: `test_every_word_of_the_report_is_in_the_file`, `test_the_position_of_a_question_is_the_only_number_in_the_contract`, `test_a_paper_becomes_a_complete_report`; `report.test.tsx` "puts no number, percentage or index beside a grade".
  - Demo: `handlers/vhint-routes.test.ts` "serves the 4.0 report with its decision, and no number beside a grade".
- [ ] D5. Radar chart and coverage view for the overall section and each parameter.
  - Product: `report.test.tsx` "gives each radar its words as a text alternative, and lists them beside it"; `test_a_part_nobody_asked_about_is_never_strong_evidence` (coverage).
  - PDF: `test_every_section_has_its_radar_and_no_page_has_a_photograph`. A chart of one or two lines is drawn as bars, not as a radar.
  - Demo: the same screen; `pdf/vhint.test.ts` "draws a radar for the whole and for each parameter, and holds no picture".
- [ ] D6. Each parameter: evidence with its source, what aligns, what is partial, gaps, remarks of at least 75 words, and 3 to 5 probing questions.
  - Product: `test_a_paper_becomes_a_complete_report`, `test_an_evidence_line_says_where_it_comes_from_in_words`.
  - Demo: `demo-sim/paper-report.test.ts` "grades every part in the four words and says enough".
- [ ] D7. The analysis is written in words about strengths and weaknesses. It never cites a question number or an option letter.
  - Product: `test_the_prose_rules_refuse`, `test_a_draft_that_breaks_a_rule_is_sent_back_and_never_written`.
  - Demo: `demo-sim/paper-report.test.ts` "grades every part in the four words and says enough".
  - **Open:** how the real model writes, as in A7.
- [ ] D8. Joining and Stay: a word grade, signals, reasons, limits and probes.
  - Product: `test_locked_settings_add_the_outcomes_and_the_two_readings`, `test_pay_is_a_signal_and_is_never_in_the_request`, `test_a_reading_without_answers_is_not_assessed_and_says_why`.
  - Demo: `handlers/vhint-routes.test.ts` "carries the locked settings into the report, one line for each outcome".
- [ ] D9. The report is released only after the proctoring report exists and is included in it. A missing one is repaired by the system, never shown as an empty section.
  - Product: `test_the_later_of_the_two_reports_orders_it`, `test_the_first_failed_analysis_is_ordered_once_more_the_same_day`, `test_the_nightly_sweep_repairs_a_missing_analysis_and_stops`, `test_the_state_says_what_the_report_waits_for`, `test_a_report_nothing_orders_any_more_says_what_the_company_can_do`, `test_a_row_offers_the_report_exactly_when_the_route_opens_it`.
  - Demo: `handlers/vhint-routes.test.ts` "says where a report stands before it can be read", "shows each state of a report that cannot be read yet, the same in the table and on its page".
- [ ] D10. A proctoring concern is shown clearly and never locks the report or the PDF.
  - Product: `test_a_flagged_session_still_opens_and_downloads`, `test_a_concern_is_shown_with_its_moment`, `test_a_noted_session_is_not_said_to_hold_nothing`; `report-screen.test.tsx` "offers the download for a flagged session and before the access answer arrives".
  - Demo: `demo-sim/paper-report.test.ts` "reports what the monitoring saw, and does not let it move a grade"; `demo-backend/proctoring.test.ts` "never sums up a blocked attempt as no issues".
- [ ] D11. Background Verification: one row per employer, and exactly Education, Address and Identity proof as third-party columns. Nothing says Verified without a real record.
  - Product: `test_every_previous_employer_is_a_row_and_only_a_confirmed_answer_verifies`, `test_a_reply_nobody_confirmed_verifies_nothing`, `test_the_background_table_prints_every_column`; `report.test.tsx` "shows a flagged session clearly, and one background row for each employer".
  - Demo: `demo-sim/hiring.test.ts` "shows the previous employer's answer, which can be given once".
- [ ] D12. The last section lists every question, what the candidate answered, and whether it was right or wrong. Case studies show how strong the choice was.
  - Product: `test_thirty_questions_grade_every_part_and_are_all_listed`, `test_code_the_review_could_not_rely_on_asks_for_a_reader_and_moves_no_result`; `report.test.tsx` "lists every question with the answer given and how it went, a case told once".
  - Demo: `pdf/vhint.test.ts` "prints every question with its answer and result"; `demo-sim/paper-report.test.ts` "prints the review of the code, and gives no grade to code of which nothing can be said".
- [ ] D13. One button, Download V-HINT Report (PDF), in the product and the demo, for the whole report, available as soon as the report is ready.
  - Product: `test_the_file_opens_as_soon_as_the_report_is_ready`, `test_the_second_file_the_older_route_and_the_waiting_day_are_gone`; `report-screen.test.tsx` "shows the report with one download that saves the server's file".
  - Demo: `pdf/vhint.test.ts` "draws every sample report".
- [ ] D14. Every PDF page repeats the candidate, position, Vivekium / Varpitech Private Limited and V-HINT Analysis Report. No clipped table.
  - Product: `test_every_page_repeats_the_header_and_its_number`, `test_no_transcript_item_and_no_employer_row_is_split`, `test_long_names_and_unbroken_strings_stay_on_the_page`.
  - Demo: `pdf/vhint.test.ts` "carries a row, an answer and code longer than a page onto the next ones".
- [ ] D15. Agreeing to share the report and video is part of the consent needed to start. Earlier refusals and withdrawals are respected.
  - Product: `test_the_start_needs_the_consent_that_covers_sharing_the_report_and_video`, `test_a_withdrawn_consent_is_not_read_as_consent`, `test_a_refusal_closes_the_report_on_every_path`, `test_a_refusal_of_the_earlier_download_text_leaves_the_report_to_read`, `test_one_consent_decides_every_way_to_the_video`.
  - Demo: `handlers/candidate-paper.test.ts` "needs the consent, then prepares the paper, then a monitored session"; `pdf/vhint.test.ts` "refuses, with the reason, a candidate who said no and a person without the permission".
- [ ] D16. Older reports open in the new layout with their recorded findings. Nothing is graded again; what was never collected says Not assessed.
  - Product: `test_vhint_earlier_reports.py`, `test_an_assessment_from_before_the_analysis_opens_in_the_same_shape`, `test_a_version_three_analysis_opens_and_downloads`; `report.test.tsx` "opens an older report in the same layout and says so".
  - Demo: Suraj Example on Operations Planner; `demo-sim/earlier-report.test.ts`.

## E. Login and administration site

- [x] E1. The login page offers two choices only: Company and Candidate.
- [x] E2. The provider, Vivekium staff and Business Development portals live only on admin.vivekium.com, with their own sign-in.
- [x] E3. app.vivekium.com and vivekium.com do not serve those portals.
- [x] E4. Nothing public links to or names the administration site, and search engines are told not to index it.

## F. Candidates page

- [x] F1. No broken words, overlapping buttons or spilling text at any width. The table scrolls sideways and the candidate stays in view.
- [ ] F2. Resume, report, evidence and action buttons are aligned, readable and easy to find.
  - Product: `candidate-ranking-table.test.tsx` "keeps an action that is not available yet in its place, with the server's reason", "holds the rest in the menu and leaves out what the reader may not open", "shows each candidate as a card with the same actions, and no table".
  - Demo: the same table; `scripts/candidates-layout.mjs` measures it in a real browser. Run by hand; no run is recorded.
  - **Open:** how it looks needs a live look, not a test.
- [x] F3. A Video button in every row: play it, download it, and see its state while it is being prepared.
- [x] F4. The viewing copy goes when the session ends. The video can be opened again from the table. No 90 day message.
- [x] F5. PDF download is reachable from the table.

## G. Demo

- [ ] G1. No screen or button in the demo says it is not simulated. That message is removed from the code.
  - Product: `coverage.test.ts` "answers every API call the product makes"; `scripts/demo-walk.mjs` looks for the old message.
  - Demo: `demo-scope.test.tsx` "never tells a visitor that something is not simulated" reads the whole demo source; `security-codes.test.ts` (the emailed codes that took the place of the notices).
  - **Open:** one sentence is left, and the sweep makes an exception for it: a PDF inside a project says it is not read in the demo (`project-files.ts`). The projects lane has the change (`8bd59aee`), not joined yet.
- [ ] G2. Everything on this page works in the demo, including the new paper, readiness, projects, video, report and PDF, and looks and behaves the same as the product.
  - Demo: the demo proofs above; `resume-reading.test.ts` (an uploaded PDF or Word resume is read and fills the profile); `workspace.test.ts` and `handlers/candidate-paper.test.ts` (reports are used as the server uses them).
  - **Open:** every line above with something open for the demo.
- [x] G4. The demo holds the company workspace and the candidate workspace only. No provider, staff or Business Development page, person, text or route, and no mention of the administration site.
- [ ] G3. An automated walk opens every page and presses every control for every demo person, and fails on any unanswered call.
  - Demo: `scripts/demo-walk.mjs` (`npm run qa:demo`) opens every page it finds, for every person, presses every control, and takes three whole papers from the invitation to the PDF. It exits with an error on a fault. CI runs it in eight parts (job `demo-walk`).
  - **Open:** no full run is recorded.

## H. Finishing

- [ ] H1. Replaced code is deleted, with sweep tests. Replaced documents move to `docs/history/`.
  - Product: `test_nothing_names_the_sandbox`, `test_old_question_writer_removed.py`, `test_the_replaced_reader_is_gone`, `test_the_retired_report_parts_are_gone`, `test_there_is_no_mode_route`. The four records of 2026-12-23 in [docs/history](../history/README.md).
  - **Open:** the old conversation engine stays until the last assessment begun on it is finished (W-91).
- [ ] H2. Full backend, frontend and end to end suites pass.
  - **Open:** no full run on the release branch is recorded.
- [ ] H3. Merged, released and checked on vivekium.com, app, admin and demo, with a record in `docs/verification/`.
  - **Open:** sections E and F are released ([record](../verification/STAFF_HOST_AND_CANDIDATES_RELEASE_2026-12-23.md)); the rest is not.
- [ ] H4. Register, specifications and this checklist match what is live.
  - **Open:** follows the release.
