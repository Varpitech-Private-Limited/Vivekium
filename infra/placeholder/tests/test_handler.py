import json
from types import SimpleNamespace

import handler

CTX = SimpleNamespace(aws_request_id="req-1")


def http_event(method, path):
    return {"rawPath": path, "requestContext": {"http": {"method": method}}}


def test_health_returns_digest(monkeypatch):
    monkeypatch.setenv("IMAGE_DIGEST", "sha256:abc")
    resp = handler.api(http_event("GET", "/api/health"), CTX)
    assert resp["statusCode"] == 200
    assert json.loads(resp["body"]) == {"status": "ok", "image_digest": "sha256:abc"}


def test_deep_health_503_when_secret_fails(monkeypatch, capsys):
    monkeypatch.setenv("DB_SECRET_ARN", "arn:aws:secretsmanager:xx:1:secret:db")

    class FailingClient:
        def get_secret_value(self, SecretId):
            raise RuntimeError("denied")

    monkeypatch.setattr(handler.boto3, "client", lambda name: FailingClient())
    resp = handler.api(http_event("GET", "/api/health/deep"), CTX)
    assert resp["statusCode"] == 503
    assert json.loads(resp["body"]) == {"status": "degraded", "database": "unavailable"}
    assert '"error_type": "RuntimeError"' in capsys.readouterr().out


def test_unknown_path_404():
    assert handler.api(http_event("GET", "/api/nope"), CTX)["statusCode"] == 404


def test_web_get_and_post():
    resp = handler.web(http_event("GET", "/"), CTX)
    assert resp["statusCode"] == 200
    assert resp["headers"]["content-type"].startswith("text/html")
    assert resp["headers"]["cache-control"] == "public, max-age=300"
    assert "<title>Vivekium</title>" in resp["body"]
    assert "Vivekium is being rebuilt. Back soon." in resp["body"]
    assert handler.web(http_event("POST", "/"), CTX)["statusCode"] == 405


def test_worker_returns_no_failures(capsys):
    event = {"Records": [{"messageId": "m1", "eventSourceARN": "arn:aws:sqs:xx:1:vivekium-scoring"}]}
    assert handler.worker(event, CTX) == {"batchItemFailures": []}
    assert '"queue": "vivekium-scoring"' in capsys.readouterr().out
