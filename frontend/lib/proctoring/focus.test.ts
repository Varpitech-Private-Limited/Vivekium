// @vitest-environment jsdom
//
// Fullscreen and focus: leaving is recorded and told to the shell, and the
// keyboard lock is asked for once fullscreen is entered, where it exists.

import { afterEach, describe, expect, it, vi } from "vitest";

import type { EventDraft } from "./events";
import { lockKeyboard, watchFocus, type FocusHandle } from "./focus";

let handle: FocusHandle | null = null;

afterEach(() => {
  handle?.release();
  handle = null;
  Object.defineProperty(document, "fullscreenElement", { value: null, configurable: true });
  Reflect.deleteProperty(navigator, "keyboard");
});

function setFullscreen(element: Element | null) {
  Object.defineProperty(document, "fullscreenElement", { value: element, configurable: true });
}

describe("fullscreen", () => {
  it("records leaving fullscreen and tells the shell both ways", () => {
    const events: EventDraft[] = [];
    const changes: boolean[] = [];
    handle = watchFocus({ ignoreUnderMs: 2000, onEvent: (draft) => events.push(draft), onFullscreenChange: (v) => changes.push(v) });
    setFullscreen(document.documentElement);
    document.dispatchEvent(new Event("fullscreenchange"));
    setFullscreen(null);
    document.dispatchEvent(new Event("fullscreenchange"));
    expect(changes).toEqual([true, false]);
    expect(events.map((event) => event.event_type)).toEqual(["FULLSCREEN_EXITED"]);
  });

  it("asks for the keyboard lock once fullscreen is entered", async () => {
    const lock = vi.fn().mockResolvedValue(undefined);
    Object.defineProperty(navigator, "keyboard", { value: { lock }, configurable: true });
    document.documentElement.requestFullscreen = vi.fn(async () => setFullscreen(document.documentElement));
    handle = watchFocus({ ignoreUnderMs: 2000, onEvent: () => undefined });
    await expect(handle.requestFullscreen()).resolves.toBe(true);
    expect(lock).toHaveBeenCalledTimes(1);
  });

  it("goes on without the keyboard lock where the browser has none, or refuses it", async () => {
    await expect(lockKeyboard(navigator)).resolves.toBeUndefined();
    const warn = vi.spyOn(console, "warn").mockImplementation(() => undefined);
    Object.defineProperty(navigator, "keyboard", { value: { lock: vi.fn().mockRejectedValue(new Error("no")) }, configurable: true });
    await expect(lockKeyboard(navigator)).resolves.toBeUndefined();
    expect(warn).toHaveBeenCalled();
    warn.mockRestore();
  });
});

describe("leaving the window", () => {
  it("is recorded on return with how long, and told to the shell", () => {
    let clock = 0;
    let focused = true;
    vi.spyOn(document, "hasFocus").mockImplementation(() => focused);
    const events: EventDraft[] = [];
    let returned = 0;
    handle = watchFocus({
      ignoreUnderMs: 2000,
      now: () => clock,
      onEvent: (draft) => events.push(draft),
      onReturned: () => {
        returned += 1;
      },
    });
    focused = false;
    window.dispatchEvent(new Event("blur"));
    clock = 5000;
    focused = true;
    window.dispatchEvent(new Event("focus"));
    expect(events).toEqual([{ event_type: "WINDOW_FOCUS_LOST", duration_ms: 5000, metadata: {} }]);
    expect(returned).toBe(1);
  });
});
