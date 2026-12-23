// What the monitoring decides in the demo and how it says it: attempts,
// warnings, pauses and the report the hiring team reads. The product's rules
// and its own sentences (backend/app/services/proctoring: ingestion.py,
// phrasing.py, report.py); proctoring.test.ts reads that file, so a sentence
// changed on one side alone fails.
import type { AnswerBehaviour } from "@/lib/assessment/contracts";
import type { WarningOut } from "@/lib/proctoring/api";
import type { ClientEventType } from "@/lib/proctoring/catalog";
import type { VHintReport } from "@/lib/vhint-report";

/** Events only the server records. */
type ServerEventType = "FAST_TEXT_ENTRY" | "QUICK_ANSWER_AFTER_GAP" | "UNIFORM_TEXT_ENTRY" | "LOW_TYPED_RATIO" | "TYPING_TIMINGS_MISSING" | "MONITORING_INTERRUPTED" | "DEVICE_PAUSE_LIMIT_EXCEEDED" | "DEVICE_RECOVERY_TIMED_OUT";
export type EventType = ClientEventType | ServerEventType;

export interface MonitoringEvent {
  type: string;
  at: string;
  durationMs?: number | null;
  /** The blocked action, named by the browser. */
  action?: string;
  /** Which warning this event earned. */
  warning?: number;
  /** An event after the first of the same act or pause; what a device event did to the clock. */
  note?: "repeat" | "paused" | "resumed";
}

type Group = "screen" | "camera" | "audio" | "answers" | "system";
type Kind = { group: Group; finding: string; activity: string };

export const EVENTS: Record<EventType, Kind> = {
  FULLSCREEN_EXITED: { group: "screen", finding: "Left the assessment screen {times}, for {duration}.", activity: "Left fullscreen" },
  WINDOW_FOCUS_LOST: { group: "screen", finding: "Left the assessment screen {times}, for {duration}.", activity: "Left the assessment window" },
  BLOCKED_ACTION_ATTEMPTED: {
    group: "screen",
    finding: "Copy-paste, right-click, and developer tools are blocked during the assessment. The candidate attempted these {times}.",
    activity: "A blocked action was attempted",
  },
  MULTIPLE_DISPLAYS_DETECTED: { group: "screen", finding: "More than one screen was connected to the candidate's computer.", activity: "More than one screen connected" },
  CAMERA_PERMISSION_LOST: { group: "camera", finding: "Camera access was switched off {times} during the assessment.", activity: "Camera access was switched off" },
  CAMERA_STREAM_FAILED: { group: "camera", finding: "The camera stopped working {times} during the assessment.", activity: "The camera stopped working" },
  CAMERA_STREAM_INTERRUPTED: { group: "camera", finding: "The camera stream was interrupted {times}, for {duration}, and recovered.", activity: "The camera stream was interrupted and recovered" },
  MIC_PERMISSION_LOST: { group: "audio", finding: "Microphone access was switched off {times} during the assessment.", activity: "Microphone access was switched off" },
  MIC_STREAM_FAILED: { group: "audio", finding: "The microphone stopped working {times} during the assessment.", activity: "The microphone stopped working" },
  MIC_STREAM_INTERRUPTED: { group: "audio", finding: "The microphone stream was interrupted {times}, for {duration}, and recovered.", activity: "The microphone stream was interrupted and recovered" },
  FAST_TEXT_ENTRY: {
    group: "answers",
    finding: "{answers} entered faster than a person can usually type, or far faster than the candidate's own typing elsewhere in the assessment. This can also happen with an assistive input method, or when a candidate has planned their answer in advance.",
    activity: "An answer was entered much faster than typing usually is",
  },
  QUICK_ANSWER_AFTER_GAP: {
    group: "answers",
    finding: "{answers} typed in a very short time after a long stretch with no typing. This can also happen when a candidate thinks an answer through before writing it.",
    activity: "An answer was typed very quickly after a long stretch with no typing",
  },
  UNIFORM_TEXT_ENTRY: {
    group: "answers",
    finding: "{answers} entered in a single uninterrupted stretch with almost no corrections, which is unusual. This can also happen when a candidate has planned their answer in advance.",
    activity: "An answer was typed in one uninterrupted stretch",
  },
  LOW_TYPED_RATIO: {
    group: "answers",
    finding: "{subject} contained more text than the recorded keystrokes would produce. This can happen with dictation software or an assistive input method as well as with text brought in from elsewhere.",
    activity: "An answer contained more text than was typed",
  },
  TYPING_TIMINGS_MISSING: {
    group: "system",
    finding: "For at least one coding answer, few or none of the keystrokes were recorded, so how it was entered could not be checked. This can happen when the page is reloaded, when a phone keyboard or an input method is used or when the time runs out, as well as with text brought in from elsewhere.",
    activity: "A coding answer arrived without a record of its typing",
  },
  MONITORING_INTERRUPTED: { group: "system", finding: "Monitoring was interrupted for {duration} during the assessment.", activity: "Monitoring was interrupted" },
  DEVICE_RECOVERED: { group: "system", finding: "The camera and microphone were restored {times} after the assessment had paused.", activity: "The camera and microphone were restored" },
  DEVICE_PAUSE_LIMIT_EXCEEDED: {
    group: "system",
    finding: "The camera or microphone stopped again after every pause allowed had been used, so the assessment was ended.",
    activity: "A device stopped again after every pause allowed was used",
  },
  DEVICE_RECOVERY_TIMED_OUT: {
    group: "system",
    finding: "The camera or microphone was not restored within the time allowed, so the assessment was ended.",
    activity: "A device was not restored within the time allowed",
  },
  INTEGRITY_CHECK_FAILED: {
    group: "system",
    finding: "The monitoring components stopped responding and did not recover, so the assessment could not continue.",
    activity: "Monitoring stopped responding and did not recover",
  },
  INTEGRITY_CHECK_WARNING: {
    group: "system",
    finding: "The monitoring components stopped responding {times}, for {duration}, and recovered.",
    activity: "Monitoring stopped responding and recovered",
  },
  SESSION_QUALITY_DEGRADED: {
    group: "system",
    finding: "The candidate's device could not keep up with the usual monitoring rate, so camera monitoring ran at a reduced rate for part of the assessment.",
    activity: "Monitoring ran at a reduced rate",
  },
};
const known = (type: string): type is EventType => type in EVENTS;

export const LOSSES: Record<string, { device: "camera" | "microphone"; fix: string }> = {
  CAMERA_PERMISSION_LOST: { device: "camera", fix: "allow camera access for this page again in your browser" },
  CAMERA_STREAM_FAILED: { device: "camera", fix: "check that your camera is connected and that no other application is using it" },
  MIC_PERMISSION_LOST: { device: "microphone", fix: "allow microphone access for this page again in your browser" },
  MIC_STREAM_FAILED: { device: "microphone", fix: "check that your microphone is connected and that no other application is using it" },
};

const SAVED = " Your answers up to this point have been saved, and the hiring team has been told why the assessment ended.";
/** What ends a session, and what the candidate reads then. */
export const ENDINGS = {
  DEVICE_PAUSE_LIMIT_EXCEEDED: `Your assessment has ended because your camera or microphone stopped again after every pause allowed had been used.${SAVED}`,
  DEVICE_RECOVERY_TIMED_OUT: `Your assessment has ended because your camera or microphone was not working again within the time allowed.${SAVED}`,
  INTEGRITY_CHECK_FAILED: `Your assessment has ended because monitoring stopped working and could not be restored.${SAVED}`,
};
export type Ending = keyof typeof ENDINGS;
const ends = (type: string): type is Ending => type in ENDINGS;

// ── Words ───────────────────────────────────────────────────────────────────

const ONES = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve", "thirteen", "fourteen", "fifteen", "sixteen", "seventeen", "eighteen", "nineteen", "twenty"];
const numberWord = (n: number) => ONES[n] ?? "more than twenty";
const countWord = (n: number) => ["never", "once", "twice"][n] ?? `${numberWord(n)} times`;
const capital = (word: string) => word[0].toUpperCase() + word.slice(1);
/** The summary's lead when nothing raised a concern (`phrasing.no_concern`): what was noted is counted, never denied. */
const noConcern = (notes: number) =>
  notes === 0 ? "No concern was recorded during this assessment." : `No concern was found. ${notes === 1 ? "One note was" : `${capital(numberWord(notes))} notes were`} recorded.`;

/** An approximate duration, never a figure. */
export function durationPhrase(ms: number | null | undefined): string {
  if (!ms || ms <= 0) return "a moment";
  const seconds = ms / 1000;
  if (seconds < 5) return "a few seconds";
  if (seconds < 15) return "about ten seconds";
  if (seconds < 25) return "about twenty seconds";
  if (seconds < 45) return "about half a minute";
  if (seconds < 90) return "about a minute";
  if (seconds < 1200) return `about ${numberWord(Math.round(seconds / 60))} minutes`;
  return seconds < 2700 ? "about half an hour" : "about an hour";
}

// ── Attempts and warnings ───────────────────────────────────────────────────

export const MAX_WARNINGS = 3;
/** Events this close to the attempt just counted are the same act. */
export const SAME_ACT_MS = 5_000;
/** The longest a warning holds the clock when nobody closes it. */
export const WARNING_HOLD_MS = 30_000;
const IGNORE_AWAY_UNDER_MS = 2_000;
const COUNTED_ACTIONS = ["copy", "cut", "paste", "drop"];

export const WARNINGS: Record<string, [what: string, please: string]> = {
  FULLSCREEN_EXITED: ["The assessment left fullscreen", "return to fullscreen and stay there"],
  WINDOW_FOCUS_LOST: ["You left the assessment window", "keep this window in front until you finish"],
  BLOCKED_ACTION_ATTEMPTED: ["Copying and pasting are blocked in this assessment", "type your answers yourself"],
  FAST_TEXT_ENTRY: ["Your last answer was entered much faster than typing usually is", "type your answers yourself as you think them through"],
  QUICK_ANSWER_AFTER_GAP: ["Your last answer was entered very quickly after a long pause", "type your answers yourself as you think them through"],
};

/** Whether an event counts on the one counter of attempts. */
export function isAttempt({ type, durationMs, action }: MonitoringEvent): boolean {
  if (type === "WINDOW_FOCUS_LOST" && durationMs != null && durationMs < IGNORE_AWAY_UNDER_MS) return false;
  if (type === "BLOCKED_ACTION_ATTEMPTED") return COUNTED_ACTIONS.includes(action ?? "");
  return type in WARNINGS;
}

export const warningsUsed = (events: MonitoringEvent[] = []) => events.filter((event) => event.warning).length;

export function warningFor(type: string, number: number): WarningOut {
  const [what, please] = WARNINGS[type];
  const final = number >= MAX_WARNINGS;
  return {
    number,
    max_warnings: MAX_WARNINGS,
    event_type: type,
    final,
    message: `${what}. Please ${please}. ${
      final
        ? "This is your last warning. You can finish the assessment, and every further attempt is recorded for the hiring team."
        : `This is your ${["first", "second"][number - 1]} of ${numberWord(MAX_WARNINGS)} warnings. Every attempt is recorded for the hiring team.`
    }`,
  };
}

/** A silence from the page longer than this is in the report. The clock runs on. */
export const SILENCE_MS = 30_000;

/** How long a typed answer took, when any five seconds of it hold more keys than
 *  a hand can press, twenty-five a second. Null when none do. */
export function fastAnswer({ keydown_offsets_ms }: AnswerBehaviour): number | null {
  const keys = [...keydown_offsets_ms].sort((a, b) => a - b);
  // Counted in the gaps between keys, so a steady twenty-five a second is allowed.
  return keys.some((at, index) => index >= 126 && at - keys[index - 126] <= 5_000) ? keys[keys.length - 1] - keys[0] : null;
}

/** How long a typed answer took, when it came very quickly after a long pause: no key for
 * ninety seconds, then a hundred characters within twenty. Null when it did not.
 * The product also compares typing with the candidate's first two typed answers;
 * a paper has two coding questions, so there is never a third to compare. */
export function quickAnswer({ keydown_offsets_ms, backspace_offsets_ms }: AnswerBehaviour): number | null {
  const keys = [...keydown_offsets_ms].sort((a, b) => a - b);
  if (!keys.length) return null;
  const gaps = keys.map((at, index) => at - (keys[index - 1] ?? 0));
  const start = gaps.indexOf(Math.max(...gaps));
  const typed = keys.length - start - backspace_offsets_ms.filter((at) => at >= keys[start]).length;
  const took = keys[keys.length - 1] - keys[start];
  return gaps[start] >= 90_000 && typed >= 100 && took <= 20_000 ? keys[keys.length - 1] - keys[0] : null;
}

/** How long a typed answer took, when two hundred keys came with no wait of
 *  more than a second and fewer than five corrections. Null when they did not. */
export function uniformAnswer({ keydown_offsets_ms, backspace_offsets_ms }: AnswerBehaviour): number | null {
  const keys = [...keydown_offsets_ms].sort((a, b) => a - b);
  let best = { from: 0, to: 0 };
  for (let from = 0, to = 1; to <= keys.length; to += 1) {
    if (to < keys.length && keys[to] - keys[to - 1] <= 1_000) continue;
    if (to - from > best.to - best.from) best = { from, to };
    from = to;
  }
  const corrections = backspace_offsets_ms.filter((at) => at >= keys[best.from] && at <= keys[best.to - 1]).length;
  return best.to - best.from >= 200 && corrections < 5 ? keys[keys.length - 1] - keys[0] : null;
}

/** One coding answer's running counts: characters it gained, keys pressed for
 *  them, and those gained since timings last came (behaviour.py). */
export interface TypingTotals { added: number; keys: number; fresh: number }

// Words and signs. An editor may write whitespace and closing brackets by itself.
const words = (text: string): string[] => text.match(/[\p{L}\p{N}_]+|[^\s\p{L}\p{N}_)\]}]/gu) ?? [];
const size = (text: string) => words(text).reduce((sum, word) => sum + word.length, 0);

/** Characters `next` has that `old` did not. Moving code about adds none. */
export function newCharacters(old: string, next: string): number {
  let start = 0;
  while (start < Math.min(old.length, next.length) && old[start] === next[start]) start += 1;
  let end = 0;
  while (end < Math.min(old.length, next.length) - start && old[old.length - 1 - end] === next[next.length - 1 - end]) end += 1;
  const had = words(old.slice(start, old.length - end));
  return words(next.slice(start, next.length - end)).reduce((sum, word) => {
    const at = had.indexOf(word);
    if (at < 0) return sum + word.length;
    had.splice(at, 1);
    return sum;
  }, 0);
}

export function countNewText(totals: TypingTotals = { added: 0, keys: 0, fresh: 0 }, old: string, next: string): TypingTotals {
  const brought = newCharacters(old, next);
  const holds = size(next);
  return { ...totals, added: Math.min(totals.added + brought, holds), fresh: Math.min(totals.fresh + brought, holds) };
}

/** Take the timings that came with an answer, null when none came, and judge
 *  the counts once they are long enough or the answer is final. */
export function judgeTyping(
  { added, keys, fresh }: TypingTotals,
  behaviour: AnswerBehaviour | null,
  final: boolean
): { totals: TypingTotals; found: EventType | null } {
  if (behaviour && fresh) {
    keys = Math.min(keys + Math.max(0, behaviour.keydown_offsets_ms.length - behaviour.backspace_offsets_ms.length), added);
    fresh = 0;
  }
  const long = added > 150;
  if (!long && !final) return { totals: { added, keys, fresh }, found: null };
  const found = added < 20 ? null : keys < added * 0.5 ? "TYPING_TIMINGS_MISSING" : long && keys < added * 0.85 ? "LOW_TYPED_RATIO" : null;
  return { totals: { added: 0, keys: 0, fresh: 0 }, found };
}

// ── The report ──────────────────────────────────────────────────────────────

const NO_ISSUES = "Nothing was recorded.";
export const CLOSING =
  "This report reflects only what the system detected during the assessment. It does not affect this candidate's score or ranking; how much weight to give it is entirely your decision.";

export const BLOCKED: [actions: string[] | null, sentence: string, activity: string][] = [
  [["paste"], "Tried to paste into an answer {times}.", "Tried to paste into an answer"],
  [["copy", "cut"], "Tried to copy or cut text {times}.", "Tried to copy or cut text"],
  [["drop"], "Tried to drag and drop text or a file into the page {times}.", "Tried to drag and drop into the page"],
  [null, "Tried another blocked action, such as right-click, printing or developer tools, {times}.", "A blocked action was attempted"],
];
const blockedKind = (action = "") => BLOCKED.find(([actions]) => !actions || actions.includes(action))!;

const fill = (sentence: string, times: number, ms: number) =>
  sentence
    .replace("{times}", countWord(times))
    .replace("{duration}", durationPhrase(ms))
    .replace("{answers}", times <= 1 ? "One answer was" : `${capital(numberWord(times))} answers were`)
    .replace("{subject}", times <= 1 ? "One answer" : `${capital(numberWord(times))} answers`);

const clock = (at: string) => new Intl.DateTimeFormat("en-GB", { hour: "2-digit", minute: "2-digit", timeZone: "Asia/Kolkata" }).format(new Date(at));

function systemDid(event: MonitoringEvent): string {
  if (ends(event.type)) return "Ended the assessment";
  if (event.warning) return `Issued the ${["first", "second", "third"][event.warning - 1]} warning`;
  if (event.note === "paused") return "Paused the assessment";
  if (event.note === "resumed") return "Resumed the assessment";
  return isAttempt(event) ? "Noted it, no further warning" : "Noted it";
}

function warnedSentence(warnings: number, ended: boolean): string {
  if (ended) return warnings ? `The candidate was warned ${countWord(warnings)} before the assessment was ended by the system.` : "The assessment was ended by the system without any prior warning.";
  return warnings ? `The candidate was warned ${countWord(warnings)} and continued to the end of the assessment.` : "The candidate was not warned at any point.";
}

/** The device pauses and what the monitoring could not see. */
function gapsOf(events: MonitoringEvent[]): string[] {
  const paused = events.filter((event) => event.note === "paused").length;
  const resumed = events.filter((event) => event.note === "resumed").length;
  const ended = events.some((event) => event.type.startsWith("DEVICE_") && ends(event.type));
  const tail = ended ? ", and it did not continue after the last pause." : resumed < paused ? "." : paused === 1 ? ", and it resumed." : ", and it resumed each time.";
  return [
    ...(paused ? [`The assessment was paused ${countWord(paused)} while the camera or microphone was restored${tail}`] : []),
    ...events.filter((event) => event.type === "MONITORING_INTERRUPTED").map((event) => fill(EVENTS.MONITORING_INTERRUPTED.finding, 1, event.durationMs ?? 0)),
    ...(events.some((event) => event.type === "SESSION_QUALITY_DEGRADED") ? [EVENTS.SESSION_QUALITY_DEGRADED.finding] : []),
    ...(events.some((event) => event.type === "INTEGRITY_CHECK_WARNING") ? ["Part of the monitoring stopped responding for a time and recovered, so some activity may not have been checked during that period."] : []),
    ...(events.some((event) => event.type === "TYPING_TIMINGS_MISSING") ? [EVENTS.TYPING_TIMINGS_MISSING.finding] : []),
  ];
}

/** The proctoring section of the report, from what the session recorded. */
export function proctoringSection(recorded: MonitoringEvent[]): VHintReport["proctoring"] {
  const events = recorded.filter((event) => known(event.type)).sort((a, b) => a.at.localeCompare(b.at));
  const warnings = warningsUsed(events);
  const ended = events.find((event) => ends(event.type))?.type;
  // One finding for each kind of thing, and leaving full screen is leaving the window.
  const found = new Map<EventType, { times: number; ms: number; rank: number }>();
  for (const event of events) {
    const type = event.type === "FULLSCREEN_EXITED" ? "WINDOW_FOCUS_LOST" : (event.type as EventType);
    const row = found.get(type) ?? { times: 0, ms: 0, rank: 3 };
    found.set(type, {
      times: row.times + (event.note === "repeat" ? 0 : 1),
      ms: row.ms + (event.durationMs ?? 0),
      rank: Math.min(row.rank, event.warning || event.note === "paused" ? 1 : isAttempt(event) || LOSSES[event.type] ? 2 : 3),
    });
  }
  // A microphone lost in the camera's pause is no new pause, and it still happened once.
  const said = [...found].sort(([, a], [, b]) => a.rank - b.rank).map(([type, { times, ms }]) => ({ type, group: EVENTS[type].group, text: fill(EVENTS[type].finding, Math.max(times, 1), ms) }));
  const of = (group: Group) => said.filter((row) => row.group === group && row.type !== "BLOCKED_ACTION_ATTEMPTED").map((row) => row.text);
  const blocked = events.filter((event) => event.type === "BLOCKED_ACTION_ATTEMPTED");
  const screen = [
    ...of("screen"),
    // One line for each kind, so a paste is never hidden inside a total.
    ...said.filter((row) => row.type === "BLOCKED_ACTION_ATTEMPTED" && found.get(row.type)!.times > 0).map((row) => row.text),
    ...BLOCKED.map((kind) => [kind[1], blocked.filter((event) => blockedKind(event.action) === kind).length] as const).filter(([, times]) => times > 0).map(([sentence, times]) => fill(sentence, times, 0)),
  ];
  const checks: [string, string[]][] = [["Screen and browser", screen], ["Camera", of("camera")], ["Sound", of("audio")], ["Answer patterns", of("answers")]];
  const flagged = checks.some(([, sentences]) => sentences.length > 0);
  // Blocked attempts lead only when nothing else does: they flag the report too.
  const notable = (said.find((row) => row.group !== "system" && row.type !== "BLOCKED_ACTION_ATTEMPTED") ?? said.find((row) => row.type === "BLOCKED_ACTION_ATTEMPTED"))?.text;
  const gaps = gapsOf(events);
  return {
    status: flagged ? "Flagged for review" : "No flags observed",
    summary: [
      ended === "INTEGRITY_CHECK_FAILED"
        ? "Assessment ended early. Monitoring could not continue, and the assessment was stopped."
        : ended
        ? "Assessment ended early because the camera or microphone stopped and was not restored within the rules the candidate was shown before starting."
        : warnings
          ? `Assessment completed. The candidate was warned ${countWord(warnings)} during the session.`
          : events.length
            ? "Assessment completed."
            : "Assessment completed. The candidate's browser reported no issues.",
      notable ? `The most notable thing detected: ${notable[0].toLowerCase()}${notable.slice(1)}` : noConcern(events.length),
      warnedSentence(warnings, Boolean(ended)),
      ...gaps.slice(0, 2),
    ].join(" "),
    checks: [
      ...checks.map(([label, sentences]) => ({ label, status: sentences.join(" ") || NO_ISSUES })),
      { label: "Monitoring", status: gaps.length ? "Incomplete for part of the session." : "Complete for the whole session." },
    ],
    events: events.map((event) => ({
      at: clock(event.at),
      label: event.type === "BLOCKED_ACTION_ATTEMPTED" ? blockedKind(event.action)[2] : EVENTS[event.type as EventType].activity,
      detail: `${event.durationMs ? durationPhrase(event.durationMs) : "Momentary"}. ${systemDid(event)}`,
    })),
    review_note: flagged ? CLOSING : null,
  };
}
