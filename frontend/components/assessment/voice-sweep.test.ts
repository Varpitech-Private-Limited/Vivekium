/**
 * The browser turns speech into text, and nothing else does (owner,
 * 2027-01-01). The old speech code stays deleted, and the whole frontend is
 * swept for the ways back: a speech vendor, sound captured or streamed by the
 * page, the old voice routes, the "Heard wrongly" review and the browser that
 * is no longer allowed. Test files are not swept: they name these things to
 * assert their absence.
 */
import { existsSync, readdirSync, readFileSync, statSync } from "node:fs";
import { join, relative, resolve } from "node:path";
import { describe, expect, it } from "vitest";

const ROOT = resolve(__dirname, "..", "..");

const GONE: Array<[name: string, pattern: RegExp, sample: string]> = [
  ["a paid speech service", /sarvam|transcribe-?streaming|amazon transcribe/i, "wss://transcribestreaming.ap-south-1"],
  ["sound streamed by the page", /pcm-worklet|audioWorklet|AudioWorkletNode|createScriptProcessor/i, "context.audioWorklet.addModule(url)"],
  ["an old voice route", /\/voice\/(stream|limit|sessions|begin)|voice-relay/, "/voice/stream"],
  ["the voice review", /voice-?_?review|heard wrongly/i, "voice_review"],
  ["how an answer was written", /\bInputSource\b|input: ?"(typed|voice|mixed)"/, 'input: "voice"'],
  ["a voice that is deleted", /voice[^.]{0,80}deleted|deleted automatically/i, "your voice is changed into text and then deleted"],
  ["a browser that is refused", /Microsoft Edge|Chrome (or|and) (Microsoft )?Edge/, "Chrome or Edge"],
];

function files(path: string): string[] {
  if (statSync(path).isFile()) return /\.(ts|tsx|js|mjs|css)$/.test(path) && !/\.test\.tsx?$/.test(path) ? [path] : [];
  return readdirSync(path).flatMap((entry) => files(join(path, entry)));
}

const swept = () => [...["app", "components", "lib", "public"].map((root) => join(ROOT, root)), join(ROOT, "next.config.js")].flatMap(files);

describe("no speech service but the browser's", () => {
  it("sweeps a real tree and catches what it looks for", () => {
    expect(swept().length).toBeGreaterThan(400);
    for (const [name, pattern, sample] of GONE) expect(pattern.test(sample), name).toBe(true);
  });

  it("finds none of the old ways back", () => {
    const found = swept().flatMap((file) => {
      const text = readFileSync(file, "utf-8");
      return GONE.filter(([, pattern]) => pattern.test(text)).map(([name]) => `${relative(ROOT, file)} has ${name}`);
    });
    expect(found).toEqual([]);
  });

  it("no longer ships the old files", () => {
    for (const file of [
      "lib/assessment/sarvam-relay.ts",
      "lib/assessment/transcribe-stream.ts",
      "components/assessment/voice-review.tsx",
      "components/assessment/voice-answer.tsx",
      "public/pcm-worklet.js",
    ]) {
      expect(existsSync(join(ROOT, file)), file).toBe(false);
    }
  });
});
