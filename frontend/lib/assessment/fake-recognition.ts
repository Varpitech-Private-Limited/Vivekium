// A browser's speech recognition for tests: it hears only what a test says.
// Real recognition is never exercised here (docs/verification/VOICE_MIC_TEST_SHEET.md).
import type { Recognition, RecognitionClass, Speech } from "./recogniser";

export interface FakeSession extends Recognition {
  calls: string[];
  /** The whole result list, as the browser sends it every time. */
  results(...results: [transcript: string, isFinal: boolean][]): void;
}

/** `modern` is Chrome with on-device speech; without it, the class is Safari's. */
export function fakeSpeech(modern?: { available: string }) {
  const sessions: FakeSession[] = [];
  const phrases: { phrase: string; boost?: number }[] = [];
  let failStart: Error | null = null;

  class Fake {
    lang = "";
    continuous = false;
    interimResults = false;
    onstart: Recognition["onstart"] = null;
    onresult: Recognition["onresult"] = null;
    onerror: Recognition["onerror"] = null;
    onend: Recognition["onend"] = null;
    calls: string[] = [];
    constructor() {
      if (modern) Object.assign(this, { processLocally: false, phrases: [], unspokenPunctuation: false });
      sessions.push(this as unknown as FakeSession);
    }
    start() {
      this.calls.push("start");
      if (failStart) throw failStart;
    }
    stop() {
      this.calls.push("stop");
    }
    abort() {
      this.calls.push("abort");
    }
    results(...results: [string, boolean][]) {
      this.onresult?.({ results: results.map(([transcript, isFinal]) => ({ isFinal, 0: { transcript } })) });
    }
  }
  if (modern) Object.assign(Fake, { available: async () => modern.available });
  class Phrase {
    constructor(phrase: string, boost?: number) {
      phrases.push({ phrase, boost });
    }
  }
  return {
    speech: { Recognition: Fake as unknown as RecognitionClass, Phrase: modern ? Phrase : undefined } as Speech,
    sessions,
    phrases,
    last: () => sessions[sessions.length - 1],
    failStart: (error: Error) => {
      failStart = error;
    },
  };
}
