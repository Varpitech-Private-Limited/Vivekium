# Yukti six-part score (removed 2026-12-14)

**What it was.** `backend/app/services/yukti/validation_fit.py` and the sixth Yukti part, `validation_fit`: the application answers (expected CTC against the job's range, notice period, document readiness) scored by value tables with sub-weights 50/30/20 and folded into the pre-assessment score at weight 10. Part weights were 40/15/15/15/5/10 (Must-have, Nice-to-have, Experience, Role Fit, Company Need, application answers).

**Why obsolete.** Register S-21: the owner approved a five-part score, 45/15/20/15/5, with compensation, notice period and document readiness shown separately and never scored.

**Replaced by.** `services/yukti/config.py` (five parts, `WEIGHTS_VERSION` "S-21" stored in every provenance) and `services/yukti/answers.py`, which turns the answers into words for the projection's "Application answers" line. Pre scores stored before the change carry no `weights_version`; reproducing them is open (T-05).

**Original text.** `git show e336e30a:backend/app/services/yukti/validation_fit.py`; `git show e336e30a:backend/app/services/yukti/config.py`.
