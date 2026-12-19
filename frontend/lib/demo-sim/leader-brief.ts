// "Hear the leaders, set the results" as rules: who is asked what, how answers
// are put side by side, what counts as a disagreement and what confirming
// still needs. The same rules as the product's `services/leadership/brief.py`.
// Pure, so the seed can use it; the actions are in `hiring.ts`.

export const LEADER_TYPES = {
  hiring_manager: "Hiring Manager",
  functional_head: "Functional Head",
  cxo: "CXO",
  ceo: "CEO",
  md: "MD",
} as const;
export type LeaderType = keyof typeof LEADER_TYPES;

export const TOPIC_LABELS = {
  business_direction: "Business direction",
  function_mandate: "The function's mandate",
  leadership_expectations: "Leadership expectations",
  judged_on: "What the role will be judged on",
  expected_results: "Expected results",
} as const;
export type Topic = keyof typeof TOPIC_LABELS;
export type TextTopic = Exclude<Topic, "expected_results">;
export const TOPICS = Object.keys(TOPIC_LABELS) as Topic[];
export const REQUIRED_TOPICS: Topic[] = ["function_mandate", "judged_on", "expected_results"];

export const QUESTIONS: Record<Topic, string> = {
  business_direction: "Where is the business heading over the next year, and why does it need this role now?",
  function_mandate: "What is this function responsible for, and what part of that will this role own?",
  leadership_expectations: "How do you expect this person to work with the team, with other functions and with you?",
  judged_on: "What will this role be judged on? Write one point on each line, the most important first.",
  expected_results: "What results do you expect, and how will you know each one has been reached?",
};

const COMPANY_LEADER: Topic[] = ["business_direction", "leadership_expectations", "judged_on", "expected_results"];
const FUNCTION_LEADER: Topic[] = ["function_mandate", "leadership_expectations", "judged_on", "expected_results"];
export const TOPICS_FOR_TYPE: Record<LeaderType, Topic[]> = {
  md: COMPANY_LEADER,
  ceo: COMPANY_LEADER,
  cxo: TOPICS,
  functional_head: FUNCTION_LEADER,
  hiring_manager: FUNCTION_LEADER,
};

export interface ExpectedResult {
  outcome: string;
  measure: string;
}
export type Answers = Record<TextTopic, string> & { expected_results: ExpectedResult[] };
export const NO_ANSWERS: Answers = {
  business_direction: "",
  function_mandate: "",
  leadership_expectations: "",
  judged_on: "",
  expected_results: [],
};

export interface LeaderInvite {
  id: string;
  token: string;
  /** Links a resend replaced. They say so instead of "not valid". */
  replaced: string[];
  type: LeaderType;
  name: string;
  email: string;
  /** Persona id of whoever invited them; they get the emails back. */
  invitedBy: string;
  dueAt: string;
  openedAt: string | null;
  submittedAt: string | null;
  remindedAt: string | null;
  revokedAt: string | null;
  draft: Answers | null;
  answers: Answers | null;
}

export interface Said {
  inviteId: string;
  name: string;
  type: LeaderType;
  text: string;
}
export interface BriefTopic {
  text: string;
  edited: boolean;
  said: Said[];
}
export interface Conflict {
  topic: Topic;
  statements: Said[];
}
export interface RoleBrief {
  version: number;
  topics: Record<Topic, BriefTopic>;
  conflicts: Conflict[];
  confirmedAt: string | null;
  /** Null for a job that was live before leaders were asked. */
  confirmedBy: string | null;
}

export const emptyBrief = (): RoleBrief => ({
  version: 0,
  topics: Object.fromEntries(TOPICS.map((topic) => [topic, { text: "", edited: false, said: [] }])) as unknown as RoleBrief["topics"],
  conflicts: [],
  confirmedAt: null,
  confirmedBy: null,
});

export type LeaderStatus = "Invited" | "Opened" | "Submitted" | "Overdue" | "Withdrawn";

export function leaderStatus(invite: LeaderInvite, now = Date.now()): LeaderStatus {
  if (invite.revokedAt) return "Withdrawn";
  if (invite.submittedAt) return "Submitted";
  if (Date.parse(invite.dueAt) <= now) return "Overdue";
  return invite.openedAt ? "Opened" : "Invited";
}

/** The answers without result rows nobody wrote in, trimmed. */
export function cleanAnswers(answers: Answers): Answers {
  const rows = answers.expected_results.map((row) => ({ outcome: row.outcome.trim(), measure: row.measure.trim() }));
  return {
    business_direction: answers.business_direction.trim(),
    function_mandate: answers.function_mandate.trim(),
    leadership_expectations: answers.leadership_expectations.trim(),
    judged_on: answers.judged_on.trim(),
    expected_results: rows.filter((row) => row.outcome || row.measure),
  };
}

/** What stops these answers from being sent, by topic. */
export function answerProblems(type: LeaderType, answers: Answers): Partial<Record<Topic, string>> {
  const clean = cleanAnswers(answers);
  const found: Partial<Record<Topic, string>> = {};
  for (const topic of TOPICS_FOR_TYPE[type]) {
    if (topic === "expected_results") {
      if (clean.expected_results.length === 0) found[topic] = "Add at least one expected result.";
      else if (clean.expected_results.some((row) => row.outcome.length < 3 || !row.measure)) {
        found[topic] = "Give each result and how you will know it has been reached.";
      }
    } else if (clean[topic].length < 10) {
      found[topic] = "Please write a little more.";
    }
  }
  return found;
}

const lines = (text: string) => text.split(/\r?\n/).map((line) => line.trim().replace(/\s+/g, " ")).filter(Boolean);

const answerText = (answers: Answers, topic: Topic) =>
  topic === "expected_results"
    ? answers.expected_results.map((row) => `${row.outcome}: ${row.measure}`).join("\n")
    : lines(answers[topic]).join("\n");

const STOP = new Set(
  "the and for with that this from into our their your will have has are was were who what when which than then they them its his her all any each per can must should not never role person every team company business work".split(" "),
);
/** The first five letters, so "reduce" and "reducing" are one word. */
const words = (line: string) =>
  new Set((line.toLowerCase().match(/[a-z]{3,}/g) ?? []).filter((word) => !STOP.has(word)).map((word) => word.slice(0, 5)));

function sameSubject(a: string, b: string): boolean {
  const left = words(a);
  const right = words(b);
  const smaller = Math.min(left.size, right.size);
  if (smaller === 0) return a.toLowerCase() === b.toLowerCase();
  return [...left].filter((word) => right.has(word)).length / smaller >= 0.5;
}

const numbers = (text: string) => [...new Set(text.match(/\d+(?:[.,]\d+)*/g) ?? [])].sort().join();
const saysNo = (text: string) => /\b(?:not|never|no|without|avoid|stop)\b/i.test(text);
const contradicts = (a: string, b: string) => numbers(a) !== numbers(b) || saysNo(a) !== saysNo(b);

function differentMeasure(a: string, b: string): boolean {
  const [left, right] = [a, b].map((line) => {
    const at = line.indexOf(": ");
    return at < 0 ? [line, ""] : [line.slice(0, at), line.slice(at + 2)];
  });
  return sameSubject(left[0], right[0]) && !sameSubject(left[1], right[1]);
}

/** Topics where two answers with nothing in common are themselves a disagreement. */
const MUST_OVERLAP: Topic[] = ["leadership_expectations", "judged_on", "expected_results"];

function disagreement(topic: Topic, a: Said, b: Said): Conflict | null {
  const [linesA, linesB] = [lines(a.text), lines(b.text)];
  const related = linesA.flatMap((x) => linesB.filter((y) => sameSubject(x, y)).map((y) => [x, y] as const));
  const agreed = new Set(linesA.map((x) => x.toLowerCase()).filter((x) => linesB.some((y) => y.toLowerCase() === x)));
  for (const [x, y] of related) {
    if (agreed.has(x.toLowerCase()) || agreed.has(y.toLowerCase())) continue;
    if (contradicts(x, y) || (topic === "expected_results" && differentMeasure(x, y))) {
      return { topic, statements: [{ ...a, text: x }, { ...b, text: y }] };
    }
  }
  return related.length === 0 && MUST_OVERLAP.includes(topic) ? { topic, statements: [a, b] } : null;
}

/**
 * Every leader's latest answers as one brief. Where leaders add to each other
 * the text carries every distinct line. Where they disagree it is left empty:
 * nobody's words are chosen for them. A topic the company edited keeps its
 * text unless a leader then says something that disagrees.
 */
export function consolidate(invites: LeaderInvite[], previous: RoleBrief): RoleBrief {
  const next = emptyBrief();
  next.version = previous.version + 1;
  for (const topic of TOPICS) {
    const said: Said[] = invites.flatMap((invite) => {
      const text = invite.answers && !invite.revokedAt ? answerText(invite.answers, topic) : "";
      return text ? [{ inviteId: invite.id, name: invite.name, type: invite.type, text }] : [];
    });
    const before = previous.topics[topic];
    if (before.edited && JSON.stringify(before.said) === JSON.stringify(said)) {
      next.topics[topic] = structuredClone(before);
      continue;
    }
    const found = said.flatMap((a, i) => said.slice(i + 1).flatMap((b) => disagreement(topic, a, b) ?? []));
    next.conflicts.push(...found);
    const distinct = new Map<string, string>();
    for (const line of said.flatMap((item) => lines(item.text))) {
      if (!distinct.has(line.toLowerCase())) distinct.set(line.toLowerCase(), line);
    }
    const keep = found.length === 0 && before.edited;
    next.topics[topic] = { text: found.length ? "" : keep ? before.text : [...distinct.values()].join("\n"), edited: keep, said };
  }
  return next;
}

/** The company's own words. Writing a topic settles its disagreement; emptying it does not. */
export function applyEdits(brief: RoleBrief, edits: Partial<Record<Topic, string>>): RoleBrief {
  const next = structuredClone(brief);
  next.version += 1;
  for (const topic of TOPICS) {
    const edit = edits[topic];
    if (edit === undefined) continue;
    const text = lines(edit).join("\n");
    if (text) next.conflicts = next.conflicts.filter((conflict) => conflict.topic !== topic);
    if (text !== next.topics[topic].text) next.topics[topic] = { ...next.topics[topic], text, edited: true };
  }
  return next;
}

/** What still stands between the company and Confirm the role. */
export function missingForConfirm(brief: RoleBrief): string[] {
  const disputed = [...new Set(brief.conflicts.map((conflict) => conflict.topic))];
  return [
    ...disputed.map((topic) => `settle the disagreement on: ${TOPIC_LABELS[topic]}`),
    ...REQUIRED_TOPICS.filter((topic) => !disputed.includes(topic) && !brief.topics[topic].text.trim()).map(
      (topic) => `write: ${TOPIC_LABELS[topic]}`,
    ),
  ];
}

/** Lines of the brief the assessment leaves out, each with the reason in words. */
export function notUsed(text: string): { text: string; reason: string }[] {
  return lines(text).flatMap((line) => {
    if (/\b(age|aged|young|male|female|gender|married|unmarried|religion|caste|pregnan\w*|disab\w*)\b/i.test(line)) {
      return [{ text: line, reason: "It is about who somebody is, not about the work." }];
    }
    return /\bcultur\w* fit\b/i.test(line) ? [{ text: line, reason: "Culture fit cannot be shown with evidence." }] : [];
  });
}
