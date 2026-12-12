/**
 * The events this client may emit, mirrored from
 * `backend/app/services/proctoring/catalog.py` (the entries with
 * `client_emittable=True`) with the consequence path the server assigns to
 * each.
 *
 * THE SERVER DECIDES. The path is carried here for ONE reason: an event on
 * Path A or Path P is flushed the moment it is queued rather than on the next
 * batch tick (`isImmediate`), because the session is about to end or pause and
 * the candidate should learn that from a screen and not from a request that
 * lands seconds later. The client never acts on a path itself; it requests,
 * the server issues.
 *
 * `lib/proctoring/server-contract.test.ts` reads the Python catalog and asserts
 * this table names exactly the client-emittable identifiers, so an event
 * added on one side without the other fails a test rather than a request.
 */

export type ConsequencePath = "A" | "B" | "C" | "P";

export const CLIENT_EVENTS = {
  // Path A: the monitoring itself was defeated.
  INTEGRITY_CHECK_FAILED: "A",
  // Path P: a lost camera or microphone pauses the assessment, so the session
  // recording stays complete.
  CAMERA_PERMISSION_LOST: "P",
  MIC_PERMISSION_LOST: "P",
  CAMERA_STREAM_FAILED: "P",
  MIC_STREAM_FAILED: "P",
  // Path B: an attempt to break the rules.
  FULLSCREEN_EXITED: "B",
  WINDOW_FOCUS_LOST: "B",
  BLOCKED_ACTION_ATTEMPTED: "B",
  // Path C: logged only.
  MULTIPLE_DISPLAYS_DETECTED: "C",
  SESSION_QUALITY_DEGRADED: "C",
  INTEGRITY_CHECK_WARNING: "C",
  CAMERA_STREAM_INTERRUPTED: "C",
  MIC_STREAM_INTERRUPTED: "C",
  // Every lost device is live again; the server closes the open pause.
  DEVICE_RECOVERED: "C",
} as const satisfies Record<string, ConsequencePath>;

export type ClientEventType = keyof typeof CLIENT_EVENTS;

/**
 * Whether the queue posts this event the moment it is queued rather than on
 * the next batch tick. Path A because the session is ending; Path P because
 * the assessment is being paused and the candidate should see the grace
 * begin now, not three seconds after their camera went dark; and the recovery
 * because the pause should lift the moment the device is back.
 */
export function isImmediate(eventType: ClientEventType): boolean {
  const path = CLIENT_EVENTS[eventType];
  return path === "A" || path === "P" || eventType === "DEVICE_RECOVERED";
}
