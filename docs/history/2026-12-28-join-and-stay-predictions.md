# Join and Stay before section 6: Joining Prediction and Stay Prediction (2026-12-14 to 2026-12-28)

Provenance only, never instructions.

**What it was.** From 2026-12-14 (V-54 to V-57, W-48) the report had two sections titled Joining Prediction and Stay Prediction. The candidate answered eleven questions (notice, other offers, why looking now, counter-offer, interest in the role, earliest join date, what keeps them, top three of six drivers, past jobs with reasons, three-year aim, what would make them leave), mostly in free text. Each reading counted facts as "lines up", "open" or "conflict" and gave Very High to Low from the counts; the block carried a statement, a rationale, signals, unknowns and probes (`services/vhint/predictions.py`, the `Prediction` contract). Past jobs were tagged "From the candidate" or "Confirmed by employer".

**Why it went.** The build document of 27 December 2026, section 1 item 4 and section 6: the words become Likely to join and Likely to stay, about twelve short questions with choices replace the free text, facts already in the resume are not asked again, each part has seven graded checks and a remark of at least 75 words, and private answers show only their topic to every employer account.

**What replaced it.** `services/vhint/join_stay.py` (questions, checks, private answers, name redaction) and `services/vhint/likely.py` (the `Likely` block); docs/spec/V_HINT_ANALYSIS.md section 18.

**What was kept.** `likely.from_stored` reads a block stored in the old shape (analysis rows are insert-only), and `join_stay.resolve_tenure_sources` keeps the employer tag of past jobs in reports written before.

**How to retrieve.** The last commit holding the old design is `099ff60b`: `backend/app/services/vhint/predictions.py`, the old `join_stay.py`, and section 18 of `docs/spec/V_HINT_ANALYSIS.md`.
