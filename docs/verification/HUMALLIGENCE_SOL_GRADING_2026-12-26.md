# Sol tier and the new grading, live check, 2026-12-26

Synthetic data only. Development keys. Run by the lead from the working tree of
`feat/humalligence`; the scripts were scratch files and are not committed.

## Vendor acceptance

`python -m app.scripts.live_model_smoke --confirm --cap-usd 1` with
`OPENAI_GPT_SOL` set: 36 of 36 calls accepted, including `rubric_writing`
(Sol, medium effort) and `answer_adjudication` (Sol, high effort). USD 0.0026.
Full table: [HUMALLIGENCE_LIVE_SMOKE_SOL_2026-12-26.md](HUMALLIGENCE_LIVE_SMOKE_SOL_2026-12-26.md).

## Old grading against new grading, same answers

One fixed question on bank reconciliation for a junior finance analyst role,
three synthetic answers written to answer it well, partly and poorly, each
graded twice on each path through the product code
(`assessment_conversation.writer.write`, then `miti.items.evaluate_skill`).

| Answer | Old: bands rubric, one grade | New: criteria rubric (Sol), cascade on |
|---|---|---|
| Strong | Highly Matching, Highly Matching | Highly Matching, Highly Matching |
| Partial | Not Matching, Not Matching | Partly Matching, Partly Matching |
| Weak | Not Matching, Not Matching | Not Matching, Not Matching |

The new path separates the three answers; the old path puts the partial and
the weak answer in the same word. Both paths gave the same word on both runs.
The cascade asked for a second grade on every answer (the skill is a
Must-have); the two grades agreed every time, so the third grade
(`answer_adjudication`) did not run here. Its acceptance is the smoke row above.

## What did not go well

- Rubric writing: in two earlier attempts the Sol rubric failed the writer's
  own check "never name a grade inside the rubric's text" on both of its
  tries, and one Sol call timed out at 41 seconds before its retry succeeded.
  In the product a write that fails takes a reserve rubric, so a candidate is
  never left without one, but the failure rate was about two writes in five
  in this small sample.
- A first test answer that did not answer the question it was asked was
  graded Not Matching on the criteria path. That is the intended reading.

## Decision

`CRITERION_RUBRICS`, `GRADING_CASCADE` and `AI_CALL_TRACES` (which the
per-company budget reads) are set to `true`, and `RETRIEVAL_RERANKER` to
`voyage`, in `infra/production/main.tf`. The production rerank key
(`/vivekium/production/VOYAGE_RERANK_2_5`) answered a `rerank-3` call with
status 200 on 2026-12-26. Code defaults stay off for local and test runs. The
Sol key was written to `/vivekium/production/OPENAI_GPT_SOL` (version 1).

Spend for this check: under USD 0.10.
