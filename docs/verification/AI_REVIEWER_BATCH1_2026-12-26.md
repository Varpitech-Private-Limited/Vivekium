# First labelling batch graded by an AI reviewer, 2026-12-26

The owner asked on 2026-12-26 that Claude grade the first labelling batch
instead of a person. These grades are an AI reviewer's, not human labels: they
were NOT imported with `label_sheet import` (which writes `source: human`,
`human_verified: true`), and the release gate still reports accuracy as
unmeasured. They are a second, independent reading, useful to see where the
product grader leans.

## How it ran

1. `python -m app.scripts.label_sheet export --set reasoning --batch 1` gave
   60 synthetic cases (question, rubric, answer; no model grade shown).
2. A fresh Claude session with no access to the repository or the grader
   graded each row against its own bands and criteria:
   [AI_REVIEWER_BATCH1_2026-12-26.csv](AI_REVIEWER_BATCH1_2026-12-26.csv)
   (GRADE, met_N and a one-line reason per row).
3. The product grader graded the same 60 live (development keys), with the
   production settings `CRITERION_RUBRICS=true` and `GRADING_CASCADE=true`,
   through `miti.items._rubric_judgement`. Spend under USD 0.30.

## Result

Same word on 41 of 60; within one grade on 60 of 60; none not assessed.

| AI reviewer (rows) against product (columns) | Not Matching | Partly Matching | Matching | Highly Matching |
|---|---|---|---|---|
| Not Matching | 30 | 0 | 0 | 0 |
| Partly Matching | 0 | 7 | 17 | 0 |
| Matching | 0 | 0 | 0 | 2 |
| Highly Matching | 0 | 0 | 0 | 4 |

Where they differ, the product grade is one word higher every time (19 of 19),
almost all on answers the reviewer read as Partly Matching and the product as
Matching. The reviewer's notes say why: those answers describe an action but
stop before an outcome, and these bands ask for an outcome for Matching.

## What it means, and what it does not

- The product grader is not erratic here: it never disagreed by two words and
  never went below the reviewer.
- It is more generous in the middle. Whether the reviewer or the product is
  right needs a person: this is the question the first human batch answers.
- No setting was changed because of this result.
