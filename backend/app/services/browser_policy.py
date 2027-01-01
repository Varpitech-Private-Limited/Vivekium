"""Which browsers may sit the interview: Google Chrome on a desktop or laptop
computer, or Safari on a Mac (owner, 2027-01-01). Only these two turn speech
into text through their own maker's service.

Read from the REQUEST HEADERS, never from a flag the page sends. The
User-Agent can be changed by a determined candidate, so this is a gate against
the wrong device or browser, not a security boundary. The client hints
(`Sec-CH-UA`, `Sec-CH-UA-Mobile`) are read when the browser sends them: Edge
and every other Chromium browser name themselves there.

WHAT THE HEADERS CANNOT SAY. Safari sends no client hints, and an iPad asks
for desktop sites by default, with the very User-Agent of a Mac. That iPad is
caught in the browser only (it has touch points, a Mac has none). A Chromium
browser that sends Chrome's own User-Agent and no hints looks like Chrome here
too; the page checks that as well.
"""
from __future__ import annotations

import re

#: What every route answers (422). The page knows the refusal by its code.
UNSUPPORTED_BROWSER_DETAIL = {
    "code": "unsupported_browser",
    "message": "This interview works only in Google Chrome on a desktop or laptop computer, "
    "or in Safari on a Mac. Open this link there to continue.",
}

#: Phones, tablets, and the browsers that add their own name to Chrome's or Safari's User-Agent.
_REFUSED_UA = re.compile(
    r"Mobile|Android|iPhone|iPad|iPod|Edg(e|A|iOS)?/|Firefox|FxiOS|CriOS|OPR/|OPX/|Opera|"
    r"SamsungBrowser|YaBrowser|Vivaldi|Brave|UCBrowser|Whale|DuckDuckGo|Ddg/|HeadlessChrome|Electron",
    re.IGNORECASE,
)
_CHROME_UA = re.compile(r"\bChrome/\d+")
_MAC_SAFARI_UA = re.compile(r"\(Macintosh;.*\bVersion/\d+[\d.]* Safari/\d+")


def is_supported_browser(
    user_agent: str | None, sec_ch_ua: str | None, sec_ch_ua_mobile: str | None
) -> bool:
    """True for desktop Chrome and for Safari on macOS. An empty user agent is refused."""
    ua = (user_agent or "").strip()
    if not ua or (sec_ch_ua_mobile or "").strip() == "?1" or _REFUSED_UA.search(ua):
        return False
    # Hints are sent by Chromium only, and only Chrome's own carry this brand.
    if sec_ch_ua and '"Google Chrome"' not in sec_ch_ua:
        return False
    return bool(_CHROME_UA.search(ua) or _MAC_SAFARI_UA.search(ua))
