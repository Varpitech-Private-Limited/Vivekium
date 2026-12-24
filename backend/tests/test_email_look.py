"""The email look (owner brief 2026-12-24, W-102): every email carries the
Vivekium logo, ink headings, violet links and pale violet accents on white.
No green, no cream, no serif, no navy."""

from app.services import email_render

COMPANY = "Circa Corp"
OLD_COLOURS = ("#1B2B4B", "#0F6B5C", "#F6F2EB", "#DDD6CB", "#5B6578", "#111827")


def _both() -> list[str]:
    body = "Hello,\n\nYour code:\n\n**660927**\n\n- one\n- two\n\nOpen it here:\nhttps://a.test/x"
    return [email_render.text_to_html(body, COMPANY), email_render.text_to_html(body, None)]


def test_every_email_carries_the_logo_by_absolute_url() -> None:
    for html in _both():
        assert html.count('<img src="https://vivekium.com/brand/vivekium-logo.png" alt="Vivekium"') == 1


def test_the_palette_and_type_are_violet_ink_figtree_and_outfit() -> None:
    for html in _both():
        assert "background:#FFFFFF" in html
        assert "font-family:Figtree,Arial,sans-serif" in html
        assert "color:#434A68" in html
        assert "font-family:Outfit,Arial,sans-serif;font-size:17px;font-weight:700;color:#060E36" in html
        assert '<a href="https://a.test/x" style="color:#7F43EC;font-weight:600">' in html
        assert "#F5F0FF" in html
        for old in OLD_COLOURS:
            assert old.lower() not in html.lower(), old
        assert "serif" not in html.replace("sans-serif", "") and "Fraunces" not in html


def test_the_wording_stays_header_body_and_footer() -> None:
    company, platform = _both()
    assert company.count(COMPANY) == 2
    assert f"Sent by Vivekium on behalf of {COMPANY}</div>" in company
    assert "Sent by Vivekium</div>" in platform and "on behalf of" not in platform
    assert company.count("<p ") == 4 and company.count("<li>") == 2
