"""The platform security email: fixed templates, the noreply platform sender,
SES only, and a context that is never logged (auth spec 9.3, 10)."""
from __future__ import annotations

import asyncio
import logging

import pytest

from app.core.config import get_settings
from app.services import security_email
from app.workers import dispatch, registry
from app.workers.registry import RLS_BYPASS, Queue

EM_DASH = chr(8212)


@pytest.mark.parametrize(
    "template, context",
    [
        ("security_code_registration", {"code": "042917"}),
        ("security_code_password", {"code": "042917", "action": "change"}),
        ("security_code_password", {"code": "042917", "action": "reset"}),
        ("account_exists_notice", {}),
        ("account_exists_notice", {"surface": "candidate"}),
    ],
)
def test_every_template_renders_in_house_style(template, context) -> None:
    subject, body = security_email.render(template, context)
    assert subject and body
    assert EM_DASH not in subject + body
    lowered = (subject + body).lower()
    assert "one-time password" not in lowered and "otp" not in lowered.split()
    if "code" in context:
        assert context["code"] in body
        assert "security code" in body


def test_the_notice_links_to_a_sign_in_page_the_server_chose() -> None:
    _subject, body = security_email.render("account_exists_notice", {})
    assert f"{get_settings().frontend_url.rstrip('/')}/company/login" in body


@pytest.mark.parametrize(
    "template, context",
    [
        ("login_code", {"code": "123456"}),
        ("security_code_registration", {}),
        ("security_code_registration", {"code": "12345"}),
        ("security_code_registration", {"code": "123456", "from": "boss@evil.test"}),
        ("security_code_password", {"code": "123456", "action": "delete"}),
        ("account_exists_notice", {"surface": "https://evil.test"}),
    ],
)
def test_a_malformed_context_is_refused_before_anything_renders(template, context) -> None:
    with pytest.raises(security_email.SecurityEmailRefused) as exc:
        security_email.render(template, context)
    # The refusal names keys, never values: a value may be a code.
    assert "123456" not in str(exc.value)


@pytest.fixture
def settings():
    value = get_settings()
    before = value.environment
    yield value
    object.__setattr__(value, "environment", before)


async def test_ses_sends_from_the_platform_sender_only(settings, monkeypatch) -> None:
    object.__setattr__(settings, "environment", "production")
    captured: list[dict] = []

    async def _ses(**kwargs):
        captured.append(kwargs)
        return "mid-1"

    monkeypatch.setattr("app.services.platform_email.send_email_async", _ses)
    assert await security_email.deliver(
        to="person@x.test", subject="s", html="<p>h</p>", text="t"
    ) == "mid-1"
    assert captured[0]["from_email"] == settings.platform_security_sender_email
    assert captured[0]["from_email"] == "noreply@vivekium.com"
    assert captured[0]["from_name"] == settings.platform_security_sender_name
    assert "reply_to" not in captured[0]
    assert captured[0]["security"] is True


def test_the_task_is_registered_as_a_short_platform_task() -> None:
    import app.workers.tasks  # noqa: F401  registration side effect

    spec = registry.resolve("pickready.send_security_email")
    assert spec.queue is Queue.WAITING_PERSON
    assert spec.rls == RLS_BYPASS and spec.rls_reason
    # The signature has no sender field: a From address cannot be passed in.
    import inspect

    assert list(inspect.signature(spec.fn).parameters) == ["to", "template", "envelope"]


def test_dispatch_validates_first_then_dispatches() -> None:
    with pytest.raises(security_email.SecurityEmailRefused):
        security_email.dispatch_security_email("a@b.test", "security_code_password", {"code": "1"})
    assert "pickready.send_security_email" not in dispatch.recorded_names()
    security_email.dispatch_security_email(
        "a@b.test", "security_code_password", {"code": "123456", "action": "reset"}
    )
    [record] = [r for r in dispatch.recorded() if r.name == "pickready.send_security_email"]
    to, template, envelope = record.args
    assert (to, template) == ("a@b.test", "security_code_password")
    # SEC-D01: the arguments hold ciphertext, never the code.
    assert isinstance(envelope, str) and "123456" not in envelope
    assert security_email.unseal(to, template, envelope) == {"code": "123456", "action": "reset"}


def test_an_envelope_is_bound_to_its_recipient_and_template_and_expires(monkeypatch) -> None:
    envelope = security_email.seal("a@b.test", "security_code_password", {"code": "123456", "action": "reset"})
    assert security_email.unseal("A@B.test", "security_code_password", envelope)["code"] == "123456"
    with pytest.raises(security_email.SecurityEmailRefused):
        security_email.unseal("other@b.test", "security_code_password", envelope)
    with pytest.raises(security_email.SecurityEmailRefused):
        security_email.unseal("a@b.test", "security_code_registration", envelope)
    with pytest.raises(security_email.SecurityEmailRefused):
        security_email.unseal("a@b.test", "security_code_password", "not-an-envelope")
    later = security_email.time.time() + 10_000
    monkeypatch.setattr(security_email.time, "time", lambda: later)
    with pytest.raises(security_email.SecurityEmailRefused, match="expired"):
        security_email.unseal("a@b.test", "security_code_password", envelope)


def test_the_task_never_logs_the_context(settings, monkeypatch, caplog) -> None:
    """Run the task body with the transport and the audit write doubled; the
    code appears in no log line, and the audit metadata carries none of the
    context."""
    import app.workers.tasks  # noqa: F401
    from app.workers import tasks_security_email

    object.__setattr__(settings, "environment", "development")
    delivered: list[dict] = []
    audited: list[tuple] = []

    async def _deliver(**kwargs):
        delivered.append(kwargs)
        return "mid-2"

    async def _record(*args):
        audited.append(args)

    monkeypatch.setattr(security_email, "deliver", _deliver)
    monkeypatch.setattr(tasks_security_email, "_record_delivery", _record)
    caplog.set_level(logging.DEBUG)
    result = tasks_security_email.send_security_email(
        "person@x.test", "security_code_password", security_email.seal("person@x.test", "security_code_password", {"code": "918273", "action": "change"})
    )
    assert result == {"status": "sent"}
    assert "918273" in delivered[0]["text"]
    assert "918273" not in caplog.text
    assert "918273" not in repr(audited)
    assert audited[0][:3] == ("person@x.test", "security_code_password", "sent")


@pytest.fixture
def memory_kv(monkeypatch):
    """The short-lived store as a dict, for the undeliverable flag."""
    from app.core import kv

    store: dict[tuple[str, str], str] = {}

    async def _set(pk, value, ttl, sk=kv.NO_SUB):
        store[(pk, sk)] = value

    async def _take(pk, sk=kv.NO_SUB):
        return store.pop((pk, sk), None)

    monkeypatch.setattr(kv, "set", _set)
    monkeypatch.setattr(kv, "get_and_delete", _take)
    return store


def _refuse(monkeypatch, settings):
    import app.workers.tasks  # noqa: F401
    from app.services.delivery_errors import PermanentDeliveryError
    from app.workers import tasks_security_email

    object.__setattr__(settings, "environment", "development")

    async def _deliver(**kwargs):
        raise PermanentDeliveryError(
            "ses", 400, "MessageRejected",
            "Email address is not verified. The following identities failed the check",
            hint="SES sandbox",
        )

    async def _record(*args):
        return None

    monkeypatch.setattr(security_email, "deliver", _deliver)
    monkeypatch.setattr(tasks_security_email, "_record_delivery", _record)
    return tasks_security_email


def test_a_refused_send_is_logged_plainly_and_remembered_once(
    settings, monkeypatch, caplog, memory_kv
) -> None:
    """The SES code and message reach the log in one line (never the code),
    and the next password-change request can hear it, exactly once."""
    from app.services.delivery_errors import PermanentDeliveryError

    tasks_security_email = _refuse(monkeypatch, settings)
    caplog.set_level(logging.ERROR)
    with pytest.raises(PermanentDeliveryError):
        tasks_security_email.send_security_email(
            "Person@X.test", "security_code_password", security_email.seal("Person@X.test", "security_code_password", {"code": "918273", "action": "change"})
        )
    assert "security_email.undeliverable" in caplog.text
    assert "error_name=MessageRejected" in caplog.text
    assert "918273" not in caplog.text
    assert asyncio.run(security_email.take_undeliverable("password_change", "person@x.test"))
    assert not asyncio.run(security_email.take_undeliverable("password_change", "person@x.test"))


def test_an_uncertain_send_finishes_so_the_queue_never_sends_a_second_code(
    settings, monkeypatch, memory_kv
) -> None:
    """The provider may have accepted it. A raise would fail the message, and an
    untracked message that fails is delivered, and sent, again."""
    from app.services.delivery_errors import PermanentDeliveryError

    tasks_security_email = _refuse(monkeypatch, settings)

    async def _uncertain(**kwargs):
        raise PermanentDeliveryError(
            "google_smtp", None, "DeliveryUncertain", "the connection dropped", cause="uncertain"
        )

    monkeypatch.setattr(security_email, "deliver", _uncertain)
    outcome = tasks_security_email.send_security_email(
        "person@x.test", "security_code_registration",
        security_email.seal("person@x.test", "security_code_registration", {"code": "918273"}),
    )
    assert outcome == {"status": "uncertain"}
    assert memory_kv == {}, "the person was told their address failed"


def test_a_refused_password_reset_is_never_remembered(settings, monkeypatch, memory_kv) -> None:
    """A reset is written only to an address with an account, so its failure
    must not be readable by anyone (enumeration safe)."""
    from app.services.delivery_errors import PermanentDeliveryError

    tasks_security_email = _refuse(monkeypatch, settings)
    with pytest.raises(PermanentDeliveryError):
        tasks_security_email.send_security_email(
            "person@x.test", "security_code_password", security_email.seal("person@x.test", "security_code_password", {"code": "918273", "action": "reset"})
        )
    assert memory_kv == {}


def test_a_permanent_ses_refusal_names_its_cause() -> None:
    """IAM, the sandbox and anything else each get their own cause and ACTION."""
    from app.services.ses_service import _cause, _permanent_hint

    sender = "noreply@vivekium.test"
    assert _cause("AccessDeniedException", "not authorized", sender) == "iam_denied"
    assert _cause("MessageRejected", "Email address is not verified: a@b.test", sender) == "recipient_not_verified"
    assert _cause("MessageRejected", f"Email address is not verified: {sender}", sender) == "sender_not_verified"
    assert _cause("MessageRejected", "Illegal header", sender) == "other"
    assert "IAM refused" in _permanent_hint("iam_denied")
    assert "sandbox" in _permanent_hint("recipient_not_verified")
    assert "From identity" in _permanent_hint("other")


def test_no_address_in_an_ses_refusal_reaches_the_error_or_the_log(settings, monkeypatch, caplog) -> None:
    """SES quotes the recipient (alone or inside an identity ARN); the raised
    error, its chain and the task's log line carry none of it."""
    import app.workers.tasks  # noqa: F401
    from botocore.exceptions import ClientError

    from app.services import ses_service
    from app.services.delivery_errors import PermanentDeliveryError
    from app.workers import tasks_security_email

    object.__setattr__(settings, "environment", "development")
    object.__setattr__(settings, "ses_configuration_set", "set")
    monkeypatch.setattr(settings, "email_provider", "ses")
    message = (
        "User 'arn:aws:sts::1:assumed-role/w/w' is not authorized to perform "
        "'ses:SendRawEmail' on resource 'arn:aws:ses:ap-south-1:1:identity/secret.person@mail.test'"
    )

    class _Client:
        def send_email(self, **kwargs):
            raise ClientError({"Error": {"Code": "AccessDeniedException", "Message": message},
                               "ResponseMetadata": {"HTTPStatusCode": 403}}, "SendEmail")

    async def _record(*args):
        return None

    monkeypatch.setattr(ses_service, "_ses_client", lambda: _Client())
    monkeypatch.setattr(tasks_security_email, "_record_delivery", _record)
    monkeypatch.setattr(security_email, "mark_undeliverable", lambda *a: _record())
    caplog.set_level(logging.DEBUG)
    with pytest.raises(PermanentDeliveryError) as raised:
        tasks_security_email.send_security_email(
            "secret.person@mail.test", "security_code_registration", security_email.seal("secret.person@mail.test", "security_code_registration", {"code": "918273"})
        )
    assert raised.value.cause == "iam_denied"
    assert raised.value.__cause__ is None
    assert "secret.person" not in str(raised.value)
    assert "cause=iam_denied" in caplog.text
    assert "secret.person" not in caplog.text


# ── SEC-D01: no secret is ever a task argument ───────────────────────────────

_SECRET_KEYS = {"code", "token", "secret", "password", "otp"}


def _secret_args(source: str) -> list[int]:
    """Lines of dispatch calls whose args literal names a secret-looking key."""
    import ast

    hits: list[int] = []
    for node in ast.walk(ast.parse(source)):
        if not isinstance(node, ast.Call):
            continue
        func = node.func
        name = func.attr if isinstance(func, ast.Attribute) else getattr(func, "id", "")
        if name not in {"dispatch", "dispatch_after_commit", "dispatch_once_after_commit"}:
            continue
        for keyword in node.keywords:
            if keyword.arg not in {"args", "kwargs"}:
                continue
            for sub in ast.walk(keyword.value):
                if isinstance(sub, ast.Dict) and any(
                    isinstance(k, ast.Constant) and k.value in _SECRET_KEYS for k in sub.keys
                ):
                    hits.append(node.lineno)
                if isinstance(sub, ast.keyword) and sub.arg in _SECRET_KEYS:
                    hits.append(node.lineno)
    return hits


def test_no_dispatch_in_the_app_passes_a_secret_as_an_argument() -> None:
    from pathlib import Path

    # Positive control: the scan finds the shape it exists for.
    assert _secret_args('dispatch("t", args=[{"code": "123456"}])') == [1]
    assert _secret_args('dispatch_after_commit(s, "t", kwargs={"token": x})') == [1]
    assert _secret_args('dispatch("t", args=[sealed])') == []
    files = sorted((Path(__file__).resolve().parents[1] / "app").rglob("*.py"))
    assert len(files) > 100
    offenders = {
        f"{path.name}:{line}"
        for path in files
        for line in _secret_args(path.read_text(encoding="utf-8"))
    }
    assert not offenders, f"a task argument names a secret: {sorted(offenders)}"
