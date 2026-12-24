/**
 * Fullscreen and focus tracking (proctoring spec 4.2, first two rows).
 *
 * Two different questions, kept apart because they have different debounces:
 *
 *   FULLSCREEN_EXITED   reported the moment the document leaves fullscreen,
 *                       no debounce. Leaving fullscreen is a deliberate act.
 *   WINDOW_FOCUS_LOST   reported when the candidate comes BACK, with how long
 *                       they were away, and only when that was at least
 *                       `focus_loss_ignore_under_seconds`. A notification
 *                       stealing focus for half a second is not leaving the
 *                       assessment, and the server applies the same rule
 *                       again because the client's clock is not trusted.
 *
 * "Away" is one state computed from two signals, the tab being hidden and the
 * window losing focus, because a candidate can leave either way and the
 * browser fires a different pair of events for each.
 *
 * Fullscreen can only be REQUESTED from a user gesture, so this module never
 * requests it on its own; the shell calls `requestFullscreen` from the Start
 * button and from the "Return to fullscreen" button. Each time fullscreen is
 * entered the keyboard lock is asked for where the browser has it
 * (`navigator.keyboard.lock`, Chrome and Edge in fullscreen): it lets the page
 * see shortcuts such as Ctrl+W that the browser would otherwise take. It is
 * not available everywhere and the interview does not depend on it.
 *
 * The shell is told when fullscreen is left or entered (`onFullscreenChange`)
 * and when the candidate came back from another tab or window
 * (`onReturned`), so it can say "Other tabs or windows are not allowed." each
 * time. Telling is all: the interview is never ended here.
 */
import type { EventDraft } from "./events";

export interface FocusHandle {
  release(): void;
  isFullscreen(): boolean;
  requestFullscreen(): Promise<boolean>;
  /** True while the lockdown expects the document to be fullscreen. */
  installed(): boolean;
}

export interface FocusOptions {
  ignoreUnderMs: number;
  onEvent: (draft: EventDraft) => void;
  onFullscreenChange?: (fullscreen: boolean) => void;
  /** The candidate is back after being away at least `ignoreUnderMs`. */
  onReturned?: () => void;
  document?: Document;
  window?: Window;
  now?: () => number;
}

export function isFullscreenSupported(doc: Document = document): boolean {
  return typeof doc.documentElement.requestFullscreen === "function";
}

type KeyboardLock = { keyboard?: { lock?: () => Promise<void> } };

/** Ask for the keyboard lock where the browser offers it. Unsupported is
 *  ordinary; a refusal is logged, because fullscreen and the lockdown still
 *  stand without it. */
export async function lockKeyboard(nav: Navigator): Promise<void> {
  const lock = (nav as Navigator & KeyboardLock).keyboard?.lock;
  if (typeof lock !== "function") return;
  try {
    await lock.call((nav as Navigator & KeyboardLock).keyboard);
  } catch (error) {
    console.warn("keyboard lock refused: " + (error instanceof Error ? error.message : "unknown"));
  }
}

export function watchFocus(options: FocusOptions): FocusHandle {
  const doc = options.document ?? document;
  const win = options.window ?? window;
  const now = options.now ?? Date.now;
  let awaySince: number | null = null;
  let released = false;

  const isAway = () => doc.visibilityState === "hidden" || (typeof doc.hasFocus === "function" && !doc.hasFocus());

  const reconcile = () => {
    const away = isAway();
    if (away && awaySince === null) {
      awaySince = now();
      return;
    }
    if (!away && awaySince !== null) {
      const duration = now() - awaySince;
      awaySince = null;
      if (duration >= options.ignoreUnderMs) {
        options.onEvent({
          event_type: "WINDOW_FOCUS_LOST",
          duration_ms: Math.round(duration),
          metadata: {},
        });
        options.onReturned?.();
      }
    }
  };

  const onFullscreenChange = () => {
    const fullscreen = Boolean(doc.fullscreenElement);
    if (!fullscreen) options.onEvent({ event_type: "FULLSCREEN_EXITED", metadata: {} });
    options.onFullscreenChange?.(fullscreen);
  };

  doc.addEventListener("visibilitychange", reconcile);
  win.addEventListener("blur", reconcile);
  win.addEventListener("focus", reconcile);
  doc.addEventListener("fullscreenchange", onFullscreenChange);

  return {
    isFullscreen: () => Boolean(doc.fullscreenElement),
    installed: () => !released,
    requestFullscreen: async () => {
      if (doc.fullscreenElement) return true;
      if (!isFullscreenSupported(doc)) return false;
      try {
        await doc.documentElement.requestFullscreen({ navigationUI: "hide" });
      } catch {
        // Refused without a user gesture, or by a browser policy. The caller
        // is told, and the next gesture is the next chance.
        return false;
      }
      await lockKeyboard(win.navigator);
      return true;
    },
    release: () => {
      released = true;
      doc.removeEventListener("visibilitychange", reconcile);
      win.removeEventListener("blur", reconcile);
      win.removeEventListener("focus", reconcile);
      doc.removeEventListener("fullscreenchange", onFullscreenChange);
    },
  };
}
