import { describe, expect, it } from "vitest";

import { ApiError } from "@/lib/api";

import { isSupportedBrowser, isUnsupportedBrowserError } from "./browser";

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

describe("the browser gate", () => {
  it("lets desktop Chrome in, with and without client hints", () => {
    expect(isSupportedBrowser({ userAgent: CHROME_WIN })).toBe(true);
    expect(
      isSupportedBrowser({
        userAgent: CHROME_WIN,
        userAgentData: { brands: brands("Chromium", "Google Chrome", "Not_A Brand"), mobile: false },
      })
    ).toBe(true);
  });

  it("lets desktop Edge in", () => {
    expect(isSupportedBrowser({ userAgent: EDGE_WIN })).toBe(true);
    expect(
      isSupportedBrowser({
        userAgent: EDGE_WIN,
        userAgentData: { brands: brands("Chromium", "Microsoft Edge"), mobile: false },
      })
    ).toBe(true);
  });

  it("refuses Chrome on Android", () => {
    expect(isSupportedBrowser({ userAgent: ANDROID_CHROME })).toBe(false);
    expect(
      isSupportedBrowser({
        userAgent: ANDROID_CHROME,
        userAgentData: { brands: brands("Chromium", "Google Chrome"), mobile: true },
      })
    ).toBe(false);
  });

  it("refuses Safari on an iPhone, a Mac and an iPad", () => {
    expect(isSupportedBrowser({ userAgent: IPHONE_SAFARI })).toBe(false);
    expect(isSupportedBrowser({ userAgent: MAC_SAFARI })).toBe(false);
    expect(isSupportedBrowser({ userAgent: MAC_SAFARI, maxTouchPoints: 5 })).toBe(false);
  });

  it("refuses Firefox, Opera and Brave", () => {
    expect(isSupportedBrowser({ userAgent: FIREFOX })).toBe(false);
    expect(isSupportedBrowser({ userAgent: OPERA })).toBe(false);
    expect(
      isSupportedBrowser({ userAgent: CHROME_WIN, userAgentData: { brands: brands("Chromium", "Opera"), mobile: false } })
    ).toBe(false);
    expect(isSupportedBrowser({ userAgent: CHROME_WIN, brave: {} })).toBe(false);
    expect(
      isSupportedBrowser({ userAgent: CHROME_WIN, userAgentData: { brands: brands("Chromium", "Brave"), mobile: false } })
    ).toBe(false);
  });

  it("recognises the server's refusal", () => {
    expect(isUnsupportedBrowserError(new ApiError(422, { detail: { code: "unsupported_browser" } }))).toBe(true);
    expect(isUnsupportedBrowserError(new ApiError(422, { detail: "Tick the box" }))).toBe(false);
    expect(isUnsupportedBrowserError(new ApiError(409, { detail: "unsupported_browser" }))).toBe(false);
  });
});
