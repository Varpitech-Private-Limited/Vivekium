"""Only desktop Google Chrome, or Safari on a Mac, sits the interview (owner,
2027-01-01), read from the request headers and never from the page's own flag
(`services/browser_policy`)."""
from __future__ import annotations

import pytest

from app.api.assessment_conversation import UNSUPPORTED_BROWSER_DETAIL as API_DETAIL
from app.services.browser_policy import UNSUPPORTED_BROWSER_DETAIL, is_supported_browser

WIN = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
MAC = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/"
CHROME = WIN + "Chrome/131.0.0.0 Safari/537.36"
MAC_CHROME = MAC + "537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
LINUX_CHROME = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
CHROMEBOOK = "Mozilla/5.0 (X11; CrOS x86_64 14541.0.0) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
SAFARI = MAC + "605.1.15 (KHTML, like Gecko) Version/17.6 Safari/605.1.15"
SAFARI_26 = MAC + "605.1.15 (KHTML, like Gecko) Version/26.0 Safari/605.1.15"


def _brands(name: str | None) -> str:
    own = f'"{name}";v="131", ' if name else ""
    return f'"Chromium";v="131", {own}"Not_A Brand";v="24"'


@pytest.mark.parametrize("ua,brands,mobile", [
    pytest.param(CHROME, _brands("Google Chrome"), "?0", id="chrome-windows"),
    pytest.param(MAC_CHROME, _brands("Google Chrome"), "?0", id="chrome-mac"),
    pytest.param(LINUX_CHROME, _brands("Google Chrome"), "?0", id="chrome-linux"),
    pytest.param(CHROMEBOOK, _brands("Google Chrome"), "?0", id="chrome-chromebook"),
    pytest.param(CHROME, None, None, id="chrome-without-hints"),
    pytest.param(SAFARI, None, None, id="safari-17-mac"),
    pytest.param(SAFARI_26, None, None, id="safari-26-mac"),
])
def test_desktop_chrome_and_mac_safari_are_admitted(ua, brands, mobile) -> None:
    assert is_supported_browser(ua, brands, mobile)


IPHONE = "Mozilla/5.0 (iPhone; CPU iPhone OS 17_6 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) "
IPAD = "Mozilla/5.0 (iPad; CPU OS 17_6 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) "
ANDROID = "Mozilla/5.0 (Linux; Android 10; K) AppleWebKit/537.36 (KHTML, like Gecko) "


@pytest.mark.parametrize("ua,brands,mobile", [
    pytest.param("", None, None, id="empty"),
    pytest.param(None, None, None, id="none"),
    pytest.param("curl/8.4.0", None, None, id="curl"),
    pytest.param(CHROME + " Edg/131.0.0.0", _brands("Microsoft Edge"), "?0", id="edge"),
    pytest.param(CHROME + " Edg/131.0.0.0", None, None, id="edge-without-hints"),
    pytest.param(MAC_CHROME + " Edg/131.0.0.0", None, None, id="edge-mac"),
    pytest.param(CHROME, _brands("Microsoft Edge"), "?0", id="edge-brand-with-chromes-agent"),
    pytest.param(CHROME, _brands("Brave"), "?0", id="brave"),
    pytest.param(CHROME, _brands(None), "?0", id="plain-chromium"),
    pytest.param(CHROME + " OPR/115.0.0.0", _brands("Opera"), "?0", id="opera"),
    pytest.param(CHROME + " Vivaldi/7.0.3495.15", None, None, id="vivaldi"),
    pytest.param(CHROME, _brands("Vivaldi"), "?0", id="vivaldi-brand"),
    pytest.param(WIN + "Chrome/130.0.0.0 YaBrowser/24.12.0.0 Safari/537.36", None, None, id="yandex"),
    pytest.param(WIN + "HeadlessChrome/131.0.0.0 Safari/537.36", None, None, id="headless"),
    pytest.param("Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:133.0) Gecko/20100101 Firefox/133.0",
                 None, None, id="firefox-windows"),
    pytest.param("Mozilla/5.0 (Macintosh; Intel Mac OS X 10.15; rv:133.0) Gecko/20100101 Firefox/133.0",
                 None, None, id="firefox-mac"),
    pytest.param(SAFARI + " Ddg/17.6", None, None, id="duckduckgo-mac"),
    pytest.param(WIN.replace("537.36", "534.57.2") + "Version/5.1.7 Safari/534.57.2", None, None,
                 id="safari-windows"),
    pytest.param(CHROME, _brands("Google Chrome"), "?1", id="mobile-hint"),
    pytest.param(ANDROID + "Chrome/131.0.0.0 Mobile Safari/537.36", _brands("Google Chrome"), "?1", id="android-phone"),
    pytest.param(ANDROID + "Chrome/131.0.0.0 Safari/537.36", _brands("Google Chrome"), "?0", id="android-tablet"),
    pytest.param(ANDROID + "SamsungBrowser/27.0 Chrome/125.0.0.0 Mobile Safari/537.36", None, None, id="samsung"),
    pytest.param(ANDROID + "Chrome/131.0.0.0 Mobile Safari/537.36 EdgA/131.0.0.0", None, None, id="edge-android"),
    pytest.param(IPHONE + "Version/17.6 Mobile/15E148 Safari/604.1", None, None, id="safari-iphone"),
    pytest.param(IPHONE + "CriOS/131.0.6778.73 Mobile/15E148 Safari/604.1", None, None, id="chrome-iphone"),
    pytest.param(IPHONE + "FxiOS/133.0 Mobile/15E148 Safari/605.1.15", None, None, id="firefox-iphone"),
    pytest.param(IPHONE + "Version/17.0 EdgiOS/131.0 Mobile/15E148 Safari/604.1", None, None, id="edge-iphone"),
    pytest.param(IPAD + "Version/17.6 Mobile/15E148 Safari/604.1", None, None, id="safari-ipad"),
])
def test_phones_tablets_and_other_browsers_are_refused(ua, brands, mobile) -> None:
    assert not is_supported_browser(ua, brands, mobile)


def test_one_sentence_says_where_to_open_it_and_the_code_stays() -> None:
    assert UNSUPPORTED_BROWSER_DETAIL == (
        "This interview works only in Google Chrome on a desktop or laptop computer, "
        "or in Safari on a Mac. Open this link there to continue."
    )
    assert API_DETAIL == {"code": "unsupported_browser", "message": UNSUPPORTED_BROWSER_DETAIL}
