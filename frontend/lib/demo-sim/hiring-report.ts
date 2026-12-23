// The V-HINT report (4.0) of one application, in the contract's shape. Each
// finished sample assessment has a written dossier over the paper its job
// used: the dossier says what was chosen and what it showed, and this file
// lays both out with the profile, the employer checks and the job's settings.
// An assessment that a visitor sits in the demo has no dossier: its report is
// read from that paper, its answers and their outcomes. Words only.
import { DOSSIERS, gradeOf } from "@/lib/demo-backend/content/reports";
import { PAPERS } from "@/lib/demo-backend/content/question-sets";
import { answerText, chosenOptions, credit, gradeAnswers, outcomeOf, type OutcomeWord } from "@/lib/demo-backend/content/papers";
import { readSkills, type SkillReading } from "@/lib/demo-backend/content/papers/reading";
import type { Axis, CasePart, Dossier, Letter, Paper, Written } from "@/lib/demo-backend/content/types";
import { readRuntime } from "@/lib/demo-backend/handlers/candidate-assessment";
import { paperOf } from "@/lib/demo-backend/handlers/candidate-paper";
import {
  LEGAL_NAME,
  MATCH_WORDS,
  type Confidence,
  type EmployerCheck,
  type Evidence,
  type Group,
  type Line,
  type Match,
  type ParameterKey,
  type Prediction,
  type ReportParameter,
  type Result,
  type TranscriptItem,
  type VHintReport,
} from "@/lib/vhint-report";
import { findCandidate, findCompany, findJob } from "./actions";
import { referenceCode } from "./format";
import { NEXT_STEP, setupOf } from "./hiring";
import type { EmploymentCheck } from "./seed-hiring";
import { PARAMETERS, type Application, type CandidateProfile, type DemoState, type Grade, type Job } from "./types";

/** The overall phrase for a sample grade. */
export const PHRASE: Record<Grade, Match> = { "Very High": "Highly Matching", High: "Matching", Medium: "Partly Matching", Low: "Not Matching" };
const WORD: Record<Letter, Match> = { H: "Highly Matching", M: "Matching", P: "Partly Matching", N: "Not Matching", U: "Not assessed" };
const LIKELY: Record<Prediction["likelihood"], Match> = { ...PHRASE, "Not assessed": "Not assessed" };
const NO_RESPONSE = "No response recorded";

const SCALE: VHintReport["scale"] = [
  { grade: "Highly Matching", meaning: "The evidence meets the requirement fully and with depth." },
  { grade: "Matching", meaning: "The evidence meets the requirement." },
  { grade: "Partly Matching", meaning: "The evidence meets part of the requirement. Ask about the rest." },
  { grade: "Not Matching", meaning: "The evidence does not meet the requirement." },
  { grade: "Not assessed", meaning: "Nothing was collected to judge this. It is not a negative finding." },
];

/** The four parameters in the report's order, with the words the server uses (services/vhint/spec.py). */
const PARTS: { key: ParameterKey; label: string; purpose: string }[] = [
  { key: "job_requirements", label: "Job-based Requirements", purpose: "Role-specific requirements, divided into Must-have, Nice-to-have and Capabilities." },
  { key: "functional_alignment", label: "Functional Alignment", purpose: "Alignment to the function's mandate, operating environment and leadership expectations." },
  { key: "business_match", label: "Business Match", purpose: "Relationship between the individual's experience and the employer's business context and direction." },
  { key: "performance_outcomes", label: "Performance Outcomes", purpose: "Evidence of achievements and the individual's capacity to contribute to the role's expected outcomes." },
];
/** The working areas of the last three, by the axis a case question is written for. */
const AXES = {
  functional_alignment: [["depth", "functional_depth", "Functional depth"], ["leadership", "leadership", "Leadership"], ["execution", "execution", "Execution"], ["stakeholders", "stakeholder_influence", "Stakeholder influence"]],
  business_match: [["sector", "sector_context", "Sector context"], ["model", "business_model", "Business model"], ["stage", "growth_stage", "Growth stage"], ["agenda", "strategic_agenda", "Strategic agenda"]],
  performance_outcomes: [["impact", "business_impact", "Business impact"], ["delivery", "delivery", "Delivery"], ["scale", "scale", "Scale"], ["sustain", "sustainability", "Sustainability"]],
} as const satisfies Record<string, readonly (readonly [Axis, string, string])[]>;
/** A chart with more spokes than this cannot be read. */
const CHART_POINTS = 8;

const listed = (items: string[]) => (items.length < 2 ? items.join("") : `${items.slice(0, -1).join(", ")} and ${items.at(-1)}`);
const small = (text: string) => text.charAt(0).toLowerCase() + text.slice(1);
const longDay = (at: Date) => at.toLocaleDateString("en-GB", { day: "numeric", month: "long", year: "numeric" });

// ── What was chosen ─────────────────────────────────────────────────────────

const CASE_RESULT: Record<string, Result> = { S: "Strongest choice", A: "Acceptable choice", K: "Weak choice", X: "Harmful choice", N: NO_RESPONSE };
const CASE_GRADE: Record<string, Match> = { S: "Highly Matching", A: "Matching", K: "Partly Matching", X: "Not Matching", N: "Not Matching" };
const FACT_RESULT: Record<string, Result> = { R: "Right", P: "Partly right", W: "Wrong", V: "Wrong", N: NO_RESPONSE };

const chosen = (part: CasePart, mark: string): string =>
  ({ S: part.strongest, A: part.acceptable, K: part.weak, X: part.harmful } as Record<string, string | undefined>)[mark] ?? NO_RESPONSE;

/** A paper beside one candidate's marks: every question with what was chosen. */
function sat(paper: Paper, dossier: Dossier) {
  const conceptual = paper.conceptual.map((item, index) => ({ item, mark: dossier.marks.conceptual[index] }));
  const cases = paper.cases
    .flatMap((study) => study.parts.map((part) => ({ study, part })))
    .map((row, index) => ({ ...row, mark: dossier.marks.cases[index] }));
  const coding = paper.coding.map((task, index) => ({ task, work: dossier.marks.coding?.[index] }));
  return { conceptual, cases, coding };
}
type Sat = ReturnType<typeof sat>;

function transcript({ conceptual, cases, coding }: Sat): VHintReport["transcript"] {
  let number = 0;
  const blank = { case_title: null, situation: null, code: null, answer_code: null };
  const facts = conceptual.map(({ item, mark }): TranscriptItem => {
    const right = [item.right].flat();
    const answer: Record<string, string[]> = { R: right, P: right.slice(0, -1), W: [item.wrong[0]], V: [item.wrong[1]] };
    return {
      ...blank,
      number: (number += 1),
      kind: right.length > 1 ? "More than one correct answer" : "One correct answer",
      question: item.question,
      code: item.code ?? null,
      answer: answer[mark]?.join("; ") ?? NO_RESPONSE,
      result: FACT_RESULT[mark],
      correct_answer: right.join("; "),
      explanation: item.why,
    };
  });
  const situations = cases.map(({ study, part, mark }): TranscriptItem => ({
    ...blank,
    number: (number += 1),
    kind: "Case study",
    case_title: study.title,
    situation: study.situation,
    question: part.question,
    answer: chosen(part, mark),
    result: CASE_RESULT[mark],
    correct_answer: part.strongest,
    explanation: part.why,
  }));
  const programs = coding.map(({ task, work }): TranscriptItem => ({
    ...blank,
    number: (number += 1),
    kind: "Coding",
    question: `${task.title}\n\n${task.question}`,
    answer: work?.answer ?? NO_RESPONSE,
    answer_code: work?.code ?? null,
    result: work?.result ?? NO_RESPONSE,
    correct_answer: null,
    explanation: work?.review ?? null,
  }));
  return {
    note: "Every question on the paper, in the order it was given, with the recorded answer. A question the candidate left blank reads No response recorded. Code is reviewed as written and is not run.",
    sections: [
      { key: "conceptual", label: "Conceptual questions", items: facts },
      { key: "case_study", label: "Case study questions", items: situations },
      { key: "coding", label: "Coding questions", items: programs },
    ].filter((section) => section.items.length),
  };
}

// ── The four parameters ─────────────────────────────────────────────────────

const observed = (source: "Assessment" | "Coding", text: string): Evidence => ({ source, status: "Observed in assessment", text });

/** How a set of answers went, in words: "right throughout", "mostly right". */
function went(good: boolean[], word: string, none: string): string {
  const share = good.filter(Boolean).length / good.length;
  return share === 1 ? `${word} throughout` : share >= 0.6 ? `mostly ${word}` : share > 0 ? `${word} only in part` : none;
}

/** What stands behind one skill: the resume, the paper and any code. */
function skillEvidence(name: string, paper: Sat, profile: CandidateProfile, resume: string | undefined): Evidence[] {
  const facts = paper.conceptual.filter(({ item }) => item.skill === name).map(({ mark }) => mark === "R");
  const choices = paper.cases.filter(({ part }) => part.skill === name).map(({ mark }) => mark === "S" || mark === "A");
  const said = [
    ...(facts.length ? [`Conceptual questions were answered ${went(facts, "correctly", "incorrectly")}.`] : []),
    ...(choices.length ? [`Choices in the case studies were ${went(choices, "sound", "weak")}.`] : []),
  ];
  const onList = profile.skills.some((skill) => skill.toLowerCase() === name.toLowerCase());
  return [
    observed("Assessment", said.join(" ") || "Read from the choices across the case studies. No question asked for it by name."),
    ...paper.coding.flatMap(({ task, work }) => (task.skill === name && work ? [observed("Coding", work.review)] : [])),
    { source: "Resume", status: "Candidate-reported", text: resume ?? (onList ? "Named in the list of skills, without an example." : "The resume does not mention it.") },
  ];
}

const NO_EVIDENCE = "The assessment had no question on this, so it is not graded and it is not held against the candidate.";

type JobSkills = Record<"must" | "nice" | "behavioural", string[]>;

function skillGroups(dossier: Dossier, paper: Sat, profile: CandidateProfile, skills: JobSkills): Group[] {
  const lines = (names: string[]): Line[] =>
    names.map((name) => {
      const [letter, finding, resume] = dossier.skills[name] ?? (["U", NO_EVIDENCE] as [Letter, string, string?]);
      return { name, grade: WORD[letter], finding, evidence: skillEvidence(name, paper, profile, resume) };
    });
  const { must, nice, capabilities } = dossier.job.groups;
  return (
    [
      ["must_have", "Must-have", must, skills.must],
      ["nice_to_have", "Nice-to-have", nice, skills.nice],
      ["capabilities", "Capabilities", capabilities, skills.behavioural],
    ] as const
  )
    .filter(([, , , names]) => names.length)
    .map(([key, label, [letter, remarks] = ["U", NO_EVIDENCE] as [Letter, string], names]) => ({ key, label, grade: WORD[letter], remarks, lines: lines(names) }));
}

const axisLines = (paper: Sat, axis: Axis): Line[] =>
  paper.cases
    .filter(({ part }) => part.axis === axis)
    .map(({ study, part, mark }) => ({
      name: part.label,
      grade: CASE_GRADE[mark],
      finding: mark === "N" ? "The candidate left this open, so nothing was shown." : `Chose to ${small(chosen(part, mark))}.`,
      evidence: [observed("Assessment", `Case study: ${study.title}. ${part.why}`)],
    }));

function outcomeGroup(results: Dossier["outcomes"]["results"], outcomes: string[]): Group[] {
  const lines = outcomes.map((name, index): Line => {
    const [letter, finding] = results[index] ?? (["U", NO_EVIDENCE] as [Letter, string]);
    return {
      name,
      grade: WORD[letter],
      finding,
      evidence: [{ source: "Employer input", status: "Employer-reported", text: "The hiring team confirmed this as an expected outcome of the role." }],
    };
  });
  const reached = lines.filter((line) => line.grade === "Highly Matching" || line.grade === "Matching");
  // The middle of the five, so one strong or weak outcome does not decide the group.
  const order = [...MATCH_WORDS, "Not assessed"] as Match[];
  const grade = lines.map((line) => line.grade).sort((a, b) => order.indexOf(a) - order.indexOf(b))[Math.floor(lines.length / 2)];
  const remarks =
    reached.length === lines.length
      ? "The answers support every outcome that the hiring team expects of this role."
      : reached.length
        ? `The answers support ${listed(reached.map((line) => `"${line.name.replace(/\.$/, "")}"`))}. The others need a conversation before they are relied on.`
        : "The answers do not yet support the outcomes that the hiring team expects of this role.";
  return lines.length ? [{ key: "expected_outcomes", label: "Expected outcomes", grade, remarks, lines }] : [];
}

function coverage(missing: string[], assessed: boolean): string {
  if (!assessed) return "Nothing in the assessment bears on this section.";
  return missing.length ? `The assessment examined all of this section except ${listed(missing)}.` : "Every part of this section was examined in the assessment.";
}

/** How much stands behind a parameter, by the server's rule: how much of it was examined, and by how many answers. */
function confidence(groups: Group[], answers: number): Confidence {
  const lines = groups.flatMap((group) => group.lines);
  const share = lines.filter((line) => line.grade !== "Not assessed").length / (lines.length || 1);
  if (share >= 0.8 && answers >= 6 && groups.every((group) => group.grade !== "Not assessed")) return "Strong evidence";
  return share >= 0.5 && answers >= 3 ? "Moderate evidence" : "Limited evidence";
}

function parameter(index: number, letter: Letter, written: Written, groups: Group[], answers: number): ReportParameter {
  const { key, label, purpose } = PARTS[index];
  const lines = groups.flatMap((group) => group.lines);
  const areas = groups.filter((group) => group.key !== "expected_outcomes");
  const open = key === "job_requirements" ? lines.filter((line) => line.grade === "Not assessed").map((line) => line.name) : areas.filter((group) => group.grade === "Not assessed").map((group) => group.label);
  return {
    key,
    label,
    purpose,
    grade: WORD[letter],
    confidence: confidence(groups, answers),
    coverage: coverage(open, letter !== "U"),
    chart: key === "job_requirements" && lines.length > 2 ? lines.slice(0, CHART_POINTS).map((line) => ({ label: line.name, grade: line.grade })) : areas.map((group) => ({ label: group.label, grade: group.grade })),
    groups,
    aligned: written.aligned,
    partial: written.partial,
    gaps: written.gaps,
    contradictions: written.contradictions ?? [],
    assumptions: written.assumptions ?? [],
    remarks: written.remarks,
    probes: written.probes,
  };
}

/** Ends the name of a line that no question was about. */
const IN_OTHERS = " in the other answers";

/** Why a missing Must-have holds the overall grade back, as services/vhint/grading.py says it. */
function mustHaveNote(lines: Line[]): string | null {
  const failed = lines.filter((line) => line.grade === "Not Matching").map((line) => line.name);
  if (failed.length) return `The assessment did not show ${listed(failed)}, which this job needs. Without ${failed.length > 1 ? "them" : "it"} the overall grade cannot be above Partly Matching, whatever else is strong.`;
  const unseen = lines.filter((line) => line.grade === "Not assessed").map((line) => line.name);
  if (unseen.length) return `${listed(unseen)} ${unseen.length > 1 ? "are" : "is"} needed for this job and ${unseen.length > 1 ? "were" : "was"} not assessed. Until then the overall grade cannot be above Matching.`;
  return null;
}

// ── Joining and stay ────────────────────────────────────────────────────────

/** The settings' words for a job's way of working. */
const MODE: Record<Job["mode"], string> = { Office: "Work from office", Remote: "Work from home", Hybrid: "Hybrid" };

/** "20 LPA", "1.1 Cr" or "2000000" as rupees a year, or null when it names no amount. */
function rupeesOf(text: string): number | null {
  const found = text.replace(/,/g, "").match(/(\d+(?:\.\d+)?)\s*(crores?|cr|lpa|lakhs?|l)?\b/i);
  if (!found) return null;
  const unit = (found[2] ?? "").toLowerCase();
  return Number(found[1]) * (unit.startsWith("cr") ? 10_000_000 : unit ? 100_000 : 1);
}

/** A notice period in days: "90 days", "3 months", "Immediate" (0); null when it names none. */
function noticeDays(text: string): number | null {
  if (/immediate/i.test(text)) return 0;
  const found = text.match(/(\d+)\s*(months?|weeks?|days?)?/i);
  if (!found) return null;
  const unit = (found[2] ?? "days").toLowerCase();
  return Number(found[1]) * (unit.startsWith("month") ? 30 : unit.startsWith("week") ? 7 : 1);
}

const NOT_EVIDENCED = "Not evidenced";
const LIMITS = "Based on what the candidate told us. Not a promise. It does not change any grade in this analysis.";
const OFFERED: Record<string, string> = { Offered: "offered", Partly: "offered in part", "Not offered": "not offered" };

interface Facts {
  job: Job;
  profile: CandidateProfile;
  settings: ReturnType<typeof setupOf>["analysis"];
  answers: Record<string, string>;
  employers: { employer: string; title: string; from: string; to: string }[];
}

const quoted = ({ answers }: Facts, about: RegExp) => {
  const text = Object.entries(answers).find(([question, answer]) => about.test(question) && answer.trim())?.[1];
  return text ? `The candidate says: "${text.trim()}"` : null;
};

function joiningSignals(facts: Facts): Prediction["signals"] {
  const { job, profile, settings } = facts;
  const { expectedSalary, noticePeriod, workMode, searchStatus } = profile.preferences;
  const [low, high] = [Number(settings.payMin) || 0, Number(settings.payMax) || 0];
  const expected = rupeesOf(expectedSalary);
  const against = !low || !high ? "The job has no pay range set to compare it with." : expected! < low ? "That is below the range for this job." : expected! > high ? "That is above the range for this job." : "That is within the range for this job.";
  const days = noticeDays(noticePeriod);
  const limit = Number(settings.joiningDays) || 0;
  const window = days === null || !limit ? "" : days <= limit ? " That fits the time this job allows." : " That is longer than this job allows.";
  const mode = settings.workMode || MODE[job.mode];
  return [
    { label: "Motivation for the opportunity", reading: quoted(facts, /stay in a role|attracts you/i) ?? (searchStatus ? `The profile reads: ${searchStatus}.` : NOT_EVIDENCED) },
    { label: "Compensation expectation and offer", reading: expected === null ? `No amount was given. The profile reads: ${expectedSalary || "nothing"}.` : `Expects ${expectedSalary} a year. ${against}` },
    { label: "Role and career expectation", reading: `${workMode ? `Prefers this way of working: ${workMode}.` : "No way of working was named."} The job is ${mode.toLowerCase()}, ${settings.location || job.location}. ${quoted(facts, /move to the job/i) ?? ""}`.trim() },
    { label: "Notice period and availability", reading: noticePeriod ? `Stated as: ${noticePeriod}.${window} ${quoted(facts, /soon could you join|realistically join/i) ?? ""}`.trim() : NOT_EVIDENCED },
    { label: "Competing options", reading: quoted(facts, /stop you|other interviews/i) ?? NOT_EVIDENCED },
  ];
}

function staySignals(facts: Facts): Prediction["signals"] {
  const offer = facts.settings.joinStay.role_offer ?? {};
  const fits = (rows: [string, string][]) => {
    const said = rows.flatMap(([key, label]) => (offer[key] ? [`${label}: ${OFFERED[offer[key].level] ?? "not set"}`] : []));
    return said.length ? `What this role gives. ${said.join("; ")}.` : NOT_EVIDENCED;
  };
  return [
    { label: "Career motivation and direction", reading: quoted(facts, /stay in a role|three years/i) ?? NOT_EVIDENCED },
    { label: "Role scope and growth", reading: fits([["growth", "Growth"], ["scope", "Scope"], ["learning", "Learning"]]) },
    { label: "Leadership and work environment", reading: fits([["manager_style", "Manager style"], ["location_flexibility", "Location or flexibility"]]) },
    { label: "Tenure and transitions", reading: facts.employers.length ? `${facts.employers.map((row) => `${row.employer}, ${row.from} to ${row.to}`).join("; ")}.` : "No previous employer." },
    { label: "Expectations and what the role offers", reading: fits([["pay_path", "Pay path"]]) },
  ];
}

// ── Integrity and background ────────────────────────────────────────────────

const REVIEW_NOTE = "Something the monitoring recorded needs a person to look at it. It changes no grade in this analysis and does not decide anything about the candidate.";

function proctoring(flagged: Dossier["flagged"]): VHintReport["proctoring"] {
  const seen = (about: RegExp) => Boolean(flagged?.events.some((event) => about.test(event.label)));
  return {
    status: flagged ? "Flagged for review" : "No flags observed",
    summary: flagged?.summary ?? "The candidate completed the session. It was monitored from start to finish, and nothing was recorded that needs a second look.",
    checks: [
      { label: "Camera permission", status: "Kept for the whole session" },
      { label: "Face presence", status: seen(/camera view/i) ? "Not visible for part of the session" : "No absence recorded" },
      { label: "Multiple-face events", status: "None recorded" },
      { label: "Sound", status: seen(/voice/i) ? "A second voice was recorded" : "Nothing unusual recorded" },
      { label: "Tab or window changes", status: "None recorded" },
      { label: "Session interruptions", status: "None recorded" },
      { label: "Integrity flag", status: flagged ? "Raised for review" : "None raised" },
      { label: "Monitoring", status: "Complete for the whole session" },
    ],
    events: (flagged?.events ?? []).map((event) => ({ at: `${event.minute} minutes into the session`, label: event.label, detail: event.detail })),
    review_note: flagged ? REVIEW_NOTE : null,
  };
}

const NOT_CAPTURED: VHintReport["proctoring"] = {
  status: "Not captured",
  summary: "No monitoring record was kept for this session, so nothing can be said about how it was taken.",
  checks: [],
  events: [],
  review_note: null,
};

/** One row for each previous employer. Verified only where that employer's own answer confirms the item. */
function background(employers: Facts["employers"], checks: EmploymentCheck[]): VHintReport["background"] {
  const rows = employers.map((row): EmployerCheck => {
    const check = checks.find((item) => item.employer === row.employer && item.sentAt);
    const confirmed = (key: string) => (check?.answers[key] ? "Verified" : check?.answeredAt && key in check.answers ? "Not confirmed" : "Pending");
    const reported = (key: string) => (check?.answers[key] ? "Yes" : check && !check.answeredAt ? "Pending" : "Not reported");
    return {
      employer: row.employer,
      response: check?.answeredAt ? "Responded" : check ? "Pending" : "Not initiated",
      period: `${row.from} to ${row.to} (${confirmed("period")})`,
      title: `${row.title} (${confirmed("title")})`,
      compensation: confirmed("pay"),
      education: reported("education"),
      address: reported("address"),
      // The employer form does not ask about an identity proof.
      identity: "Not reported",
    };
  });
  const sent = checks.filter((check) => check.sentAt);
  const status = !employers.length ? "No previous employer" : !sent.length ? "Not started" : rows.every((row) => row.response === "Responded") ? "Complete" : "In progress";
  return { status, employers: rows };
}

/** Strong when three parameters are and none is limited; limited when three are. */
function overallConfidence(parameters: ReportParameter[]): Confidence {
  const having = (word: Confidence) => parameters.filter((block) => block.confidence === word).length;
  if (having("Strong evidence") >= 3 && !having("Limited evidence")) return "Strong evidence";
  return having("Limited evidence") >= 3 ? "Limited evidence" : "Moderate evidence";
}

// ── A paper sat in the demo ─────────────────────────────────────────────────

type Held = NonNullable<ReturnType<typeof paperOf>>;
const LETTER: Record<Grade, Letter> = { "Very High": "H", High: "M", Medium: "P", Low: "N" };

const RESULT: Record<OutcomeWord, Result> = {
  Correct: "Right",
  "Partly correct": "Partly right",
  "Not correct": "Wrong",
  "Strongest choice": "Strongest choice",
  "Acceptable choice": "Acceptable choice",
  "Weak choice": "Weak choice",
  "Harmful choice": "Harmful choice",
  // The demo reads code only for whether a full attempt was made.
  Reviewed: "Workable solution",
  "Not answered": NO_RESPONSE,
};
const KIND = { mcq_single: "One correct answer", mcq_multi: "More than one correct answer", case_single: "Case study", coding: "Coding" } as const;
const SECTIONS = { conceptual: "Conceptual questions", case_study: "Case study questions", coding: "Coding questions" } as const;

/** Which working area a question bears on, by the skill it reads. The last area of a list takes the rest. */
const AREA_WORDS: Record<keyof typeof AXES, [Axis, RegExp][]> = {
  functional_alignment: [["leadership", /lead|people|review|coach|judgement|delegat/i], ["execution", /releas|risk|safe|security|control|speed|fault|plan|detail|test/i], ["stakeholders", /speak|across|need|design$|communicat|clear writing|others|customer|report/i], ["depth", /./]],
  business_match: [["model", /money|value|cost|customer|communicat|need/i], ["stage", /risk|scale|plan|priorit|generated/i], ["sector", /law|information|inventory|logistics|honest|accessib|control|security/i], ["agenda", /./]],
  performance_outcomes: [["impact", /money|value|improv/i], ["delivery", /plan|day|test|deliver|releas|asking/i], ["scale", /across|lead|people|shared|team|others|delegat/i], ["sustain", /./]],
};

/** The paper's note on a choice speaks to its author; the report speaks of the candidate. */
const spoken = (note: string) => note.replace(/\byour\b/g, "their").replace(/\b(makes) you\b/gi, "$1 them").replace(/\byou\b/g, "they");

/** Everything the report says of one answer, from the paper's own words. */
function answered({ paper, record }: Held) {
  return paper.questions.map((question) => {
    const answer = record.answers[question.id] ?? null;
    const outcome = outcomeOf(question, answer);
    const earned = credit(question, answer);
    const result: Result = outcome === "Reviewed" && earned < 0.6 ? "Weak solution" : RESULT[outcome];
    const shown = question.type === "coding" ? [] : chosenOptions(question, answer).filter((option) => (earned >= 0.6 ? option.correct !== false : !option.correct));
    const shows =
      result === NO_RESPONSE ? null
      : question.type === "coding" ? (earned >= 0.6 ? "Wrote a full attempt at the task" : "Started the task and left most of it unwritten")
      : result === "Partly right" && shown.length === 0 ? "Gives part of a full answer and misses the rest"
      : spoken((shown[0] ?? chosenOptions(question, answer)[0]).shows);
    return { question, answer, result, sound: earned >= 0.6, shows, setting: paper.cases.find((item) => item.id === question.caseId) ?? null };
  });
}
type Answered = ReturnType<typeof answered>;

/** The paper marks code words with backticks for its own screen; a report is read as plain text. */
const plain = (text: string) => text.replaceAll("`","");

function paperTranscript(answers: Answered): VHintReport["transcript"] {
  const items = answers.map(({ question, answer, result, setting }): TranscriptItem => {
    const coding = question.type === "coding";
    const best = coding ? [] : question.options.filter((option) => option.correct || option.level === "strongest");
    return {
      number: question.number,
      kind: KIND[question.type],
      case_title: setting?.title ?? null,
      situation: setting?.situation ?? null,
      question: plain(coding ? `${question.prompt}\n\n${question.constraints}` : question.prompt),
      code: coding ? { language: question.language, text: question.starter } : question.code,
      answer: result === NO_RESPONSE ? NO_RESPONSE : coding ? "The code is shown as it was written." : plain(answerText(question, answer)),
      answer_code: coding && answer && "code" in answer && result !== NO_RESPONSE ? { language: answer.language, text: answer.code } : null,
      result,
      correct_answer: coding ? null : plain(best.map((option) => option.text).join("; ")),
      explanation: plain(coding ? `${question.explanation} A reviewer looks for this: ${question.looksFor.map(small).join("; ")}.` : question.explanation),
    };
  });
  return {
    note: "Every question on the paper, in the order it was given, with the recorded answer. A question the candidate left blank reads No response recorded. Code is reviewed as written and is not run.",
    sections: (["conceptual", "case_study", "coding"] as const)
      .map((key) => ({ key, label: SECTIONS[key], items: items.filter((_, index) => answers[index].question.section === key) }))
      .filter((section) => section.items.length),
  };
}

const sentence = (text: string) => text.replace(/[.\s]*$/, ".");
const notes = (items: string[]) => items.map(sentence).join(" ");
const unique = (items: string[]) => [...new Set(items)];
const strong = (answers: Answered) => unique(answers.flatMap(({ sound, shows }) => (sound && shows ? [shows] : [])));
const weak = (answers: Answered) => unique(answers.flatMap(({ sound, shows }) => (!sound && shows ? [shows] : [])));

/** What some answers showed, best and weakest first, in one or two sentences. */
function finding(answers: Answered): string {
  const [good] = strong(answers);
  const [poor] = weak(answers);
  if (!good && !poor) return "The candidate left this open, so nothing was shown.";
  return [good, poor && good ? `In another answer: ${small(poor)}` : poor].filter((text): text is string => Boolean(text)).map(sentence).join(" ");
}

const evidenceOf = (answers: Answered): Evidence[] =>
  answers.map(({ question, shows, setting }) =>
    observed(question.type === "coding" ? "Coding" : "Assessment", `${setting ? `Case study: ${setting.title}` : question.type === "coding" ? "Coding task" : "Conceptual question"}. ${sentence(shows ?? "No answer was given")}`),
  );

const rank = (grade: Match) => (MATCH_WORDS as readonly Match[]).indexOf(grade);

/** The grade in the middle of a list. A skill that was not shown holds it at Partly Matching or below. */
function middle(lines: Line[]): Match {
  const grades = lines.map((line) => line.grade).sort((a, b) => rank(a) - rank(b));
  const grade = grades[Math.floor(grades.length / 2)];
  return grades.includes("Not Matching") && rank(grade) < 2 ? "Partly Matching" : grade;
}

const REACHED: Record<Match, string> = {
  "Highly Matching": "The answers here were sound almost throughout.",
  Matching: "Most of the answers here were sound, with a point or two to ask about.",
  "Partly Matching": "Some of the answers here were sound and some were not, so ask for examples.",
  "Not Matching": "Little of this was shown in the answers. Ask for real examples before relying on it.",
  "Not assessed": NO_EVIDENCE,
};

function skillLines(readings: SkillReading[], answers: Answered): Line[] {
  return readings.map(({ name, grade, asked, onResume }) => {
    const own = answers.filter(({ question }) => asked.includes(question));
    return {
      name,
      grade: PHRASE[grade],
      finding: own.length ? finding(own) : `No question named this skill, so it is read from the nearest answers${onResume ? " and the resume" : ""}. Ask about it directly.`,
      evidence: [
        ...(own.length ? evidenceOf(own) : [observed("Assessment", "Read from the other answers on the paper.")]),
        { source: "Resume", status: "Candidate-reported", text: onResume ? "Named on the resume." : "The resume does not mention it." },
      ],
    };
  });
}

/** One working area: a line for each thing its questions read. */
function areaGroup([axis, key, label]: readonly [Axis, string, string], part: keyof typeof AXES, answers: Answered, whole: Match): Group {
  const own = answers.filter(({ question }) => AREA_WORDS[part].find(([, words]) => words.test(question.skill))?.[0] === axis);
  if (!own.length) {
    const remarks = "No question was about this alone. It is read from the other answers in this section, so ask about it directly.";
    return { key, label, grade: whole, remarks, lines: [{ name: `${label}${IN_OTHERS}`, grade: whole, finding: finding(answers), evidence: evidenceOf(answers).slice(0, 2) }] };
  }
  const lines = unique(own.map(({ question }) => question.skill)).map((name): Line => {
    const about = own.filter(({ question }) => question.skill === name);
    return { name, grade: gradeOfAnswers(about), finding: finding(about), evidence: evidenceOf(about) };
  });
  const grade = gradeOfAnswers(own);
  return { key, label, grade, remarks: REACHED[grade], lines };
}

const gradeOfAnswers = (answers: Answered): Match =>
  PHRASE[gradeAnswers(answers.map(({ question }) => question), Object.fromEntries(answers.map(({ question, answer }) => [question.id, answer])))];

const PROBES: Record<ParameterKey, string[]> = {
  job_requirements: ["Show us a recent piece of work that used the main skill of this role. What did you build or prepare yourself?", "Which part of this job would you need to learn first, and how would you go about it?", "Tell us about a mistake in your own work. How did you find it, and what did you change?"],
  functional_alignment: ["Walk us through a problem at work that had no clear owner. What did you do first?", "Tell us about a time you had to choose between a quick answer and a thorough one. What decided it?", "Who depends on your work today, and how do you know that they get what they need?"],
  business_match: ["What do you understand about how this company earns its money, and where would your role help?", "Tell us about a decision where the customer and the budget wanted different things. What did you recommend?", "Which rule or duty in your field do people most often forget, and how do you keep to it?"],
  performance_outcomes: ["Tell us about a result you are proud of. What was it like before, and what stayed after you had finished?", "Describe a piece of work that ran late. When did you know, and whom did you tell?", "What would you want to have finished in your first months here, and how would we see it?"],
};
const NEXT_TALK: Record<ParameterKey, string> = {
  job_requirements: "In the interview, ask the candidate to walk through one recent piece of work that used these skills, and listen for what they decided and did themselves. Where the paper had no question that named a skill, the grade is held lower and a few minutes of direct questions will settle it.",
  functional_alignment: "In the interview, take one situation the candidate has really been in and follow it from the first sign of trouble to the end. Listen for the order in which things were done, who was told and when, and what the candidate would do differently with the same facts today.",
  business_match: "In the interview, describe one real choice this business has faced and ask what the candidate would want to know before deciding. Listen for the customer, the cost and the rules that apply, and for whether the candidate asks about them without being led there.",
  performance_outcomes: "In the interview, go through the outcomes expected of this role one at a time and ask for the nearest thing the candidate has already done. Listen for what changed, how anybody could tell, and whether the result lasted after the candidate had moved on to other work.",
};

function paperParameter(index: number, grade: Grade, groups: Group[], answers: Answered, indirect: string[]): ReportParameter {
  const { key, label } = PARTS[index];
  const [good, poor] = [strong(answers), weak(answers)];
  const open = answers.some(({ shows }) => !shows);
  const shown = answers.filter(({ shows }) => shows).length;
  // What no question was about is weaker evidence, however many answers there are.
  const parts = key === "job_requirements" ? groups.flatMap((group) => group.lines).length : AXES[key].length;
  const behind = indirect.length * 2 > parts ? 0 : indirect.length ? Math.min(shown, 5) : shown;
  const remarks = [
    REACHED[PHRASE[grade]],
    good.length ? `What the better answers showed: ${notes(good.slice(0, 3))}` : "No answer in this section was strong enough to stand on its own.",
    poor.length ? `What the weaker answers showed: ${notes(poor.slice(0, 3))}` : open ? "" : "No answer in this section was a poor one.",
    open ? "Questions were left open here, and an open question counts as not shown." : "",
    NEXT_TALK[key],
  ];
  const [subject] = groups.flatMap((group) => group.lines).filter((line) => line.grade === "Not Matching" || line.grade === "Partly Matching");
  return {
    ...parameter(
      index,
      LETTER[grade],
      {
        remarks: remarks.filter(Boolean).join(" "),
        aligned: good.slice(0, 3),
        partial: poor.slice(3, 6),
        gaps: poor.slice(0, 3),
        probes: [...PROBES[key], ...(subject ? [`One subject to go deeper on: ${subject.name.replace(IN_OTHERS, "")}. Where have you needed it at work, and what did you find hard?`] : [])],
      },
      groups,
      behind,
    ),
    coverage: indirect.length ? `The assessment had no question of its own on ${listed(indirect)}. The grade there is read from the nearest answers.` : `Every part of ${label} was examined in the assessment.`,
  };
}

// ── Joining and stay, from what the candidate stated ────────────────────────

interface Stated {
  what: string;
  /** Null when the candidate or the job said nothing to compare. */
  fits: boolean | null;
  yes: string;
  no: string;
}
const LIKELY_WORDS: Record<Grade, string> = { "Very High": "is very likely to", High: "is likely to", Medium: "may", Low: "is unlikely to" };

function outlook(name: string, act: string, stated: Stated[], probes: string[], signals: Prediction["signals"]): Prediction {
  const known = stated.filter((item) => item.fits !== null);
  const share = known.filter((item) => item.fits).length / (known.length || 1);
  // One known point is too little for a firm word either way.
  const likelihood: Grade = known.length < 2 ? "Medium" : share === 1 && known.length > 2 ? "Very High" : share >= 0.6 ? "High" : share >= 0.35 ? "Medium" : "Low";
  return {
    grade: PHRASE[likelihood],
    likelihood,
    statement: `${name} ${LIKELY_WORDS[likelihood]} ${act}.`,
    rationale: `${known.map((item) => (item.fits ? item.yes : item.no)).join(" ") || "The candidate gave nothing to compare with this job."} ${known.length < 2 ? "That is too little to be sure either way, so ask before you plan around it." : "This rests on what the candidate stated, so confirm it in person before an offer is written."}`,
    unknowns: stated.filter((item) => item.fits === null).map((item) => item.what),
    probes,
    signals,
    limits: LIMITS,
  };
}

function joiningStated(facts: Facts): Stated[] {
  const { job, profile, settings } = facts;
  const { expectedSalary, noticePeriod, workMode } = profile.preferences;
  const expected = rupeesOf(expectedSalary);
  const high = Number(settings.payMax) || 0;
  const days = noticeDays(noticePeriod);
  const limit = Number(settings.joiningDays) || 0;
  const counter = Object.entries(facts.answers).find(([question]) => /offers you more/i.test(question))?.[1] ?? "";
  const mode = settings.workMode || MODE[job.mode];
  return [
    { what: "Whether the expected pay fits the range", fits: expected === null || !high ? null : expected <= high, yes: "The expected pay is within what this job can offer.", no: "The expected pay is above what this job can offer." },
    { what: "Whether the notice period fits the start date", fits: days === null || !limit ? null : days <= limit, yes: "The notice period fits the time this job allows.", no: "The notice period is longer than this job allows." },
    { what: "Whether the way of working suits the candidate", fits: workMode ? mode.toLowerCase().includes(workMode.toLowerCase()) || workMode.toLowerCase().includes(mode.toLowerCase()) : null, yes: "The way of working is the one the candidate prefers.", no: "The candidate prefers another way of working than this job has." },
    { what: "What the candidate would do with a counter offer", fits: /leave/i.test(counter) ? true : /stay/i.test(counter) ? false : null, yes: "The candidate would still leave if the present employer offered more.", no: "The candidate would stay if the present employer offered more." },
  ];
}

const DRIVER: Record<string, string> = { growth: "growth", scope: "scope", pay_path: "a pay path", manager_style: "the manager's style", learning: "learning", location_flexibility: "location or flexibility" };

function stayStated(facts: Facts): Stated[] {
  const offer = facts.settings.joinStay.role_offer ?? {};
  const wanted = Object.entries(facts.answers).find(([question]) => /matter most to you/i.test(question))?.[1] ?? "";
  const spans = facts.employers.map(({ from, to }) => [Number(from.match(/\d{4}/)?.[0]), /present|now|current/i.test(to) ? new Date().getFullYear() : Number(to.match(/\d{4}/)?.[0])]).filter(([from, to]) => from && to);
  const years = spans.reduce((sum, [from, to]) => sum + to - from, 0) / (spans.length || 1);
  return [
    ...Object.entries(DRIVER)
      .filter(([key]) => wanted.includes(key))
      .map(([key, words]): Stated => ({ what: `Whether this role gives ${words}`, fits: offer[key] ? offer[key].level !== "Not offered" : null, yes: `The candidate looks for ${words}, and this role gives it.`, no: `The candidate looks for ${words}, and this role does not give it.` })),
    ...(wanted ? [] : [{ what: "What would keep the candidate in a job", fits: null, yes: "", no: "" }]),
    { what: "How long the candidate stays with an employer", fits: spans.length ? years >= 2 : null, yes: "Past employers were usually kept for two years or longer.", no: "Past employers were usually left within two years." },
  ];
}

const CAMERA_OFF: [string, string] = ["Camera stopped", "The camera was off for a time and the assessment waited."];
const MICROPHONE_OFF: [string, string] = ["Microphone stopped", "The microphone was off for a time and the assessment waited."];
const SEEN: Record<string, [string, string]> = {
  FULLSCREEN_EXITED: ["Left full screen", "The assessment was not in full screen for a time."],
  WINDOW_FOCUS_LOST: ["Left the assessment window", "Another window or tab was in front for a time."],
  BLOCKED_ACTION_ATTEMPTED: ["Tried a blocked action", "Copying, pasting or a similar action was tried and did not go through."],
  CAMERA_PERMISSION_LOST: CAMERA_OFF,
  CAMERA_STREAM_FAILED: CAMERA_OFF,
  MIC_PERMISSION_LOST: MICROPHONE_OFF,
  MIC_STREAM_FAILED: MICROPHONE_OFF,
};

/** The monitoring of a session taken in the demo, from the events the screen sent. */
function monitored(application: Application, startedAt: string | null): VHintReport["proctoring"] {
  const { sessionId, events } = readRuntime(application);
  if (!sessionId || !startedAt) return NOT_CAPTURED;
  const noticed = (events ?? []).filter((event) => SEEN[event.type]);
  const seen = (...types: string[]) => noticed.some((event) => types.includes(event.type));
  const flagged = noticed.length > 0;
  return {
    status: flagged ? "Flagged for review" : "No flags observed",
    summary: flagged ? "The candidate completed the session. The monitoring recorded something that a person should look at beside the session video." : "The candidate completed the session. It was monitored from start to finish, and nothing was recorded that needs a second look.",
    checks: [
      { label: "Camera and microphone", status: noticed.some((event) => [CAMERA_OFF, MICROPHONE_OFF].includes(SEEN[event.type])) ? "Off for part of the session" : "Kept for the whole session" },
      { label: "Tab or window changes", status: seen("WINDOW_FOCUS_LOST", "FULLSCREEN_EXITED") ? "Recorded, see below" : "None recorded" },
      { label: "Blocked actions", status: seen("BLOCKED_ACTION_ATTEMPTED") ? "Recorded, see below" : "None recorded" },
      { label: "Integrity flag", status: flagged ? "Raised for review" : "None raised" },
    ],
    events: noticed.map((event) => ({ at: `${Math.max(0, Math.round((Date.parse(event.at) - Date.parse(startedAt)) / 60_000))} minutes into the session`, label: SEEN[event.type][0], detail: SEEN[event.type][1] })),
    review_note: flagged ? REVIEW_NOTE : null,
  };
}

type Core = Pick<VHintReport, "overall" | "parameters" | "joining" | "stay" | "proctoring" | "transcript">;

/** The report of a paper sat in the demo: its own questions, answers and outcomes, and nothing beside them. */
function fromPaper(application: Application, held: Held, facts: Facts, skills: JobSkills, outcomes: string[]): Core {
  const report = application.assessment.report!;
  const { paper, record } = held;
  const answers = answered(held);
  const read = (names: string[], kind: "work" | "conduct") => readSkills(paper, record.answers, names, kind, facts.profile);
  const lists = [["must_have", "Must-have", read(skills.must, "work")], ["nice_to_have", "Nice-to-have", read(skills.nice, "work")], ["capabilities", "Capabilities", read(skills.behavioural, "conduct")]] as const;
  const parameters = PARAMETERS.map((name, index) => {
    const { key } = PARTS[index];
    const { grade } = report.parameters[name];
    const about = answers.filter(({ question }) => question.topic === index);
    if (key === "job_requirements") {
      const groups = lists.filter(([, , readings]) => readings.length).map(([groupKey, label, readings]): Group => {
        const lines = skillLines(readings, answers);
        const middling = middle(lines);
        return { key: groupKey, label, grade: middling, remarks: REACHED[middling], lines };
      });
      return paperParameter(index, grade, groups, about, lists.flatMap(([, , readings]) => readings.filter((item) => !item.asked.length).map((item) => item.name)));
    }
    const groups = AXES[key].map((area) => areaGroup(area, key, about, PHRASE[grade]));
    const indirect = groups.filter((group) => group.lines[0].name.endsWith(IN_OTHERS)).map((group) => small(group.label));
    const results = outcomes.map((): [Letter, string] => [LETTER[grade], "No question named this outcome. It is read from the answers on planning, delivery and results."]);
    return paperParameter(index, grade, key === "performance_outcomes" ? [...groups, ...outcomeGroup(results, outcomes)] : groups, about, indirect);
  });
  const best = [...parameters].sort((a, b) => rank(a.grade) - rank(b.grade));
  const strengths = unique(best.flatMap((part) => part.aligned.slice(0, 1)));
  const gaps = unique([...best].reverse().flatMap((part) => part.gaps.slice(0, 1)));
  // The weakest subjects first: what the next conversation is for.
  const lines = parameters.flatMap((part) => part.groups.filter((group) => group.key !== "expected_outcomes").flatMap((group) => group.lines));
  const focus = unique((["Not Matching", "Partly Matching"] as const).flatMap((grade) => lines.filter((line) => line.grade === grade).map((line) => line.name.replace(IN_OTHERS, ""))));
  const [name] = facts.profile.name.split(" ");
  return {
    overall: {
      grade: PHRASE[report.overall],
      recommendation: NEXT_STEP[report.overall].words,
      narrative: [
        `${name} sat the assessment for the ${facts.job.title} role. ${report.summary}`,
        [strengths.length ? `The clearest strengths in the answers: ${notes(strengths.slice(0, 2))}` : "Nothing in the answers stood out as a strength.", gaps.length ? `The points to look at again: ${notes(gaps.slice(0, 2))}` : ""].filter(Boolean).join(" "),
        NEXT_STEP[report.overall].why,
      ].join("\n\n"),
      confidence: overallConfidence(parameters),
      radar: parameters.map(({ key, label, grade }) => ({ key, label, grade })),
      strengths,
      gaps,
      focus: focus.length ? focus.slice(0, 5) : ["How the candidate would use these strengths in this role"],
      must_have_note: mustHaveNote(parameters[0].groups.find((group) => group.key === "must_have")?.lines ?? []),
    },
    parameters,
    joining: outlook(name, "accept and join within the time this job allows", joiningStated(facts), ["What would have to be true about this role for you to accept it?", "Which other conversations are you in, and when do you expect to decide?"], joiningSignals(facts)),
    stay: outlook(name, "stay for the time this job hopes for", stayStated(facts), ["What would make you start looking again?", "What would you want to be responsible for in two years?"], staySignals(facts)),
    proctoring: monitored(application, record.startedAt),
    transcript: paperTranscript(answers),
  };
}

function written(dossier: Dossier, paper: Paper, facts: Facts, skills: JobSkills, outcomes: string[]): Core {
  const answers = sat(paper, dossier);
  const { grades } = dossier;
  const groupsOf = (key: keyof typeof AXES, said: Partial<Record<Axis, [Letter, string]>>): Group[] =>
    AXES[key].map(([axis, name, label]) => {
      const [letter, remarks] = said[axis] ?? ["U", NO_EVIDENCE];
      return { key: name, label, grade: WORD[letter], remarks, lines: axisLines(answers, axis) };
    });
  /** How many answers bear on the areas of one parameter. */
  const count = (key: keyof typeof AXES) => AXES[key].reduce((sum, [axis]) => sum + answers.cases.filter(({ part }) => part.axis === axis).length, 0);
  const parameters = [
    parameter(0, grades.job, dossier.job, skillGroups(dossier, answers, facts.profile, skills), paper.conceptual.length),
    parameter(1, grades.functional, dossier.functional, groupsOf("functional_alignment", dossier.functional.groups), count("functional_alignment")),
    parameter(2, grades.business, dossier.business, groupsOf("business_match", dossier.business.groups), count("business_match")),
    parameter(3, grades.outcomes, dossier.outcomes, [...groupsOf("performance_outcomes", dossier.outcomes.groups), ...outcomeGroup(dossier.outcomes.results, outcomes)], count("performance_outcomes")),
  ];
  const read = (value: Dossier["joining"], signals: Prediction["signals"]): Prediction => ({ grade: LIKELY[value.likelihood], ...value, signals, limits: LIMITS });
  return {
    overall: {
      grade: WORD[grades.overall],
      recommendation: NEXT_STEP[gradeOf(grades.overall)].words,
      narrative: dossier.narrative,
      confidence: overallConfidence(parameters),
      radar: parameters.map(({ key, label, grade }) => ({ key, label, grade })),
      strengths: dossier.strengths,
      gaps: dossier.gaps,
      focus: dossier.focus,
      must_have_note: mustHaveNote(parameters[0].groups.find((group) => group.key === "must_have")?.lines ?? []),
    },
    parameters,
    joining: read(dossier.joining, joiningSignals(facts)),
    stay: read(dossier.stay, staySignals(facts)),
    proctoring: proctoring(dossier.flagged),
    transcript: transcript(answers),
  };
}

const money = (amount: string) => `Rs. ${Number(amount).toLocaleString("en-IN")}`;

/** The V-HINT report of one application, or null before its assessment is graded. */
export function buildReport(state: DemoState, application: Application): VHintReport | null {
  const job = findJob(state, application.jobId);
  const profile = findCandidate(state, application.candidateId)?.profile;
  const dossier = DOSSIERS[application.id];
  const held = paperOf(application);
  if (!job || !profile || !application.assessment.report || (!dossier && !held)) return null;

  const setup = setupOf(state, job.id);
  const { analysis: settings, skills } = setup;
  const checks = state.hiring.checks.filter((check) => check.candidateId === application.candidateId);
  const employers = profile.experience.length ? profile.experience.map(({ company, title, from, to }) => ({ employer: company, title, from, to })) : checks.map(({ employer, title, from, to }) => ({ employer, title, from, to }));
  const facts: Facts = { job, profile, settings, employers, answers: application.assessment.joinStay ?? {} };
  const outcomes = settings.outcomes.filter((text) => text.trim());
  const at = new Date(application.history.find((event) => event.stage === "Decision")?.at ?? application.appliedAt);
  const last = employers[0];
  const started = Number(employers.at(-1)?.from.match(/\d{4}/)?.[0]);
  const years = started ? at.getFullYear() - started : 0;

  return {
    report_version: "4.0",
    from_earlier_assessment: false,
    header: {
      title: "V-HINT Analysis Report",
      subtitle: "Human Intelligence Analysis for one candidate and one job",
      company: "Vivekium",
      legal_name: LEGAL_NAME,
      confidentiality: "Confidential. For the hiring team of this job only.",
      report_date: longDay(at),
      candidate_reference: referenceCode(job.companyId, job.id, application.candidateId),
      job_reference: referenceCode(job.companyId, job.id),
    },
    candidate: {
      name: profile.name,
      headline: profile.headline || (last ? `${last.title}, ${last.employer}` : null),
      facts: [
        { label: "Total experience", value: !employers.length ? "No previous employer" : years ? `About ${years} ${years === 1 ? "year" : "years"}` : "" },
        { label: "Last or current role", value: last?.title ?? "" },
        { label: "Last or current employer", value: last?.employer ?? "" },
        { label: "Education", value: profile.education[0]?.degree ?? "" },
        { label: "City", value: profile.city },
        { label: "Notice period", value: profile.preferences.noticePeriod },
        { label: "Preferred work mode", value: profile.preferences.workMode },
      ].filter((fact) => fact.value),
    },
    job: {
      employer: findCompany(state, job.companyId)?.name ?? "Vivekium customer",
      title: job.title,
      level: settings.grade || setup.grade,
      location: `${settings.workMode || MODE[job.mode]}, ${settings.location || job.location}`,
      reporting_line: setup.reportingTo || null,
      compensation: settings.payMin && settings.payMax ? `${money(settings.payMin)} to ${money(settings.payMax)} a year` : null,
      joining_requirement: settings.joiningDays ? `Within ${settings.joiningDays} days` : null,
    },
    scale: SCALE,
    ...(held ? fromPaper(application, held, facts, skills, outcomes) : written(dossier, PAPERS[job.id], facts, skills, outcomes)),
    background: background(employers, checks),
  };
}
