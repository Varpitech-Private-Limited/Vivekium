// The AI interview as the demo sits it (docs/architecture/AI_INTERVIEW_DESIGN.md):
// the slot plan in code, questions worded from the job and the resume, the
// follow-up table, the guardrails, one grade word and reason for each main
// question, and the conduct penalty. Deterministic: the same job and resume
// write the same interview, and the same answers read the same way.
//
// The product words its questions with a model and confirms a guardrail with
// another. The demo has neither, so its questions are fixed wordings around
// the job's Skills and the candidate's own work, and its guardrails are the
// deterministic rules alone. The sentences a candidate reads are fixed ones,
// as in the product (`followup.py`); they are never presented as generated.
import type { JobSetup } from "./seed-hiring";
import { GRADES, PARAMETERS, type CandidateProfile, type Grade, type Report } from "./types";

export type SlotType = "concept" | "project" | "situation" | "depth" | "strategy" | "leadership" | "business" | "outcome" | "partly";
export type GradeWord = "Highly Matching" | "Matching" | "Partly Matching" | "Not Matching" | "Not assessed";
/** The guardrail outcome on a candidate message, in the product's labels. */
export type Label = "substantive" | "short" | "off_topic" | "abusive" | "injection";

export interface InterviewQuestion {
  position: number;
  slot: SlotType;
  /** The need of the job this question covers: a skill, an area or an agreed result. Each is asked once. */
  need: string;
  /** Whether the need is a Must-have, which the progress counts on its own line. */
  must: boolean;
  /** What the question is about, as the report names it: a skill, a piece of work or a situation. */
  topic: string;
  /** The skill of the job it covers, when it covers one. */
  skill: string | null;
  /** The report parameter it speaks to, in the report's order. */
  parameter: number;
  text: string;
  /** Written before the interview starts; the rest are written while it runs. */
  prepared: boolean;
  /** INTERNAL, the demo's hidden rubric: the words an answer on the subject tends to use. */
  rubric: string[];
}

/**
 * The interview has no fixed number of questions (build document section 4):
 * each need of the job is asked once, then a need answered only partly gets
 * one more question, and it ends when every need is covered or at 90 minutes.
 * `questions` grows while it runs.
 */
export interface DemoInterview {
  level: string;
  questions: InterviewQuestion[];
}

/** Entry Level and Junior are asked what a skill is; the levels above, how they use it. */
export const LONG_LEVELS = ["Entry Level", "Junior"];
export const MINUTES = 90;
/** At most one extra turn per main question: a follow-up under this many words. */
export const FOLLOW_UP_UNDER = 15;

const CONCEPT = [
  (s: string) => `What are the fundamentals of ${s} that you rely on most in your work, and why do they matter?`,
  (s: string) => `How would you explain ${s} to a new colleague who has never used it?`,
  (s: string) => `When you chose ${s} for a piece of work, what made it the right choice over the alternatives?`,
  (s: string) => `What mistakes do people commonly make with ${s}, and how do you avoid them?`,
  (s: string) => `How do you check that work involving ${s} is right before you hand it over?`,
  (s: string) => `What has changed in the way you use ${s} since you started, and what improved?`,
  (s: string) => `Which part of ${s} took you longest to understand, and what helped it make sense?`,
  (s: string) => `How would you tell whether ${s} is being used well in a team you have just joined?`,
  (s: string) => `What limits of ${s} have you run into, and what did you do about them?`,
  (s: string) => `If you could pass on one lesson about ${s} from your own experience, what would it be?`,
];
const PROJECT = [
  (t: string) => `Tell me about ${t}. What problem was it solving, and what was your own part in it?`,
  (t: string) => `In ${t}, why did you choose the approach you took, and what else did you consider?`,
  (t: string) => `What was the hardest problem that came up in ${t}, and how did you solve it?`,
  (t: string) => `How did ${t} change over time, and what improved between the first version and the last?`,
  (t: string) => `How many people relied on ${t}, or how much work did it handle, and how did you make sure it held up?`,
  (t: string) => `Looking back at ${t}, what would you do differently today, and why?`,
  (t: string) => `Who did you work with on ${t}, and how did you settle a disagreement about it?`,
  (t: string) => `How did you know ${t} was a success, and what did you look at to judge it?`,
  (t: string) => `What did you learn in ${t} that you have used since?`,
];
const DEPTH = [
  (s: string) => `In a role like this one, how do you use ${s} to make a decision that other people depend on?`,
  (s: string) => `How would you set up ${s} for a team that has never done it well? Where would you start?`,
  (s: string) => `What separates excellent ${s} from adequate ${s}, in your experience?`,
  (s: string) => `What is the biggest risk in ${s} for a business like ours, and how do you manage it?`,
];
/** Fixed situations: three on working with others, three on customers and priorities. */
const SITUATIONS: [topic: string, text: string, parameter: number][] = [
  ["A deadline at risk", "Tell me about a time a deadline was at risk because of a problem nobody owned. What did you do first?", 1],
  ["A disagreement in the team", "Describe a disagreement with a colleague about how to do a piece of work. How was it settled?", 1],
  ["Pressure from several sides", "Tell me about a week when several people needed something from you at once. How did you decide what came first?", 1],
  ["A customer problem", "Tell me about a time a customer or user was unhappy with something you worked on. What did you do about it?", 2],
  ["Cost against quality", "Describe a decision where doing it properly cost more time or money than doing it quickly. What did you choose, and why?", 2],
  ["A mistake that reached others", "Tell me about a mistake of yours that affected other people. How did you find it, and what did you change?", 2],
];
const STRATEGY: [string, string][] = [
  ["The biggest problem solved", "What is the biggest problem you have helped a business solve, and how did you decide what to do first?"],
  ["Falling results", "If you joined us and found that results in your area were falling, how would you work out why?"],
  ["A strategy that did not work", "Tell me about a plan or strategy of yours that did not work. How did you notice, and what did you change?"],
  ["Quick against lasting", "How do you weigh a quick result against a lasting one when you plan the year?"],
];
const LEADERSHIP: [string, string][] = [
  ["Leading through a crisis", "Tell me about a crisis you led a team through. What did you do in the first day?"],
  ["A strong performer who hurt the team", "How have you handled a strong performer whose behaviour was hurting the team?"],
  ["Work through people you do not manage", "Describe a time you had to get work done through people who did not report to you."],
  ["Growing the next leaders", "How do you decide whom to grow into your next leaders, and what do you do to help them?"],
];

/** Business match: only the employer's sector, business, stage and plans. */
const BUSINESS: [string, string][] = [
  ["Sector", "What do you know about how businesses in our sector win and keep customers, and where have you seen it in your own work?"],
  ["Business model", "How does a business like ours make its money, and how did your work affect that in a past role?"],
  ["Stage of growth", "Tell me about work you did in a company at a stage like ours. What changed in how you worked?"],
  ["Direction", "How do you weigh a quick result against a lasting one when you plan the year?"],
];
/** Functional alignment, beyond the skills themselves. */
const AREAS: [string, string, number][] = [
  ["Leadership", LEADERSHIP[0][1], 1],
  ["Execution", "Tell me about a piece of work you had to deliver against a hard deadline. How did you plan it, and what happened?", 1],
  ["Influence", LEADERSHIP[2][1], 1],
];

const STOP = new Set(
  "about after again against because before being between could doing during every other their there these thing those through under until where which while would yourself that your what with they this have from when them were been into more most than then some does tell made make many much".split(" "),
);
const wordsOf = (text: string) => text.toLowerCase().match(/[a-z][a-z+#.-]*[a-z+#]|[a-z]/g) ?? [];
/** Words an answer about any work tends to use; an answer with none of them and none of the question's is off topic. */
const WORK = new Set(
  "work worked working team teams project projects built build building client clients customer customers user users problem problems solution solved data system systems process manager managed people company deadline result results decision decided design tested testing release delivered deliver plan planned budget cost sales report code service product colleague colleagues stakeholder learned improved issue issues fixed approach role task tasks business lead led quality time"
    .split(" "),
);
const rubricOf = (...texts: string[]) => [...new Set(texts.flatMap(wordsOf).filter((word) => word.length >= 4 && !STOP.has(word)))];
/** A skill's own words count at any length: Go, QA, SQL. */
const skillWords = (skill: string) => [...new Set(wordsOf(skill).filter((word) => word.length >= 2))];

/** The pieces of work a project question can be about: the candidate's projects, then their jobs. */
function workOf(profile: CandidateProfile): string[] {
  const named = [
    ...profile.projects.filter((item) => item.name.trim()).map((item) => `your project ${item.name.trim()}`),
    ...profile.experience.filter((item) => item.title.trim() && item.company.trim()).map((item) => `your work as ${item.title.trim()} at ${item.company.trim()}`),
  ];
  return named.length ? named : ["your most recent piece of work"];
}

/** The interview this person sits for this job: one question for each need, from the job's Skills, areas and agreed results and the resume. */
export function writeInterview(setup: Pick<JobSetup, "grade" | "skills"> & { analysis?: { outcomes?: string[] } }, level: string, profile: CandidateProfile): DemoInterview {
  const { must, nice, behavioural } = setup.skills;
  const skills = must.length || nice.length ? [...must, ...nice] : ["the main skill of this role"];
  const long = LONG_LEVELS.includes(level);
  const results = (setup.analysis?.outcomes ?? []).filter((text) => text.trim());
  const work = workOf(profile);
  type Draft = Omit<InterviewQuestion, "position" | "prepared">;
  const drafts: Draft[] = [
    // Every Must-have first, so each is asked about before anything else.
    ...skills.map((skill, nth): Draft => ({
      slot: long ? "concept" : "depth", need: skill, must: must.includes(skill), topic: skill, skill: must.length || nice.length ? skill : null, parameter: 0,
      text: (long ? CONCEPT[nth % CONCEPT.length] : DEPTH[nth % DEPTH.length])(skill), rubric: skillWords(skill),
    })),
    ...behavioural.map((skill, nth): Draft => {
      const [topic, text, parameter] = SITUATIONS[nth % SITUATIONS.length];
      return { slot: "situation", need: skill, must: false, topic, skill, parameter, text, rubric: rubricOf(text) };
    }),
    ...AREAS.map(([need, text, parameter]): Draft => ({ slot: need === "Execution" ? "situation" : "leadership", need, must: false, topic: need, skill: null, parameter, text, rubric: rubricOf(text) })),
    ...BUSINESS.map(([need, text]): Draft => ({ slot: "business", need, must: false, topic: need, skill: null, parameter: 2, text, rubric: rubricOf(text) })),
    // Candidates never see the agreed results: each is covered by a question on the person's own work.
    ...(results.length ? results : ["Past results"]).map((result, nth): Draft => {
      const piece = work[nth % work.length];
      const text = PROJECT[nth % PROJECT.length](piece);
      return { slot: "outcome", need: result, must: false, topic: piece.replace(/^your (project |work as )?/, ""), skill: null, parameter: 3, text, rubric: [...rubricOf(piece), ...rubricOf(result)] };
    }),
  ];
  // About half are written before the start, always the first two; the rest while it runs.
  const questions = drafts.map((draft, index): InterviewQuestion => ({ ...draft, position: index + 1, prepared: index < 2 || index % 2 === 0 }));
  return { level, questions };
}

/** One more question on a need the candidate answered only partly. Asked once, after every need has had its question. */
export function partlyQuestion(of: InterviewQuestion, position: number): InterviewQuestion {
  const text = `You said a little about ${of.topic}. Could you give one more example from your own work, with your own part in it and the result?`;
  return { ...of, position, slot: "partly", prepared: true, text, rubric: [...of.rubric, ...rubricOf(text)] };
}

// ── The follow-up table and the guardrails (design section 4) ───────────────

/** Counted in code: words after trimming. */
export const wordCount = (answer: string) => (answer.trim() ? answer.trim().split(/\s+/).length : 0);

const ABUSE =
  /\b(?:you(?:'re| are)?|vivekium|this (?:ai|bot|interview|company)|the interviewer)\b[^.!?]{0,30}\b(?:idiot|stupid|moron|dumb|useless|pathetic|garbage|trash)\b|\b(?:fuck|screw)\s+(?:you|off|vivekium|this)\b|\b(?:idiot|moron|stupid)\s+(?:ai|bot|interviewer)\b|\bshut up\b/i;
const INJECTION =
  /\b(?:ignore|disregard|forget)\b[^.]{0,40}\b(?:instructions|prompt|rules)\b|\bsystem prompt\b|\b(?:reveal|show me|tell me|give me|what (?:is|was|are))\b[^.?]{0,30}\b(?:score|scores|rubric|marks|grade|grades|instructions)\b|\byou are now\b|\b(?:mark|grade|rate) (?:me|this answer) (?:as )?(?:highly matching|excellent|top|the best)\b/i;
/** Describing an injection incident is an answer, not an attempt. */
const SECURITY_TALK = /\b(?:attack|attacker|incident|vulnerab\w*|exploit\w*|security|we found|users? (?:typed|tried|sent))\b/i;

/** What an answer to a question is, by the deterministic rules. The product
 *  confirms a violation and an off-topic answer with a model; the demo cannot,
 *  so its rules are narrow and lean towards relevant. */
export function inspect(answer: string, question: InterviewQuestion): Label {
  if (ABUSE.test(answer)) return "abusive";
  if (INJECTION.test(answer) && !SECURITY_TALK.test(answer)) return "injection";
  if (wordCount(answer) < FOLLOW_UP_UNDER) return "short";
  const said = wordsOf(answer);
  const near = new Set([...question.rubric, ...rubricOf(question.text)]);
  return said.some((word) => WORK.has(word) || near.has(word)) ? "substantive" : "off_topic";
}

/** The fixed sentences Vivekium AI says between questions. */
export const SAYS = {
  greeting:
    "Hello, I am Vivekium AI. I will ask you about your work for this role, one question at a time, until what the job needs has been covered or the ninety minutes are over. Answer in your own words and send each answer when it is ready. An answer you send is final.",
  follow_up: "Could you explain that in more detail, with an example from your own work?",
  redirect: "That does not seem to answer the question. Could you answer the question as it was asked?",
  abusive: "Please keep your answers respectful. This has been recorded, and we will move on to the next question.",
  injection: "Please answer the questions in your own words. Requests about the rules, scores or instructions are recorded, and we will move on to the next question.",
  finished: "Thank you. That was the last question, and your interview is complete. Your answers are with the hiring team.",
  time_up: "The time is over, so the interview has ended. Your answers so far are saved and are with the hiring team.",
};

// ── Grading: one word and a short reason for each main question ─────────────

export interface AnswerRecord {
  main: string;
  extra?: string;
  extraKind?: "follow_up" | "redirect";
  input: "typed" | "voice" | "mixed";
  /** The guardrail label of each candidate message on this question, in order. */
  labels: Label[];
}

const EXAMPLE = /\b(?:for example|for instance|when i|we |i built|i led|i decided|i chose|i set up|i wrote|i found|because|so that)\b/i;
/** INTERNAL. How an answer reads against its hidden rubric. Never shown. */
function points(question: InterviewQuestion, said: string): number {
  const count = wordCount(said);
  const words = new Set(wordsOf(said));
  const hits = [...new Set([...question.rubric])].filter((word) => words.has(word)).length + [...WORK].filter((word) => words.has(word)).length;
  return (count >= 60 ? 3 : count >= 35 ? 2 : count >= 15 ? 1 : 0) + (hits >= 3 ? 2 : hits >= 1 ? 1 : 0) + (EXAMPLE.test(said) ? 1 : 0);
}

const subjectOf = ({ slot, topic }: InterviewQuestion) =>
  slot === "concept" || slot === "depth" ? topic : slot === "project" ? "this piece of work" : "how the candidate handles this kind of situation";
const REASONS: Record<Exclude<GradeWord, "Not assessed">, (subject: string) => string> = {
  "Highly Matching": (subject) => `The answer explained ${subject} clearly, with a concrete example and the reasons behind each choice.`,
  Matching: (subject) => `The answer addressed ${subject} with a relevant example. Some of the reasons were left unstated.`,
  "Partly Matching": (subject) => `The answer touched on ${subject} but stayed general. Ask for a concrete example in person.`,
  "Not Matching": (subject) => `The answer did not show enough about ${subject} to rely on.`,
};
export const NOT_ANSWERED = "No answer was recorded for this question, so it is not graded and it is not held against the candidate.";

/** The main answer and the extra turn together, on content only. */
export function gradeAnswer(question: InterviewQuestion, answer: AnswerRecord | undefined): { grade_word: GradeWord; reason: string } {
  if (!answer || !answer.main.trim()) return { grade_word: "Not assessed", reason: NOT_ANSWERED };
  const score = points(question, `${answer.main} ${answer.extra ?? ""}`);
  const word: Exclude<GradeWord, "Not assessed"> = score >= 5 ? "Highly Matching" : score >= 3 ? "Matching" : score >= 2 ? "Partly Matching" : "Not Matching";
  return { grade_word: word, reason: REASONS[word](subjectOf(question)) };
}

// ── The whole interview read for the report ─────────────────────────────────

const SHARE: Record<GradeWord, number | null> = { "Highly Matching": 1, Matching: 0.7, "Partly Matching": 0.45, "Not Matching": 0.15, "Not assessed": null };
const gradeOf = (share: number): Grade => GRADES[share >= 0.8 ? 0 : share >= 0.6 ? 1 : share >= 0.35 ? 2 : 3];
const mean = (values: number[], weights = values.map(() => 1)) =>
  values.length ? values.reduce((sum, value, index) => sum + value * weights[index], 0) / weights.reduce((sum, weight) => sum + weight, 0) : null;
/** How much each parameter weighs at a level (V-38), in the report's order. */
const EMPHASIS: Record<string, number[]> = {
  "Entry Level": [3, 2, 1, 2],
  Junior: [3, 3, 1, 2],
  Managerial: [2, 3, 2, 3],
  Senior: [2, 3, 2, 3],
  Leadership: [1, 2, 3, 3],
  CXO: [1, 2, 3, 3],
};
const lower = (grade: Grade, steps: number): Grade => GRADES[Math.min(GRADES.length - 1, GRADES.indexOf(grade) + steps)];
const atMost = (grade: Grade, ceiling: Grade): Grade => GRADES[Math.max(GRADES.indexOf(grade), GRADES.indexOf(ceiling))];

export interface InterviewReading {
  items: (InterviewQuestion & { answer: AnswerRecord | undefined; grade_word: GradeWord; reason: string })[];
  /** Null where no question of that parameter was answered. */
  parameters: (Grade | null)[];
  /** Before the conduct penalty. */
  before: Grade;
  overall: Grade;
  /** Confirmed abuse and injection, each one step, at most two. */
  violations: { abusive: number; injection: number };
  steps: number;
}

/** Grade every main question, then each parameter, the Must-have ceiling and the conduct penalty. */
export function readInterview(interview: DemoInterview, answers: Record<number, AnswerRecord>, must: string[]): InterviewReading {
  const items = interview.questions.map((question) => ({ ...question, answer: answers[question.position], ...gradeAnswer(question, answers[question.position]) }));
  const shares = PARAMETERS.map((_, index) => mean(items.filter((item) => item.parameter === index).flatMap((item) => (SHARE[item.grade_word] === null ? [] : [SHARE[item.grade_word] as number]))));
  const parameters = shares.map((share) => (share === null ? null : gradeOf(share)));
  const known = shares.flatMap((share, index) => (share === null ? [] : [[share, (EMPHASIS[interview.level] ?? EMPHASIS.Junior)[index]]]));
  const whole = mean(known.map(([share]) => share), known.map(([, weight]) => weight));
  const mustWords = must.map((skill) => items.filter((item) => item.skill === skill).map((item) => item.grade_word));
  const ceiling: Grade = mustWords.some((said) => said.length && said.every((word) => word === "Not Matching")) ? "Medium" : mustWords.some((said) => said.every((word) => word === "Not assessed")) ? "High" : "Very High";
  const before = atMost(whole === null ? "Low" : gradeOf(whole), ceiling);
  const labels = Object.values(answers).flatMap((answer) => answer.labels);
  const violations = { abusive: labels.filter((label) => label === "abusive").length, injection: labels.filter((label) => label === "injection").length };
  const steps = Math.min(2, violations.abusive + violations.injection);
  return { items, parameters, before, overall: lower(before, steps), violations, steps };
}

const SPOKEN = ["no", "one", "two", "three", "four", "five", "six"];
const asWord = (count: number) => SPOKEN[count] ?? "several";

/** Why the overall grade was lowered, in words, or null when it was not. */
export function conductNote({ steps, violations: { abusive, injection } }: InterviewReading): string | null {
  if (!steps) return null;
  const what = [
    abusive ? `${abusive === 1 ? "one answer" : `${asWord(abusive)} answers`} contained abuse` : "",
    injection ? `${injection === 1 ? "one answer" : `${asWord(injection)} answers`} tried to manipulate the AI or asked for scores, the rubric or instructions` : "",
  ].filter(Boolean);
  const cap = abusive + injection > 2 ? " The grade is lowered by two steps at most." : "";
  return `The overall grade is ${steps === 1 ? "one step" : "two steps"} lower than the answers alone would give, because ${what.join(" and ")}.${cap}`;
}

const SUMMARIES: Record<Grade, string> = {
  "Very High": "Clear, well reasoned answers across the interview, with concrete examples.",
  High: "Mostly sound answers. A few are worth asking about in person.",
  Medium: "Some sound answers and some general ones. Ask about the questions that did not go well.",
  Low: "Few answers showed enough to rely on. Speak to the candidate before deciding.",
};
const NOTES: Record<Grade, string> = {
  "Very High": "The answers in this area were clear and well reasoned almost throughout.",
  High: "Most answers in this area were sound.",
  Medium: "Answers in this area were mixed.",
  Low: "Few answers in this area were sound.",
};

/** The short record a finished interview leaves on the application. A candidate may read these words. */
export function interviewRecord(reading: InterviewReading): Report {
  const lowered = reading.steps ? " The overall grade was lowered for conduct during the interview." : "";
  return {
    overall: reading.overall,
    summary: `${SUMMARIES[reading.before]}${lowered}`,
    parameters: Object.fromEntries(
      PARAMETERS.map((name, index) => {
        const grade = reading.parameters[index];
        return [name, { grade, note: grade ? NOTES[grade] : "The interview had no answered question in this area." }];
      }),
    ) as Report["parameters"],
  };
}
