# Humalligence runbook

**Status:** current; released 2026-12-26 (PR 222, image `6763e52c`). Decisions: register rows H-01 to H-04 (approved by Saravan, developer, 2026-12-26). Every new behaviour is a setting.

What Humalligence adds: a measured grade. The engineering checks (schema, grounding, style) already existed; what was missing was any way to say whether a grade agrees with a trained person. This runbook covers how to label, evaluate, read the health report, flip each setting and roll back.

## 1. Label (the only source of truth)

No model output is ever a label. Only rows Saravan fills by hand become `source: human`, `human_verified: true`.

1. Export the first batch (60 cases covering every level, bucket and typed or spoken cell):
   `cd backend && python -m app.scripts.label_sheet export --out labels_batch1.csv`
2. Fill the `GRADE` column (and criteria marks if shown) in a spreadsheet. The sheet never shows a model grade. Cells that a spreadsheet could run as a formula carry a leading apostrophe; leave it.
3. Import: `python -m app.scripts.label_sheet import --sheet labels_batch1.csv --labeller saravan`
4. Self-consistency: a week later, `python -m app.scripts.label_sheet reask --count 20 --out reask.csv` (shuffled, blind), fill it, import it, and read the self-consistency report. That number is the noise floor the release gate uses.
5. Weekly: `python -m app.scripts.review_sheet` turns reviewer disagreements and uncertain grades into a new sheet; labelled rows are anonymised into the dataset.

Exact flags: run each script with `--help`. Detail: [EVALUATION.md](EVALUATION.md).

## 2. Evaluate

| Command | What it does | Cost |
|---|---|---|
| `./scripts/eval.sh` | Offline: dataset load, metrics self-test, release gate with fakes (attack suite, schema, grounding, self-agreement). Runs in CI. | none |
| `./scripts/eval.sh --live --cap 10` | Adds a live grader run under the USD cap and writes `docs/verification/EVAL_<date>.md`. Needs `EVAL_LIVE_GRADER` and `EVAL_LIVE_PRICES`. | up to the cap |
| `python -m app.scripts.live_model_smoke --confirm --cap-usd 1` | Proves the vendor accepts every strict schema and reasoning effort. Synthetic prompts. | about USD 0.002 |
| `python -m app.evaluation.attacks.runner --confirm --cap 3` | Attack success rate per prompt builder, one line per builder; a stuck call or builder is reported as timed out (`--call-timeout`, `--builder-limit`). Last run: [HUMALLIGENCE_ATTACKS_2026-12-26.md](../verification/HUMALLIGENCE_ATTACKS_2026-12-26.md). | capped; about USD 0.21 a run |
| `python -m app.scripts.yukti_invariance` | Verdict flips when names, gendered terms, college, employer change. An invalid reading is not measured; exit 1 on a flip, an invalid reading or a cap stop. | capped |
| `python -m app.scripts.compare_rerankers` / `compare_embeddings` | rerank-3 versus rerank-2.5 versus lexical; voyage-4 versus voyage-4-large and voyage-context-4, on the retrieval golden set. | small |
| `eval_live --compare` | Luna, Terra and Sol on the same cases; indicative only until human labels exist. | capped |

Until human labels exist the gate prints "accuracy is unmeasured: no human labels". That line is the truth, not a failure to fix.

## 3. Read the health report

`cd backend && python -m app.scripts.ai_health_report` reads `agent_execution_traces` (one row per model call when `AI_CALL_TRACES` is on) plus the grade tables, and prints: not-assessed rate, schema and validator failures, truncation, refusals, grade-word distribution, repeat disagreement, injection flags, cost per candidate and per task. The nightly task `pickready.report_ai_health` (02:00 India time, read only, no model key) runs the same report over the last 24 hours and logs `ai.health metric=... value=... threshold=...` for each breached threshold; that worker log line is what the CloudWatch alarm watches ([ALARM_RUNBOOK.md](ALARM_RUNBOOK.md)). Running the command by hand prints the same lines but does not reach that log. The weekly drift check logs `ai.drift agreement=...`; record its reference run first with `python -m app.scripts.drift_check --record`.

## 4. Settings: what each does, how to flip, how to roll back

Every row is an environment setting in `backend/app/core/config.py` and `.env.example`. Flip one at a time, watch the health report and alarms for a day, then the next. Roll back by setting it back and redeploying (or `rollback.yml`); no setting below needs a migration to roll back.

| Setting | Default on branch | What on means | Before turning on |
|---|---|---|---|
| `LLM_STRICT_JSON_SCHEMA` | see `.env.example` | JSON calls send a strict `json_schema` | Live smoke passed 2026-12-26 |
| `LLM_REASONING_EFFORT` | see `.env.example` | each task sends its registry effort | Live smoke passed for Luna and Terra; Sol and Astra unverified |
| `AI_CALL_TRACES` | false | one trace row per model call, no content | Watch write latency; the budget needs it. production: on since 2026-12-26 (`infra/production/main.tf`, [record](../verification/HUMALLIGENCE_SOL_GRADING_2026-12-26.md)) |
| `AI_DAILY_BUDGET_USD_PER_COMPANY` | 20.0 | over it, background AI work waits for India midnight; a live interview turn and finished-assessment scoring continue with an alert | Needs `AI_CALL_TRACES` |
| `OPENAI_GPT_SOL` | empty | enables the Sol tier (rubric writing, third grade) | In SSM since 2026-12-26 (`/vivekium/production/OPENAI_GPT_SOL`); live smoke 36 of 36 |
| `EMBEDDING_PROVENANCE_FILTER` | false | semantic reads skip vectors of another model | Only after `scripts/reembed.py` stamps every vector |
| `RETRIEVAL_RERANK_MODEL` | rerank-3 | which cross-encoder `RETRIEVAL_RERANKER=voyage` calls | Measured live 2026-12-26: tie with rerank-2.5 (Legacy) |
| `RETRIEVAL_RERANKER` | lexical | `voyage` turns the cross-encoder on (nDCG@10 0.72 against lexical 0.47 on the synthetic golden set) | production: on since 2026-12-26 (`infra/production/main.tf`, [record](../verification/HUMALLIGENCE_SOL_GRADING_2026-12-26.md)); the production rerank key answered rerank-3 |
| `YUKTI_WHOLE_RESUME_PASSAGES` | false | long resumes read as per-skill passages from the whole text | Invariance and eval run |
| `YUKTI_REREAD` | false | borderline verdicts read twice more, majority wins | Costs up to 3x on those resumes |
| `YUKTI_NEUTRALISE_GENDERED_TERMS` | false | gendered words scrubbed before the judge | Invariance run |
| `EMBEDDING_DOCUMENT_MODEL`, `EMBEDDING_QUERY_MODEL`, `EMBEDDING_CONTEXTUALIZED` | voyage-4, voyage-4, false | alternative embeddings | Needs a full production re-embed |
| `CALIBRATION_OUTCOME_RECORDS` | false | outcome records on shortlist, interview, offer, join, reject | Consent and erasure paths are covered |
| `DURABLE_SCORING_PIPELINE` | false | checkpointed scoring; sweep re-runs go to the bulk queue | none |
| `AI_DRIFT_CHECK_ENABLED` | false | weekly drift re-grade | Record a reference run first |
| `EVAL_LIVE_USD_CAP`, `EVAL_LIVE_GRADER`, `EVAL_LIVE_PRICES` | 10, empty, empty | live evaluation wiring | none |
| Grading and interview settings | false, `GRADING_CONCURRENCY=1` | see section 5 | Live smoke of grading, then human labels |

Infrastructure: the WAF is built and off (`enable_waf=false`) because register row W-34 says "No WAF"; turning it on needs a new owner decision and `wafv2:*` on the release role. The AI alarms are not gated and are created at the next release.

## 5. Grading and interview settings

All default off in code, and off in production. `CRITERION_RUBRICS` and `GRADING_CASCADE` were on in production for part of 2026-12-26 and were switched off the same day: live, the criteria rubric writer failed its own checks three times on some interview positions (`agent_loop.degraded name=interview_rubric`), those positions were not written, an AI interview finished without asking four of a job's skills, and the release AI check failed `every_position_written` on two of three samples. Before turning it on again, a degraded criteria rubric must fall back to a reserve rather than leave a position empty, and the release AI check must pass three times in a row. `CRITERION_RUBRICS` is the master switch: with it off, the rubric writer and the grader behave exactly as before the build (rubric prompt v3, scoring v5), and every setting that needs criteria (cascade, anchors, separation check, abstention, content-aware probe, uncertain spans in the grader) does nothing. A rubric change applies to new jobs only: each job pins its rubric format (`payload_json.rubric_format`), and a job with any question written in the old format keeps it.

| Setting | What on means | Order to turn on |
|---|---|---|
| `CRITERION_RUBRICS` | rubrics of 3 to 5 observable criteria (task `rubric_writing`, Sol tier); the grader returns a band and a position, or marks criteria with verbatim quotes, and code maps them to the band | 1. After a live grading smoke and, ideally, the first human labels. Needs `OPENAI_GPT_SOL`, or rubric writing fails to not-assessed |
| `GRADING_CASCADE` | a second Terra grade on a must-have or a band edge, a third (`answer_adjudication`, Sol) on disagreement, the median wins, the spread is stored; a two-band spread on a must-have goes to human review | 2 |
| `RUBRIC_SEPARATION_CHECK` | a rubric must separate a weak and a strong sample answer by two bands, else a reserve question is used | 3 |
| `GRADING_CALIBRATION_ANCHORS` | per-band anchors from human labels in the grader prompt (empty until labels exist) | after labels |
| `GRADING_ABSTENTION` | doubtful grades go to human review; inactive until 30 human-labelled cases exist | after labels |
| `GRADING_CONCURRENCY` | skills graded in parallel up to this number (1 is today's sequential order); saves stay in contract order | any time |
| `LIVE_ANGLE_FROM_EVIDENCE` | a live work question aims at the must-have with the least evidence so far | any time |
| `CONTENT_AWARE_PROBE` | an on-topic answer of 15 or more words that misses a criterion gets the one extra turn (H-03), capped at 8 s | after `CRITERION_RUBRICS` |
| `VOICE_UNCERTAIN_SPANS` | low-confidence voice spans are marked for the grader as data; the transcript is never rewritten. Sarvam's confidence field is not verified live | after a voice check |
| `ASSIST_SIGNALS` | time to first word, its variance, paste events and similarity to a reference answer are recorded internally; they never change a grade and are shown to nobody | any time |
| `INTERVIEW_STREAM_QUESTION` | the already-checked question streams as NDJSON; the client does not request the stream yet, so nothing changes on screen | with a client change |

Removing the old path, once `CRITERION_RUBRICS` is on in production and holds: delete the setting, `assessment_answer_scoring.txt`, `interview_write_rubric.txt` and the off branches in `miti/items._judge_once` and `assessment_conversation/writer._rubric`.

## 6. Roll back the whole build

The branch adds migrations `0171_model_call_traces` (nullable columns and an index), and `0172_outcome_records` (outcome columns, `scoring_checkpoints`). The billing keys' ON DELETE RESTRICT (SEC-D11, H-06) is the next release's migration: this release ships the test purge helper it needs first. Turning every setting off restores today's behaviour without a downgrade. `0172`'s downgrade refuses while new rows exist; do not downgrade production.
