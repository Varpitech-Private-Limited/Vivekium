import { describe, expect, it, vi } from "vitest";

import { PREPARATION_POLL_MS, waitForPreparation, type PreparationState } from "./preparation";

const PREPARING: PreparationState = { status: "preparing", message: "Preparing your assessment" };

function scripted(...answers: Array<PreparationState | Error>) {
  const read = vi.fn(async () => {
    const next = answers.length > 1 ? answers.shift()! : answers[0];
    if (next instanceof Error) throw next;
    return next;
  });
  const waits: number[] = [];
  const sleep = vi.fn(async (ms: number) => {
    waits.push(ms);
  });
  return { read, sleep, waits };
}

describe("waitForPreparation", () => {
  it("backs off between polls and stops when the assessment is ready", async () => {
    const ready: PreparationState = { status: "ready", message: null };
    const { read, sleep, waits } = scripted(PREPARING, PREPARING, PREPARING, PREPARING, PREPARING, ready);
    const state = await waitForPreparation("link-1", { read, sleep });
    expect(state).toEqual(ready);
    expect(read).toHaveBeenCalledTimes(6);
    expect(waits).toEqual([...PREPARATION_POLL_MS, 15000, 15000]);
  });

  it("stops on a failed preparation and returns its message", async () => {
    const failed: PreparationState = { status: "failed", message: "We could not prepare your assessment." };
    const { read, sleep } = scripted(PREPARING, failed);
    expect(await waitForPreparation("link-1", { read, sleep })).toEqual(failed);
    expect(read).toHaveBeenCalledTimes(2);
  });

  it("keeps waiting through a read that did not arrive", async () => {
    const ready: PreparationState = { status: "ready", message: null };
    const { read, sleep } = scripted(new Error("offline"), ready);
    expect(await waitForPreparation("link-1", { read, sleep })).toEqual(ready);
  });

  it("stops asking once cancelled", async () => {
    let cancelled = false;
    const { read, sleep } = scripted(PREPARING);
    sleep.mockImplementation(async () => {
      cancelled = read.mock.calls.length >= 2;
    });
    expect(await waitForPreparation("link-1", { read, sleep, isCancelled: () => cancelled })).toBeNull();
    expect(read).toHaveBeenCalledTimes(2);
  });
});
