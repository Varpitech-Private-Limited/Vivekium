"""No file reaches the API in a request body (rebuild phase 3, task 3.7).

Resumes, compliance documents, project files, chat attachments, spoken answers
and recording parts go straight to storage on signed links
(`services/direct_uploads`, `services/video`). The in-request upload paths are
deleted and nothing may name them again.

ONE EXEMPTION, BY PRODUCT RULE: the proctoring audio chunk
(`api/proctoring.py`) is read into memory, analysed and destroyed, and is never
written anywhere (proctoring spec section 10). Storing it to upload it would
break that rule. It is at most `proctoring_audio_max_chunk_bytes` (2 MB), under
a function's 6 MB request limit, and phase 5 replaces it with browser-only
proctoring.
"""
from __future__ import annotations

import re

from app.core.config import get_settings
from app.main import app
from tests.removal_sweep import BACKEND, sweep

THIS_FILE = BACKEND / "tests" / "test_in_request_uploads_removed.py"
PROCTORING_AUDIO = "/api/v2/proctoring/sessions/{session_id}/audio"
FUNCTION_REQUEST_LIMIT = 6 * 1024 * 1024

GONE = re.compile(
    r"read_validated_resume|read_validated_document|read_validated_files"
    r"|store_resume\(|store_document\(|stage_intake|record_part\b|validate_audio"
    r"|store_audio|_read_capped|upload_recording_part|_parts_from_row|MAX_ATTACHMENT_BYTES \+ 1"
)


def test_the_sweep_pattern_matches_a_sample() -> None:
    assert GONE.search("await store_resume(file)")
    assert GONE.search("recordings.record_part(")


def test_nothing_names_a_deleted_upload_path() -> None:
    assert not sweep(GONE, exempt=(THIS_FILE,))


def test_no_module_but_proctoring_audio_takes_an_uploaded_file() -> None:
    uses = sweep(re.compile(r"\bUploadFile\b"), roots=(BACKEND / "app",))
    assert uses  # positive control: the proctoring chunk still takes one
    files = {hit.split(":")[0].replace("\\", "/") for hit in uses}
    assert files == {"backend/app/api/proctoring.py"}, uses


def _file_routes() -> set[str]:
    routes = set()
    for path, methods in app.openapi()["paths"].items():
        for operation in methods.values():
            body = operation.get("requestBody", {}).get("content", {})
            for media in body.values():
                schema = media.get("schema", {})
                ref = schema.get("$ref", "")
                if ref:
                    schema = app.openapi()["components"]["schemas"][ref.rsplit("/", 1)[1]]
                fields = schema.get("properties", {}).values()
                if any(
                    field.get("format") == "binary"
                    or field.get("contentMediaType") == "application/octet-stream"
                    or field.get("items", {}).get("format") == "binary"
                    for field in fields
                ):
                    routes.add(path)
    return routes


def test_the_only_route_taking_a_file_is_the_proctoring_chunk() -> None:
    assert _file_routes() == {PROCTORING_AUDIO}


def test_that_chunk_fits_a_function_request() -> None:
    assert get_settings().proctoring_audio_max_chunk_bytes < FUNCTION_REQUEST_LIMIT
