/**
 * The events this client may send, mirrored from
 * `backend/app/services/proctoring/catalog.py` (the entries with
 * `client_emittable=True`).
 *
 * A NOTE IS ONLY A NOTE (owner, 2026-12-28). Every event here is a fact for
 * the Conversation notes: leaving the screen, a paste attempt, a second
 * screen, the page's own checks stopping. None warns the candidate and none
 * ends the conversation, so no event is posted ahead of the others. No camera
 * is used.
 *
 * The interviewer's conduct records, a second device and a whole
 * answer appearing at once are the server's alone.
 *
 * `lib/proctoring/server-contract.test.ts` reads the Python catalog and asserts
 * this list names exactly the client-emittable identifiers.
 */

export const CLIENT_EVENTS = [
  "WINDOW_FOCUS_LOST",
  "FULLSCREEN_EXITED",
  "BLOCKED_ACTION_ATTEMPTED",
  "MULTIPLE_DISPLAYS_DETECTED",
  "INTEGRITY_CHECK_WARNING",
] as const;

export type ClientEventType = (typeof CLIENT_EVENTS)[number];
