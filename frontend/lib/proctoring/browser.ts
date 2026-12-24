/**
 * The browser gate: the interview runs only in Chrome or Microsoft Edge on a
 * desktop or laptop computer (owner spec section 7). It is asked before the
 * terms, so a candidate on a phone is told at once rather than after agreeing.
 *
 * User-Agent Client Hints first (`navigator.userAgentData`: its brands and
 * its `mobile` flag), the user agent string when the browser has no hints.
 * Chromium browsers that are not Chrome or Edge (Opera, Brave, Samsung
 * Internet, Vivaldi) announce themselves in the brands or the string and are
 * refused; Brave hides in both on some versions, which is why it also exposes
 * `navigator.brave`. The server refuses the same browsers at the consent route,
 * so this screen is the friendly half of a check the server enforces.
 */

export const BROWSER_REFUSED =
  "This interview works only in Chrome or Microsoft Edge on a desktop or laptop computer. Open this link there to continue.";

interface Brand {
  brand: string;
  version?: string;
}

type GateNavigator = Pick<Navigator, "userAgent"> & {
  userAgentData?: { brands?: Brand[]; mobile?: boolean };
  brave?: unknown;
  maxTouchPoints?: number;
  platform?: string;
};

const OTHER_CHROMIUM = /\b(OPR|Opera|Brave|SamsungBrowser|Vivaldi|YaBrowser|UCBrowser|Electron)\b/i;
const MOBILE_UA = /Android|iPhone|iPad|iPod|Mobile|Tablet|Silk|Kindle/i;

/** Whether this browser may sit the interview. */
export function isSupportedBrowser(nav: GateNavigator = navigator): boolean {
  if (nav.brave !== undefined) return false;
  const ua = nav.userAgent ?? "";
  if (OTHER_CHROMIUM.test(ua)) return false;
  // An iPad on iPadOS reports a Mac user agent; touch points give it away.
  if (/Macintosh/.test(ua) && (nav.maxTouchPoints ?? 0) > 1) return false;

  const hints = nav.userAgentData;
  if (hints && Array.isArray(hints.brands) && hints.brands.length > 0) {
    if (hints.mobile) return false;
    const names = hints.brands.map((entry) => entry.brand);
    if (names.some((name) => OTHER_CHROMIUM.test(name))) return false;
    return names.some((name) => name === "Google Chrome" || name === "Microsoft Edge");
  }

  if (MOBILE_UA.test(ua)) return false;
  // Edge says "Edg/"; Chrome says "Chrome/" and is not Edge. Firefox, Safari
  // and the iOS wrappers (CriOS, EdgiOS, FxiOS) never say "Chrome/" here.
  return /\bEdg\//.test(ua) || (/\bChrome\//.test(ua) && !/\bEdg[A-Za-z]*\//.test(ua));
}

/** A 422 from the consent route that refused the browser. */
export function isUnsupportedBrowserError(error: unknown): boolean {
  if (!error || typeof error !== "object" || (error as { status?: unknown }).status !== 422) return false;
  return JSON.stringify((error as { detail?: unknown }).detail ?? null).includes("unsupported_browser");
}
