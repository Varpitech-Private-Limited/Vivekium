// The demo's monitoring says what the product says: every sentence here is
// looked up in the Python file that writes the product's.
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";
import { CLIENT_EVENTS } from "@/lib/proctoring/catalog";
import { BLOCKED, CLOSING, ENDINGS, EVENTS, LOSSES, MAX_WARNINGS, SAME_ACT_MS, WARNINGS, WARNING_HOLD_MS, durationPhrase, isAttempt, SILENCE_MS, countNewText, fastAnswer, judgeTyping, newCharacters, proctoringSection, quickAnswer, uniformAnswer, warningFor, type MonitoringEvent } from "./proctoring";

const source = (file: string) => readFileSync(resolve(process.cwd(), "../backend/app", file), "utf-8").replace(/\r\n/g, "\n");
/** The file with its adjacent string literals joined, as Python reads them. */
const phrasing = source("services/proctoring/phrasing.py").replace(/"\s*\n\s*f?"/g, "");
const at = (second: number) => new Date(Date.UTC(2026, 11, 22, 5, 2, second)).toISOString();

describe("the product's words", () => {
  it("are used for every event, warning, blocked action and ending", () => {
    const said = [
      ...Object.values(EVENTS).flatMap(({ finding, activity }) => [finding, activity]),
      ...Object.values(WARNINGS).flat(),
      ...BLOCKED.flatMap(([, sentence, activity]) => [sentence, activity]),
      ...Object.values(LOSSES).map(({ fix }) => fix),
      ...Object.values(ENDINGS).map((message) => message.split(". ")[0]),
      CLOSING,
    ];
    for (const sentence of said) expect(phrasing, sentence).toContain(sentence);
    expect(Object.keys(EVENTS)).toEqual(expect.arrayContaining(Object.keys(CLIENT_EVENTS)));
  });

  it("and its limits", () => {
    const settings = source("core/config.py");
    expect(settings).toContain(`proctoring_max_warnings: int = ${MAX_WARNINGS}\n`);
    expect(settings).toContain(`proctoring_attempt_merge_seconds: int = ${SAME_ACT_MS / 1000}\n`);
    expect(settings).toContain(`proctoring_heartbeat_gap_seconds: int = ${SILENCE_MS / 1000}\n`);
    for (const limit of ["uniform_span_chars: int = 200", "uniform_max_corrections: int = 5", "uniform_max_pause_seconds: float = 1.0", "low_ratio_min_length: int = 150", "low_ratio_threshold: float = 0.85"]) {
      expect(settings).toContain(`proctoring_${limit}\n`);
    }
    expect(settings).toContain(`assessment_warning_pause_max_seconds: int = ${WARNING_HOLD_MS / 1000}\n`);
  });

  it("number the first two warnings and say the third is the last", () => {
    expect(warningFor("WINDOW_FOCUS_LOST", 1)).toMatchObject({ final: false, message: "You left the assessment window. Please keep this window in front until you finish. This is your first of three warnings. Every attempt is recorded for the hiring team." });
    expect(warningFor("BLOCKED_ACTION_ATTEMPTED", 3)).toMatchObject({ final: true, message: "Copying and pasting are blocked in this assessment. Please type your answers yourself. This is your last warning. You can finish the assessment, and every further attempt is recorded for the hiring team." });
  });
});

describe("what counts as an attempt", () => {
  it.each([
    [{ type: "FULLSCREEN_EXITED" }, true],
    [{ type: "WINDOW_FOCUS_LOST", durationMs: 1_500 }, false],
    [{ type: "WINDOW_FOCUS_LOST", durationMs: 2_000 }, true],
    [{ type: "BLOCKED_ACTION_ATTEMPTED", action: "paste" }, true],
    [{ type: "BLOCKED_ACTION_ATTEMPTED", action: "context_menu" }, false],
    [{ type: "CAMERA_PERMISSION_LOST" }, false],
  ])("%o: %s", (event, counts) => expect(isAttempt({ ...event, at: at(0) })).toBe(counts));

  it("a hundred characters within twenty seconds, after ninety without a key", () => {
    const typed = (wait: number, count: number, every: number) => ({
      keydown_offsets_ms: [1_000, ...Array.from({ length: count }, (_, index) => 1_000 + wait + index * every)],
      backspace_offsets_ms: [], blocked_action_count: 0, focus_ms: 0, mouse_samples: 0, mouse_path_px: 0, mouse_idle_ms: 0, mouse_clicks: 0, option_click_offsets_ms: [], scroll_events: 0,
    });
    expect(quickAnswer(typed(95_000, 120, 100))).toBeGreaterThan(95_000);
    expect(quickAnswer(typed(80_000, 120, 100))).toBeNull();
    expect(quickAnswer(typed(95_000, 90, 100))).toBeNull();
    expect(quickAnswer(typed(95_000, 120, 400))).toBeNull();
    expect(quickAnswer(typed(0, 0, 0))).toBeNull();
  });
});

describe("how code was typed", () => {
  const keys = (count: number, every = 100, backspaces: number[] = []) => ({
    keydown_offsets_ms: Array.from({ length: count }, (_, index) => index * every),
    backspace_offsets_ms: backspaces, blocked_action_count: 0, focus_ms: 0, mouse_samples: 0, mouse_path_px: 0, mouse_idle_ms: 0, mouse_clicks: 0, option_click_offsets_ms: [], scroll_events: 0,
  });
  const code = "const total = rows.reduce((sum, row) => sum + row.value, start); ".repeat(5);

  it("counts what is new and not what was moved, spaced or closed", () => {
    expect(newCharacters("a one b", "a one two b")).toBe(3);
    expect(newCharacters("first(); second();", "second(); first();")).toBe(0);
    expect(newCharacters("if (x) {", "if (x) {\n  \n}")).toBe(0);
  });

  it("two hundred keys without a wait or five corrections are one stretch", () => {
    expect(uniformAnswer(keys(200))).toBe(19_900);
    expect(uniformAnswer(keys(199))).toBeNull();
    expect(uniformAnswer(keys(200, 1_100))).toBeNull();
    expect(uniformAnswer(keys(200, 100, [100, 200, 300, 400, 500]))).toBeNull();
    expect(uniformAnswer(keys(0))).toBeNull();
  });

  it("more than twenty-five keys a second for five seconds is no hand", () => {
    expect(fastAnswer(keys(127, 39))).toBe(4_914);
    expect(fastAnswer(keys(126, 39))).toBeNull();
    expect(fastAnswer(keys(400, 40))).toBeNull();
    expect(fastAnswer(keys(400, 30))).toBe(11_970);
  });

  it("text without its keys is found, also when it comes in pieces", () => {
    const pasted = countNewText(undefined, "", code);
    expect(judgeTyping(pasted, null, true).found).toBe("TYPING_TIMINGS_MISSING");
    expect(judgeTyping(pasted, keys(Math.ceil(pasted.added * 0.7)), true).found).toBe("LOW_TYPED_RATIO");
    expect(judgeTyping(pasted, keys(pasted.added), true).found).toBeNull();
    let held = undefined as ReturnType<typeof countNewText> | undefined;
    for (let end = 40; end <= code.length; end += 40) held = countNewText(held, code.slice(0, end - 40), code.slice(0, end));
    expect(judgeTyping(held!, null, false).found).toBe("TYPING_TIMINGS_MISSING");
  });

  it("a few words are not worth a sentence", () => {
    expect(judgeTyping(countNewText(undefined, "", "return x"), null, true).found).toBeNull();
  });
});

describe("the report section", () => {
  it("states a lost connection and typing nobody saw, and flags neither", () => {
    const section = proctoringSection([
      { type: "MONITORING_INTERRUPTED", at: at(1), durationMs: 60_000 },
      { type: "TYPING_TIMINGS_MISSING", at: at(90) },
    ]);
    expect(section.status).toBe("No flags observed");
    expect(section.summary).toMatch(/^Assessment completed\. No concern was found\. Two notes were recorded\. /);
    expect(section.summary).toContain("Monitoring was interrupted for about a minute during the assessment. For at least one coding answer,");
    expect(section.checks.at(-1)).toEqual({ label: "Monitoring", status: "Incomplete for part of the session." });
    expect(section.events.map(({ label }) => label)).toEqual(["Monitoring was interrupted", "A coding answer arrived without a record of its typing"]);
  });

  it("flags an answer that holds more than was typed", () => {
    const section = proctoringSection([{ type: "LOW_TYPED_RATIO", at: at(1) }, { type: "UNIFORM_TEXT_ENTRY", at: at(2), durationMs: 20_000 }]);
    expect(section.status).toBe("Flagged for review");
    expect(section.checks[3].status).toMatch(/^One answer contained more text than the recorded keystrokes.*One answer was entered in a single uninterrupted stretch/);
  });

  it("never sums up a blocked attempt as no issues", () => {
    const section = proctoringSection([{ type: "BLOCKED_ACTION_ATTEMPTED", at: at(1), action: "paste" }]);
    expect(section.status).toBe("Flagged for review");
    expect(section.summary).toMatch(/^Assessment completed\. The most notable thing detected: /);
  });

  it("says nothing was found when nothing was", () => {
    expect(proctoringSection([])).toMatchObject({
      status: "No flags observed",
      summary: "Assessment completed. The candidate's browser reported no issues. No concern was recorded during this assessment. The candidate was not warned at any point.",
      events: [], review_note: null,
    });
  });

  it("tells each act, its length and what was done, in the order it happened", () => {
    const events: MonitoringEvent[] = [
      { type: "FULLSCREEN_EXITED", at: at(1), warning: 1 },
      { type: "WINDOW_FOCUS_LOST", at: at(4), durationMs: 12_000, note: "repeat" },
      { type: "BLOCKED_ACTION_ATTEMPTED", at: at(20), action: "paste", warning: 2 },
      { type: "CAMERA_PERMISSION_LOST", at: at(30), note: "paused" },
      { type: "DEVICE_RECOVERED", at: at(50), durationMs: 20_000, note: "resumed" },
    ];
    const section = proctoringSection(events);
    expect(section.status).toBe("Flagged for review");
    expect(section.summary).toBe(
      "Assessment completed. The candidate was warned twice during the session. The most notable thing detected: left the assessment screen once, for about ten seconds. The candidate was warned twice and continued to the end of the assessment. The assessment was paused once while the camera or microphone was restored, and it resumed."
    );
    expect(section.checks.map((check) => check.status)).toEqual([
      "Left the assessment screen once, for about ten seconds. Copy-paste, right-click, and developer tools are blocked during the assessment. The candidate attempted these once. Tried to paste into an answer once.",
      "Camera access was switched off once during the assessment.",
      "Nothing was recorded.",
      "Nothing was recorded.",
      "Incomplete for part of the session.",
    ]);
    expect(section.events.map(({ at: time, label, detail }) => `${time} ${label}. ${detail}`)).toEqual([
      "10:32 Left fullscreen. Momentary. Issued the first warning",
      "10:32 Left the assessment window. about ten seconds. Noted it, no further warning",
      "10:32 Tried to paste into an answer. Momentary. Issued the second warning",
      "10:32 Camera access was switched off. Momentary. Paused the assessment",
      "10:32 The camera and microphone were restored. about twenty seconds. Resumed the assessment",
    ]);
    expect(section.review_note).toBe(CLOSING);
  });

  it("says a microphone lost together with the camera stopped once, never that it did not", () => {
    const section = proctoringSection([
      { type: "CAMERA_STREAM_FAILED", at: at(1), note: "paused" },
      { type: "MIC_STREAM_FAILED", at: at(1), note: "repeat" },
      { type: "DEVICE_RECOVERED", at: at(5), durationMs: 4_000, note: "resumed" },
    ]);
    expect(section.checks[2].status).toBe("The microphone stopped working once during the assessment.");
    expect(section.summary).toContain("paused once");
  });

  it("says why a session ended, and prints no count or timing as a figure", () => {
    const section = proctoringSection([
      { type: "MIC_STREAM_FAILED", at: at(1), note: "paused" },
      { type: "DEVICE_RECOVERY_TIMED_OUT", at: at(59) },
    ]);
    expect(section.summary).toContain("and it did not continue after the last pause.");
    expect(section.summary).toContain("ended early because the camera or microphone stopped");
    expect(section.events.at(-1)!.detail).toBe("Momentary. Ended the assessment");
    expect(JSON.stringify([section.summary, section.checks, section.events.map((event) => event.detail)])).not.toMatch(/\d|\u2014/);
    expect([0, 3, 12, 20, 40, 60, 125, 1500, 3600].map((seconds) => durationPhrase(seconds * 1000))).toEqual(["a moment", "a few seconds", "about ten seconds", "about twenty seconds", "about half a minute", "about a minute", "about two minutes", "about half an hour", "about an hour"]);
  });
});
