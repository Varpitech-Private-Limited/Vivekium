// @vitest-environment jsdom
//
// A hidden tab polls nothing, and the first tick after it comes back runs at
// once (CLOUD_WORKLOADS group 1, "Screen polling").

import { act, cleanup, renderHook } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { backoffDelay, useVisibleInterval, whenVisible } from "./visible-poll";
import { markInteraction, resetInteractions } from "./user-activity";

let visibility: DocumentVisibilityState = "visible";

function setVisibility(next: DocumentVisibilityState) {
  visibility = next;
  document.dispatchEvent(new Event("visibilitychange"));
}

beforeEach(() => {
  vi.useFakeTimers();
  visibility = "visible";
  Object.defineProperty(document, "visibilityState", {
    configurable: true,
    get: () => visibility,
  });
});
afterEach(() => {
  cleanup();
  vi.useRealTimers();
});

describe("whenVisible", () => {
  it("resolves at once on a visible page", async () => {
    await expect(whenVisible()).resolves.toBeUndefined();
  });

  it("waits for the tab to come back", async () => {
    visibility = "hidden";
    let done = false;
    void whenVisible().then(() => {
      done = true;
    });
    await Promise.resolve();
    expect(done).toBe(false);
    setVisibility("visible");
    await Promise.resolve();
    expect(done).toBe(true);
  });

  it("lets go when its signal aborts", async () => {
    visibility = "hidden";
    const stop = new AbortController();
    const waiting = whenVisible(stop.signal);
    stop.abort();
    await expect(waiting).resolves.toBeUndefined();
  });
});

describe("useVisibleInterval", () => {
  it("ticks every period while visible", async () => {
    const tick = vi.fn();
    renderHook(() => useVisibleInterval(tick, 1000));
    await act(() => vi.advanceTimersByTimeAsync(3000));
    expect(tick).toHaveBeenCalledTimes(3);
  });

  it("stops while hidden and ticks at once on return", async () => {
    const tick = vi.fn();
    renderHook(() => useVisibleInterval(tick, 1000));
    act(() => setVisibility("hidden"));
    await act(() => vi.advanceTimersByTimeAsync(60_000));
    expect(tick).not.toHaveBeenCalled();
    expect(vi.getTimerCount()).toBe(0);

    await act(async () => setVisibility("visible"));
    expect(tick).toHaveBeenCalledTimes(1);
    await act(() => vi.advanceTimersByTimeAsync(1000));
    expect(tick).toHaveBeenCalledTimes(2);
  });

  it("does nothing when disabled and stops on unmount", async () => {
    const tick = vi.fn();
    const { rerender, unmount } = renderHook(
      ({ on }) => useVisibleInterval(tick, 1000, on),
      { initialProps: { on: false } },
    );
    await act(() => vi.advanceTimersByTimeAsync(5000));
    expect(tick).not.toHaveBeenCalled();

    rerender({ on: true });
    await act(() => vi.advanceTimersByTimeAsync(1000));
    expect(tick).toHaveBeenCalledTimes(1);
    unmount();
    await act(() => vi.advanceTimersByTimeAsync(5000));
    expect(tick).toHaveBeenCalledTimes(1);
  });

  it("never overlaps a slow tick", async () => {
    let finish: () => void = () => undefined;
    const tick = vi.fn(
      () => new Promise<void>((resolve) => (finish = resolve)),
    );
    renderHook(() => useVisibleInterval(tick, 1000));
    await act(() => vi.advanceTimersByTimeAsync(5000));
    expect(tick).toHaveBeenCalledTimes(1);
    await act(async () => finish());
    await act(() => vi.advanceTimersByTimeAsync(1000));
    expect(tick).toHaveBeenCalledTimes(2);
  });

  it("backs off after a failed tick and recovers after a good one", async () => {
    let fail = true;
    const tick = vi.fn(() => (fail ? false : true));
    renderHook(() => useVisibleInterval(tick, 1000));
    await act(() => vi.advanceTimersByTimeAsync(1000));
    expect(tick).toHaveBeenCalledTimes(1);
    // The failed tick doubles the wait (at least 1600 ms with jitter).
    await act(() => vi.advanceTimersByTimeAsync(1500));
    expect(tick).toHaveBeenCalledTimes(1);
    fail = false;
    await act(() => vi.advanceTimersByTimeAsync(1000));
    expect(tick).toHaveBeenCalledTimes(2);
    // A good tick returns the period to normal.
    await act(() => vi.advanceTimersByTimeAsync(1000));
    expect(tick).toHaveBeenCalledTimes(3);
  });

  it("treats a thrown error as a failed tick", async () => {
    const tick = vi.fn(() => {
      throw new Error("down");
    });
    renderHook(() => useVisibleInterval(tick, 1000));
    await act(() => vi.advanceTimersByTimeAsync(1000));
    await act(() => vi.advanceTimersByTimeAsync(1500));
    expect(tick).toHaveBeenCalledTimes(1);
  });

  it("stops for good when the tick answers stop", async () => {
    const tick = vi.fn(() => "stop");
    renderHook(() => useVisibleInterval(tick, 1000));
    await act(() => vi.advanceTimersByTimeAsync(10_000));
    expect(tick).toHaveBeenCalledTimes(1);
    expect(vi.getTimerCount()).toBe(0);
  });

  it("starts again for a new subject after a stop", async () => {
    const tick = vi.fn(() => "stop");
    const { rerender } = renderHook(
      ({ subject }) => useVisibleInterval(tick, 1000, true, { subject }),
      { initialProps: { subject: "a" } },
    );
    await act(() => vi.advanceTimersByTimeAsync(5000));
    expect(tick).toHaveBeenCalledTimes(1);
    rerender({ subject: "b" });
    await act(() => vi.advanceTimersByTimeAsync(5000));
    expect(tick).toHaveBeenCalledTimes(2);
  });

  it("pauses when idle and resumes on the next interaction", async () => {
    const tick = vi.fn();
    renderHook(() => useVisibleInterval(tick, 1000, true, { idleAfterMs: 5000 }));
    await act(() => vi.advanceTimersByTimeAsync(4000));
    expect(tick).toHaveBeenCalledTimes(4);
    await act(() => vi.advanceTimersByTimeAsync(10_000));
    const before = tick.mock.calls.length;
    await act(() => vi.advanceTimersByTimeAsync(10_000));
    expect(tick.mock.calls.length).toBe(before);
    await act(async () => {
      markInteraction();
      window.dispatchEvent(new Event("pointerdown"));
    });
    expect(tick.mock.calls.length).toBe(before + 1);
  });
});

describe("backoffDelay", () => {
  it("doubles, jitters within 20 percent and caps at a minute", () => {
    expect(backoffDelay(5000, 0)).toBe(5000);
    expect(backoffDelay(5000, 1, () => 0.5)).toBe(10_000);
    expect(backoffDelay(5000, 2, () => 0)).toBe(16_000);
    expect(backoffDelay(5000, 10, () => 1)).toBe(72_000);
  });
});
