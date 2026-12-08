// Every poller in this app waits here while its tab is hidden.
//
// WHY
// A forgotten tab that keeps asking the API keeps a function and the database
// awake for nobody (CLOUD_WORKLOADS group 1, "Screen polling"). So a poll runs
// only while the page is visible, and the first tick after the tab comes back
// runs at once, so what changed meanwhile is fetched without waiting a period.
//
// Two shapes, one rule: `whenVisible` for a poll written as a loop or a timer
// chain, `useVisibleInterval` for a poll that is simply "every N ms while this
// is true". The hook is built on `whenVisible`, so there is one implementation.

import * as React from "react";

/**
 * Resolves now when the page is visible, otherwise when it next becomes
 * visible. Also resolves when `signal` aborts, so a stopped poller lets go of
 * its listener; the caller checks its own cancellation after the await.
 */
export function whenVisible(signal?: AbortSignal): Promise<void> {
  return new Promise((resolve) => {
    if (
      typeof document === "undefined" ||
      document.visibilityState === "visible" ||
      signal?.aborted
    ) {
      resolve();
      return;
    }
    const settle = () => {
      if (document.visibilityState !== "visible" && !signal?.aborted) return;
      document.removeEventListener("visibilitychange", settle);
      signal?.removeEventListener("abort", settle);
      resolve();
    };
    document.addEventListener("visibilitychange", settle);
    signal?.addEventListener("abort", settle);
  });
}

/**
 * Call `callback` every `ms` while `enabled` and the page is visible.
 *
 * Ticks never overlap: the next period starts when the previous call settles.
 * A hidden tab holds no timer once the current period ends; it waits for
 * `visibilitychange` and then ticks at once. The callback receives a signal
 * that aborts when the poll stops (unmount, `enabled` false, `ms` changed), so
 * a slow answer can tell it arrived for a poll nobody is running any more.
 */
export function useVisibleInterval(
  callback: (signal: AbortSignal) => unknown,
  ms: number,
  enabled = true,
): void {
  const latest = React.useRef(callback);
  latest.current = callback;

  React.useEffect(() => {
    if (!enabled) return;
    const stop = new AbortController();
    let timer: ReturnType<typeof setTimeout> | undefined;
    const schedule = () => {
      timer = setTimeout(async () => {
        await whenVisible(stop.signal);
        if (stop.signal.aborted) return;
        try {
          await latest.current(stop.signal);
        } finally {
          // A failed tick is the callback's to report; the poll goes on.
          if (!stop.signal.aborted) schedule();
        }
      }, ms);
    };
    schedule();
    return () => {
      stop.abort();
      clearTimeout(timer);
    };
  }, [ms, enabled]);
}
