/**
 * The events this client may emit, mirrored from
 * `backend/app/services/proctoring/catalog.py` (the entries with
 * `client_emittable=True`) with the consequence path the server assigns to
 * each.
 *
 * THE SERVER DECIDES. The path is carried here for ONE reason: an event on
 * Path A is flushed the moment it is queued rather than on the next batch tick
 * (`isImmediate`), because the session is about to end and the candidate
 * should learn that from a screen and not from a request that lands seconds
 * later. The client never acts on a path itself; it requests, the server
 * issues.
 *
 * No video device is opened and no microphone is monitored (owner spec
 * section 2), so the device events are the server's alone, kept for reports
 * already stored. Abusive input and prompt injection are recorded by the
 * server from the answers, never by this client.
 *
 * `lib/proctoring/server-contract.test.ts` reads the Python catalog and asserts
 * this table names exactly the client-emittable identifiers, so an event
 * added on one side without the other fails a test rather than a request.
 */

export type ConsequencePath = "A" | "B" | "C" | "P";

export const CLIENT_EVENTS = {
  // Path A: the monitoring itself was defeated.
  INTEGRITY_CHECK_FAILED: "A",
  // Path B: an attempt to break the rules.
  FULLSCREEN_EXITED: "B",
  WINDOW_FOCUS_LOST: "B",
  BLOCKED_ACTION_ATTEMPTED: "B",
  // Path C: logged only.
  MULTIPLE_DISPLAYS_DETECTED: "C",
  SESSION_QUALITY_DEGRADED: "C",
  INTEGRITY_CHECK_WARNING: "C",
  KEYBOARD_SHORTCUT_BLOCKED: "C",
} as const satisfies Record<string, ConsequencePath>;

export type ClientEventType = keyof typeof CLIENT_EVENTS;

/** Whether the queue posts this event the moment it is queued rather than on
 *  the next batch tick: Path A, because the session is ending. */
export function isImmediate(eventType: ClientEventType): boolean {
  return CLIENT_EVENTS[eventType] === "A";
}
