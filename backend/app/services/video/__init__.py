"""Assessment media stored before W-106: status values and verified deletion.

No session is recorded and no spoken answer is uploaded since W-106. What
stays is what playback, download and deletion of media already stored need:
`lifecycle` (the status values) and `storage` (HEAD-confirmed deletion).

NOTHING here is imported by a scorer, by Miti, by ranking or by the
dashboard, and nothing here imports `services/proctoring/` or the other way
round, so a stored recording never becomes an input to a grade
(`tests/test_dual_mode_assessment.py`, `tests/test_proctoring_scoring_isolation.py`).
"""
