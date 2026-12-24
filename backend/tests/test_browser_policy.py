"""Only desktop Chrome or Microsoft Edge sits the interview, read from the
request headers and never from the page's own flag (`services/browser_policy`)."""
from __future__ import annotations

import pytest

from app.services.browser_policy import UNSUPPORTED_BROWSER_DETAIL, is_supported_browser

CHROME = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)
EDGE = CHROME + " Edg/131.0.0.0"
MAC_CHROME = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)
CHROME_BRANDS = '"Chromium";v="131", "Google Chrome";v="131", "Not_A Brand";v="24"'


@pytest.mark.parametrize("ua,brands", [(CHROME, CHROME_BRANDS), (EDGE, None), (MAC_CHROME, None)])
def test_desktop_chrome_and_edge_are_admitted(ua, brands) -> None:
    assert is_supported_browser(ua, brands, "?0")


@pytest.mark.parametrize(
    "ua,brands,mobile",
    [
        ("", None, None),
        (None, None, None),
        (CHROME, None, "?1"),
        ("Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) "
         "Chrome/131.0.0.0 Mobile Safari/537.36", None, None),
        ("Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 "
         "(KHTML, like Gecko) CriOS/131.0 Mobile/15E148 Safari/604.1", None, None),
        ("Mozilla/5.0 (iPad; CPU OS 17_0 like Mac OS X) AppleWebKit/605.1.15 "
         "(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1", None, None),
        ("Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:133.0) Gecko/20100101 Firefox/133.0",
         None, None),
        ("Mozilla/5.0 (Macintosh; Intel Mac OS X 14_0) AppleWebKit/605.1.15 "
         "(KHTML, like Gecko) Version/17.0 Safari/605.1.15", None, None),
        (CHROME + " OPR/115.0.0.0", None, None),
        (CHROME, '"Brave";v="131", "Chromium";v="131", "Not_A Brand";v="24"', "?0"),
        ("curl/8.4.0", None, None),
    ],
    ids=["empty", "none", "mobile-hint", "android", "iphone", "ipad", "firefox", "safari",
         "opera", "brave", "curl"],
)
def test_phones_and_other_browsers_are_refused(ua, brands, mobile) -> None:
    assert not is_supported_browser(ua, brands, mobile)


def test_the_refusal_says_where_to_open_it() -> None:
    assert "Chrome or Microsoft Edge" in UNSUPPORTED_BROWSER_DETAIL
    assert "\u2014" not in UNSUPPORTED_BROWSER_DETAIL
