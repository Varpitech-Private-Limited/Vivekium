/**
 * The system check: four questions, each answered pass or fail with a
 * plain-language fix. The assessment does not begin until every row passes.
 * The camera and microphone streams it opened are kept, so the session starts
 * on them without asking the browser twice.
 */
import { type DeviceContextIn, type SystemCheckIn } from "./api";
import { isPermissionDenied, openDevice } from "./devices";
import { isExtended } from "./displays";
import { isFullscreenSupported } from "./focus";

export type CheckKey = keyof SystemCheckIn;

export interface CheckRow {
  key: CheckKey;
  label: string;
  passed: boolean | null;
  /** What to do about it. Present only when the row failed. */
  fix: string | null;
}

export const CHECK_LABELS: Record<CheckKey, string> = {
  camera: "Camera available and permission granted",
  microphone: "Microphone available and permission granted",
  browser_supported: "Browser supported",
  fullscreen_supported: "Fullscreen supported",
};

export const CHECK_ORDER: CheckKey[] = [
  "camera",
  "microphone",
  "browser_supported",
  "fullscreen_supported",
];

export const FIX_INSTRUCTIONS = {
  camera_denied:
    "Allow camera access for this site in your browser's address bar or site settings, then try again.",
  camera_missing:
    "No camera could be opened. Connect a webcam, close any other app that is using it, then try again.",
  microphone_denied:
    "Allow microphone access for this site in your browser's address bar or site settings, then try again.",
  microphone_missing:
    "No microphone could be opened. Connect one, close any other app that is using it, then try again.",
  browser:
    "This browser cannot run the assessment. Use a current version of Chrome, Edge or Firefox on a laptop or desktop computer.",
  fullscreen:
    "This browser cannot enter fullscreen. Use a current version of Chrome, Edge or Firefox, not an embedded or in-app browser.",
} as const;

export interface SystemCheckOutcome {
  rows: CheckRow[];
  payload: SystemCheckIn;
  allPassed: boolean;
  camera: MediaStream | null;
  microphone: MediaStream | null;
  deviceContext: DeviceContextIn;
}

export function isBrowserSupported(win: Window = window): boolean {
  const nav = win.navigator;
  // `MediaRecorder` is an ambient declaration rather than a member of `Window`.
  const globals = win as unknown as Record<string, unknown>;
  return Boolean(
    nav.mediaDevices &&
      typeof nav.mediaDevices.getUserMedia === "function" &&
      typeof globals.MediaRecorder === "function"
  );
}

export function buildRows(payload: SystemCheckIn, fixes: Partial<Record<CheckKey, string>>): CheckRow[] {
  return CHECK_ORDER.map((key) => ({
    key,
    label: CHECK_LABELS[key],
    passed: payload[key],
    fix: payload[key] ? null : (fixes[key] ?? null),
  }));
}

function deviceContext(win: Window, camera: MediaStream | null): DeviceContextIn {
  const settings = camera?.getVideoTracks()[0]?.getSettings();
  const nav = win.navigator as Navigator & { userAgentData?: { platform?: string } };
  return {
    user_agent: nav.userAgent.slice(0, 400),
    platform: (nav.userAgentData?.platform ?? nav.platform ?? "").slice(0, 100),
    screen_count: isExtended(win) ? 2 : 1,
    screen_width: win.screen.width || null,
    screen_height: win.screen.height || null,
    camera_width: settings?.width ?? null,
    camera_height: settings?.height ?? null,
    hardware_concurrency: nav.hardwareConcurrency || null,
  };
}

/**
 * Run the checks. Streams the check opened are RETURNED, not released, so the
 * session can start on them; the caller releases them if the candidate never
 * starts.
 */
export async function runSystemCheck(win: Window = window): Promise<SystemCheckOutcome> {
  const fixes: Partial<Record<CheckKey, string>> = {};
  const nav = win.navigator;

  const browserSupported = isBrowserSupported(win);
  if (!browserSupported) fixes.browser_supported = FIX_INSTRUCTIONS.browser;
  const fullscreenSupported = isFullscreenSupported(win.document);
  if (!fullscreenSupported) fixes.fullscreen_supported = FIX_INSTRUCTIONS.fullscreen;

  let camera: MediaStream | null = null;
  let microphone: MediaStream | null = null;
  if (browserSupported) {
    try {
      camera = await openDevice("camera", nav);
    } catch (error) {
      fixes.camera = isPermissionDenied(error) ? FIX_INSTRUCTIONS.camera_denied : FIX_INSTRUCTIONS.camera_missing;
    }
    try {
      microphone = await openDevice("microphone", nav);
    } catch (error) {
      fixes.microphone = isPermissionDenied(error)
        ? FIX_INSTRUCTIONS.microphone_denied
        : FIX_INSTRUCTIONS.microphone_missing;
    }
  } else {
    fixes.camera = FIX_INSTRUCTIONS.browser;
    fixes.microphone = FIX_INSTRUCTIONS.browser;
  }

  const payload: SystemCheckIn = {
    camera: camera !== null,
    microphone: microphone !== null,
    browser_supported: browserSupported,
    fullscreen_supported: fullscreenSupported,
  };
  const rows = buildRows(payload, fixes);
  return {
    rows,
    payload,
    allPassed: rows.every((row) => row.passed === true),
    camera,
    microphone,
    deviceContext: deviceContext(win, camera),
  };
}

export function releaseOutcome(outcome: SystemCheckOutcome): void {
  outcome.camera?.getTracks().forEach((track) => track.stop());
  outcome.microphone?.getTracks().forEach((track) => track.stop());
}
