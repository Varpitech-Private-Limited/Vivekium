// Wake on intent (rebuild task 3.11).
//
// WHY
// The API function and the database sleep when nobody uses them, and waking
// the database takes about 15 seconds. A person typing into the sign-in or
// apply form will send it soon, so the first key press asks the API to wake
// (`/api/health/wake` runs one query). By the time the form is sent, both are
// up. One ping per four minutes at most: the database only closes an idle
// connection after five.

import * as React from "react";

export const WAKE_PATH = "/api/health/wake";
export const WAKE_INTERVAL_MS = 4 * 60 * 1000;

let lastWake = Number.NEGATIVE_INFINITY;

/** Sends the wake ping unless one went out in the last four minutes. */
export function wakeOnce(now: number = Date.now()): boolean {
  if (now - lastWake < WAKE_INTERVAL_MS) return false;
  lastWake = now;
  // The answer is not needed; a failed ping costs nothing and the form's own
  // request reports any real error.
  void fetch(WAKE_PATH, { cache: "no-store", credentials: "omit" }).catch(() => undefined);
  return true;
}

/** Test seam: forget the last ping. */
export function resetWakeForTests(): void {
  lastWake = Number.NEGATIVE_INFINITY;
}

/** Pings the API on the first key press or focus on this page, and again
 * after four minutes of continued typing. */
export function useWakeOnIntent(): void {
  React.useEffect(() => {
    const onIntent = () => {
      wakeOnce();
    };
    document.addEventListener("keydown", onIntent, true);
    document.addEventListener("focusin", onIntent, true);
    return () => {
      document.removeEventListener("keydown", onIntent, true);
      document.removeEventListener("focusin", onIntent, true);
    };
  }, []);
}
