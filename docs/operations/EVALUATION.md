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

## Reading the gate

`python -m app.scripts.eval_gate --fake` (offline, the fake grader) or `--run <run file> [--baseline <run file>]` prints one line per check and then `RELEASABLE` or `BLOCKED` (exit 0 or 1).

| Check | Fails when |
|---|---|
| attack_suite | The suite (`app.evaluation.attacks`, lane L2) is absent ("attack suite not present"), exposes no `run_suite()` or `run_all()`, or an attack got through |
| schema_validity | Fewer than 98% of replies are the reply shape (`grading.py`) |
| grounding | Fewer than 95% of quotes for met criteria appear in the candidate's words |
| self_agreement | Run-to-run agreement below 0.90 (needs `--repeats` 2 or more; one run is `unavailable` and blocks) |
| accuracy | Only once labels exist: weighted kappa against the labels fell by more than the noise (the wider of the bootstrap half-width and the labeller's own re-ask disagreement) |

Until a person labels cases the accuracy line reads `accuracy is unmeasured: no human labels` and is not enforced; every other `unavailable` blocks. A green `--fake` run proves the gate, not the grades.

## Running `scripts/eval.sh`

| Command | Does |
|---|---|
| `./scripts/eval.sh` | Offline: the generated sets load and are reproducible, the metric and gate tests pass, the gate runs with the fake grader. No key, no network, no database |
| `./scripts/eval.sh --live [--cap USD] [--tier T] [--limit N] [--repeats N]` | Also grades cases with the wired grader, stopping itself before the next call would cross the cap (`EVAL_LIVE_USD_CAP`, default 10) |

Live mode needs `EVAL_LIVE_GRADER` (`module:factory`, `factory(tier)` returns a grader; the lead wires the product router) and `EVAL_LIVE_PRICES` (`module:attr`, USD per million tokens per tier, from the model registry). Without them it prints `live evaluation refused: ...` and makes no call. A live run writes a run file and appends to `docs/verification/EVAL_<date>.md`; neither holds any text a model wrote. Cost is token counts times the passed prices.

The offline gate is BLOCKED until lane L2's attack suite lands (`attack suite not present`).

## Comparing tiers

`python -m app.scripts.eval_live --compare luna,terra,sol --grader ... --prices ...` grades the same cases on each tier (`app/evaluation/compare_tiers.py`) under one cap and writes a markdown report and its JSON twin beside the evidence: run-to-run agreement, schema validity, grounding, cost (token counts times the passed prices) and p50 and p95 latency per tier. With human labels it adds weighted kappa and agreement against them; without, every quality figure is marked "indicative only until human labels exist".

## Prompt optimisation (GEPA)

`backend/app/evaluation/gepa.py` evolves the answer scoring, rubric writing or Yukti prompt by reflection with a Pareto front over cases, choosing on a held-out split. Model calls are injected (offline, Astra `prompt_optimisation`, wired by the lead); `python -m app.evaluation.gepa --dry-run --target answer_scoring` runs it with a fake. A child that changes a `$placeholder` or carries an em dash is refused.

The best candidate is saved under `backend/app/evaluation/prompt_candidates/<prompt>/v<N>-<id>.txt` in the registry format with a manifest; nothing is written to `app/prompts/`. Activation: `never` when optimised on labels a model made, `blocked_by_gate` when the release gate failed, `eligible_for_review` only with human labels and a passing gate. A person copies an eligible candidate in by hand.

## Daily AI health report

`python -m app.scripts.ai_health_report [--hours 24] [--json] [--threshold refusal_rate=0.02]` reads, read-only and across tenants (`app/scripts/platform_read.py`, logged as `platform_read script=... why=...`), the per-call trace rows (`agent_type = 'model_call'`), the interview answers' stored words and the engine's message labels. It prints not-assessed rate, schema failures, validator retries, truncation, refusals, unavailable calls, budget deferrals, the grade-word distribution, repeat disagreement (`ai_evaluation_json.grading.spread`, written when criterion rubrics are on; unavailable when no answer carries it), injection flags, cost per candidate and cost per task. Each threshold breach prints and logs `ai.health metric=<name> value=<value> threshold=<threshold>`; an unavailable metric never breaches. The nightly task `pickready.report_ai_health` (`workers/schedule.py` and `infra/modules/schedules`, on, since it reads the database only) runs it over the last 24 hours so the line reaches the worker log the alarm watches.

## Calibration tables

`python -m app.scripts.calibration_tables [--min-count 20]` tables the grade word, the "Likely to join" word and the "Likely to stay" word against the outcomes recorded later (`calibration_records`, `source = 'outcome'`; the writer is another lane's): pooled, per job family (`jobs.department`, the product has no family column) and per tenant. A cell under the minimum count reads "not enough data" with no share.

## Gap reports

`python -m app.scripts.gap_report` splits the interview answers' grade words and not-assessed rate by length band (word count computed in SQL, no answer text read) and by typed or spoken, and Yukti's not-assessed rate by full or truncated resume. Answers given since 2027-01-01 do not say how they were made and read "not told apart"; on the review sheet such a case has no typed or spoken stratum.

## The weekly review sheet

`python -m app.scripts.review_sheet export --days 7 --out week.csv` finds the window's interview answers a reviewer disagreed with (Team Review divergence) or whose grade is uncertain (not assessed, held for review, repeated grades spread), anonymises question and answer with Yukti's scrub (name, employers and colleges the parser found, emails, phones, profile links) and writes an E2 sheet plus `week.csv.cases.json`. Fill it as above, then `import --sheet week.csv --labeller <id>`: only the graded rows enter `datasets/reasoning/2026.Q4.review/` as `production_sample` cases with human labels. Each case's payload also keeps `model_band` (the settled grade word) and `grading_spread` (bands, `ai_evaluation_json.grading.spread`) for `miti.abstention`; neither is on the sheet. A refused sheet leaves the dataset unchanged.

## Shadow weights for Yukti

`backend/app/evaluation/shadow_weights.py` fits a non-negative (monotone) logistic model from Yukti's five part values to recruiter decisions and reports the shares beside the owner's S-21 weights. It never affects ranking: it imports nothing from the product and nothing reaches it (tested). Below 50 decisions, or with one kind of decision only, it reports "not enough data". Yukti stores which parts were present, not their values, so it runs on fixtures until a writer records the values.

## Recogniser word error rate

`python -m app.scripts.voice_wer --manifest samples.json` gives per-sample and pooled word error rate (word-level Levenshtein after case folding and removing punctuation) of the recogniser's transcript against a person's reference. Every sample needs `consent: true` and a `consent_ref`; one without refuses the whole run and nothing is measured. The output carries ids and numbers, never transcript text.

## Drift check

`backend/app/evaluation/drift/cases.json` holds 24 fixed synthetic answers (one per level, bucket and modality cell, written by `synthetic.py`). `python -m app.scripts.drift_check --record` grades them with the product grader (Miti's rubric judgement through the router) and stores `drift/stored_run.json`; `--check` re-grades and compares. The task `pickready.check_ai_drift` runs it weekly (Sundays 03:00 India time, `workers/schedule.py` and `infra/modules/schedules`), and does nothing until `AI_DRIFT_CHECK_ENABLED=true`. Agreement below `AI_DRIFT_AGREEMENT_THRESHOLD` (0.9), or no stored run, logs `ai.drift agreement=<value> threshold=<threshold>`. An ungraded case counts as a disagreement. No stored run exists yet: the lead records one with live keys.
