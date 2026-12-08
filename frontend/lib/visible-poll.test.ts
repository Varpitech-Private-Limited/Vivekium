// @vitest-environment jsdom
//
// A hidden tab polls nothing, and the first tick after it comes back runs at
// once (CLOUD_WORKLOADS group 1, "Screen polling").

import { act, cleanup, renderHook } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { useVisibleInterval, whenVisible } from "./visible-poll";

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
});
