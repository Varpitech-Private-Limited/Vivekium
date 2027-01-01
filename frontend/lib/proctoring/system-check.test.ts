// @vitest-environment jsdom
//
// Safari's own question about speech recognition is raised by the system
// check, before fullscreen, and only for a candidate who agreed to voice.

import { afterEach, describe, expect, it, vi } from "vitest";

import { fakeSpeech } from "@/lib/assessment/fake-recognition";

import { runSystemCheck } from "./system-check";

const SAFARI =
  "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.1 Safari/605.1.15";
const CHROME =
  "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/142.0.0.0 Safari/537.36";

function browser(userAgent: string) {
  const fake = fakeSpeech();
  vi.stubGlobal("webkitSpeechRecognition", fake.speech.Recognition);
  vi.stubGlobal("navigator", {
    userAgent,
    platform: "",
    mediaDevices: { getUserMedia: async () => ({ getTracks: () => [] }) },
  });
  return fake;
}

const check = (voiceAgreed: boolean) => runSystemCheck(async () => undefined, voiceAgreed);

afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

describe("Safari's question about speech recognition", () => {
  it("is raised in the check and the recognition ends as soon as it listens", async () => {
    const fake = browser(SAFARI);
    const result = check(true);
    await vi.waitFor(() => expect(fake.sessions).toHaveLength(1));
    fake.last().onstart?.();
    await expect(result).resolves.toBeTruthy();
    expect(fake.last().calls).toEqual(["start", "abort"]);
  });

  it("never holds the check up: refused, or not answered", async () => {
    vi.spyOn(console, "warn").mockImplementation(() => undefined);
    const refused = browser(SAFARI);
    const first = check(true);
    await vi.waitFor(() => expect(refused.sessions).toHaveLength(1));
    refused.last().onerror?.({ error: "not-allowed" });
    expect((await first).rows.find((row) => row.key === "microphone")?.passed).toBe(true);

    vi.useFakeTimers();
    const silent = browser(SAFARI);
    const second = check(true);
    await vi.advanceTimersByTimeAsync(15_000);
    await expect(second).resolves.toBeTruthy();
    expect(silent.last().calls).toContain("abort");
  });

  it("is never raised without the voice tick, nor in Chrome", async () => {
    const safari = browser(SAFARI);
    await check(false);
    expect(safari.sessions).toHaveLength(0);
    const chrome = browser(CHROME);
    await check(true);
    expect(chrome.sessions).toHaveLength(0);
  });
});
