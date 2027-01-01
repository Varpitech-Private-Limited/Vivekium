// What the Conversation notes record in the demo and how they say it. The
// product's rules and its own sentences (backend/app/services/proctoring:
// ingestion.py, phrasing.py, report.py); proctoring.test.ts reads
// that file, so a sentence changed on one side alone fails.
//
// A NOTE IS ONLY A NOTE (owner, 2026-12-28): time away from the screen, paste
// attempts and a second device. A note never warns the candidate, never ends the
// conversation and never changes a grade. How the words were made, spoken or
// typed, is not noted (owner, 2027-01-01). No camera.
import type { ConversationNotesOut } from "@/lib/proctoring/api";
import type { ClientEventType } from "@/lib/proctoring/catalog";
import type { VHintReport } from "@/lib/vhint-report";

/** Events only the server records. */
type ServerEventType = "SECOND_DEVICE_DETECTED" | "MONITORING_INTERRUPTED" | "ABUSIVE_INPUT" | "PROMPT_INJECTION_ATTEMPT";
export type EventType = ClientEventType | ServerEventType;

export interface MonitoringEvent {
  type: string;
  at: string;
  durationMs?: number | null;
  /** The blocked action, named by the browser. */
  action?: string;
  /** Leaving the screen again inside the merge window: the same act. */
  note?: "repeat";
}

type Group = "screen" | "system" | "not_shown";
type Kind = { group: Group; finding?: string; activity?: string };

export const EVENTS: Record<EventType, Kind> = {
  WINDOW_FOCUS_LOST: { group: "screen", finding: "Left the conversation screen {times}, for {seconds}{in_total}.", activity: "Left the conversation window" },
  FULLSCREEN_EXITED: { group: "screen", activity: "Left full screen" },
  BLOCKED_ACTION_ATTEMPTED: { group: "screen", finding: "Tried to paste text into an answer {times}.", activity: "Tried to paste text" },
  SECOND_DEVICE_DETECTED: {
    group: "screen",
    finding: "The conversation was open on a second device or in a second browser window at the same time.",
    activity: "Open on a second device or window",
  },
  MULTIPLE_DISPLAYS_DETECTED: { group: "screen", finding: "A second screen was connected to the computer.", activity: "A second screen was connected" },
  MONITORING_INTERRUPTED: { group: "system", finding: "The page stopped reporting for {seconds}, so that stretch was not checked.", activity: "The page stopped reporting" },
  INTEGRITY_CHECK_WARNING: {
    group: "system",
    finding: "Part of the page's checks stopped responding for a while and recovered, so some of the conversation was not checked.",
    activity: "The page's checks stopped and recovered",
  },
  ABUSIVE_INPUT: { group: "not_shown" },
  PROMPT_INJECTION_ATTEMPT: { group: "not_shown" },
};
const known = (type: string): type is EventType => type in EVENTS;

// ── Words ───────────────────────────────────────────────────────────────────

const ONES = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve", "thirteen", "fourteen", "fifteen", "sixteen", "seventeen", "eighteen", "nineteen"];
const TENS = ["", "", "twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety"];

/** A whole number in words, up to the thousands (`phrasing.number_word`). */
export function numberWord(n: number): string {
  n = Math.max(0, Math.floor(n));
  if (n < 20) return ONES[n];
  if (n < 100) return TENS[Math.floor(n / 10)] + (n % 10 ? `-${ONES[n % 10]}` : "");
  if (n < 1000) return `${ONES[Math.floor(n / 100)]} hundred` + (n % 100 ? ` and ${numberWord(n % 100)}` : "");
  const rest = n % 1000;
  return `${numberWord(Math.floor(n / 1000))} thousand` + (rest ? `${rest < 100 ? " and " : " "}${numberWord(rest)}` : "");
}
const countWord = (n: number) => ["never", "once", "twice"][n] ?? `${numberWord(n)} times`;
const unit = (n: number, word: string) => `${numberWord(n)} ${word}${n === 1 ? "" : "s"}`;

/** Seconds in words (`phrasing.seconds_phrase`). */
export function secondsPhrase(ms: number | null | undefined): string {
  const seconds = Math.round((ms ?? 0) / 1000);
  if (seconds < 1) return "less than a second";
  const minutes = Math.floor(seconds / 60);
  const rest = seconds % 60;
  if (!minutes) return unit(rest, "second");
  return rest ? `${unit(minutes, "minute")} and ${unit(rest, "second")}` : unit(minutes, "minute");
}

// ── What is noted ───────────────────────────────────────────────────────────

/** Leaving the screen again this soon is the same act. */
export const SAME_ACT_MS = 5_000;
/** A silence from the page longer than this is noted. The clock runs on. */
export const SILENCE_MS = 30_000;
const IGNORE_AWAY_UNDER_MS = 2_000;
const PASTE_ACTIONS = ["paste", "drop"];

/** Whether the notes show this event. */
export function isShown({ type, durationMs, action }: MonitoringEvent): boolean {
  if (!known(type) || EVENTS[type].group === "not_shown") return false;
  if (type === "WINDOW_FOCUS_LOST" && durationMs != null && durationMs < IGNORE_AWAY_UNDER_MS) return false;
  if (type === "BLOCKED_ACTION_ATTEMPTED") return PASTE_ACTIONS.includes(action ?? "");
  return true;
}

// ── The notes ───────────────────────────────────────────────────────────────

const NO_ISSUES = "Nothing was noted.";
export const CLOSING =
  "Identity: to be checked by the employer at the first meeting. These notes are facts only. They never change a grade and never end the conversation.";

const fill = (sentence: string, times: number, ms: number) =>
  sentence
    .replace("{times}", countWord(times))
    .replace("{seconds}", secondsPhrase(ms))
    .replace("{in_total}", times > 1 ? " in total" : "");

const clock = (at: string) => new Intl.DateTimeFormat("en-GB", { hour: "2-digit", minute: "2-digit", timeZone: "Asia/Kolkata" }).format(new Date(at));

type Notes = Pick<ConversationNotesOut, "summary" | "findings" | "activity_log" | "closing" | "monitoring_was_incomplete">;

/** The notes, as `report.compose` writes them, from what the session recorded. */
export function conversationNotes(recorded: MonitoringEvent[]): Notes {
  const events = recorded.filter(isShown).sort((a, b) => a.at.localeCompare(b.at));
  // One fact for each kind, and leaving full screen is leaving the window.
  const found = new Map<EventType, { times: number; ms: number }>();
  const gaps: string[] = [];
  for (const event of events) {
    if (event.type === "MONITORING_INTERRUPTED") {
      gaps.push(fill(EVENTS.MONITORING_INTERRUPTED.finding!, 1, event.durationMs ?? 0));
      continue;
    }
    const type = (event.type === "FULLSCREEN_EXITED" ? "WINDOW_FOCUS_LOST" : event.type) as EventType;
    const row = found.get(type) ?? { times: 0, ms: 0 };
    found.set(type, { times: row.times + (event.note === "repeat" ? 0 : 1), ms: row.ms + (event.durationMs ?? 0) });
  }
  const said = [...found].map(([type, { times, ms }]) => ({ group: EVENTS[type].group, text: fill(EVENTS[type].finding!, times, ms) }));
  gaps.push(...said.filter((row) => row.group === "system").map((row) => row.text));
  const screen = said.filter((row) => row.group === "screen").map((row) => row.text);
  const summary = [...screen.slice(0, 2), ...gaps.slice(0, 2)];
  return {
    summary: summary.length ? summary.join(" ") : "Nothing was noted during this conversation.",
    findings: {
      screen_browser: screen.length ? screen : [NO_ISSUES],
      answer_patterns: [],
    },
    activity_log: events.map((event) => ({
      time: clock(event.at),
      what_happened: EVENTS[event.type as EventType].activity!,
      how_long: event.durationMs ? secondsPhrase(event.durationMs) : "Momentary",
      what_the_system_did: "Noted",
    })),
    closing: CLOSING,
    monitoring_was_incomplete: gaps.length > 0,
  };
}

/** The Conversation notes section of the report (`vhint/reading.proctoring_words`). */
export function proctoringSection(recorded: MonitoringEvent[]): VHintReport["proctoring"] {
  const notes = conversationNotes(recorded);
  const flagged = notes.findings.screen_browser.some((line) => line !== NO_ISSUES);
  return {
    status: flagged ? "Flagged for review" : "No flags observed",
    summary: `Conversation completed. ${notes.summary}`,
    checks: [
      { label: "Screen and browser", status: notes.findings.screen_browser.join(" ") },
      { label: "Monitoring", status: notes.monitoring_was_incomplete ? "Incomplete for part of the session." : "Complete for the whole session." },
    ],
    events: notes.activity_log.map((row) => ({ at: row.time, label: row.what_happened, detail: `${row.how_long}. ${row.what_the_system_did}` })),
    review_note: flagged ? CLOSING : null,
  };
}
