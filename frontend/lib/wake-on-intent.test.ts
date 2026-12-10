// @vitest-environment jsdom
//
// The sign-in and apply pages wake the API while the person types (task 3.11).

import { cleanup, renderHook } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { WAKE_INTERVAL_MS, WAKE_PATH, resetWakeForTests, useWakeOnIntent, wakeOnce } from "./wake-on-intent";

const fetchMock = vi.fn(() => Promise.resolve(new Response("{}")));

beforeEach(() => {
  resetWakeForTests();
  fetchMock.mockClear();
  vi.stubGlobal("fetch", fetchMock);
});
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

describe("wake on intent", () => {
  it("pings once, then not again within four minutes", () => {
    expect(wakeOnce(0)).toBe(true);
    expect(wakeOnce(WAKE_INTERVAL_MS - 1)).toBe(false);
    expect(wakeOnce(WAKE_INTERVAL_MS)).toBe(true);
    expect(fetchMock).toHaveBeenCalledTimes(2);
    expect(fetchMock).toHaveBeenCalledWith(WAKE_PATH, { cache: "no-store", credentials: "omit" });
  });

  it("the first key press on the page sends the ping, later ones do not", () => {
    renderHook(() => useWakeOnIntent());
    expect(fetchMock).not.toHaveBeenCalled();
    document.dispatchEvent(new KeyboardEvent("keydown", { key: "a" }));
    document.dispatchEvent(new KeyboardEvent("keydown", { key: "b" }));
    expect(fetchMock).toHaveBeenCalledTimes(1);
  });

  it("stops listening when the page unmounts", () => {
    const { unmount } = renderHook(() => useWakeOnIntent());
    unmount();
    document.dispatchEvent(new KeyboardEvent("keydown", { key: "a" }));
    expect(fetchMock).not.toHaveBeenCalled();
  });
});
