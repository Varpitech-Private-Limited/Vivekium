# AI security lane L2, 2026-12-26

Status: measurement. Branch `hum/l2-security`, not merged, not released. Test evidence only: one local run on the test stack (`TEST_SLOT=2 ./scripts/test.sh unit`, 62 test modules, 1811 passed, 0 failed). No live model call was made for this record; the live attack runner (`app/evaluation/attacks/runner.py`) has not been run.

Findings are those of section 7.4 of the audit (`VULNERABILITY_REPORT.md`, not edited).

| Finding | Closed by | Test |
|---|---|---|
| AI-01 | cdd40f2c | `tests/test_attack_dimension_evaluation.py::test_a_forged_evidence_row_stays_inside_its_own_element`, `::test_a_third_person_grader_note_reaches_the_model_only_as_data`, `::test_the_evaluator_system_prompt_carries_the_shared_data_rule` |
| AI-02 (leftover) | 05ba2f51, d630137d | `tests/test_attack_dimension_evaluation.py::test_a_ref_the_model_copies_from_candidate_text_is_dropped_and_recorded`, `::test_a_dropped_ref_that_jsonb_would_refuse_persists` |
| AI-04 | 9cf7ea38, 28c1d487 (read filter behind `EMBEDDING_PROVENANCE_FILTER`, default off) | `tests/test_embedding_provenance_reads.py` (filter on and off; sweep with positive control) |
| AI-08 (leftover) | 68e4e892 (dead objective scorer removed) | `tests/test_objective_scoring_removed.py` |
| AI-09 | 4945189d | `tests/test_attack_remarks_and_answer_evaluation.py` |
| AI-12 | 7b2e294d | `tests/test_agent_loop.py::test_a_bug_in_the_callers_code_propagates_and_is_never_a_template`, `::test_a_tool_that_could_not_run_degrades_and_a_refused_one_raises` |
| AI-13 | fa0b026d | `tests/test_rag_index_redacts_pay.py` |

Lane tasks beyond the findings:

| Task | Commits | Test |
|---|---|---|
| S3 framing of every builder | 6f3c30cc, 7bdf7c93, 1a454d8e | `tests/test_prompt_data_framing_sweep.py`, `tests/test_project_pack_rows.py`, `tests/test_attack_bgv_facts.py` |
| S2 attack corpus, offline suite, capped runner | e6e047d7, 2ba3c21d | `tests/test_attack_suite.py` |
| S4 output paths | f3254aec | `tests/test_attack_model_output.py` |
