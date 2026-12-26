# Live model smoke check, 2026-12-26

Run by `python -m app.scripts.live_model_smoke --confirm` with development keys.
Synthetic prompts only; no candidate or tenant data. Settings under test:
`LLM_STRICT_JSON_SCHEMA=true`, `LLM_REASONING_EFFORT=true`.

- Calls: 36; tokens in 5913 (cached 0), out 1661
- Estimated cost: USD 0.0026 against a cap of USD 1.00
- Passed: 36 of 36

| Check | Task | Model | Effort | Result | Seconds |
|---|---|---|---|---|---|
| schema answer_classification | extraction | gpt-6-luna | low | accepted | 4.19 |
| schema bd_reach_evaluation | extraction | gpt-6-luna | low | accepted | 1.47 |
| schema bgv_reply_fields | extraction | gpt-6-luna | low | accepted | 1.81 |
| schema bgv_verification_email_body | extraction | gpt-6-luna | low | accepted | 1.73 |
| schema coding_review | extraction | gpt-6-luna | low | accepted | 1.62 |
| schema company_profile_draft | extraction | gpt-6-luna | low | accepted | 1.86 |
| schema dimension_evaluation | extraction | gpt-6-luna | low | accepted | 2.06 |
| schema evidence_answer_evaluation | extraction | gpt-6-luna | low | accepted | 1.89 |
| schema gap_probes | extraction | gpt-6-luna | low | accepted | 1.64 |
| schema interview_question | extraction | gpt-6-luna | low | accepted | 1.61 |
| schema interview_rubric | extraction | gpt-6-luna | low | accepted | 2.12 |
| schema interview_rubric_criteria | extraction | gpt-6-luna | low | accepted | 2.44 |
| schema interview_rubric_samples | extraction | gpt-6-luna | low | accepted | 1.89 |
| schema jd_document_prose | extraction | gpt-6-luna | low | accepted | 1.7 |
| schema jd_generation | extraction | gpt-6-luna | low | accepted | 1.89 |
| schema leadership_draft | extraction | gpt-6-luna | low | accepted | 1.95 |
| schema project_evidence | extraction | gpt-6-luna | low | accepted | 2.03 |
| schema resume_extraction | extraction | gpt-6-luna | low | accepted | 1.83 |
| schema rubric_band_position | extraction | gpt-6-luna | low | accepted | 1.66 |
| schema rubric_band_score | extraction | gpt-6-luna | low | accepted | 1.59 |
| schema rubric_criteria_marks | extraction | gpt-6-luna | low | accepted | 1.81 |
| schema sutra_assessment_context | extraction | gpt-6-luna | low | accepted | 1.78 |
| schema sutra_skills_draft | extraction | gpt-6-luna | low | accepted | 1.62 |
| schema vhint_join_stay | extraction | gpt-6-luna | low | accepted | 2.19 |
| schema vhint_outcomes | extraction | gpt-6-luna | low | accepted | 1.74 |
| schema vhint_overall | extraction | gpt-6-luna | low | accepted | 1.86 |
| schema vhint_role_offer | extraction | gpt-6-luna | low | accepted | 2.02 |
| schema vhint_tagging | extraction | gpt-6-luna | low | accepted | 1.94 |
| schema vhint_writing | extraction | gpt-6-luna | low | accepted | 1.44 |
| schema yukti_matching | extraction | gpt-6-luna | low | accepted | 2.19 |
| effort extraction | extraction | gpt-6-luna | low | accepted | 1.77 |
| effort context_prefix | context_prefix | gpt-6-luna | none | accepted | 1.41 |
| effort remark_writing | remark_writing | gpt-6.1-terra | low | accepted | 2.34 |
| effort report_synthesis | report_synthesis | gpt-6.1-terra | medium | accepted | 2.48 |
| effort rubric_writing | rubric_writing | gpt-6.2-sol | medium | accepted | 2.59 |
| effort answer_adjudication | answer_adjudication | gpt-6.2-sol | high | accepted | 2.34 |
