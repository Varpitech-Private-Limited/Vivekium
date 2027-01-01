/**
 * The browser gate: the interview runs in Google Chrome on a desktop or laptop
 * computer, or in Safari on a Mac (owner, 2027-01-01). Only these two turn
 * speech into text through their own maker. It is asked before the terms, so a
 * candidate on a phone is told at once rather than after agreeing.
 *
 * User-Agent Client Hints first (`navigator.userAgentData`), the user agent
 * string when the browser has none; Safari has none. Every other Chromium
 * browser names itself in the brands or the string and is refused; Brave hides
 * in both on some versions, which is why it also exposes `navigator.brave`.
 * The server refuses the same browsers at the consent route, except an iPad
 * that asks for desktop sites: it sends the headers of a Mac, and only its
 * touch points, seen here, give it away.
 */

export const BROWSER_REFUSED =
  "This interview works only in Google Chrome on a desktop or laptop computer, or in Safari on a Mac. Open this link there to continue.";

export type AssessmentBrowser = "chrome" | "safari";

interface Brand {
  brand: string;
  version?: string;
}

type GateNavigator = Pick<Navigator, "userAgent"> & {
  userAgentData?: { brands?: Brand[]; mobile?: boolean; platform?: string };
  brave?: unknown;
  maxTouchPoints?: number;
};

const OTHER_BROWSER =
  /\b(Edg|EdgA|EdgiOS|OPR|OPX|Opera|Brave|SamsungBrowser|Vivaldi|YaBrowser|UCBrowser|Whale|DuckDuckGo|Ddg|Electron|Firefox|FxiOS|CriOS)\b/i;
const MOBILE_UA = /Android|iPhone|iPad|iPod|Mobile|Tablet|Silk|Kindle/i;

/** Which of the two browsers this is, or null when the interview cannot run. */
export function assessmentBrowser(nav: GateNavigator = navigator): AssessmentBrowser | null {
  const ua = nav.userAgent ?? "";
  if (nav.brave !== undefined || OTHER_BROWSER.test(ua) || MOBILE_UA.test(ua)) return null;
  // An iPad on iPadOS reports a Mac user agent; a Mac has no touch screen.
  const mac = /\(Macintosh;/.test(ua);
  if (mac && (nav.maxTouchPoints ?? 0) > 1) return null;

  const hints = nav.userAgentData;
  if (hints?.brands?.length) {
    if (hints.mobile || hints.platform === "Android") return null;
    return hints.brands.some(({ brand }) => brand === "Google Chrome") ? "chrome" : null;
  }
  if (/\bChrome\/\d/.test(ua)) return "chrome";
  return mac && /\bVersion\/[\d.]+ Safari\/\d/.test(ua) ? "safari" : null;
}

/** Whether this browser may sit the interview. */
export function isSupportedBrowser(nav: GateNavigator = navigator): boolean {
  return assessmentBrowser(nav) !== null;
}

/** A 422 from the consent route that refused the browser. */
export function isUnsupportedBrowserError(error: unknown): boolean {
  if (!error || typeof error !== "object" || (error as { status?: unknown }).status !== 422) return false;
  return JSON.stringify((error as { detail?: unknown }).detail ?? null).includes("unsupported_browser");
}
