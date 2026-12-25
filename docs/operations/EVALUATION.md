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

## The metrics

`backend/app/evaluation/metrics.py`, each hand-checked in `tests/test_eval_ordinal_metrics.py`:

| Metric | Needs a human label | Meaning |
|---|---|---|
| Quadratic weighted kappa | yes | Chance-corrected agreement on the ordinal grade; a two-band miss costs four times a one-band miss |
| Exact agreement | yes | Share on the person's band |
| Adjacent agreement | yes | Share within one band |
| Top-quartile recall | yes | Of the cases the person put in the top quarter, the share the grader did too |
| Run-to-run agreement | no | The same input graded N times: mean share of the most common grade. Repeatability, not accuracy |

`human_label_report` gives each one for the whole set and per stratum, with an interval (Wilson for shares, a seeded bootstrap otherwise). With no human label every one is `unavailable` and carries no number.

## How to label (solo)

From `backend/`:

1. `python -m app.scripts.label_sheet export --set reasoning --batch 1 --out sheet.csv` writes 60 cases chosen to cover every level, bucket and typed or spoken cell (deterministic). The sheet shows the case and the rubric, never a model's grade and never `synthetic_target`.
2. Fill the `GRADE` column with one of the four grade words, and `met_1` to `met_5` with `y` or `n` where you can. Leave a row empty to skip it.
3. `python -m app.scripts.label_sheet import --set reasoning --sheet sheet.csv --labeller <your id>` writes `labels.json` beside the cases: `source: human`, `human_verified: true`, your id and the date, for the filled rows only. One bad cell refuses the whole sheet.
4. Some days later: `reask --count 20 --out reask.csv` re-exports 20 labelled cases, shuffled, with no prior label shown. Fill and import it the same way (round `reask`).
5. `consistency --set reasoning` prints your agreement with yourself (exact, adjacent, weighted kappa). That is the noise the release gate allows.
