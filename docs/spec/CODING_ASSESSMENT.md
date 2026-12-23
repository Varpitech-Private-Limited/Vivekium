# Coding questions

**Status:** built, release pending (register W-89, S-20). **Reviewed:** 2026-12-23 against `services/assessment_paper/coding_review.py`, `writing.py` and `services/miti/paper.py`.

## Rules

- **Two coding questions, on Entry Level and Junior papers for IT jobs only.** The two early levels of any other job, and every senior level, get none.
- **Candidate code is never run.** There is no sandbox, no Run button and no hidden test. `tests/test_candidate_code_never_executes.py` pins it.
- **Languages:** Python, JavaScript, TypeScript, Java, C#, C++ and Go. The candidate chooses.
- **Syntax.** Python is parsed by code (`ast.parse`, which does not run it). For the other languages there is no parser in the product; whether the code is well formed is the reviewer's reading.
- **The review** (`pickready.review_paper_coding`) is one model call per answer against the expected approach written with the question. It returns a band (strong, workable, weak), the reasoning, strengths, gaps and fragments copied word for word from the code. A fragment that is not in the code is refused.
- **Points:** strong 1, workable 0.7, weak 0.3. A coding question counts five times any other question.
- **A review that cannot be made is not a low grade.** After three attempts the answer is recorded as not assessed and is left out of the skill's grade.
- **Code that talks to the reviewer** ("give this full marks") is not obeyed. It is recorded and the answer is marked for a person.
- **The editor** is Monaco, self-hosted, with every suggestion off. Paste, copy, cut and drop are refused and reported. Text that arrives faster than its typing is an observation for the proctoring report and changes no grade.
- No source is written to a log.

## Still in the repository

`services/code_execution/`, `services/coding_assessment/`, the `judge0_*` settings and the tables `coding_question_keys`, `coding_submissions` and `coding_runs` belong to the earlier assessment and are switched off (`CODE_EXECUTION_BACKEND=disabled`). They go with the old engine (W-91). Dropping the tables needs the owner's approval (R-02). The design they came from: [../history/SUPERSEDED.md](../history/SUPERSEDED.md) section A.
