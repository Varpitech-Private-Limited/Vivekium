/**
 * The system check: four rows, each answered with a plain-language fix when
 * it fails. Browser, fullscreen and the connection must pass before the
 * interview starts. The microphone is optional and informational: without it
 * the candidate types, and the mic button says why it cannot listen. No video
 * device is ever asked for.
 *
 * The microphone is asked for here, once, so the permission prompt appears
 * before fullscreen rather than in the middle of the interview, which would
 * take the page out of fullscreen. Its stream is stopped at once; the browser's
 * own speech recognition opens the microphone when the candidate speaks.
 */
import { LANGUAGE, browserSpeech } from "@/lib/assessment/recogniser";

import { type DeviceContextIn, type SystemCheckIn } from "./api";
import { BROWSER_REFUSED, assessmentBrowser, isSupportedBrowser } from "./browser";
import { isExtended } from "./displays";
import { isFullscreenSupported } from "./focus";

export type CheckKey = "browser_supported" | "fullscreen_supported" | "network" | "microphone";

export interface CheckRow {
  key: CheckKey;
  label: string;
  passed: boolean | null;
  /** A row the interview does not need: a failure is information, not a stop. */
  optional: boolean;
  /** What to do about it. Present only when the row failed. */
  fix: string | null;
}

export const CHECK_LABELS: Record<CheckKey, string> = {
  browser_supported: "Google Chrome on a desktop or laptop computer, or Safari on a Mac",
  fullscreen_supported: "Fullscreen supported",
  network: "Connection to Vivekium",
  microphone: "Microphone (optional)",
};

export const CHECK_ORDER: CheckKey[] = ["browser_supported", "fullscreen_supported", "network", "microphone"];

const OPTIONAL: ReadonlySet<CheckKey> = new Set<CheckKey>(["microphone"]);

export const FIX_INSTRUCTIONS = {
  browser: BROWSER_REFUSED,
  fullscreen:
    "This browser cannot enter fullscreen. Use a current version of Google Chrome, or of Safari on a Mac, not an embedded or in-app browser.",
  network: "We could not reach Vivekium. Check your internet connection, then check again.",
  microphone: "You can type your answers. To speak them, allow the microphone for this page in your browser, then check again.",
} as const;

export type CheckResults = Record<CheckKey, boolean>;

export interface SystemCheckOutcome {
  rows: CheckRow[];
  payload: SystemCheckIn;
  allPassed: boolean;
  deviceContext: DeviceContextIn;
}

export function buildRows(results: CheckResults): CheckRow[] {
  const fixFor: Record<CheckKey, string> = {
    browser_supported: FIX_INSTRUCTIONS.browser,
    fullscreen_supported: FIX_INSTRUCTIONS.fullscreen,
    network: FIX_INSTRUCTIONS.network,
    microphone: FIX_INSTRUCTIONS.microphone,
  };
  return CHECK_ORDER.map((key) => ({
    key,
    label: CHECK_LABELS[key],
    passed: results[key],
    optional: OPTIONAL.has(key),
    fix: results[key] ? null : fixFor[key],
  }));
}

/** Whether every row the interview needs has passed. */
export function requiredPassed(rows: CheckRow[]): boolean {
  return rows.every((row) => row.optional || row.passed === true);
}

function deviceContext(win: Window): DeviceContextIn {
  const nav = win.navigator as Navigator & { userAgentData?: { platform?: string } };
  return {
    user_agent: nav.userAgent.slice(0, 400),
    platform: (nav.userAgentData?.platform ?? nav.platform ?? "").slice(0, 100),
    screen_count: isExtended(win) ? 2 : 1,
    screen_width: win.screen.width || null,
    screen_height: win.screen.height || null,
    hardware_concurrency: nav.hardwareConcurrency || null,
  };
}

/** Ask for the microphone and let it go at once. False when there is none or
 *  the candidate said no; neither stops the interview. */
export async function microphoneAvailable(nav: Navigator): Promise<boolean> {
  if (!nav.mediaDevices || typeof nav.mediaDevices.getUserMedia !== "function") return false;
  try {
    const stream = await nav.mediaDevices.getUserMedia({ audio: true });
    stream.getTracks().forEach((track) => track.stop());
    return true;
  } catch (error) {
    console.warn("microphone not available: " + (error instanceof Error ? error.name : "unknown"));
    return false;
  }
}

/** How long the candidate may take over Safari's question. */
const SPEECH_QUESTION_MS = 15_000;

/**
 * Safari asks about speech recognition apart from the microphone. Raise the
 * question here, before fullscreen, by starting one recognition and ending it
 * as soon as it listens. Whatever happens, the check goes on: the mic button
 * says later why it cannot listen.
 */
export function raiseSpeechQuestion(win: Window): Promise<void> {
  const { Recognition } = browserSpeech(win);
  if (!Recognition || assessmentBrowser(win.navigator) !== "safari") return Promise.resolve();
  return new Promise((resolve) => {
    const asked = new Recognition();
    const done = () => {
      clearTimeout(timer);
      asked.onstart = asked.onerror = asked.onend = null;
      asked.abort();
      resolve();
    };
    const timer = setTimeout(done, SPEECH_QUESTION_MS);
    asked.lang = LANGUAGE;
    asked.onstart = asked.onerror = asked.onend = done;
    try {
      asked.start();
    } catch (error) {
      console.warn("speech recognition did not start: " + (error instanceof Error ? error.name : "unknown"));
      done();
    }
  });
}

/**
 * Run the checks. `voiceAgreed` is the candidate's own tick: without it no
 * recognition is ever started. `reachBackend` is a request to the backend that resolves
 * when the server answered; its failure is the network row.
 */
export async function runSystemCheck(
  reachBackend: () => Promise<unknown>,
  voiceAgreed: boolean,
  win: Window = window
): Promise<SystemCheckOutcome> {
  const browserSupported = isSupportedBrowser(win.navigator);
  const fullscreenSupported = isFullscreenSupported(win.document);
  const [network, microphone] = await Promise.all([
    reachBackend().then(
      () => true,
      () => false
    ),
    microphoneAvailable(win.navigator),
  ]);
  if (microphone && voiceAgreed) await raiseSpeechQuestion(win);
  const rows = buildRows({
    browser_supported: browserSupported,
    fullscreen_supported: fullscreenSupported,
    network,
    microphone,
  });
  return {
    rows,
    payload: { microphone, browser_supported: browserSupported, fullscreen_supported: fullscreenSupported },
    allPassed: requiredPassed(rows),
    deviceContext: deviceContext(win),
  };
}
