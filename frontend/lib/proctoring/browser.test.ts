import { describe, expect, it } from "vitest";

import { ApiError } from "@/lib/api";

import { assessmentBrowser, isSupportedBrowser, isUnsupportedBrowserError } from "./browser";

const CHROME_WIN =
  "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36";
const EDGE_WIN = `${CHROME_WIN} Edg/131.0.0.0`;
const ANDROID_CHROME =
  "Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36";
const IPHONE_SAFARI =
  "Mozilla/5.0 (iPhone; CPU iPhone OS 18_1 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.1 Mobile/15E148 Safari/604.1";
const FIREFOX = "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:133.0) Gecko/20100101 Firefox/133.0";
const MAC_SAFARI =
  "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.1 Safari/605.1.15";
const OPERA = `${CHROME_WIN} OPR/115.0.0.0`;

const brands = (...names: string[]) => names.map((brand) => ({ brand, version: "131" }));

const CHROME_MAC =
  "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36";
const ANDROID_TABLET =
  "Mozilla/5.0 (Linux; Android 14; SM-X710) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36";

describe("the browser gate", () => {
  it("lets desktop Chrome in, with and without client hints", () => {
    for (const userAgent of [CHROME_WIN, CHROME_MAC]) {
      expect(assessmentBrowser({ userAgent, maxTouchPoints: 0 })).toBe("chrome");
      expect(
        assessmentBrowser({
          userAgent,
          userAgentData: { brands: brands("Chromium", "Google Chrome", "Not_A Brand"), mobile: false },
        })
      ).toBe("chrome");
    }
    // A Windows laptop with a touch screen is still a laptop.
    expect(isSupportedBrowser({ userAgent: CHROME_WIN, maxTouchPoints: 10 })).toBe(true);
  });

  it("lets Safari on a Mac in, and refuses an iPad that says it is one", () => {
    expect(assessmentBrowser({ userAgent: MAC_SAFARI, maxTouchPoints: 0 })).toBe("safari");
    expect(assessmentBrowser({ userAgent: MAC_SAFARI, maxTouchPoints: 5 })).toBeNull();
    expect(assessmentBrowser({ userAgent: IPHONE_SAFARI, maxTouchPoints: 5 })).toBeNull();
  });

  it("refuses Edge", () => {
    expect(isSupportedBrowser({ userAgent: EDGE_WIN })).toBe(false);
    expect(
      isSupportedBrowser({
        userAgent: EDGE_WIN,
        userAgentData: { brands: brands("Chromium", "Microsoft Edge"), mobile: false },
      })
    ).toBe(false);
  });

  it("refuses Android phones and tablets, whatever the hints say", () => {
    for (const userAgent of [ANDROID_CHROME, ANDROID_TABLET]) {
      expect(isSupportedBrowser({ userAgent })).toBe(false);
      expect(isSupportedBrowser({ userAgent, userAgentData: { brands: brands("Google Chrome"), mobile: false } })).toBe(false);
    }
    // "Request desktop site" hides Android in the string but not in the hints.
    expect(
      isSupportedBrowser({
        userAgent: CHROME_WIN,
        userAgentData: { brands: brands("Google Chrome"), mobile: false, platform: "Android" },
      })
    ).toBe(false);
    expect(
      isSupportedBrowser({ userAgent: CHROME_WIN, userAgentData: { brands: brands("Google Chrome"), mobile: true } })
    ).toBe(false);
  });

  it("refuses Firefox, Opera, Vivaldi, DuckDuckGo and Brave", () => {
    expect(isSupportedBrowser({ userAgent: FIREFOX })).toBe(false);
    expect(isSupportedBrowser({ userAgent: OPERA })).toBe(false);
    expect(isSupportedBrowser({ userAgent: `${CHROME_WIN} Vivaldi/7.0` })).toBe(false);
    expect(isSupportedBrowser({ userAgent: `${MAC_SAFARI} Ddg/18.1`, maxTouchPoints: 0 })).toBe(false);
    for (const name of ["Opera", "Brave", "Vivaldi"]) {
      expect(
        isSupportedBrowser({ userAgent: CHROME_WIN, userAgentData: { brands: brands("Chromium", name), mobile: false } }),
        name
      ).toBe(false);
    }
    expect(isSupportedBrowser({ userAgent: CHROME_WIN, brave: {} })).toBe(false);
  });

  it("recognises the server's refusal", () => {
    expect(isUnsupportedBrowserError(new ApiError(422, { detail: { code: "unsupported_browser" } }))).toBe(true);
    expect(isUnsupportedBrowserError(new ApiError(422, { detail: "Tick the box" }))).toBe(false);
    expect(isUnsupportedBrowserError(new ApiError(409, { detail: "unsupported_browser" }))).toBe(false);
  });
});
