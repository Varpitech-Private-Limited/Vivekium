// The interview mic's streaming client (AI_INTERVIEW_DESIGN section 7).
//
// Pinned here: the event stream framing matches the reference the
// coordinator verified against a real Transcribe stream (built independently
// below with node's own CRC32), a corrupt frame is refused rather than read,
// partial results replace the live tail while finals are appended, and the
// session closes itself on stop, on silence and at its length cap, saying
// "busy" only for the account's stream limit.

import { existsSync, readFileSync, readdirSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { crc32 as zlibCrc32 } from "node:zlib";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import {
  SILENCE_STOP_MS,
  appendWords,
  audioEventFrame,
  createTranscriptMerge,
  crc32,
  decodeEventMessage,
  encodeEventMessage,
  micProblem,
  parseServerMessage,
  startTranscription,
  type TranscribeEnd,
  type TranscribeEnv,
} from "./transcribe-stream";

/** The reference framing, as `transcribe_probe.py` writes it. */
function referenceFrame(headers: Array<[string, string]>, payload: Buffer): Buffer {
  const head = Buffer.concat(
    headers.map(([name, value]) => {
      const n = Buffer.from(name);
      const v = Buffer.from(value);
      const length = Buffer.alloc(2);
      length.writeUInt16BE(v.length);
      return Buffer.concat([Buffer.from([n.length]), n, Buffer.from([7]), length, v]);
    })
  );
  const total = 12 + head.length + payload.length + 4;
  const prelude = Buffer.alloc(12);
  prelude.writeUInt32BE(total, 0);
  prelude.writeUInt32BE(head.length, 4);
  prelude.writeUInt32BE(zlibCrc32(prelude.subarray(0, 8)), 8);
  const body = Buffer.concat([prelude, head, payload]);
  const tail = Buffer.alloc(4);
  tail.writeUInt32BE(zlibCrc32(body));
  return Buffer.concat([body, tail]);
}

const AUDIO: Array<[string, string]> = [
  [":content-type", "application/octet-stream"],
  [":event-type", "AudioEvent"],
  [":message-type", "event"],
];

function serverEvent(json: unknown): Uint8Array {
  return encodeEventMessage(
    [
      [":event-type", "TranscriptEvent"],
      [":content-type", "application/json"],
      [":message-type", "event"],
    ],
    new TextEncoder().encode(JSON.stringify(json))
  );
}

function serverException(code: string): Uint8Array {
  return encodeEventMessage(
    [
      [":exception-type", code],
      [":content-type", "application/json"],
      [":message-type", "exception"],
    ],
    new TextEncoder().encode(JSON.stringify({ Message: "refused" }))
  );
}

function transcript(text: string, partial: boolean) {
  return { Transcript: { Results: [{ IsPartial: partial, Alternatives: [{ Transcript: text }] }] } };
}

describe("event stream framing", () => {
  it("computes the IEEE CRC32", () => {
    expect(crc32(new TextEncoder().encode("123456789"))).toBe(0xcbf43926);
    const bytes = new Uint8Array(1000).map((_, i) => (i * 37) % 256);
    expect(crc32(bytes)).toBe(zlibCrc32(bytes));
  });

  it("writes an audio frame byte for byte as the verified reference does", () => {
    const pcm = new Uint8Array(3200).map((_, i) => i % 251);
    expect(Buffer.from(audioEventFrame(pcm))).toEqual(referenceFrame(AUDIO, Buffer.from(pcm)));
    // The end-of-stream frame is the same headers with no payload.
    expect(Buffer.from(audioEventFrame(new Uint8Array(0)))).toEqual(
      referenceFrame(AUDIO, Buffer.alloc(0))
    );
  });

  it("round trips headers and payload", () => {
    const payload = new TextEncoder().encode('{"hello":"world"}');
    const decoded = decodeEventMessage(
      encodeEventMessage([[":message-type", "event"], [":event-type", "TranscriptEvent"]], payload)
    );
    expect(decoded.headers).toEqual({ ":message-type": "event", ":event-type": "TranscriptEvent" });
    expect(new TextDecoder().decode(decoded.payload)).toBe('{"hello":"world"}');
  });

  it("refuses a frame whose prelude or message checksum fails", () => {
    const frame = audioEventFrame(new Uint8Array([1, 2, 3, 4]));
    const badBody = frame.slice();
    badBody[badBody.length - 6] ^= 0xff;
    expect(() => decodeEventMessage(badBody)).toThrow(/message checksum/);
    const badPrelude = frame.slice();
    badPrelude[9] ^= 0xff;
    expect(() => decodeEventMessage(badPrelude)).toThrow(/prelude checksum/);
    expect(() => decodeEventMessage(frame.slice(0, 10))).toThrow(/too short/);
  });

  it("reads transcript events and exceptions", () => {
    expect(parseServerMessage(serverEvent(transcript("we moved the queue", true)))).toEqual({
      type: "transcript",
      results: [{ text: "we moved the queue", partial: true }],
    });
    // Speaker labels (show-speaker-label) say how many voices were heard.
    const twoVoices = {
      Transcript: {
        Results: [
          {
            IsPartial: false,
            Alternatives: [{ Transcript: "yes tell them", Items: [{ Speaker: "0" }, { Speaker: "1" }, { Speaker: "0" }] }],
          },
        ],
      },
    };
    expect(parseServerMessage(serverEvent(twoVoices))).toEqual({
      type: "transcript",
      results: [{ text: "yes tell them", partial: false, speakers: ["0", "1"] }],
    });
    expect(parseServerMessage(serverException("LimitExceededException"))).toEqual({
      type: "exception",
      code: "LimitExceededException",
      message: "refused",
    });
  });
});

describe("merging results into the box", () => {
  it("replaces the live tail with each partial and appends each final", () => {
    const merge = createTranscriptMerge("");
    expect(merge.apply({ text: "we moved", partial: true })).toBe("we moved");
    expect(merge.apply({ text: "we moved the queue", partial: true })).toBe("we moved the queue");
    expect(merge.apply({ text: "We moved the queue.", partial: false })).toBe("We moved the queue.");
    expect(merge.apply({ text: "Then", partial: true })).toBe("We moved the queue. Then");
    expect(merge.apply({ text: "Then it held.", partial: false })).toBe(
      "We moved the queue. Then it held."
    );
  });

  it("appends a second session to the box as edited, never replacing it", () => {
    // The candidate spoke, turned the mic off, corrected a word, spoke again.
    const merge = createTranscriptMerge("We moved the job queue.");
    expect(merge.apply({ text: "It held under load.", partial: false })).toBe(
      "We moved the job queue. It held under load."
    );
    expect(appendWords("Typed first\n", "spoken")).toBe("Typed first\nspoken");
    expect(appendWords("", "spoken")).toBe("spoken");
  });

  it("leaves the transcript's own words alone", () => {
    const merge = createTranscriptMerge("");
    expect(merge.apply({ text: "um so we kinda did it", partial: false })).toBe(
      "um so we kinda did it"
    );
  });
});

describe("mic problems", () => {
  it("says why the mic is off in a short sentence", () => {
    expect(micProblem(new DOMException("", "NotAllowedError"))).toBe(
      "Microphone access is blocked in this browser"
    );
    expect(micProblem(new DOMException("", "NotFoundError"))).toBe("No microphone was found");
  });
});

// ---------------------------------------------------------------------------

class FakeSocket {
  readyState = 0;
  binaryType = "blob";
  sent: Uint8Array[] = [];
  closed = false;
  onopen: (() => void) | null = null;
  onmessage: ((event: { data: ArrayBuffer }) => void) | null = null;
  onerror: (() => void) | null = null;
  onclose: ((event: { code: number }) => void) | null = null;
  send(frame: Uint8Array) {
    this.sent.push(frame);
  }
  close() {
    this.closed = true;
    this.readyState = 3;
  }
  open() {
    this.readyState = 1;
    this.onopen?.();
  }
  receive(frame: Uint8Array) {
    this.onmessage?.({ data: frame.slice().buffer });
  }
}

function harness() {
  let now = 0;
  const socket = new FakeSocket();
  const port: { onmessage: ((event: { data: { pcm: ArrayBuffer; rms: number } }) => void) | null } = {
    onmessage: null,
  };
  const track = { stop: vi.fn(), onended: null as null | (() => void) };
  const stream = {
    getTracks: () => [track],
    getAudioTracks: () => [track],
  } as unknown as MediaStream;
  const context = {
    state: "running",
    audioWorklet: { addModule: vi.fn(async () => undefined) },
    createMediaStreamSource: () => ({ connect: vi.fn(), disconnect: vi.fn() }),
    close: vi.fn(async () => undefined),
  };
  const env: TranscribeEnv = {
    getUserMedia: async () => stream,
    createAudioContext: () => context as unknown as AudioContext,
    createWorkletNode: () => ({ port, disconnect: vi.fn() }) as unknown as AudioWorkletNode,
    createSocket: () => socket as unknown as WebSocket,
    now: () => now,
  };
  const results: Array<{ text: string; partial: boolean }> = [];
  const ends: TranscribeEnd[] = [];
  const chunk = (rms: number, advanceMs = 100) => {
    now += advanceMs;
    port.onmessage?.({ data: { pcm: new Uint8Array(3200).buffer, rms } });
  };
  return {
    socket,
    track,
    results,
    ends,
    chunk,
    start: () =>
      startTranscription(
        stream,
        { url: "wss://transcribe.test/stream", max_seconds: 300, sample_rate: 16000 },
        { onResult: (r) => results.push(r), onEnd: (e) => ends.push(e) },
        env
      ),
  };
}

const isEndFrame = (frame: Uint8Array) => decodeEventMessage(frame).payload.length === 0;

describe("a live stream", () => {
  beforeEach(() => vi.useFakeTimers());
  afterEach(() => vi.useRealTimers());

  it("holds audio until the socket opens, then sends AudioEvents", async () => {
    const h = harness();
    await h.start();
    expect(h.socket.binaryType).toBe("arraybuffer");
    h.chunk(0.2);
    expect(h.socket.sent).toHaveLength(0);
    h.socket.open();
    h.chunk(0.2);
    expect(h.socket.sent).toHaveLength(2);
    expect(decodeEventMessage(h.socket.sent[0]).headers[":event-type"]).toBe("AudioEvent");
  });

  it("ends gracefully: empty frame, last results, then the end", async () => {
    const h = harness();
    const session = await h.start();
    h.socket.open();
    h.socket.receive(serverEvent(transcript("we moved", true)));
    session.stop();
    expect(h.track.stop).toHaveBeenCalled();
    expect(isEndFrame(h.socket.sent[h.socket.sent.length - 1])).toBe(true);
    h.socket.receive(serverEvent(transcript("We moved the queue.", false)));
    h.socket.onclose?.({ code: 1000 });
    expect(h.results).toEqual([
      { text: "we moved", partial: true },
      { text: "We moved the queue.", partial: false },
    ]);
    expect(h.ends).toEqual([{ reason: "stopped" }]);
  });

  it("stops itself after twenty seconds of silence", async () => {
    const h = harness();
    await h.start();
    h.socket.open();
    h.chunk(0.2);
    for (let elapsed = 0; elapsed < SILENCE_STOP_MS - 100; elapsed += 100) h.chunk(0.001);
    expect(h.ends).toEqual([]);
    h.chunk(0.001);
    h.socket.onclose?.({ code: 1000 });
    expect(h.ends).toEqual([{ reason: "silence" }]);
  });

  it("stops itself at the server's length cap", async () => {
    const h = harness();
    await h.start();
    h.socket.open();
    vi.advanceTimersByTime(300_000);
    expect(isEndFrame(h.socket.sent[h.socket.sent.length - 1])).toBe(true);
    h.socket.onclose?.({ code: 1000 });
    expect(h.ends).toEqual([{ reason: "max_length" }]);
  });

  it("calls the account's stream limit busy, and any other refusal a failure", async () => {
    const busy = harness();
    await busy.start();
    busy.socket.open();
    busy.socket.receive(serverException("LimitExceededException"));
    expect(busy.ends).toEqual([{ failure: { kind: "busy", code: "LimitExceededException" } }]);
    expect(busy.socket.closed).toBe(true);

    const other = harness();
    await other.start();
    other.socket.open();
    other.socket.receive(serverException("BadRequestException"));
    expect(other.ends).toEqual([{ failure: { kind: "failed", code: "BadRequestException" } }]);
  });

  it("treats a socket that drops mid stream as a failure", async () => {
    const h = harness();
    await h.start();
    h.socket.open();
    h.socket.onclose?.({ code: 1006 });
    expect(h.ends).toEqual([{ failure: { kind: "failed", code: "closed_1006" } }]);
  });

  it("drops everything on abort and says nothing more", async () => {
    const h = harness();
    const session = await h.start();
    h.socket.open();
    session.abort();
    expect(h.socket.closed).toBe(true);
    expect(h.track.stop).toHaveBeenCalled();
    h.socket.receive(serverEvent(transcript("late words", false)));
    expect(h.results).toEqual([]);
    expect(h.ends).toEqual([]);
  });

  it("reports a lost microphone", async () => {
    const h = harness();
    await h.start();
    h.track.onended?.();
    expect(h.ends).toEqual([{ reason: "mic_lost" }]);
  });
});

// ---------------------------------------------------------------------------
// The recorded spoken answer is gone: the mic streams to the box instead.

describe("the recorded spoken answer is removed", () => {
  const here = dirname(fileURLToPath(import.meta.url));
  const root = resolve(here, "..", "..");
  const swept = ["components/assessment", "lib/assessment"].flatMap((dir) =>
    readdirSync(join(root, dir))
      .filter((name) => /\.(ts|tsx)$/.test(name) && name !== "transcribe-stream.test.ts")
      .map((name) => join(root, dir, name))
  );
  // Built from parts so this file is never a hit.
  const RETIRED = [
    ["Voice", "Answer"].join(""),
    ["voice", "answer", "id"].join("_"),
    ["Media", "Recorder"].join(""),
    ["voice", "answer"].join("-"),
  ];

  it("sweeps a real tree", () => {
    expect(swept.length).toBeGreaterThan(20);
    // Positive control: a name that is still there is found.
    expect(swept.some((file) => readFileSync(file, "utf-8").includes("MicButton"))).toBe(true);
  });

  it("names none of the recorder's pieces and ships none of its files", () => {
    const hits = swept.flatMap((file) =>
      RETIRED.filter((name) => readFileSync(file, "utf-8").includes(name)).map(
        (name) => `${file} names ${name}`
      )
    );
    expect(hits).toEqual([]);
    expect(existsSync(join(root, "components/assessment", `${RETIRED[3]}.tsx`))).toBe(false);
  });
});
