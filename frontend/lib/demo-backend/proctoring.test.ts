// The demo's Conversation notes say what the product says: every sentence here
// is looked up in the Python file that writes the product's. Rewritten on
// 2026-12-28 with the change it pins: no warning, no ending, no fast-typing
// note and no camera.
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";
import { CLIENT_EVENTS } from "@/lib/proctoring/catalog";
import { CLOSING, EVENTS, SAME_ACT_MS, SILENCE_MS, isShown, numberWord, proctoringSection, secondsPhrase, wholeAnswerAtOnce, type MonitoringEvent } from "./proctoring";
import { RULES } from "./handlers/candidate-assessment";

const source = (file: string) => readFileSync(resolve(process.cwd(), "../backend/app", file), "utf-8").replace(/\r\n/g, "\n");
/** The file with its adjacent string literals joined, as Python reads them. */
const phrasing = source("services/proctoring/phrasing.py").replace(/"\s*\n\s*f?"/g, "");
const at = (second: number) => new Date(Date.UTC(2026, 11, 28, 5, 2, second)).toISOString();
const behaviour = (keys: number[]) => ({
  keydown_offsets_ms: keys, backspace_offsets_ms: [], blocked_action_count: 0, focus_ms: 0, mouse_samples: 0,
  mouse_path_px: 0, mouse_idle_ms: 0, mouse_clicks: 0, option_click_offsets_ms: [], scroll_events: 0,
});

describe("the product's words", () => {
  it("are used for every fact, the closing line and what the candidate is told", () => {
    const said = [
      ...Object.values(EVENTS).flatMap(({ finding, activity }) => [finding, activity].filter((text): text is string => Boolean(text))),
      CLOSING,
      ...RULES,
    ];
    expect(said.length).toBeGreaterThan(15);
    for (const sentence of said) expect(phrasing, sentence).toContain(sentence);
    expect(Object.keys(EVENTS)).toEqual(expect.arrayContaining([...CLIENT_EVENTS]));
  });

  it("and its limits", () => {
    const settings = source("core/config.py");
    expect(settings).toContain(`proctoring_attempt_merge_seconds: int = ${SAME_ACT_MS / 1000}\n`);
    expect(settings).toContain(`proctoring_heartbeat_gap_seconds: int = ${SILENCE_MS / 1000}\n`);
    for (const limit of ["low_ratio_min_length: int = 150", "low_ratio_threshold: float = 0.85", "quick_answer_gap_seconds: int = 90", "quick_answer_min_chars: int = 100", "quick_answer_max_seconds: int = 20"]) {
      expect(settings).toContain(`proctoring_${limit}\n`);
    }
    expect(settings).not.toContain("proctoring_max_warnings");
  });

  it("spell numbers and seconds as the product does", () => {
    expect([0, 7, 47, 105, 2003].map(numberWord)).toEqual(["zero", "seven", "forty-seven", "one hundred and five", "two thousand and three"]);
    expect([0, 1_000, 47_000, 60_000, 125_000].map(secondsPhrase)).toEqual(["less than a second", "one second", "forty-seven seconds", "one minute", "two minutes and five seconds"]);
  });
});

describe("what is noted", () => {
  it.each([
    [{ type: "FULLSCREEN_EXITED" }, true],
    [{ type: "WINDOW_FOCUS_LOST", durationMs: 1_500 }, false],
    [{ type: "WINDOW_FOCUS_LOST", durationMs: 2_000 }, true],
    [{ type: "BLOCKED_ACTION_ATTEMPTED", action: "paste" }, true],
    [{ type: "BLOCKED_ACTION_ATTEMPTED", action: "copy" }, false],
    [{ type: "SECOND_VOICE_HEARD" }, true],
    [{ type: "ABUSIVE_INPUT" }, false],
    [{ type: "FAST_TEXT_ENTRY" }, false],
    [{ type: "CAMERA_PERMISSION_LOST" }, false],
  ])("%o: %s", (event, shown) => expect(isShown({ ...event, at: at(0) })).toBe(shown));

  it("a whole answer appearing at once, and never fast typing", () => {
    const steady = Array.from({ length: 400 }, (_, index) => index * 15);
    expect(wholeAnswerAtOnce(behaviour(steady), 400)).toBe(false);
    expect(wholeAnswerAtOnce(behaviour(steady.slice(0, 20)), 600)).toBe(true);
    const afterWait = [1_000, ...Array.from({ length: 120 }, (_, index) => 96_000 + index * 100)];
    expect(wholeAnswerAtOnce(behaviour(afterWait), 121)).toBe(true);
    const thought = [1_000, ...Array.from({ length: 120 }, (_, index) => 96_000 + index * 400)];
    expect(wholeAnswerAtOnce(behaviour(thought), 121)).toBe(false);
  });
});

describe("the notes section", () => {
  it("states each fact in words, the time away in seconds", () => {
    const events: MonitoringEvent[] = [
      { type: "FULLSCREEN_EXITED", at: at(1), durationMs: 8_000 },
      { type: "WINDOW_FOCUS_LOST", at: at(4), durationMs: 8_000, note: "repeat" },
      { type: "WINDOW_FOCUS_LOST", at: at(9), durationMs: 31_000 },
      { type: "BLOCKED_ACTION_ATTEMPTED", at: at(20), action: "paste" },
      { type: "SECOND_VOICE_HEARD", at: at(25) },
      { type: "WHOLE_ANSWER_AT_ONCE", at: at(28) },
      { type: "ABUSIVE_INPUT", at: at(30) },
    ];
    const section = proctoringSection(events);
    expect(section.checks.map((check) => [check.label, check.status])).toEqual([
      ["Screen and browser", "Left the conversation screen twice, for forty-seven seconds in total. Tried to paste text into an answer once."],
      ["Sound", "Another voice was heard once."],
      ["Answer patterns", "A whole answer appeared at once."],
      ["Monitoring", "Complete for the whole session."],
    ]);
    expect(section.events.map(({ label, detail }) => `${label}. ${detail}`)).toEqual([
      "Left full screen. eight seconds. Noted",
      "Left the conversation window. eight seconds. Noted",
      "Left the conversation window. thirty-one seconds. Noted",
      "Tried to paste text. Momentary. Noted",
      "Another voice was heard. Momentary. Noted",
      "A whole answer appeared at once. Momentary. Noted",
    ]);
    expect(section.review_note).toBe(CLOSING);
    expect(JSON.stringify(section)).not.toMatch(/camera|warn|suspicious|cheat|fail|\u2014/i);
  });

  it("states a lost connection as a gap", () => {
    const section = proctoringSection([{ type: "MONITORING_INTERRUPTED", at: at(1), durationMs: 60_000 }]);
    expect(section.summary).toBe("Conversation completed. The page stopped reporting for one minute, so that stretch was not checked.");
    expect(section.checks.at(-1)).toEqual({ label: "Monitoring", status: "Incomplete for part of the session." });
  });

  it("says nothing was noted when nothing was", () => {
    expect(proctoringSection([])).toMatchObject({
      summary: "Conversation completed. Nothing was noted during this conversation.",
      events: [], review_note: null,
    });
  });
});
