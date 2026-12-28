// Live speech to text for the interview answer box (AI_INTERVIEW_DESIGN
// section 7).
//
// The browser streams the microphone straight to Amazon Transcribe over a
// WebSocket URL the backend presigned for this candidate's own interview.
// Audio is 16 kHz PCM16 mono, framed as AWS event stream messages; results
// come back the same way. Audio never touches disk, storage or a log: it
// lives in this tab's memory for the 100 ms it takes to frame and send.
//
// THE TRANSCRIPT IS THE CANDIDATE'S WORDS, UNCHANGED. Nothing here summarises,
// rewrites or corrects it. Partial results replace the live tail; final
// results are appended to what is already in the box.

/** Stop after this long without speech, so an open mic does not hold a
 *  stream (and a share of the account's quota) for nobody. */
export const SILENCE_STOP_MS = 20_000;

/** The RMS (on a 0..1 scale) a 100 ms chunk must reach to count as speech.
 *  shortcut: one fixed threshold for every microphone, calibrate per device
 *  if quiet speakers are cut off. */
export const SILENCE_RMS = 0.01;

/** How long a graceful stop waits for the last results before closing. */
export const CLOSE_WAIT_MS = 5_000;

/** Served from `public/`, so it is same origin under CSP `script-src 'self'`. */
export const PCM_WORKLET_URL = "/pcm-worklet.js";
export const PCM_WORKLET_NAME = "pcm16-downsampler";

/** Said, exactly, when the account's stream limit or the server's rate limit
 *  refuses a stream (AI_INTERVIEW_DESIGN section 7). */
export const VOICE_BUSY = "Voice is busy. Type your answer or try the mic again shortly";

/** Said for any other stream failure. The text stays and typing goes on. */
export const VOICE_FAILED =
  "The mic stopped working. Your words are still in the box, and you can keep typing.";

// ---------------------------------------------------------------------------
// AWS event stream framing
//
//   total_len u32 BE | headers_len u32 BE | prelude CRC32 u32 BE
//   headers | payload | message CRC32 u32 BE
//
// A header is: name_len u8 | name | type u8 | value. Type 7 (string) is
// value_len u16 BE | value, which is what Transcribe sends and expects.

const CRC_TABLE = (() => {
  const table = new Uint32Array(256);
  for (let n = 0; n < 256; n += 1) {
    let c = n;
    for (let k = 0; k < 8; k += 1) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1;
    table[n] = c >>> 0;
  }
  return table;
})();

/** CRC32 (IEEE 802.3), as the event stream format uses. */
export function crc32(bytes: Uint8Array): number {
  let crc = 0xffffffff;
  for (let i = 0; i < bytes.length; i += 1) {
    crc = CRC_TABLE[(crc ^ bytes[i]) & 0xff] ^ (crc >>> 8);
  }
  return (crc ^ 0xffffffff) >>> 0;
}

const encoder = new TextEncoder();
const decoder = new TextDecoder();

/** Encode one event stream message. Headers are strings, sent in order. */
export function encodeEventMessage(
  headers: ReadonlyArray<readonly [string, string]>,
  payload: Uint8Array
): Uint8Array {
  const encoded = headers.map(([name, value]) => [encoder.encode(name), encoder.encode(value)]);
  const headersLength = encoded.reduce((sum, [name, value]) => sum + 1 + name.length + 1 + 2 + value.length, 0);
  const total = 12 + headersLength + payload.length + 4;
  const bytes = new Uint8Array(total);
  const view = new DataView(bytes.buffer);
  view.setUint32(0, total);
  view.setUint32(4, headersLength);
  view.setUint32(8, crc32(bytes.subarray(0, 8)));
  let offset = 12;
  for (const [name, value] of encoded) {
    view.setUint8(offset, name.length);
    bytes.set(name, offset + 1);
    offset += 1 + name.length;
    view.setUint8(offset, 7);
    view.setUint16(offset + 1, value.length);
    bytes.set(value, offset + 3);
    offset += 3 + value.length;
  }
  bytes.set(payload, offset);
  view.setUint32(total - 4, crc32(bytes.subarray(0, total - 4)));
  return bytes;
}

export interface EventMessage {
  headers: Record<string, string | number | boolean | Uint8Array>;
  payload: Uint8Array;
}

/** Decode one event stream message, checking both CRCs. Throws on a frame
 *  that is short, mis-sized or corrupt: a frame that fails its check is never
 *  read as a transcript. */
export function decodeEventMessage(bytes: Uint8Array): EventMessage {
  if (bytes.length < 16) throw new Error("event stream frame is too short");
  const view = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
  const total = view.getUint32(0);
  const headersLength = view.getUint32(4);
  if (total !== bytes.length) throw new Error("event stream frame length does not match");
  if (view.getUint32(8) !== crc32(bytes.subarray(0, 8))) {
    throw new Error("event stream prelude checksum failed");
  }
  if (view.getUint32(total - 4) !== crc32(bytes.subarray(0, total - 4))) {
    throw new Error("event stream message checksum failed");
  }
  const headers: EventMessage["headers"] = {};
  let offset = 12;
  const end = 12 + headersLength;
  while (offset < end) {
    const nameLength = view.getUint8(offset);
    const name = decoder.decode(bytes.subarray(offset + 1, offset + 1 + nameLength));
    offset += 1 + nameLength;
    const type = view.getUint8(offset);
    offset += 1;
    switch (type) {
      case 0:
        headers[name] = true;
        break;
      case 1:
        headers[name] = false;
        break;
      case 2:
        headers[name] = view.getInt8(offset);
        offset += 1;
        break;
      case 3:
        headers[name] = view.getInt16(offset);
        offset += 2;
        break;
      case 4:
        headers[name] = view.getInt32(offset);
        offset += 4;
        break;
      case 5:
      case 8:
        headers[name] = Number(view.getBigInt64(offset));
        offset += 8;
        break;
      case 6:
      case 7: {
        const length = view.getUint16(offset);
        const value = bytes.subarray(offset + 2, offset + 2 + length);
        headers[name] = type === 7 ? decoder.decode(value) : value.slice();
        offset += 2 + length;
        break;
      }
      case 9:
        headers[name] = bytes.slice(offset, offset + 16);
        offset += 16;
        break;
      default:
        throw new Error(`event stream header type ${type} is not known`);
    }
  }
  return { headers, payload: bytes.slice(end, total - 4) };
}

// WebSocket readyState values, named here so a test double need not be a
// real WebSocket.
const SOCKET_CONNECTING = 0;
const SOCKET_OPEN = 1;

const AUDIO_HEADERS = [
  [":content-type", "application/octet-stream"],
  [":event-type", "AudioEvent"],
  [":message-type", "event"],
] as const;

/** One audio frame. An empty `pcm` is the end-of-stream frame. */
export function audioEventFrame(pcm: Uint8Array): Uint8Array {
  return encodeEventMessage(AUDIO_HEADERS, pcm);
}

export interface TranscriptResult {
  text: string;
  partial: boolean;
  /** The speaker labels Transcribe gave the words (`show-speaker-label`). */
  speakers?: string[];
}

export type ServerMessage =
  | { type: "transcript"; results: TranscriptResult[] }
  | { type: "exception"; code: string; message: string };

interface TranscriptEventJson {
  Transcript?: {
    Results?: Array<{
      IsPartial?: boolean;
      Alternatives?: Array<{ Transcript?: string; Items?: Array<{ Speaker?: string }> }>;
    }>;
  };
}

/** Read one message from Transcribe. */
export function parseServerMessage(bytes: Uint8Array): ServerMessage {
  const { headers, payload } = decodeEventMessage(bytes);
  const body = payload.length > 0 ? decoder.decode(payload) : "";
  if (headers[":message-type"] === "exception" || headers[":message-type"] === "error") {
    const code = String(headers[":exception-type"] ?? headers[":error-code"] ?? "unknown");
    let message = "";
    if (body) {
      const parsed = JSON.parse(body) as { Message?: string };
      message = parsed.Message ?? "";
    }
    return { type: "exception", code, message };
  }
  if (headers[":event-type"] !== "TranscriptEvent") return { type: "transcript", results: [] };
  const event = JSON.parse(body) as TranscriptEventJson;
  const results = (event.Transcript?.Results ?? []).map((result) => {
    const speakers = [
      ...new Set((result.Alternatives?.[0]?.Items ?? []).flatMap((item) => (item.Speaker ? [item.Speaker] : []))),
    ];
    const read: TranscriptResult = { text: result.Alternatives?.[0]?.Transcript ?? "", partial: Boolean(result.IsPartial) };
    return speakers.length > 0 ? { ...read, speakers } : read;
  });
  return { type: "transcript", results };
}

// ---------------------------------------------------------------------------
// Merging results into the box

/** `text` after `base`, with one space between them unless `base` already
 *  ends in whitespace or is empty. Neither side is changed otherwise. */
export function appendWords(base: string, text: string): string {
  if (text === "") return base;
  if (base === "" || /\s$/.test(base)) return base + text;
  return `${base} ${text}`;
}

/**
 * What the box shows while a stream runs. `base` is the box when the mic was
 * turned on (so speaking again appends to it, edits included). A partial
 * result is the live tail and is replaced by the next; a final result is
 * appended for good.
 */
export function createTranscriptMerge(base: string) {
  let committed = base;
  return {
    apply(result: TranscriptResult): string {
      const words = result.text.trim();
      const shown = appendWords(committed, words);
      if (!result.partial) committed = shown;
      return shown;
    },
  };
}

// ---------------------------------------------------------------------------
// The live session

export type TranscribeFailure = {
  kind: "busy" | "failed";
  code: string;
  /** The Sarvam relay failed in a way Amazon Transcribe can take over from. */
  fallback?: boolean;
  /** The relay itself reported (and logged) this failure. */
  fromRelay?: boolean;
};
export type StopReason = "stopped" | "silence" | "max_length" | "mic_lost";
export type TranscribeEnd = { reason: StopReason } | { failure: TranscribeFailure };

export interface TranscribeHandlers {
  onResult(result: TranscriptResult): void;
  /** Called once, unless the session was aborted. */
  onEnd(end: TranscribeEnd): void;
}

export interface TranscribeSession {
  /** Stop gracefully: the last results still arrive, then `onEnd`. */
  stop(): void;
  /** Stop now and drop anything still on its way. No `onEnd`. */
  abort(): void;
}

export interface StreamTarget {
  url: string;
  max_seconds: number;
  sample_rate: number;
}

export interface TranscribeEnv {
  getUserMedia(constraints: MediaStreamConstraints): Promise<MediaStream>;
  createAudioContext(): AudioContext;
  createWorkletNode(context: AudioContext, sampleRate: number): AudioWorkletNode;
  createSocket(url: string): WebSocket;
  now(): number;
}

export const BROWSER_ENV: TranscribeEnv = {
  getUserMedia: (constraints) => navigator.mediaDevices.getUserMedia(constraints),
  createAudioContext: () => new AudioContext(),
  createWorkletNode: (context, sampleRate) =>
    new AudioWorkletNode(context, PCM_WORKLET_NAME, {
      numberOfInputs: 1,
      // No output: the node only reads, and a node with no output is still
      // processed while its input is connected.
      numberOfOutputs: 0,
      processorOptions: { targetRate: sampleRate },
    }),
  createSocket: (url) => new WebSocket(url),
  now: () => Date.now(),
};

export const MIC_CONSTRAINTS: MediaStreamConstraints = {
  audio: { channelCount: 1, echoCancellation: true, noiseSuppression: true },
  video: false,
};

/** Open the microphone. Done before any stream is asked for, so a browser
 *  that refuses the mic never costs a presigned URL. */
export function openMicrophone(env: TranscribeEnv = BROWSER_ENV): Promise<MediaStream> {
  return env.getUserMedia(MIC_CONSTRAINTS);
}

/** Why the mic button is off, in a short sentence, for a `getUserMedia`
 *  failure. Every one of these disables the button until the page reloads. */
export function micProblem(error: unknown): string {
  const name = error instanceof Error || error instanceof DOMException ? error.name : "";
  if (name === "NotAllowedError" || name === "SecurityError") {
    return "Microphone access is blocked in this browser";
  }
  if (name === "NotFoundError" || name === "OverconstrainedError") return "No microphone was found";
  if (name === "NotReadableError") return "The microphone is in use by another app";
  return "The microphone could not be opened";
}

export interface CaptureHandlers {
  /** One 100 ms chunk of 16 kHz PCM16 mono. */
  onPcm(pcm: Uint8Array): void;
  /** The capture stopped itself; called once, never after `release`. */
  onStop(reason: Exclude<StopReason, "stopped">): void;
}

export interface Capture {
  /** Stop the microphone and the audio graph. Safe to call more than once. */
  release(): void;
}

/**
 * The microphone as PCM chunks, for either provider: the worklet, the stop
 * after a long silence, the length cap and a lost microphone. Resolves once
 * the audio graph is running.
 */
export async function startCapture(
  stream: MediaStream,
  target: Pick<StreamTarget, "max_seconds" | "sample_rate">,
  handlers: CaptureHandlers,
  env: TranscribeEnv = BROWSER_ENV
): Promise<Capture> {
  const context = env.createAudioContext();
  let source: MediaStreamAudioSourceNode | null = null;
  let node: AudioWorkletNode | null = null;
  let maxTimer: ReturnType<typeof setTimeout> | null = null;
  let released = false;
  let lastSoundAt = env.now();

  const release = () => {
    if (released) return;
    released = true;
    if (maxTimer !== null) clearTimeout(maxTimer);
    maxTimer = null;
    for (const track of stream.getTracks()) {
      track.onended = null;
      track.stop();
    }
    if (node) {
      node.port.onmessage = null;
      node.disconnect();
    }
    source?.disconnect();
    if (context.state !== "closed") void context.close();
  };

  const stop = (reason: Exclude<StopReason, "stopped">) => {
    if (released) return;
    release();
    handlers.onStop(reason);
  };

  try {
    await context.audioWorklet.addModule(PCM_WORKLET_URL);
    source = context.createMediaStreamSource(stream);
    node = env.createWorkletNode(context, target.sample_rate);
    source.connect(node);
  } catch (error) {
    release();
    throw error;
  }

  node.port.onmessage = (event: MessageEvent<{ pcm: ArrayBuffer; rms: number }>) => {
    if (released) return;
    const at = env.now();
    if (event.data.rms >= SILENCE_RMS) lastSoundAt = at;
    if (at - lastSoundAt >= SILENCE_STOP_MS) {
      stop("silence");
      return;
    }
    handlers.onPcm(new Uint8Array(event.data.pcm));
  };
  for (const track of stream.getAudioTracks()) {
    track.onended = () => stop("mic_lost");
  }
  maxTimer = setTimeout(() => stop("max_length"), target.max_seconds * 1000);
  return { release };
}

/**
 * Stream `stream` to Transcribe at `target.url`. Resolves once the audio
 * graph is running; the socket may still be connecting, and audio spoken
 * meanwhile is held and sent when it opens.
 */
export async function startTranscription(
  stream: MediaStream,
  target: StreamTarget,
  handlers: TranscribeHandlers,
  env: TranscribeEnv = BROWSER_ENV
): Promise<TranscribeSession> {
  let socket: WebSocket | null = null;
  let capture: Capture | null = null;
  let closeTimer: ReturnType<typeof setTimeout> | null = null;
  let state: "running" | "closing" | "done" = "running";
  let stopReason: StopReason = "stopped";
  const held: Uint8Array[] = [];

  const end = (outcome: TranscribeEnd) => {
    if (state === "done") return;
    state = "done";
    if (closeTimer !== null) clearTimeout(closeTimer);
    capture?.release();
    if (socket) {
      socket.onmessage = null;
      socket.onerror = null;
      socket.onclose = null;
      if (socket.readyState === SOCKET_CONNECTING || socket.readyState === SOCKET_OPEN) {
        socket.close();
      }
    }
    handlers.onEnd(outcome);
  };

  const finish = (reason: StopReason) => {
    if (state !== "running") return;
    stopReason = reason;
    capture?.release();
    if (socket && socket.readyState === SOCKET_OPEN) {
      state = "closing";
      // The empty frame tells Transcribe the audio is over; it sends the last
      // results and closes the socket itself.
      socket.send(audioEventFrame(new Uint8Array(0)));
      closeTimer = setTimeout(() => end({ reason }), CLOSE_WAIT_MS);
    } else {
      end({ reason });
    }
  };

  const send = (frame: Uint8Array) => {
    if (socket && socket.readyState === SOCKET_OPEN) socket.send(frame);
    else held.push(frame);
  };

  capture = await startCapture(
    stream,
    target,
    {
      onPcm: (pcm) => {
        if (state === "running") send(audioEventFrame(pcm));
      },
      onStop: finish,
    },
    env
  );

  socket = env.createSocket(target.url);
  socket.binaryType = "arraybuffer";
  socket.onopen = () => {
    if (!socket) return;
    for (const frame of held.splice(0)) socket.send(frame);
  };
  socket.onmessage = (event: MessageEvent<ArrayBuffer>) => {
    let message: ServerMessage;
    try {
      message = parseServerMessage(new Uint8Array(event.data));
    } catch (error) {
      console.warn(
        "voice stream frame could not be read: " + (error instanceof Error ? error.message : "unknown")
      );
      end({ failure: { kind: "failed", code: "bad_frame" } });
      return;
    }
    if (message.type === "exception") {
      end({
        failure: {
          kind: message.code === "LimitExceededException" ? "busy" : "failed",
          code: message.code,
        },
      });
      return;
    }
    for (const result of message.results) handlers.onResult(result);
  };
  socket.onerror = () => end({ failure: { kind: "failed", code: "socket_error" } });
  socket.onclose = (event: CloseEvent) => {
    if (state === "closing") end({ reason: stopReason });
    else end({ failure: { kind: "failed", code: `closed_${event.code}` } });
  };

  return {
    stop: () => finish("stopped"),
    abort: () => {
      if (state === "done") return;
      state = "done";
      if (closeTimer !== null) clearTimeout(closeTimer);
      capture?.release();
      if (socket) {
        socket.onmessage = null;
        socket.onerror = null;
        socket.onclose = null;
        socket.onopen = null;
        socket.close();
      }
    },
  };
}
