// Live speech to text through Vivekium's Sarvam relay (AI_INTERVIEW_DESIGN
// section 7.1), the primary provider.
//
// The Sarvam key never reaches the browser, so the browser talks only to its
// own origin: it reads NDJSON events from `events_url` with a streaming fetch,
// sending the session's single-use `events_token` in the `X-Voice-Token`
// header (never in the URL, so no access log holds it), and posts 250 ms PCM16 chunks to `audio_url` in order, each with its
// `X-Chunk-Seq`. The last post carries `X-Chunk-End: 1` and no audio.
//
// The session ends with `onEnd` exactly as a Transcribe session does. A
// failure marked `fallback` is one the mic button recovers from on Amazon
// Transcribe (section 7.2): an error line that says so, an events stream that
// does not open within 5 s or goes quiet, an HTTP 5xx or a network error. After
// the candidate turns the mic off nothing falls back: the session just ends.
//
// THE TRANSCRIPT IS THE CANDIDATE'S WORDS, UNCHANGED, as on Transcribe.

import { apiFetch } from "@/lib/api";
import {
  BROWSER_ENV,
  CLOSE_WAIT_MS,
  startCapture,
  type Capture,
  type StopReason,
  type TranscribeEnd,
  type TranscribeEnv,
  type TranscribeFailure,
  type TranscribeHandlers,
  type TranscribeSession,
} from "@/lib/assessment/transcribe-stream";

/** An events stream that has not opened by now is a fallback. */
export const EVENTS_OPEN_MS = 5_000;
/** The relay pings every 5 s; three missed pings is a stalled stream. */
export const EVENTS_STALL_MS = 15_000;
/** 250 ms of 16 kHz PCM16 mono. */
export const RELAY_CHUNK_BYTES = 8_000;
/** 10 ms of PCM16: the server takes no smaller chunk, so a shorter tail is dropped. */
export const MIN_CHUNK_BYTES = 320;

export interface RelayTarget {
  provider: "sarvam";
  session_id: string;
  events_url: string;
  events_token: string;
  audio_url: string;
  max_seconds: number;
  sample_rate: number;
}

export type RelayLine =
  | { type: "partial" | "final"; text: string }
  | { type: "ping" }
  | { type: "end"; reason?: string }
  | { type: "error"; fallback: boolean; reason: string };

export interface RelayEnv extends TranscribeEnv {
  openEvents(url: string, token: string, signal: AbortSignal): Promise<Response>;
  postChunk(url: string, seq: number, body: Uint8Array, end: boolean): Promise<Response>;
}

export const BROWSER_RELAY_ENV: RelayEnv = {
  ...BROWSER_ENV,
  openEvents: (url, token, signal) =>
    apiFetch(url, { method: "GET", headers: { "X-Voice-Token": token }, signal }),
  postChunk: (url, seq, body, end) =>
    apiFetch(url, {
      method: "POST",
      headers: {
        "Content-Type": "application/octet-stream",
        "X-Chunk-Seq": String(seq),
        ...(end ? { "X-Chunk-End": "1" } : {}),
      },
      body: body as BodyInit,
    }),
};

/** Splits a byte stream into NDJSON lines. Throws on a line that is not JSON:
 *  a line that cannot be read is never shown as a transcript. */
export function createLineReader(onLine: (line: RelayLine) => void) {
  const decoder = new TextDecoder();
  let buffer = "";
  return {
    push(bytes: Uint8Array): void {
      buffer += decoder.decode(bytes, { stream: true });
      let newline = buffer.indexOf("\n");
      while (newline >= 0) {
        const raw = buffer.slice(0, newline).trim();
        buffer = buffer.slice(newline + 1);
        if (raw) onLine(JSON.parse(raw) as RelayLine);
        newline = buffer.indexOf("\n");
      }
    },
  };
}

/** Collects PCM into chunks of exactly `size` bytes; `flush` hands over the
 *  rest when it is at least MIN_CHUNK_BYTES. */
export function createChunker(size: number, onChunk: (chunk: Uint8Array) => void) {
  let pending = new Uint8Array(size);
  let filled = 0;
  return {
    push(pcm: Uint8Array): void {
      let offset = 0;
      while (offset < pcm.length) {
        const take = Math.min(size - filled, pcm.length - offset);
        pending.set(pcm.subarray(offset, offset + take), filled);
        filled += take;
        offset += take;
        if (filled === size) {
          onChunk(pending);
          pending = new Uint8Array(size);
          filled = 0;
        }
      }
    },
    flush(): void {
      if (filled >= MIN_CHUNK_BYTES) onChunk(pending.slice(0, filled));
      filled = 0;
    },
  };
}

const failed = (code: string, fallback: boolean, fromRelay = false): TranscribeEnd => ({
  failure: { kind: "failed", code, fallback, fromRelay } satisfies TranscribeFailure,
});

/**
 * Stream `stream` through the relay session `target`. Resolves once the audio
 * graph is running; chunks are posted from the first one, and the relay reads
 * them from the start once its events stream opens.
 */
export async function startRelay(
  stream: MediaStream,
  target: RelayTarget,
  handlers: TranscribeHandlers,
  env: RelayEnv = BROWSER_RELAY_ENV
): Promise<TranscribeSession> {
  let state: "running" | "closing" | "done" = "running";
  let stopReason: StopReason = "stopped";
  let capture: Capture | null = null;
  let closeTimer: ReturnType<typeof setTimeout> | null = null;
  let stallTimer: ReturnType<typeof setTimeout> | null = null;
  const controller = new AbortController();
  let seq = 0;
  let posting: Promise<void> = Promise.resolve();

  // A function, so TypeScript does not narrow `state` across awaits.
  const ended = () => state === "done";

  const clearTimers = () => {
    for (const timer of [closeTimer, stallTimer]) if (timer !== null) clearTimeout(timer);
    closeTimer = stallTimer = null;
  };

  const end = (outcome: TranscribeEnd) => {
    if (state === "done") return;
    // After the mic was turned off nothing falls back: the session ends.
    if (state === "closing" && "failure" in outcome) outcome = { reason: stopReason };
    state = "done";
    clearTimers();
    capture?.release();
    controller.abort();
    handlers.onEnd(outcome);
  };

  const watchStall = () => {
    if (stallTimer !== null) clearTimeout(stallTimer);
    stallTimer = setTimeout(() => end(failed("events_stalled", true)), EVENTS_STALL_MS);
  };

  // One post at a time, in order: the relay forwards chunks by sequence.
  const post = (body: Uint8Array, last: boolean) => {
    const mine = seq++;
    posting = posting.then(async () => {
      if (state === "done") return;
      let response: Response;
      try {
        response = await env.postChunk(target.audio_url, mine, body, last);
      } catch {
        end(failed("audio_network", true));
        return;
      }
      if (response.status >= 500) end(failed(`audio_${response.status}`, true));
      else if (!response.ok) end(failed(`audio_${response.status}`, false));
    });
  };

  const chunker = createChunker(RELAY_CHUNK_BYTES, (chunk) => post(chunk, false));

  const finish = (reason: StopReason) => {
    if (state !== "running") return;
    stopReason = reason;
    capture?.release();
    state = "closing";
    chunker.flush();
    post(new Uint8Array(0), true);
    closeTimer = setTimeout(() => end({ reason }), CLOSE_WAIT_MS);
  };

  const onLine = (line: RelayLine) => {
    // One read may carry lines after the one that ended the session.
    if (state === "done") return;
    watchStall();
    if (line.type === "partial" || line.type === "final") {
      handlers.onResult({ text: line.text, partial: line.type === "partial" });
    } else if (line.type === "error") {
      end(failed(line.reason, line.fallback, true));
    } else if (line.type === "end") {
      if (state === "closing") end({ reason: stopReason });
      else if (line.reason === "max_length") end({ reason: "max_length" });
      // The relay ended while the mic was on: it stopped receiving audio.
      else end(failed(`relay_${line.reason ?? "end"}`, true));
    }
  };

  const readEvents = async () => {
    const openTimer = setTimeout(() => end(failed("events_timeout", true)), EVENTS_OPEN_MS);
    let response: Response;
    try {
      response = await env.openEvents(target.events_url, target.events_token, controller.signal);
    } catch {
      end(failed("events_network", true));
      return;
    } finally {
      clearTimeout(openTimer);
    }
    if (ended()) return;
    if (!response.ok || !response.body) {
      end(failed(`events_${response.status}`, true));
      return;
    }
    watchStall();
    const reader = response.body.getReader();
    const lines = createLineReader(onLine);
    try {
      while (!ended()) {
        const { done, value } = await reader.read();
        if (done) break;
        lines.push(value);
      }
    } catch (error) {
      if (ended()) return;
      const bad = error instanceof SyntaxError;
      end(failed(bad ? "bad_line" : "events_network", true));
      return;
    }
    if (state === "closing") end({ reason: stopReason });
    else end(failed("events_closed", true));
  };

  capture = await startCapture(
    stream,
    target,
    {
      onPcm: (pcm) => {
        if (state === "running") chunker.push(pcm);
      },
      onStop: finish,
    },
    env
  );
  void readEvents();

  return {
    stop: () => finish("stopped"),
    abort: () => {
      if (state === "done") return;
      state = "done";
      clearTimers();
      capture?.release();
      controller.abort();
    },
  };
}
