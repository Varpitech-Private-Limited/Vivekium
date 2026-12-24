"""Which browsers may sit the interview: desktop Chrome or Microsoft Edge only.

Read from the REQUEST HEADERS, never from a flag the page sends. The
User-Agent can be changed by a determined candidate, so this is a gate against
the wrong device or browser, not a security boundary; the client hints
(`Sec-CH-UA`, `Sec-CH-UA-Mobile`) are read when the browser sends them.
"""
from __future__ import annotations

import re

UNSUPPORTED_BROWSER_DETAIL = (
    "This interview works only in Chrome or Microsoft Edge on a desktop or "
    "laptop computer. Open this link there to continue."
)

#: Phones, tablets and the browsers that are not Chrome or Edge, in the UA.
_REFUSED_UA = re.compile(
    r"Mobile|Android|iPhone|iPad|iPod|Firefox|FxiOS|CriOS|EdgiOS|OPR/|Opera|"
    r"SamsungBrowser|YaBrowser|Vivaldi|Brave",
    re.IGNORECASE,
)
_CHROMIUM_UA = re.compile(r"(Chrome|Edg)/\d+")
#: Brands in `Sec-CH-UA` that are Chromium but not Chrome or Edge.
_REFUSED_BRANDS = re.compile(r"Brave|Opera|Vivaldi|Yandex|Samsung", re.IGNORECASE)


def is_supported_browser(
    user_agent: str | None, sec_ch_ua: str | None, sec_ch_ua_mobile: str | None
) -> bool:
    """True for desktop Chrome or Edge. An empty user agent is refused."""
    ua = (user_agent or "").strip()
    if not ua:
        return False
    if (sec_ch_ua_mobile or "").strip() == "?1":
        return False
    if _REFUSED_UA.search(ua) or not _CHROMIUM_UA.search(ua):
        return False
    return not (sec_ch_ua and _REFUSED_BRANDS.search(sec_ch_ua))
