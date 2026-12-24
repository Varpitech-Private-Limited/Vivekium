# Assessment question formats

**Status:** current, released 2026-12-24 (register W-89, W-90). **Reviewed:** 2026-12-23 against `services/assessment_paper/` and `services/assessment_formats/types.py`. How many of each kind a paper has, and how it is written and sat: [ASSESSMENT_FLOW.md](ASSESSMENT_FLOW.md). The formats this replaces: [record](../history/removal-conversation-assessment-2026-12-23.md).

## The kinds

| Kind | What the candidate does | Points, internal, 0 to 1 |
|---|---|---|
| Conceptual, one correct answer | Picks one of four options | 1 or 0 |
| Conceptual, several correct answers | Picks every correct option; the question says there are several | `(correct chosen - incorrect chosen) / correct`, never below 0 |
| Case study | Reads a situation and picks the best of four actions | strongest 1, acceptable 0.7, weak 0.3, harmful 0 |
| Coding | Writes code ([CODING_ASSESSMENT.md](CODING_ASSESSMENT.md)) | the reviewer's band: strong 1, workable 0.7, weak 0.3 |

- There are no minus marks. A blank earns 0. A coding question weighs five and every other question one.
- A paper has five questions with several correct answers at Entry Level and Junior, and four above.
- A case is one question or a linked set of up to four. A linked set shares one situation, answered part by part.
- No fill in the blank, typed answer, spoken answer or follow-up is written for a new assessment.

## Data

`candidate_questions` holds one row per question: the kind, the payload with its answer key and explanation (`payload_json`), the skill, the section and position, the case, the weight and the bank item it came from. `assessment_cases` holds the shared situations. `assessment_answers` holds the choice, whether it is still open or final, and the points (`auto_score`) or the code review (`ai_evaluation_json`).

## What the candidate can see

`services/assessment_formats/types.candidate_view` is the only function that turns a stored payload into what a candidate sees. It is an allowlist per kind: options without the correct ones, a case without the quality of each action, a coding question without its expected approach. A field added to a payload stays hidden until it is named there. Options are stored in the order they are shown, dealt so that the right one favours no place.

## What the employer can see

The last section of the V-HINT Analysis lists every question, the options, the answer given, the correct answer, the result in words and the explanation. No number crosses the boundary.

## The editor

The paper screens are `frontend/components/assessment/paper-*.tsx`. The code editor is Monaco, self-hosted, with every suggestion off. Copy, cut, paste and drop are refused in every answer field. Each attempt is reported once with its kind and brings one warning, for the first three; attempts that reach the server together bring one between them.

## Older rows

`evidence_based`, `short_answer` and `fill_blank` questions exist on assessments started before the release. They can be answered to the end and read ([ASSESSMENT_FLOW.md](ASSESSMENT_FLOW.md) section 9).
