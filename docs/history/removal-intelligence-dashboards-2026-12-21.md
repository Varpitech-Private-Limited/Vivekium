# Removal: the 18 Talent Intelligence dashboards (2026-12-21)

Provenance only, never instructions.

**What it was.** A registry of 18 dashboards in four tiers (`services/intelligence_dashboards.py`), each a list of metric ids from `services/intelligence_metrics.py`, read through `GET /intelligence/dashboards` and `GET /intelligence/dashboards/{key}`. Seven of the metrics could be computed (review latency, review SLA, interview selectivity, stagnation, join rate, AI sourcing precision, a truncated time to fill); the rest answered `no_data` with a reason. Health was a green, amber or red word from thresholds fixed in the code. `services/metrics.py` held the shared formulas.

**Why it went.** The owner's specification of 2026-12-21: one Intelligence Dashboard with exactly seven sections, no arbitrary universal thresholds, and every figure explainable.

**What replaced it.** [../spec/INTELLIGENCE_DASHBOARD.md](../spec/INTELLIGENCE_DASHBOARD.md). The alerts panel stays (`services/intelligence_alerts.py`), and `services/metrics.py` keeps only the stagnation figure the alerts read. `backend/tests/test_intelligence_dashboards_removed.py` keeps the rest gone.

**What was not carried over.** The AI recruiter performance view: the specification makes it a product operations view, not a hiring-team measure. AI sourcing precision went with it.

**How to retrieve.** `f9142cc5` is the last commit holding the code, for example `git show f9142cc5:backend/app/services/intelligence_metrics.py`.
