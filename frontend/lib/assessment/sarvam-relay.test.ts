// The Sarvam relay client (AI_INTERVIEW_DESIGN 7.1 and 7.2): NDJSON lines,
// 250 ms chunks posted in order, and exactly which failures fall back to
// Amazon Transcribe.

import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import {
  EVENTS_OPEN_MS,
  EVENTS_STALL_MS,
  RELAY_CHUNK_BYTES,
  createChunker,
  createLineReader,
  startRelay,
  type RelayEnv,
  type RelayLine,
} from "./sarvam-relay";
import type { TranscribeEnd } from "./transcribe-stream";

const encode = (text: string) => new TextEncoder().encode(text);

describe("NDJSON lines", () => {
  it("reads lines split anywhere, Telugu included, and skips blank lines", () => {
    const lines: RelayLine[] = [];
    const reader = createLineReader((line) => lines.push(line));
    const bytes = encode('{"type":"partial","text":"నేను"}\n\n{"type":"final","text":"నేను Python"}\n{"type":"pi');
    reader.push(bytes.subarray(0, 23)); // splits inside a Telugu character
    reader.push(bytes.subarray(23));
    reader.push(encode('ng"}\n'));
    expect(lines).toEqual([
      { type: "partial", text: "నేను" },
      { type: "final", text: "నేను Python" },
      { type: "ping" },
    ]);
  });

  it("refuses a line that is not JSON", () => {
    const reader = createLineReader(() => undefined);
    expect(() => reader.push(encode("not json\n"))).toThrow(SyntaxError);
  });
});

describe("chunks", () => {
  it("cuts 100 ms worklet frames into 250 ms chunks and flushes the rest", () => {
    const chunks: Uint8Array[] = [];
    const chunker = createChunker(RELAY_CHUNK_BYTES, (chunk) => chunks.push(chunk));
    for (let i = 0; i < 6; i += 1) chunker.push(new Uint8Array(3200).fill(i));
    expect(chunks.map((c) => c.length)).toEqual([8000, 8000]);
    expect(chunks[0][6399]).toBe(1);
    expect(chunks[0][6400]).toBe(2);
    chunker.push(new Uint8Array(3200).fill(9));
    chunker.flush();
    expect(chunks.map((c) => c.length)).toEqual([8000, 8000, 6400]);
    chunker.flush();
    expect(chunks).toHaveLength(3);
    // A tail under 10 ms is dropped: the server takes no smaller chunk.
    chunker.push(new Uint8Array(318));
    chunker.flush();
    expect(chunks).toHaveLength(3);
  });
});

function harness() {
  let now = 0;
  const port: { onmessage: ((event: { data: { pcm: ArrayBuffer; rms: number } }) => void) | null } = {
    onmessage: null,
  };
  const track = { stop: vi.fn(), onended: null as null | (() => void) };
  const stream = { getTracks: () => [track], getAudioTracks: () => [track] } as unknown as MediaStream;
  const context = {
    state: "running",
    audioWorklet: { addModule: vi.fn(async () => undefined) },
    createMediaStreamSource: () => ({ connect: vi.fn(), disconnect: vi.fn() }),
    close: vi.fn(async () => undefined),
  };
  let events: ReadableStreamDefaultController<Uint8Array> | null = null;
  let openEvents: () => Promise<Response> = async () =>
    new Response(new ReadableStream<Uint8Array>({ start: (c) => void (events = c) }), { status: 200 });
  const posts: Array<{ seq: number; bytes: number; end: boolean }> = [];
  const opened: Array<{ url: string; token: string }> = [];
  let postAnswer: () => Promise<Response> = async () => new Response(null, { status: 204 });
  const env: RelayEnv = {
    getUserMedia: async () => stream,
    createAudioContext: () => context as unknown as AudioContext,
    createWorkletNode: () => ({ port, disconnect: vi.fn() }) as unknown as AudioWorkletNode,
    createSocket: () => {
      throw new Error("the relay opens no socket in the browser");
    },
    now: () => now,
    openEvents: (url, token) => {
      opened.push({ url, token });
      return openEvents();
    },
    postChunk: (_url, seq, body, end) => {
      posts.push({ seq, bytes: body.length, end });
      return postAnswer();
    },
  };
  const results: Array<{ text: string; partial: boolean }> = [];
  const ends: TranscribeEnd[] = [];
  return {
    posts,
    opened,
    results,
    ends,
    setEvents: (fn: () => Promise<Response>) => (openEvents = fn),
    setPosts: (fn: () => Promise<Response>) => (postAnswer = fn),
    line: (line: object) => events?.enqueue(encode(JSON.stringify(line) + "\n")),
    closeEvents: () => events?.close(),
    chunk: (rms = 0.2) => {
      now += 100;
      port.onmessage?.({ data: { pcm: new Uint8Array(3200).buffer, rms } });
    },
    start: () =>
      startRelay(
        stream,
        {
          provider: "sarvam",
          session_id: "s1",
          events_url: "/api/voice-relay/sessions/s1/events",
          events_token: "single-use-token-value",
          audio_url: "/api/v2/assessments/conversations/c1/voice/sessions/s1/audio",
          max_seconds: 300,
          sample_rate: 16000,
        },
        { onResult: (r) => results.push(r), onEnd: (e) => ends.push(e) },
        env
      ),
  };
}

const flush = () => vi.advanceTimersByTimeAsync(0);

describe("a relay session", () => {
  beforeEach(() => vi.useFakeTimers());
  afterEach(() => vi.useRealTimers());

  it("posts chunks in order, shows partials and finals, and ends after the end line", async () => {
    const h = harness();
    const session = await h.start();
    for (let i = 0; i < 6; i += 1) h.chunk();
    await flush();
    // The token goes in a header, never in the URL.
    expect(h.opened).toEqual([
      { url: "/api/voice-relay/sessions/s1/events", token: "single-use-token-value" },
    ]);
    h.line({ type: "partial", text: "we moved" });
    h.line({ type: "final", text: "We moved the queue." });
    h.line({ type: "ping" });
    await flush();
    expect(h.results).toEqual([
      { text: "we moved", partial: true },
      { text: "We moved the queue.", partial: false },
    ]);
    h.chunk();
    session.stop();
    await flush();
    expect(h.posts).toEqual([
      { seq: 0, bytes: 8000, end: false },
      { seq: 1, bytes: 8000, end: false },
      { seq: 2, bytes: 6400, end: false },
      { seq: 3, bytes: 0, end: true },
    ]);
    h.line({ type: "final", text: "tail" });
    h.line({ type: "end", reason: "end" });
    await flush();
    expect(h.results.at(-1)).toEqual({ text: "tail", partial: false });
    expect(h.ends).toEqual([{ reason: "stopped" }]);
  });

  it("falls back on an error line that says so, reported by the relay", async () => {
    const h = harness();
    await h.start();
    await flush();
    h.line({ type: "error", fallback: true, reason: "quota" });
    h.line({ type: "final", text: "never shown" });
    await flush();
    expect(h.ends).toEqual([{ failure: { kind: "failed", code: "quota", fallback: true, fromRelay: true } }]);
    expect(h.results).toEqual([]);
  });

  it("does not fall back on an error line that says not to", async () => {
    const h = harness();
    await h.start();
    await flush();
    h.line({ type: "error", fallback: false, reason: "no_audio" });
    await flush();
    expect(h.ends).toEqual([{ failure: { kind: "failed", code: "no_audio", fallback: false, fromRelay: true } }]);
  });

  it("falls back when the events stream does not open within 5 s", async () => {
    const h = harness();
    h.setEvents(() => new Promise<Response>(() => undefined));
    await h.start();
    await vi.advanceTimersByTimeAsync(EVENTS_OPEN_MS);
    expect(h.ends).toEqual([
      { failure: { kind: "failed", code: "events_timeout", fallback: true, fromRelay: false } },
    ]);
  });

  it("falls back when the events stream answers 5xx or goes quiet", async () => {
    const h = harness();
    h.setEvents(async () => new Response("no", { status: 502 }));
    await h.start();
    await flush();
    expect(h.ends[0]).toMatchObject({ failure: { code: "events_502", fallback: true } });

    const quiet = harness();
    await quiet.start();
    await vi.advanceTimersByTimeAsync(EVENTS_STALL_MS);
    expect(quiet.ends[0]).toMatchObject({ failure: { code: "events_stalled", fallback: true } });
  });

  it("falls back on an audio post that fails with 5xx or a network error, not on a 4xx", async () => {
    for (const [answer, code, fallback] of [
      [async () => new Response(null, { status: 503 }), "audio_503", true],
      [async () => Promise.reject(new TypeError("offline")), "audio_network", true],
      [async () => new Response(null, { status: 404 }), "audio_404", false],
    ] as const) {
      const h = harness();
      h.setPosts(answer);
      await h.start();
      for (let i = 0; i < 3; i += 1) h.chunk();
      await flush();
      expect(h.ends).toEqual([{ failure: { kind: "failed", code, fallback, fromRelay: false } }]);
    }
  });

  it("never falls back after the mic was turned off", async () => {
    const h = harness();
    const session = await h.start();
    await flush();
    session.stop();
    h.line({ type: "error", fallback: true, reason: "provider_internal" });
    await flush();
    expect(h.ends).toEqual([{ reason: "stopped" }]);
  });

  it("drops everything on abort and says nothing more", async () => {
    const h = harness();
    const session = await h.start();
    await flush();
    session.abort();
    h.line({ type: "final", text: "late" });
    await vi.advanceTimersByTimeAsync(EVENTS_STALL_MS);
    expect(h.results).toEqual([]);
    expect(h.ends).toEqual([]);
  });
});
