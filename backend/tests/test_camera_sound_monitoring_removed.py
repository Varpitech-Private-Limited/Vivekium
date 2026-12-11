"""Camera and sound monitoring is gone (P-32): no detector, model, analysis
call or per-job warning setting may come back."""
from __future__ import annotations

import re

from tests.removal_sweep import BACKEND, REPO, sweep

GONE = re.compile(
    r"face-api|coco-ssd|@mediapipe|tensorflow-models|face_descriptor\b(?!_baseline)"
    r"|postAudioChunk|post_audio_chunk|proctoring_analysis_service|PROCTORING_ANALYSIS"
    r"|proctoring_warning_policy"
)


def test_the_pattern_matches_a_sample() -> None:
    assert GONE.search("import faceapi from 'face-api.js'")


def test_nothing_names_the_removed_monitoring() -> None:
    here = BACKEND / "tests" / "test_camera_sound_monitoring_removed.py"
    # infra/legacy is the retiring pilot deployment, removed at launch.
    assert not sweep(GONE, exempt=(here, REPO / "infra" / "legacy"))
