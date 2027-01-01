import * as React from "react";

/**
 * The Firebase SDK, loaded after the page rather than with it: on phones and
 * Safari it opens its sign-in iframe and Google's gapi as soon as it starts.
 * The first focus, key press or touch starts the load, and a page that offers
 * Google also starts it once the page is idle, because the popup must open
 * from the click itself. A failed load is forgotten, so the next try reloads.
 */
type FirebaseSdk = typeof import("@/lib/firebase-auth") & typeof import("@/lib/firebase");
let sdk: FirebaseSdk | null = null;
let load: Promise<FirebaseSdk> | null = null;
export function loadFirebase(): Promise<FirebaseSdk> {
  load ??= Promise.all([import("@/lib/firebase-auth"), import("@/lib/firebase")]).then(
    ([auth, app]) => (sdk = { ...auth, ...app }),
    (failure: unknown) => {
      load = null;
      throw failure;
    },
  );
  return load;
}

/** The SDK when it is already here. A click that opens the popup must not wait. */
export const loadedFirebase = (): FirebaseSdk | null => sdk;

const INTENT = ["focusin", "keydown", "pointerdown", "touchstart"] as const;

/** Starts the SDK load on the first sign of intent, or when idle if `idle`. */
export function useFirebaseOnIntent(idle: boolean): void {
  React.useEffect(() => {
    let timer: number | undefined;
    let stopped = false;
    const stop = () => {
      if (stopped) return;
      stopped = true;
      for (const type of INTENT) document.removeEventListener(type, start, true);
      window.removeEventListener("load", later);
      window.clearTimeout(timer);
    };
    const start = () => {
      stop();
      void loadFirebase().catch(() => undefined);
    };
    const later = () => {
      timer = window.setTimeout(start, 1000);
    };
    for (const type of INTENT) document.addEventListener(type, start, true);
    if (idle) {
      if (document.readyState === "complete") later();
      else window.addEventListener("load", later);
    }
    return stop;
  }, [idle]);
}
