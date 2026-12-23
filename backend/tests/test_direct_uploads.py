"""Uploads straight to storage (rebuild phase 3, task 3.7), one kind at a time.

No database: the short-lived store is a dict (`direct_upload_fixtures.MemoryKv`)
and the bucket is `fake_s3`. The test plays the browser by writing the signed
key itself, then plays storage's object-created event by calling `verify`.
"""
from __future__ import annotations

import asyncio
import json
import pathlib
import types
import uuid
from dataclasses import replace

import pytest
from fastapi import HTTPException

from app.services import direct_uploads
from tests import fake_s3
from tests.direct_upload_fixtures import MemoryKv
from tests.project_fixtures import docx_bytes, pdf_bytes

PDF = pdf_bytes()
DOCX = docx_bytes()
PNG = b"\x89PNG\r\n\x1a\n" + b"x" * 200
ZIP = b"PK\x03\x04" + b"z" * 200

CANDIDATE = types.SimpleNamespace(user_id=uuid.uuid4(), tenant_id=None)
RECRUITER = types.SimpleNamespace(user_id=uuid.uuid4(), tenant_id=uuid.uuid4())

#: (kind, owner, filename, content type, good bytes, bad bytes, refusal words)
CASES = [
    ("resume", CANDIDATE, "cv.pdf", "application/pdf", PDF, b"MZ" + PDF, "not a valid PDF"),
    ("sourced-resume", RECRUITER, "cv.docx",
     "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
     DOCX, b"%PDF" + DOCX, "not a valid DOCX"),
    ("compliance-document", RECRUITER, "gstin.png", "image/png", PNG, b"GIF89a" + PNG,
     "not a valid PNG"),
    ("project-file", CANDIDATE, "code.zip", "application/zip", ZIP, b"Rar!" + ZIP,
     "does not match its declared format"),
    ("chat-attachment", RECRUITER, "note.pdf", "application/pdf", PDF, None, None),
    ("kpi-file", RECRUITER, "kpis.pdf", "application/pdf", PDF, b"MZ" + PDF,
     "not a readable PDF or DOCX"),
    ("company-logo", RECRUITER, "logo.png", "image/png", PNG, b"GIF89a" + PNG,
     "not a valid PNG"),
    ("candidate-photo", CANDIDATE, "me.png", "image/png", PNG, b"%PDF" + PNG,
     "not a readable JPEG, PNG or WebP"),
]


def _run(coro):
    return asyncio.run(coro)


@pytest.fixture
def stores(monkeypatch):
    return fake_s3.install(monkeypatch), MemoryKv().install(monkeypatch)


def _sign(kind, user, filename, content_type, size):
    return _run(direct_uploads.sign(
        kind, user, filename=filename, content_type=content_type, size_bytes=size
    ))


def _upload(store, kind, user, filename, content_type, data) -> str:
    """Sign, then PUT as the browser would, then fire the object-created event."""
    link = _sign(kind, user, filename, content_type, len(data))
    key = direct_uploads.incoming_key(link["upload_id"])
    store.objects[key] = data
    _run(direct_uploads.verify(key))
    return link["upload_id"]


def test_every_kind_has_a_case_here() -> None:
    assert {case[0] for case in CASES} == set(direct_uploads.KINDS)


@pytest.mark.parametrize("kind,user,filename,content_type,good,_bad,_words", CASES, ids=[case[0] for case in CASES])
def test_a_link_is_signed_for_exactly_the_declared_size_and_type(
    stores, kind, user, filename, content_type, good, _bad, _words
) -> None:
    store, kv = stores
    link = _sign(kind, user, filename, content_type, len(good))
    signed = store.signed[-1]
    assert signed["op"] == "put_object"
    assert signed["Key"] == f"incoming/{link['upload_id']}"
    assert signed["ContentLength"] == len(good)
    assert signed["ContentType"] == content_type
    assert signed["ServerSideEncryption"] == "AES256"
    assert 0 < signed["expires"] <= 900
    assert link["headers"]["Content-Type"] == content_type
    record = json.loads(kv.items[f"upload:{link['upload_id']}"])
    assert record["state"] == "pending" and record["kind"] == kind


@pytest.mark.parametrize(
    "kind,user,filename,content_type,good,_bad,_words", CASES, ids=[case[0] for case in CASES]
)
def test_a_good_file_is_ready_and_claimed_to_its_durable_key(
    stores, kind, user, filename, content_type, good, _bad, _words
) -> None:
    store, _kv = stores
    upload_id = _upload(store, kind, user, filename, content_type, good)
    assert _run(direct_uploads.state(uuid.UUID(upload_id), user))["state"] == "ready"
    verified = _run(direct_uploads.claim(uuid.UUID(upload_id), kind=kind, user=user))
    assert store.objects[verified.key] == good
    assert f"incoming/{upload_id}" not in store.objects
    assert not verified.key.startswith("incoming/")
    assert verified.filename == filename and verified.size_bytes == len(good)
    # A retried request after a lost response gets the same object.
    again = _run(direct_uploads.claim(uuid.UUID(upload_id), kind=kind, user=user))
    assert again.key == verified.key


@pytest.mark.parametrize(
    "kind,user,filename,content_type,_good,bad,words",
    [case for case in CASES if case[5] is not None],
    ids=[case[0] for case in CASES if case[5] is not None],
)
def test_a_bad_file_is_refused_on_arrival_and_deleted(
    stores, kind, user, filename, content_type, _good, bad, words
) -> None:
    store, _kv = stores
    upload_id = _upload(store, kind, user, filename, content_type, bad)
    state = _run(direct_uploads.state(uuid.UUID(upload_id), user))
    assert state["state"] == "rejected" and words in state["message"]
    assert f"incoming/{upload_id}" not in store.objects
    with pytest.raises(HTTPException) as refused:
        _run(direct_uploads.claim(uuid.UUID(upload_id), kind=kind, user=user))
    assert refused.value.status_code == 422 and words in str(refused.value.detail)


def test_nothing_uses_a_file_before_its_checks_ran(stores) -> None:
    link = _sign("resume", CANDIDATE, "cv.pdf", "application/pdf", len(PDF))
    with pytest.raises(HTTPException) as pending:
        _run(direct_uploads.claim(uuid.UUID(link["upload_id"]), kind="resume", user=CANDIDATE))
    assert pending.value.status_code == 409


def test_a_body_of_another_size_is_refused(stores) -> None:
    store, _kv = stores
    link = _sign("resume", CANDIDATE, "cv.pdf", "application/pdf", len(PDF) + 1)
    key = direct_uploads.incoming_key(link["upload_id"])
    store.objects[key] = PDF
    assert _run(direct_uploads.verify(key)) == "rejected"


def test_only_the_owner_and_only_the_kind_may_claim(stores) -> None:
    store, _kv = stores
    upload_id = uuid.UUID(_upload(store, "sourced-resume", RECRUITER, "cv.pdf", "application/pdf", PDF))
    other = types.SimpleNamespace(user_id=RECRUITER.user_id, tenant_id=uuid.uuid4())
    for kind, user in (("sourced-resume", other), ("resume", RECRUITER)):
        with pytest.raises(HTTPException) as missing:
            _run(direct_uploads.claim(upload_id, kind=kind, user=user))
        assert missing.value.status_code == 404
    with pytest.raises(HTTPException):
        _run(direct_uploads.state(upload_id, other))


@pytest.mark.parametrize(
    "kind,filename,content_type,size,status",
    [
        ("resume", "cv.exe", "application/pdf", 10, 422),
        ("resume", "cv.pdf", "image/png", 10, 422),
        ("resume", "cv.pdf", "application/pdf", 10 * 1024 * 1024 + 1, 413),
        ("resume", "cv.pdf", "application/pdf", 0, 422),
        ("compliance-document", "pan.docx", "application/pdf", 10, 422),
        ("compliance-document", "pan.pdf", "application/pdf", 10 * 1024 * 1024 + 1, 413),
        ("project-file", "", "application/zip", 10, 422),
        ("project-file", "big.zip", "application/zip", 25 * 1024 * 1024 + 1, 413),
        ("chat-attachment", "x.exe", "application/x-msdownload", 10, 415),
        ("chat-attachment", "x.pdf", "application/pdf", 25 * 1024 * 1024 + 1, 413),
    ],
)
def test_a_declaration_is_refused_before_any_link_is_signed(
    stores, kind, filename, content_type, size, status
) -> None:
    store, kv = stores
    with pytest.raises(HTTPException) as refused:
        _sign(kind, RECRUITER, filename, content_type, size)
    assert refused.value.status_code == status
    assert not store.signed and not kv.items


def test_a_set_check_runs_before_any_file_moves(stores) -> None:
    store, _kv = stores
    ids = [
        uuid.UUID(_upload(store, "project-file", CANDIDATE, f"f{n}.zip", "application/zip", ZIP))
        for n in range(2)
    ]

    def refuse(sizes):
        assert sizes == [len(ZIP), len(ZIP)]
        raise HTTPException(status_code=413, detail="too big together")

    with pytest.raises(HTTPException):
        _run(direct_uploads.claim_many(ids, kind="project-file", user=CANDIDATE, check_sizes=refuse))
    assert not any(write["op"] == "CopyObject" for write in store.writes)


def test_an_unknown_object_is_deleted_and_a_repeat_event_is_harmless(stores) -> None:
    store, _kv = stores
    key = direct_uploads.incoming_key(str(uuid.uuid4()))
    store.objects[key] = PDF
    assert _run(direct_uploads.verify(key)) == "unknown"
    assert key not in store.objects
    upload_id = _upload(store, "resume", CANDIDATE, "cv.pdf", "application/pdf", PDF)
    assert _run(direct_uploads.verify(direct_uploads.incoming_key(upload_id))) == "already_checked"


def test_a_file_whose_check_takes_the_worker_down_is_refused_in_the_end(stores, monkeypatch) -> None:
    class WorkerGone(BaseException):
        pass

    def gone(*_args):
        raise WorkerGone

    store, _kv = stores
    link = _sign("resume", CANDIDATE, "cv.pdf", "application/pdf", len(PDF))
    key = direct_uploads.incoming_key(link["upload_id"])
    store.objects[key] = PDF
    monkeypatch.setitem(
        direct_uploads.KINDS, "resume", replace(direct_uploads.KINDS["resume"], check=gone)
    )
    for _ in range(direct_uploads.MAX_CHECKS):
        with pytest.raises(WorkerGone):
            _run(direct_uploads.verify(key))
    assert _run(direct_uploads.verify(key)) == "rejected"
    state = _run(direct_uploads.state(uuid.UUID(link["upload_id"]), CANDIDATE))
    assert state["message"] == direct_uploads.UNCHECKED_DETAIL and key not in store.objects


def test_a_key_outside_incoming_is_a_wiring_error(stores) -> None:
    with pytest.raises(ValueError):
        _run(direct_uploads.verify("resumes/abc"))


def test_the_real_signer_binds_length_and_type() -> None:
    """Against botocore itself (offline): the length is a SIGNED header, so the
    store refuses a body of any other size."""
    import boto3

    client = boto3.client(
        "s3", region_name="ap-south-1",
        aws_access_key_id="test", aws_secret_access_key="test",
    )
    url = client.generate_presigned_url(
        "put_object",
        Params={"Bucket": "b", "Key": "incoming/x", "ContentType": "application/pdf",
                "ContentLength": 10},
        ExpiresIn=60,
    )
    assert "content-length%3Bcontent-type" in url
    part = client.generate_presigned_url(
        "upload_part",
        Params={"Bucket": "b", "Key": "k", "UploadId": "u", "PartNumber": 1, "ContentLength": 10},
        ExpiresIn=60,
    )
    assert "content-length" in part


def test_the_event_rule_sends_this_task_with_this_argument() -> None:
    """The Terraform input template and the task must agree on name and key."""
    from app.workers import registry, tasks  # noqa: F401  (registers every task)

    spec = registry.resolve("pickready.verify_direct_upload")
    assert spec.rls == "bypass"
    storage_tf = (
        pathlib.Path(__file__).resolve().parents[2] / "infra" / "modules" / "storage" / "main.tf"
    ).read_text(encoding="utf-8")
    assert '{"task": "pickready.verify_direct_upload", "kwargs": {"key": <key>}}' in storage_tf
    assert 'prefix = "incoming/"' in storage_tf


def test_every_kind_has_a_sign_route_with_its_own_permission() -> None:
    from app.api import uploads

    paths = {route.path for route in uploads.router.routes if "POST" in route.methods}
    assert paths == {f"/{kind}" for kind in direct_uploads.KINDS}


def test_bytes_put_after_the_check_are_never_copied_to_the_durable_key(stores) -> None:
    """SVC-05: the signed link outlives `verify`, so a second PUT of other bytes
    must not ride the first one's check into storage."""
    store, _kv = stores
    upload_id = _upload(store, "resume", CANDIDATE, "cv.pdf", "application/pdf", PDF)
    swapped = PDF.replace(b"Bridge", b"Tunnel")  # same size, same type, other bytes
    store.objects[direct_uploads.incoming_key(upload_id)] = swapped
    with pytest.raises(HTTPException) as refused:
        _run(direct_uploads.claim(uuid.UUID(upload_id), kind="resume", user=CANDIDATE))
    assert refused.value.status_code == 422
    assert swapped not in store.objects.values()


@pytest.mark.parametrize("kind,user,filename,content_type", [
    ("resume", CANDIDATE, "cv.pdf", "application/pdf"),
    ("compliance-document", RECRUITER, "gstin.png", "image/png"),
])
def test_the_same_bytes_from_two_owners_are_two_objects(
    stores, kind, user, filename, content_type
) -> None:
    """SVC-06: erasing one owner's file must not delete another owner's."""
    store, _kv = stores
    data = PDF if kind == "resume" else PNG
    other = types.SimpleNamespace(user_id=uuid.uuid4(), tenant_id=user.tenant_id)
    keys = []
    for owner in (user, other):
        upload_id = _upload(store, kind, owner, filename, content_type, data)
        claimed = _run(direct_uploads.claim(uuid.UUID(upload_id), kind=kind, user=owner))
        keys.append(claimed.key)
    assert keys[0] != keys[1]
    assert store.objects[keys[0]] == store.objects[keys[1]] == data
