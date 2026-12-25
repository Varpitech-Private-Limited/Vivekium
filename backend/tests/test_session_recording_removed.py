"""Session recording, camera monitoring, batch voice transcription and the
device pause are gone (W-106). Stored recordings keep playback, download and
job-closure deletion; nothing may record, upload or pause again."""
from __future__ import annotations

import re

from tests.removal_sweep import BACKEND, REPO, sweep

GONE = re.compile(
    r"services\.video\.(?:recordings|processing|transcribe|voice|keys)\b"
    r"|from app\.services\.video import (?:recordings|processing|transcribe|voice|keys)\b"
    r"|api\.assessment_recording\b|import assessment_recording\b"
    r"|workers\.tasks_voice\b|import tasks_voice\b"
    r"|pickready\.(?:process_assessment_video|reconcile_assessment_recordings|transcribe_voice_answer)\b"
    r"|session-media/|/voice/begin\b|/upload-link\b"
    r"|device_pause\b|enforce_pause\b|pause_out\b|PauseOut\b|INTERRUPTED_FORM\b"
    r"|StartTranscriptionJob\b"
    r"|TRANSCRIBE_ENABLED\b|TRANSCRIBE_BUCKET\b|transcribe_enabled\b|transcribe_bucket\b"
    r"|PROCTORING_DEVICE_\w+|proctoring_device_\w+"
    r"|ASSESSMENT_VOICE_\w+|assessment_voice_(?:max|transcribe|failure)_\w+"
    r"|VIDEO_(?:MAX_UPLOAD|MAX_DURATION|PART_MAX|MAX_SEGMENTS|RECORDING|ORPHAN|COMPRESSION|FFMPEG|DURATION_TOLERANCE)\w*"
    r"|video_(?:max_upload|max_duration|part_max|max_segments|recording_(?:video|audio|max)|orphan|compression|ffmpeg|duration_tolerance)\w*"
)

#: The backend, its harness and the infrastructure: the frontend is swept by the
#: lanes that own it once they land.
ROOTS = (
    BACKEND / "app",
    BACKEND / "tests",
    BACKEND / "scripts",
    REPO / "infra",
    REPO / ".env.example",
)


def test_the_pattern_matches_a_sample() -> None:
    assert GONE.search("from app.services.video import recordings")
    assert GONE.search("pickready.transcribe_voice_answer")
    assert GONE.search("VIDEO_PART_MAX_BYTES=1")
    assert not GONE.search("video_preview_url_ttl_seconds")


def test_nothing_names_the_removed_recording_or_batch_voice() -> None:
    here = BACKEND / "tests" / "test_session_recording_removed.py"
    # The foundation test names StartTranscriptionJob to forbid it, and the
    # permissions boundary only caps what a role may be granted; it is applied
    # by an administrator alone (infra/bootstrap), so it is not edited here.
    exempt = (
        here,
        # The paper removal sweep names the old voice routes to forbid them.
        BACKEND / "tests" / "test_paper_delivery_removed.py",
        BACKEND / "tests" / "test_foundation_terraform.py",
        REPO / "infra" / "bootstrap" / "boundary.tf",
    )
    assert not sweep(GONE, exempt=exempt, roots=ROOTS)
