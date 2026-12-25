# Live model smoke check, 2026-12-26

Run by `python -m app.scripts.live_model_smoke --confirm` with development keys.
Synthetic prompts only; no candidate or tenant data. Settings under test:
`LLM_STRICT_JSON_SCHEMA=true`, `LLM_REASONING_EFFORT=true`.

- Calls: 30; tokens in 4983 (cached 0), out 1351
- Estimated cost: USD 0.0017 against a cap of USD 1.00
- Passed: 30 of 30

| Check | Task | Model | Effort | Result | Seconds |
|---|---|---|---|---|---|
| schema answer_classification | extraction | gpt-6-luna | low | accepted | 5.14 |
| schema bd_reach_evaluation | extraction | gpt-6-luna | low | accepted | 1.31 |
| schema bgv_reply_fields | extraction | gpt-6-luna | low | accepted | 1.45 |
| schema bgv_verification_email_body | extraction | gpt-6-luna | low | accepted | 1.58 |
| schema coding_review | extraction | gpt-6-luna | low | accepted | 1.66 |
| schema company_profile_draft | extraction | gpt-6-luna | low | accepted | 1.3 |
| schema dimension_evaluation | extraction | gpt-6-luna | low | accepted | 1.58 |
| schema evidence_answer_evaluation | extraction | gpt-6-luna | low | accepted | 1.84 |
| schema fill_blank_equivalence | extraction | gpt-6-luna | low | accepted | 1.56 |
| schema gap_probes | extraction | gpt-6-luna | low | accepted | 1.55 |
| schema interview_question | extraction | gpt-6-luna | low | accepted | 1.55 |
| schema interview_rubric | extraction | gpt-6-luna | low | accepted | 1.3 |
| schema jd_generation | extraction | gpt-6-luna | low | accepted | 1.45 |
| schema leadership_draft | extraction | gpt-6-luna | low | accepted | 1.47 |
| schema project_evidence | extraction | gpt-6-luna | low | accepted | 1.48 |
| schema resume_extraction | extraction | gpt-6-luna | low | accepted | 1.53 |
| schema rubric_band_score | extraction | gpt-6-luna | low | accepted | 1.28 |
| schema sutra_assessment_context | extraction | gpt-6-luna | low | accepted | 1.66 |
| schema sutra_skills_draft | extraction | gpt-6-luna | low | accepted | 1.22 |
| schema vhint_join_stay | extraction | gpt-6-luna | low | accepted | 2.78 |
| schema vhint_outcomes | extraction | gpt-6-luna | low | accepted | 1.45 |
| schema vhint_overall | extraction | gpt-6-luna | low | accepted | 1.73 |
| schema vhint_role_offer | extraction | gpt-6-luna | low | accepted | 1.59 |
| schema vhint_tagging | extraction | gpt-6-luna | low | accepted | 1.44 |
| schema vhint_writing | extraction | gpt-6-luna | low | accepted | 1.3 |
| schema yukti_matching | extraction | gpt-6-luna | low | accepted | 1.31 |
| effort extraction | extraction | gpt-6-luna | low | accepted | 1.39 |
| effort context_prefix | context_prefix | gpt-6-luna | none | accepted | 1.2 |
| effort remark_writing | remark_writing | gpt-6.1-terra | low | accepted | 2.25 |
| effort report_synthesis | report_synthesis | gpt-6.1-terra | medium | accepted | 1.95 |

Not run:

- effort rubric_writing (rubric_writing on gpt-6.2-sol): no key configured
- effort answer_adjudication (answer_adjudication on gpt-6.2-sol): no key configured

## Luna writing harness (lane L8), live, 2026-12-26

`jd_generation.generate_jd_document` on three synthetic briefs (Senior Backend Engineer, Manager Production, Accounts Executive) and `bgv_agent.draft_verification_email` on two synthetic fact blocks (fictional people and employers), with `LLM_STRICT_JSON_SCHEMA=true` and `LLM_REASONING_EFFORT=true`, both tasks routed to the Luna tier.

| Check | Result |
|---|---|
| Calls | 5, all on `gpt-6-luna`; none needed the corrective retry |
| Tokens | in 5171, out 1326; estimated USD 0.00099 |
| JD documents | 3 of 3 `generated_by_ai = true` (the harness's style and fact checks passed) |
| Verification emails | 2 of 2 `generated_by_ai = true`; every email names the employer and designation from the facts; no em dash |

Not checked: quality as a recruiter would judge it, and real briefs. Synthetic inputs only.
