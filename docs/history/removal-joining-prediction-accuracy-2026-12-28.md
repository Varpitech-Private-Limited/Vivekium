# Removal: Joining prediction accuracy (2026-12-28)

Provenance only, never instructions.

**What it was.** An Intelligence Dashboard measure, `joining_prediction_accuracy`, in Hiring Quality & Outcomes: correct joining predictions divided by predictions with a known joining outcome, as a percentage. It waited until HR said, in Central HR Configuration (`prediction_rule` with `prediction = joining`), which V-HINT words meant "expected to join".

**Why it went.** The build document of 2026-12-27, section 15: the Join row shows the Likely to join grade beside what happened (Offer, Joined or Withdrew), and the dashboard uses the new grade words everywhere. A percentage made from words HR chose is a prediction score in another form.

**What replaced it.** The measure `join_grade_outcome` ([../spec/INTELLIGENCE_DASHBOARD.md](../spec/INTELLIGENCE_DASHBOARD.md), section 15 rows). `prediction_rule` now offers only Likely to stay. `backend/tests/test_intelligence_rules.py` keeps the old measure gone.

**How to retrieve.** `099ff60b` is the last commit holding it: `git show 099ff60b:backend/app/services/intelligence_dictionary.py`.
