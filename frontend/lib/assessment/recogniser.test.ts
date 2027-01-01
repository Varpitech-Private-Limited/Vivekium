// The recogniser against a fake browser. Headless browsers recognise nothing,
// so this proves the handling and never that a microphone works.
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { fakeSpeech } from "./fake-recognition";
import { EMPTY_TRIES, STOP_MS, startRecogniser } from "./recogniser";

beforeEach(() => void vi.useFakeTimers());
afterEach(() => {
  vi.useRealTimers();
  vi.restoreAllMocks();
});

const settle = () => vi.advanceTimersByTimeAsync(0);
const retry = () => vi.advanceTimersByTimeAsync(500);

async function start(fake = fakeSpeech(), terms: string[] = []) {
  const words: [string, boolean][] = [];
  const ends: (string | null)[] = [];
  const onLive = vi.fn();
  const mic = startRecogniser(fake.speech, terms, {
    onLive,
    onWords: (text, settled) => words.push([text, settled]),
    onEnd: (failure) => ends.push(failure),
  });
  await settle();
  /** What the box would hold, phrases in order. */
  const heard = () => {
    const settled = words.filter(([, done]) => done).map(([text]) => text);
    const [text, done] = words[words.length - 1] ?? ["", true];
    return [...settled, ...(done ? [] : [text])].filter(Boolean).join(" ");
  };
  return { fake, mic, words, ends, onLive, heard };
}

describe("listening", () => {
  it("starts inside the click in Safari, in Indian English, with live words", () => {
    const fake = fakeSpeech();
    startRecogniser(fake.speech, ["PostgreSQL"], { onLive: vi.fn(), onWords: vi.fn(), onEnd: vi.fn() });
    // No await in between: the call has already been made.
    expect(fake.last().calls).toEqual(["start"]);
    expect(fake.last()).toMatchObject({ lang: "en-IN", continuous: true, interimResults: true });
    expect(fake.phrases).toEqual([]);
  });

  it("hands over the phrase as it changes, then settled, then the next one", async () => {
    const { fake, words, onLive } = await start();
    fake.last().onstart?.();
    fake.last().results(["we moved", false]);
    fake.last().results(["we moved the queue", true]);
    fake.last().results(["we moved the queue", true], ["it", false], [" held", false]);
    expect(onLive).toHaveBeenCalledTimes(1);
    expect(words.filter(([text]) => text)).toEqual([["we moved", false], ["we moved the queue", true], ["it held", false]]);
  });

  it("keeps the words in order when a later result is final first", async () => {
    const { fake, heard } = await start();
    fake.last().results(["first", false], ["second", true]);
    expect(heard()).toBe("first second");
    fake.last().results(["first", true], ["second", true]);
    expect(heard()).toBe("first second");
  });
});

describe("the browser ending its own session", () => {
  it("opens a new one quietly, keeps what was shown and repeats nothing", async () => {
    const { fake, ends, onLive, heard } = await start();
    fake.last().onstart?.();
    fake.last().results(["we moved the queue", true], ["and it", false]);
    const first = fake.last();
    first.onend?.();
    await settle();
    expect(fake.sessions).toHaveLength(2);
    fake.last().onstart?.();
    fake.last().results(["held under load", true]);
    expect(heard()).toBe("we moved the queue and it held under load");
    expect(onLive).toHaveBeenCalledTimes(1);
    expect(ends).toEqual([]);
    // The old session is no longer listened to.
    expect(first.onresult).toBeNull();
  });

  it("carries on after an error that comes with no end, as Safari may send", async () => {
    const { fake, ends } = await start();
    fake.last().results(["we moved", true]);
    fake.last().onerror?.({ error: "aborted" });
    await settle();
    expect(fake.sessions).toHaveLength(2);
    expect(ends).toEqual([]);
  });

  it("drops a phrase that is handed over twice", async () => {
    const { fake, heard } = await start();
    fake.last().results(["We use FastAPI here.", true]);
    fake.last().results(["We use FastAPI here.", true], ["we use fastapi here", true]);
    fake.last().results(["We use FastAPI here.", true], ["we use fastapi here", true], ["we use FastAPI here daily", false]);
    expect(heard()).toBe("We use FastAPI here. daily");
  });

  it("gives up after a few sessions that heard nothing, and only then", async () => {
    const { fake, ends } = await start();
    for (let index = 1; index < EMPTY_TRIES; index += 1) {
      fake.last().onerror?.({ error: "no-speech" });
      await retry();
      expect(fake.sessions).toHaveLength(index + 1);
      expect(ends).toEqual([]);
    }
    fake.last().onend?.();
    expect(ends).toEqual(["no-speech"]);
    await retry();
    expect(fake.sessions).toHaveLength(EMPTY_TRIES);
  });

  it("counts the silences again after any word", async () => {
    const { fake, ends } = await start();
    for (let round = 0; round < 3; round += 1) {
      for (let index = 1; index < EMPTY_TRIES; index += 1) {
        fake.last().onend?.();
        await retry();
      }
      fake.last().results(["still here", true]);
      fake.last().onend?.();
      await retry();
    }
    expect(ends).toEqual([]);
  });
});

describe("stopping", () => {
  it("waits for the last words, then ends once", async () => {
    const { fake, mic, ends, heard } = await start();
    fake.last().results(["it held under", false]);
    mic.stop();
    expect(fake.last().calls).toContain("stop");
    fake.last().results(["it held under load", true]);
    fake.last().onend?.();
    expect(heard()).toBe("it held under load");
    expect(ends).toEqual([null]);
  });

  it("keeps what is shown when the browser never answers the stop", async () => {
    const { fake, mic, words, ends } = await start();
    fake.last().results(["it held under", false]);
    mic.stop();
    await vi.advanceTimersByTimeAsync(STOP_MS);
    expect(words[words.length - 1]).toEqual(["it held under", true]);
    expect(ends).toEqual([null]);
  });

  it("abort settles what is shown at once and lets nothing else in", async () => {
    const { fake, mic, words, ends } = await start();
    fake.last().results(["spoken", false]);
    const session = fake.last();
    mic.abort();
    session.results(["spoken late", true]);
    mic.abort();
    expect(words).toEqual([["spoken", false], ["spoken", true]]);
    expect(session.calls).toContain("abort");
    expect(ends).toEqual([null]);
  });

  it("opens nothing when it was turned off while the browser was being asked", async () => {
    const fake = fakeSpeech({ available: "available" });
    const ends: unknown[] = [];
    startRecogniser(fake.speech, [], { onLive: vi.fn(), onWords: vi.fn(), onEnd: (end) => ends.push(end) }).stop();
    await settle();
    expect(fake.sessions).toHaveLength(0);
    expect(ends).toEqual([null]);
  });

  it("opens nothing when it was turned off between two sessions", async () => {
    const { fake, mic, ends } = await start();
    fake.last().onend?.();
    mic.stop();
    await retry();
    expect(fake.sessions).toHaveLength(1);
    expect(ends).toEqual([null]);
  });
});

describe("failures", () => {
  it.each(["not-allowed", "service-not-allowed", "audio-capture", "language-not-supported"])(
    "%s ends at once with its code, and the words stay",
    async (error) => {
      const { fake, ends, heard } = await start();
      fake.last().results(["kept words", false]);
      fake.last().onerror?.({ error });
      await retry();
      expect(ends).toEqual([error]);
      expect(heard()).toBe("kept words");
      expect(fake.sessions).toHaveLength(1);
    }
  );

  it.each([["network", "network"], ["aborted", "aborted"], ["bad-grammar", "start-failed"]])(
    "%s is tried again a few times, then says %s",
    async (error, said) => {
      const { fake, ends } = await start();
      for (let index = 0; index < EMPTY_TRIES; index += 1) {
        fake.last().onerror?.({ error });
        await retry();
      }
      expect(ends).toEqual([said]);
      expect(fake.sessions).toHaveLength(EMPTY_TRIES);
    }
  );

  it("names a browser without recognition and a start that throws", async () => {
    vi.spyOn(console, "warn").mockImplementation(() => undefined);
    const ends: unknown[] = [];
    startRecogniser({}, [], { onLive: vi.fn(), onWords: vi.fn(), onEnd: (end) => ends.push(end) });
    const fake = fakeSpeech();
    fake.failStart(new DOMException("", "InvalidStateError"));
    startRecogniser(fake.speech, [], { onLive: vi.fn(), onWords: vi.fn(), onEnd: (end) => ends.push(end) });
    expect(ends).toEqual(["unsupported", "start-failed"]);
  });
});

describe("recognising on this computer", () => {
  it("is used, with the job's terms and punctuation, when the language is already there", async () => {
    const { fake } = await start(fakeSpeech({ available: "available" }), ["PostgreSQL", "FastAPI"]);
    expect(fake.last()).toMatchObject({ lang: "en-IN", processLocally: true, unspokenPunctuation: true });
    expect(fake.last().phrases).toHaveLength(2);
    expect(fake.phrases.map(({ phrase }) => phrase)).toEqual(["PostgreSQL", "FastAPI"]);
  });

  it.each(["unavailable", "downloadable", "downloading"])(
    "is not used, and no terms are sent, when it is %s",
    async (available) => {
      const { fake } = await start(fakeSpeech({ available }), ["PostgreSQL"]);
      expect(fake.last()).toMatchObject({ processLocally: false, phrases: [] });
    }
  );

  it("starts again without the terms when they are refused", async () => {
    const { fake, ends } = await start(fakeSpeech({ available: "available" }), ["PostgreSQL"]);
    fake.last().onerror?.({ error: "phrases-not-supported" });
    expect(fake.sessions).toHaveLength(2);
    expect(fake.last()).toMatchObject({ processLocally: true, phrases: [] });
    expect(ends).toEqual([]);
  });

  it("moves to the browser's service once when it fails", async () => {
    const { fake, ends } = await start(fakeSpeech({ available: "available" }), ["PostgreSQL"]);
    fake.last().onerror?.({ error: "language-not-supported" });
    expect(fake.last()).toMatchObject({ processLocally: false, phrases: [] });
    fake.last().onerror?.({ error: "language-not-supported" });
    expect(ends).toEqual(["language-not-supported"]);
  });
});
