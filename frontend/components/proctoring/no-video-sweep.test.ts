/**
 * The candidate side asks for no video device, records nothing, and offers
 * no way to withdraw consent (owner spec section 2, design section 9).
 *
 * The deleted pieces stay deleted, and the candidate folders are swept for
 * the ways back: a `getUserMedia` call that asks for video, a
 * `MediaRecorder`, `video: true`, the word for the device in anything a
 * candidate could read (comments are stripped first, so an explanation is
 * not a hit), and the withdraw control and its route. Test files are not
 * swept: they name these things to assert their absence.
 *
 * Video is removed everywhere (owner, 2026-12-28: only audio), so the whole
 * of `app`, `components` and `lib` is swept as well, for any video capture
 * or recorder and for the retired video playback route.
 */
import { describe, expect, it } from "vitest";
import { existsSync, readFileSync, readdirSync, statSync } from "node:fs";
import { dirname, join, relative, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const frontendRoot = resolve(here, "..", "..");

const ROOTS = [
  join("app", "(candidate)"),
  join("app", "assessments"),
  "components/assessment",
  "components/proctoring",
  "components/candidate-report-access.tsx",
  "lib/assessment",
  "lib/proctoring",
];

/** The microphone files of lane chat-ui: they open audio, never video, and
 *  their own tests say so. */
const MIC_FILES = ["components/assessment/voice-answer.tsx", "components/assessment/mic-button.tsx"];

/** Chat files whose comments and strings lane chat-ui rewrites in the same
 *  release; exempt from the wording check only. */
const CHAT_UI_WORDING = [
  "components/assessment/assessment-conversation.tsx",
  "components/assessment/turn-timer.tsx",
  "lib/assessment/contracts.ts",
];

/** Each built from parts, so this file's own text is never a hit. */
const CODE: Array<[string, RegExp]> = [
  ["a video request", new RegExp("getUserMedia\\s*\\(\\s*\\{[^}]*" + "video\\s*:(?!\\s*false)")],
  ["a media recorder", new RegExp("Media" + "Recorder")],
  ["video: true", new RegExp("video" + "\\s*:\\s*true")],
  ["the withdraw control", new RegExp("Withdraw" + " download consent", "i")],
  ["the withdraw route", new RegExp("act\\(\\s*[\"'`]" + "withdraw")],];
const WORDING: [string, RegExp] = ["the video device", new RegExp("\\b" + "camera" + "s?\\b", "i")];

function walk(path: string, out: string[] = []): string[] {
  if (!existsSync(path)) return out;
  if (statSync(path).isFile()) {
    if (/\.(ts|tsx)$/.test(path) && !/\.test\.(ts|tsx)$/.test(path)) out.push(path);
    return out;
  }
  for (const entry of readdirSync(path)) walk(join(path, entry), out);
  return out;
}

const rel = (file: string) => relative(frontendRoot, file).split("\\").join("/");

function sweptFiles(): string[] {
  return ROOTS.flatMap((root) => walk(join(frontendRoot, root))).filter((file) => !MIC_FILES.includes(rel(file)));
}

const withoutComments = (text: string) => text.replace(/\/\*[\s\S]*?\*\//g, "").replace(/(^|[^:])\/\/[^\n]*/g, "$1");

function hits(file: string): string[] {
  const text = readFileSync(file, "utf-8");
  const found: string[] = [];
  for (const [name, pattern] of CODE) if (pattern.test(text)) found.push(`${rel(file)} has ${name}`);
  if (!CHAT_UI_WORDING.includes(rel(file)) && WORDING[1].test(withoutComments(text))) {
    found.push(`${rel(file)} names ${WORDING[0]}`);
  }
  return found;
}

describe("the candidate side without video", () => {
  it("sweeps a real tree, not an empty one", () => {
    expect(sweptFiles().length).toBeGreaterThan(40);
  });

  it("catches what it is looking for", () => {
    // Positive controls: each pattern matches the thing it exists to catch.
    const samples = [
      "navigator.mediaDevices.getUserMedia({ audio: true, video: { width: 640 } })",
      "new Media" + "Recorder(stream)",
      "{ vid" + "eo: true }",
      "Withdraw download" + " consent",
      'act("with' + 'draw", {})',    ];
    CODE.forEach(([name, pattern], index) => expect(pattern.test(samples[index]), name).toBe(true));
    expect(WORDING[1].test(withoutComments('<p>Turn on your came' + 'ra</p>'))).toBe(true);
    expect(WORDING[1].test(withoutComments("// the came" + "ra is gone"))).toBe(false);
    expect(CODE[0][1].test("getUserMedia({ audio: true, video: false })")).toBe(false);
  });

  it("asks for no video device, records nothing and offers no withdraw", () => {
    expect(sweptFiles().flatMap(hits)).toEqual([]);
  });

  it("no longer ships the deleted files", () => {
    for (const deleted of [
      "components/assessment/paper-player.tsx",
      "components/assessment/paper-gate.tsx",
      "components/assessment/paper-question.tsx",
      "components/assessment/paper-coding-answer.tsx",
      "components/assessment/paper-review.tsx",
      "components/assessment/paper-screens.tsx",
      "components/assessment/paper-clock.tsx",
      "components/assessment/answer-sheet.tsx",
      "lib/assessment/paper.ts",
      "lib/assessment/use-paper.ts",
      "components/proctoring/pause-overlay.tsx",
      "lib/proctoring/devices.ts",
      "lib/proctoring/device-watch.ts",
      "lib/proctoring/recorder.ts",
      "public/proctoring/cv.worker.js",
      "public/proctoring/identity.worker.js",
    ]) {
      expect(existsSync(join(frontendRoot, deleted)), deleted).toBe(false);
    }
  });
});

/** Each built from parts, so this file's own text is never a hit. */
const ANYWHERE: Array<[string, RegExp]> = [
  ...CODE.slice(0, 3),
  ["a camera facing mode", new RegExp("facing" + "Mode")],
  ["the video playback route", new RegExp("/vid" + "eos/links")],
];

function everyFile(): string[] {
  return ["app", "components", "lib"].flatMap((root) => walk(join(frontendRoot, root)));
}

describe("the whole product without video", () => {
  it("sweeps a real tree, not an empty one", () => {
    expect(everyFile().length).toBeGreaterThan(400);
  });

  it("catches what it is looking for", () => {
    const samples = [
      "getUserMedia({ video: { width: 640 } })",
      "new Media" + "Recorder(stream)",
      "{ vid" + "eo: true }",
      '{ facing' + 'Mode: "user" }',
      "apiGet(`/vid" + "eos/links/${id}`)",
    ];
    ANYWHERE.forEach(([name, pattern], index) => expect(pattern.test(samples[index]), name).toBe(true));
  });

  it("captures, records and plays no video anywhere", () => {
    const found = everyFile().flatMap((file) => {
      const text = readFileSync(file, "utf-8");
      return ANYWHERE.filter(([, pattern]) => pattern.test(text)).map(([name]) => `${rel(file)} has ${name}`);
    });
    expect(found).toEqual([]);
  });

  it("no longer ships the video playback files", () => {
    for (const deleted of [
      "components/assessment-video-section.tsx",
      "components/candidate-dashboard/video-dialog.tsx",
      "public/demo/assessment-session.mp4",
    ]) {
      expect(existsSync(join(frontendRoot, deleted)), deleted).toBe(false);
    }
  });
});
