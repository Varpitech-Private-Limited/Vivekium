# Coding questions

**Status:** current, released 2026-12-24 (register W-89, S-20). **Reviewed:** 2026-12-23 against `services/assessment_paper/coding_review.py`, `syntax.py`, `writing.py` and `services/miti/paper.py`.

## Rules

- **Two coding questions, on Entry Level and Junior papers for IT jobs only.** The two early levels of any other job, and every senior level, get none.
- **Candidate code is never run.** There is no sandbox, no Run button and no hidden test. `tests/test_candidate_code_never_executes.py` pins it.
- **Languages:** Python, JavaScript, TypeScript, Java, C#, C++ and Go. The candidate chooses.
- **Syntax is checked by code in all seven languages** (`syntax.py`, `syntax_child.py`), and the check never runs the answer. Python is read by its own parser, the other six by tree-sitter grammars pinned in `backend/requirements.in`. The check has its own process with no credential and is stopped after 8 seconds. Its finding, with the place of the first fault, is given to the reviewer, whose answer is refused if it contradicts it. When no parser could finish, the syntax is "not established", which says nothing against the answer, and the reading is the reviewer's own.
- **The review** (`pickready.review_paper_coding`) is one model call per answer against the expected approach written with the question. It returns a band (strong, workable, weak), the reasoning, strengths, gaps and fragments copied word for word from the code. A fragment that is not in the code is refused.
- **Points:** strong 1, workable 0.7, weak 0.3. A coding question counts five times any other question.
- **A review that cannot be made is not a low grade.** After three attempts the answer is recorded as not assessed and is left out of the skill's grade.
- **The reviewer reads the program and not its comments.** The parser that checks the syntax says where the comments are, and their words are emptied; every line that runs is sent as it was written. The stored answer is complete.
- **A person reads the code as well** when a comment speaks to the reviewer ("give this full marks"), when the comments could not all be found, or when the answer holds nothing but comments. When such words, or the candidate's own pay, stand in the program itself, no model is asked and the answer is not assessed. The report, on the screen and in both PDFs, says under the answer: "The automatic review could not rely on all of this code. Read it yourself." It accuses nobody and moves no grade.
- **The editor** is Monaco, self-hosted, with every suggestion off. Paste, copy, cut and drop are refused and reported. Text that arrives faster than its typing is an observation for the proctoring report and changes no grade.
- No source is written to a log.

## The earlier design

The sandbox, its Run button and its tasks were deleted on 2026-12-23. It was never enabled in production. What it was, and what was kept: [../history/removal-code-sandbox-2026-12-23.md](../history/removal-code-sandbox-2026-12-23.md). Its three tables stay until the owner approves dropping them (R-02): [../operations/LEGACY_TABLES.md](../operations/LEGACY_TABLES.md).
