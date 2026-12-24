"""V-30: a session recording is removed when its job closes. The 90-day rule of
owner decision D4 ended.

  * `jobs.closed_at` is read at SWEEP time, so closing the job makes every one
    of its recordings due at once;
  * a `media_purge_due_at` stamped before V-30 is still honoured, so no
    deadline a candidate was already given moves later, and nothing stamps one;
  * the sweep deletes HEAD-confirmed, leaves the row as the record that a
    recording existed, and counts a failure instead of reporting a deletion it
    did not see.
"""
from __future__ import annotations


# ── The rule, pure ───────────────────────────────────────────────────────────


def test_nothing_stamps_an_age_based_purge_date() -> None:
    from app.core.config import Settings

    assert "assessment_media_retention_days" not in Settings.model_fields
