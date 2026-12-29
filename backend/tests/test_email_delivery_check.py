"""`pickready.email_delivery_check`: a read-only diagnostic whose report is
sealed to the caller's key, because the workflow log that carries it is public."""
from __future__ import annotations

import base64
import json
import zlib

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from app.workers import tasks_health
from app.workers.registry import resolve


def _open(blob: str, private: rsa.RSAPrivateKey) -> dict:
    raw = base64.b64decode(blob)
    size = int.from_bytes(raw[:2], "big")
    wrapped, nonce, body = raw[2:2 + size], raw[2 + size:14 + size], raw[14 + size:]
    secret = private.decrypt(
        wrapped,
        padding.OAEP(mgf=padding.MGF1(algorithm=hashes.SHA256()), algorithm=hashes.SHA256(), label=None),
    )
    return json.loads(zlib.decompress(AESGCM(secret).decrypt(nonce, body, None)))


def _key() -> tuple[rsa.RSAPrivateKey, str, str]:
    import hashlib

    private = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    public = private.public_key()
    pem = public.public_bytes(serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo).decode()
    der = public.public_bytes(serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo)
    return private, pem, hashlib.sha256(der).hexdigest()


def test_the_report_is_sealed_only_to_the_pinned_operator_key(monkeypatch) -> None:
    import pytest

    _, pem, _ = _key()
    with pytest.raises(tasks_health.UnknownOperatorKey):
        tasks_health.seal({"emails": []}, pem)


def test_the_pinned_key_is_the_one_in_the_repository() -> None:
    import hashlib
    import pathlib

    pem = (pathlib.Path(__file__).resolve().parents[2] / "ops" / "email-check.pub").read_bytes()
    der = serialization.load_pem_public_key(pem).public_bytes(
        serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo
    )
    assert hashlib.sha256(der).hexdigest() == tasks_health.OPERATOR_KEY_SHA256


def test_the_sealed_report_opens_only_with_the_private_key(monkeypatch) -> None:
    private, pem, fingerprint = _key()
    monkeypatch.setattr(tasks_health, "OPERATOR_KEY_SHA256", fingerprint)
    report = {"emails": [{"status": "sent", "recipient_email": "someone@example.com"}]}
    blob = tasks_health.seal(report, pem)
    assert "someone" not in blob
    assert _open(blob, private) == report


def test_the_check_writes_nothing_runs_once_and_is_never_scheduled() -> None:
    from app.workers.schedule import SCHEDULE

    spec = resolve("pickready.email_delivery_check")
    assert spec.rls == "bypass" and spec.max_attempts == 1
    assert not [e for e in SCHEDULE if e.task == spec.name]


def test_the_report_reads_the_real_schema_through_the_handler(monkeypatch) -> None:
    import asyncio

    import pytest

    from app.workers.entrypoints import lambda_worker
    from tests import comms_world

    if not asyncio.run(comms_world.reachable()):
        pytest.skip("no database reachable -- skipping the email check against Postgres")
    private = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    pem = private.public_key().public_bytes(
        serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo
    ).decode()
    sealed: list[str] = []
    monkeypatch.setattr(tasks_health, "seal", lambda report, key: sealed.append(json.dumps(report, default=str)) or "x")
    for section in tasks_health.REPORT_SECTIONS:
        event = {"Records": [{"messageId": "email-check", "body": json.dumps(
            {"run_id": "", "task": "pickready.email_delivery_check", "args": [["00" * 32], [], pem, section], "kwargs": {}}
        )}]}
        assert lambda_worker.lambda_handler(event, None) == {"batchItemFailures": []}
    reports = [json.loads(one) for one in sealed]
    assert [sorted(r) for r in reports] == [sorted(keys) for keys in tasks_health.REPORT_SECTIONS.values()]
    assert reports[1]["links"] == [] and reports[2]["emails"] == [] and reports[3]["minted"] == []
