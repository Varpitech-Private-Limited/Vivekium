"""No file passes through the API: every upload goes straight to storage."""
from __future__ import annotations

import re

from app.main import app
from tests.removal_sweep import BACKEND, sweep

THIS_FILE = BACKEND / "tests" / "test_in_request_uploads_removed.py"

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


def test_no_module_takes_an_uploaded_file() -> None:
    assert not sweep(re.compile(r"\bUploadFile\b"), roots=(BACKEND / "app",))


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


def test_no_route_takes_a_file() -> None:
    assert _file_routes() == set()
