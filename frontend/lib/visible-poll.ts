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

import { ApiError } from "@/lib/api";
import { INTERACTION_EVENTS, lastInteractionAtMs } from "@/lib/user-activity";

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

/** The longest wait a failing poll backs off to. */
export const MAX_BACKOFF_MS = 60_000;

export interface VisibleIntervalOptions {
  /**
   * Pause when nobody has touched the page for this long (the page's own load
   * counts as a touch). The first interaction afterwards ticks at once. Unset
   * means a screen that waits for the server on its own (a grading run) keeps
   * polling without anyone clicking.
   */
  idleAfterMs?: number;
  /**
   * What is being polled. A new subject starts a new poll, so a stop or a
   * backoff one conversation earned is not served on the next.
   */
  subject?: string | null;
}

/** Delay before the tick after `failures` consecutive failed ones. */
export function backoffDelay(
  ms: number,
  failures: number,
  random: () => number = Math.random,
): number {
  if (failures <= 0) return ms;
  const grown = Math.min(ms * 2 ** failures, Math.max(ms, MAX_BACKOFF_MS));
  return Math.round(grown * (0.8 + random() * 0.4));
}

function whenInteracted(signal: AbortSignal): Promise<void> {
  return new Promise((resolve) => {
    const done = () => {
      for (const name of INTERACTION_EVENTS) window.removeEventListener(name, done);
      signal.removeEventListener("abort", done);
      resolve();
    };
    for (const name of INTERACTION_EVENTS) {
      window.addEventListener(name, done, { passive: true });
    }
    signal.addEventListener("abort", done);
  });
}

/**
 * Call `callback` every `ms` while `enabled` and the page is visible.
 *
 * Ticks never overlap: the next period starts when the previous call settles.
 * A hidden tab holds no timer once the current period ends; it waits for
 * `visibilitychange` and then ticks at once. The callback receives a signal
 * that aborts when the poll stops (unmount, `enabled` false, `ms` or `subject` changed), so
 * a slow answer can tell it arrived for a poll nobody is running any more.
 *
 * A callback that throws or returns `false` has failed: the next tick backs
 * off (doubling, jittered, capped at MAX_BACKOFF_MS), so a fleet of tabs does
 * not hammer a recovering backend at a fixed rate. One that returns `"stop"`
 * ends the poll: the answer was a definite 401, 403 or 404, which asking again
 * every period never changes. Anything else is a success.
 */
export function useVisibleInterval(
  callback: (signal: AbortSignal) => unknown,
  ms: number,
  enabled = true,
  options: VisibleIntervalOptions = {},
): void {
  const latest = React.useRef(callback);
  latest.current = callback;
  const { idleAfterMs, subject } = options;

  React.useEffect(() => {
    if (!enabled) return;
    const stop = new AbortController();
    const startedAt = Date.now();
    let timer: ReturnType<typeof setTimeout> | undefined;
    let failures = 0;
    const schedule = () => {
      timer = setTimeout(async () => {
        await whenVisible(stop.signal);
        if (stop.signal.aborted) return;
        if (idleAfterMs !== undefined) {
          const touched = Math.max(startedAt, lastInteractionAtMs());
          if (Date.now() - touched > idleAfterMs) {
            await whenInteracted(stop.signal);
            if (stop.signal.aborted) return;
          }
        }
        let outcome: unknown;
        try {
          outcome = await latest.current(stop.signal);
        } catch {
          outcome = false;
        }
        if (stop.signal.aborted || outcome === "stop") return;
        failures = outcome === false ? failures + 1 : 0;
        schedule();
      }, backoffDelay(ms, failures));
    };
    schedule();
    return () => {
      stop.abort();
      clearTimeout(timer);
    };
  }, [ms, enabled, idleAfterMs, subject]);
}

/**
 * What a poll's `catch` returns to the hook: a definite refusal (401, 403 or
 * 404) ends the poll, anything else (5xx, a dropped connection) backs off.
 */
export function pollFailure(error: unknown): false | "stop" {
  const status = error instanceof ApiError ? error.status : 0;
  return status === 401 || status === 403 || status === 404 ? "stop" : false;
}
