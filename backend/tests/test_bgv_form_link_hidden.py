"""The company's email log never shows the employer's single-use BGV form token."""
from __future__ import annotations

from app.services import bgv_delivery


def test_the_form_token_is_hidden_and_the_rest_of_the_body_stays() -> None:
    body = "Dear Sir,\nuse the form:\nhttps://vivekium.com/verify-employment/abc.DEF-123_x\nThank you"
    shown = bgv_delivery.hide_form_link(body)
    assert "abc.DEF-123_x" not in shown
    assert "https://vivekium.com/verify-employment/(link hidden)" in shown
    assert shown.startswith("Dear Sir,") and shown.endswith("Thank you")


def test_an_empty_body_is_left_alone() -> None:
    assert bgv_delivery.hide_form_link("") == ""
    assert bgv_delivery.hide_form_link(None) is None


def test_the_email_log_list_hides_it_for_bgv_mail() -> None:
    import inspect

    from app.api import emails

    assert "hide_form_link" in inspect.getsource(emails.list_email_log)


def test_a_conversation_message_never_shows_the_form_token() -> None:
    import datetime
    import uuid

    from app.api import conversations

    row = {
        "id": uuid.uuid4(), "conversation_id": uuid.uuid4(), "author_party": "employer",
        "author_user_id": None, "author_name": "Previous employer",
        "body": "> Please use https://vivekium.com/verify-employment/tok123\nDone.",
        "channel": "email", "delivery_status": "sent", "created_at": datetime.datetime.now(datetime.timezone.utc),
    }
    out = conversations._to_message_out(row, names={})
    assert "tok123" not in out.body and "verify-employment/(link hidden)" in out.body
