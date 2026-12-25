# Evaluation: labelling, the eval script and the release gate

**Status:** current for the offline tools; the live runs are wired by the lead and have no evidence yet (nothing under `docs/verification/EVAL_*.md`). Accuracy is **unmeasured**: no human label exists.

## The sets

| Set | Version | Cases | What it is |
|---|---|---|---|
| reasoning | 2026.Q3.2 | 0 | Human set, empty until a person labels real evidence packs |
| decision | 2026.Q3.2 | 0 | Human set, empty |
| reasoning | 2026.Q4.1 | 200 | Generated answer-grading cases: question, rubric (four bands, 3 to 5 criteria), answer |
| screening | 2026.Q4.1 | 150 | Generated resume and job pairs |
| decision | 2026.Q4.1 | 60 | Generated applications (resume, answer words, join and stay words) |

The 2026.Q4.1 sets come from `backend/app/evaluation/synthetic.py` (seeded templates, no model call). Every case is `provenance: synthetic`, `source: synthetic`, `human_verified: false` and has no expected label. `synthetic_target` is the generator's intent and is never read as truth. Regenerate with `python -m app.evaluation.synthetic`; `--check` fails when the committed files differ.

Strata: level (four job grades), bucket, typed or spoken, length band (answers); level, job family, full or truncated resume (pairs).
