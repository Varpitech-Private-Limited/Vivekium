// Waiting for a candidate's questions to be written (incident 2026-12-20).
//
// The page used to call the START every five seconds while it said
// "preparing". The start is a rate-limited write, so after ten calls the
// candidate saw "Too many requests" for ever. The wait now polls the cheap
// preparation read, backs off, and stops on the two terminal answers: `ready`
// (the caller starts once) and `failed` (the caller shows the message and a
// retry). Nothing here calls the start.

import { apiGet } from "@/lib/api";

export interface PreparationState {
  status: "preparing" | "ready" | "failed";
  message: string | null;
}

/** Seconds between polls, then the last one repeated: quick at first, when
 *  a short preparation finishes, and gentle after. */
export const PREPARATION_POLL_MS = [2000, 4000, 8000, 15000] as const;

export const preparationPath = (linkId: string) =>
  `/api/v2/assessments/conversations/links/${linkId}/preparation`;

export function pollDelay(attempt: number): number {
  return PREPARATION_POLL_MS[Math.min(attempt, PREPARATION_POLL_MS.length - 1)];
}

interface WaitOptions {
  read?: (linkId: string) => Promise<PreparationState>;
  sleep?: (ms: number) => Promise<void>;
  isCancelled?: () => boolean;
}

/** Poll until the preparation is `ready` or `failed`, and return that state.
 *  Returns null when cancelled. A read that fails (network) is waited out
 *  like a `preparing` answer: the next poll asks again. */
export async function waitForPreparation(
  linkId: string,
  {
    read = (id) => apiGet<PreparationState>(preparationPath(id)),
    sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms)),
    isCancelled = () => false,
  }: WaitOptions = {},
): Promise<PreparationState | null> {
  for (let attempt = 0; ; attempt += 1) {
    await sleep(pollDelay(attempt));
    if (isCancelled()) return null;
    let state: PreparationState | null = null;
    try {
      state = await read(linkId);
    } catch {
      // The poll is a read; one that did not arrive changes nothing.
      state = null;
    }
    if (isCancelled()) return null;
    if (state && state.status !== "preparing") return state;
  }
}
