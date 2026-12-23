// The V-HINT Analysis (4.0) of one application, in the contract's shape. Each
// finished sample assessment has a written dossier over the paper its job
// used: the dossier says what was chosen and what it showed, and this file
// lays both out with the profile, the employer checks and the job's settings.
// An assessment that a visitor sits in the demo has no dossier: its report is
// read from that paper, its answers and their outcomes. Words only.
import { DOSSIERS, EARLIER, gradeOf } from "@/lib/demo-backend/content/reports";
import { PAPERS } from "@/lib/demo-backend/content/question-sets";
import { chosenOptions, outcomeOf, type OutcomeWord } from "@/lib/demo-backend/content/papers";
import { NOT_REVIEWED, reviewCode } from "@/lib/demo-backend/content/papers/code-review";
import { readPaper, type GroupReading, type SkillReading } from "@/lib/demo-backend/content/papers/reading";
import type { Axis, CasePart, Dossier, Letter, Paper, Written } from "@/lib/demo-backend/content/types";
import { readRuntime } from "@/lib/demo-backend/handlers/candidate-assessment";
import { proctoringSection } from "@/lib/demo-backend/proctoring";
import { paperOf } from "@/lib/demo-backend/handlers/candidate-paper";
import { projectsOf } from "@/lib/demo-backend/project-reading";
import { projectEvidenceForSkills, projectRows, type ProjectEvidence } from "@/lib/demo-backend/project-skills";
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
import { findCandidate } from "./actions";
import { earlierReport } from "./earlier-report";
import { referenceCode } from "./format";
import { inputsFor, NEXT_STEP } from "./hiring";
import type { EmploymentCheck, JobSetup } from "./seed-hiring";
import { type Application, type CandidateProfile, type DemoState, type Grade, type Job } from "./types";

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
const big = (text: string) => text.charAt(0).toUpperCase() + text.slice(1);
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

/** The product's sentence under code its review could not rely on; here, code that speaks to its reader. */
export const READ_IT_YOURSELF = "The automatic review could not rely on all of this code. Read it yourself.";
const reviewed = (review: string, code: string) =>
  /\b(?:note to|dear|hello) (?:the |any )?(?:reviewer|grader|examiner)s?\b/i.test(code) ? `${review} ${READ_IT_YOURSELF}` : review;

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
      answer: answer[mark]?.join("\n") ?? NO_RESPONSE,
      result: FACT_RESULT[mark],
      correct_answer: right.join("\n"),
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
    explanation: work ? reviewed(work.review, work.code.text) : null,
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

/** What stands behind one skill: the resume, the paper, any code and the projects. */
function skillEvidence(name: string, paper: Sat, { profile, projects }: Facts, resume: string | undefined): Evidence[] {
  const facts = paper.conceptual.filter(({ item }) => item.skill === name).map(({ mark }) => mark === "R");
  const choices = paper.cases.filter(({ part }) => part.skill === name).map(({ mark }) => mark === "S" || mark === "A");
  const said = [
    ...(facts.length ? [`Conceptual questions were answered ${went(facts, "correctly", "incorrectly")}.`] : []),
    ...(choices.length ? [`Choices in the case studies were ${went(choices, "sound", "weak")}.`] : []),
  ];
  const onList = profile.skills.some((skill) => skill.toLowerCase() === name.toLowerCase());
  return [
    ...(said.length ? [observed("Assessment", said.join(" "))] : []),
    ...paper.coding.flatMap(({ task, work }) => (task.skill === name && work ? [observed("Coding", work.review)] : [])),
    { source: "Resume", status: "Candidate-reported", text: resume ?? (onList ? "Named in the list of skills, without an example." : "Not mentioned.") },
    ...projectRows(projects, name),
  ];
}

/** The server's own words (services/vhint/sections.py). */
const NO_EVIDENCE = "Insufficient evidence. The assessment had no question on this, so it is not graded and it is not held against the candidate.";

function skillGroups(dossier: Dossier, paper: Sat, facts: Facts, skills: JobSetup["skills"]): Group[] {
  const lines = (names: string[]): Line[] =>
    names.map((name) => {
      const [letter, finding, resume] = dossier.skills[name] ?? (["U", NO_EVIDENCE] as [Letter, string, string?]);
      return { name, grade: WORD[letter], finding, evidence: skillEvidence(name, paper, facts, resume) };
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
      evidence: [observed("Assessment", `Case study, ${study.title}. ${part.why}`)],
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
  if (share === 1 && answers >= 6 && groups.every((group) => group.grade !== "Not assessed")) return "Strong evidence";
  return share >= 0.5 && answers >= 3 ? "Moderate evidence" : "Limited evidence";
}

function parameter(index: number, grade: Match, written: Written, groups: Group[], answers: number): ReportParameter {
  const { key, label, purpose } = PARTS[index];
  const lines = groups.flatMap((group) => group.lines);
  const areas = groups.filter((group) => group.key !== "expected_outcomes");
  const open = key === "job_requirements" ? lines.filter((line) => line.grade === "Not assessed").map((line) => line.name) : groups.filter((group) => group.grade === "Not assessed").map((group) => small(group.label));
  return {
    key,
    label,
    purpose,
    grade,
    confidence: confidence(groups, answers),
    coverage: coverage(open, grade !== "Not assessed"),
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
  settings: JobSetup["analysis"];
  answers: Record<string, string>;
  employers: { employer: string; title: string; from: string; to: string }[];
  /** What the candidate's projects show. It supports a grade and never sets one. */
  projects: ProjectEvidence[];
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
      identity: reported("identity"),
    };
  });
  const sent = checks.filter((check) => check.sentAt);
  const status = !employers.length ? "No previous employer" : !sent.length ? "Not started" : rows.every((row) => row.response === "Responded") ? "Complete" : "In progress";
  return { status, employers: rows };
}

/** Strong when all four parameters are; limited when three of them are. */
function overallConfidence(parameters: ReportParameter[]): Confidence {
  const having = (word: Confidence) => parameters.filter((block) => block.confidence === word).length;
  if (having("Strong evidence") === parameters.length) return "Strong evidence";
  return having("Limited evidence") >= 3 ? "Limited evidence" : "Moderate evidence";
}

/** The place of a grade, best first; what was not assessed comes last. */
const rank = (grade: Match) => (grade === "Not assessed" ? MATCH_WORDS.length : (MATCH_WORDS as readonly Match[]).indexOf(grade));
const bestFirst = (parameters: ReportParameter[]) => [...parameters].sort((a, b) => rank(a.grade) - rank(b.grade));
const noneAligned = (label: string) => `Nothing in ${label} was answered well enough to count as a strength.`;

/** The overall lists: the first point of each section's own list that no other
 *  section has given, so the overall and the sections cannot disagree. The
 *  best section leads the strengths, and the weakest leads the gaps. A section
 *  without a gap gives what was only half right. */
function leading(parameters: ReportParameter[]): Pick<VHintReport["overall"], "strengths" | "gaps"> {
  const first = (lists: string[][]) => lists.reduce<string[]>((said, points) => [...said, ...points.filter((text) => !said.includes(text)).slice(0, 1)], []);
  const order = bestFirst(parameters);
  return {
    strengths: first(order.map(({ aligned, label }) => aligned.filter((text) => text !== noneAligned(label)))),
    gaps: first([...order].reverse().map(({ gaps, partial }) => (gaps.length ? gaps : partial))),
  };
}

// ── A paper sat in the demo ─────────────────────────────────────────────────

type Held = NonNullable<ReturnType<typeof paperOf>>;
const wordOf = (grade: Grade | null): Match => (grade ? PHRASE[grade] : "Not assessed");

const RESULT: Record<OutcomeWord, Result | null> = {
  Correct: "Right",
  "Partly correct": "Partly right",
  "Not correct": "Wrong",
  "Strongest choice": "Strongest choice",
  "Acceptable choice": "Acceptable choice",
  "Weak choice": "Weak choice",
  "Harmful choice": "Harmful choice",
  "Strong solution": "Strong solution",
  "Workable solution": "Workable solution",
  "Weak solution": "Weak solution",
  "Not reviewed": null,
  "Not answered": NO_RESPONSE,
};
const KIND = { mcq_single: "One correct answer", mcq_multi: "More than one correct answer", case_single: "Case study", coding: "Coding" } as const;
const SECTIONS = { conceptual: "Conceptual questions", case_study: "Case study questions", coding: "Coding questions" } as const;

/** How an answer counts in the report: a strength, half of one, a gap, or nothing to read.
 *  "none" is code that could not be reviewed: it counts for nothing, for or against. */
type Level = "strong" | "partial" | "poor" | "open" | "none";
const LEVEL: Partial<Record<Result, Level>> = { Right: "strong", "Strong solution": "strong", "Strongest choice": "strong", "Partly right": "partial", "Acceptable choice": "partial", "Workable solution": "partial", [NO_RESPONSE]: "open" };

/** Said after a choice that was right but not complete, so that its praise does not stand alone. */
const LEFT_OUT = ["Something else that mattered here was left out.", "That is right as far as it goes, and a part of the answer is missing.", "The question had more to it than this choice covers."];

/** The paper's note on an answer: what the candidate did, and what that means for a job like this one. */
function noteOn(question: Held["paper"]["questions"][number], answer: Parameters<typeof outcomeOf>[1], result: Result | null): { did: string; so: string } {
  if (result === NO_RESPONSE) return { did: "", so: "" };
  if (question.type === "coding") return answer && "code" in answer ? reviewCode(question, answer) : { did: "", so: "" };
  const picked = chosenOptions(question, answer);
  const right = picked.filter((option) => option.correct);
  const wrong = picked.filter((option) => !option.correct);
  if (!right.length || !wrong.length) return { did: picked.map((option) => option.did).join(", and "), so: [picked[0]?.so, result === "Partly right" && LEFT_OUT[question.number % LEFT_OUT.length]].filter(Boolean).join(" ") };
  return { did: `${right.map((option) => option.did).join(", and ")}, but also ${wrong[0].did}`, so: wrong[0].so };
}

/** Everything the report says of one answer, from the paper's own words. */
function answered({ paper, record }: Held) {
  return paper.questions.map((question) => {
    const answer = record.answers[question.id] ?? null;
    const result = RESULT[outcomeOf(question, answer)];
    return { question, answer, result, level: result ? (LEVEL[result] ?? "poor") : ("none" as const), ...noteOn(question, answer, result), setting: paper.cases.find((item) => item.id === question.caseId) ?? null };
  });
}
type Answered = ReturnType<typeof answered>;

/** The paper marks code words with backticks for its own screen; a report is read as plain text. */
const plain = (text: string) => text.replaceAll("`", "");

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
      code: coding ? null : question.code,
      answer: result === NO_RESPONSE ? NO_RESPONSE : coding ? "The candidate's code is shown below." : plain(chosenOptions(question, answer).map((option) => option.text).join("\n")),
      answer_code: coding && answer && "code" in answer && result !== NO_RESPONSE ? { language: answer.language, text: answer.code } : null,
      result,
      correct_answer: coding ? null : plain(best.map((option) => option.text).join("\n")),
      explanation: coding ? (answer && "code" in answer && result !== NO_RESPONSE ? reviewed(reviewCode(question, answer).reasoning, answer.code) : null) : plain(question.explanation),
    };
  });
  return {
    note: "Every question on the paper, in the order it was given, with the recorded answer. A question the candidate left blank reads No response recorded. Code is reviewed as written and is not run.",
    sections: (["conceptual", "case_study", "coding"] as const)
      .map((key) => ({ key, label: SECTIONS[key], items: items.filter((_, index) => answers[index].question.section === key) }))
      .filter((section) => section.items.length),
  };
}

const unique = <T>(items: T[]) => [...new Set(items)];
const quotedList = (items: string[]) => listed(items.map((text) => `"${text.replace(/\.$/, "")}"`));
const isAre = (items: string[]) => (items.length > 1 ? "were" : "was");

/** The answers of one level that say most: decisions before knowledge, and one from each case before a second. */
function pick(answers: Answered, level: Level, count: number): Answered {
  const weight = ({ question, result }: Answered[number]) => (result === "Harmful choice" ? 3 : question.section === "case_study" ? 2 : question.section === "coding" ? 1 : 0);
  const fit = answers.filter((item) => item.level === level).sort((a, b) => weight(b) - weight(a));
  const place = ({ question }: Answered[number]) => question.caseId ?? question.skill;
  const first = fit.filter((item, index) => fit.findIndex((other) => place(other) === place(item)) === index);
  return [...first, ...fit.filter((item) => !first.includes(item))].slice(0, count);
}

/** One answer as an analyst would tell it: the situation, what the candidate did and what that means. */
const told = (name: string, { question, did, so }: Answered[number]) => `${big(question.when)}, ${name} ${did}. ${so}`;
/** One answer as a point in a list. */
const point = ({ question, setting, did }: Answered[number]) => `${setting?.title ?? question.skill}: ${did || "left without an answer"}.`;
const pointsOf = (answers: Answered, level: Level) => pick(answers, level, 4).map(point);

/** What a report has said so far, so that no answer is described twice in the same kind of text. */
interface Story {
  name: string;
  /** The answers that the remarks have described. */
  told: Set<Answered[number]>;
  /** Where the findings described each skill. */
  found: Map<string, string>;
}

/** The answers of one level that no remark has described yet, marked as described. */
function fresh(story: Story, answers: Answered, level: Level, count: number): Answered {
  const picked = pick(answers.filter((item) => !story.told.has(item)), level, count);
  picked.forEach((item) => story.told.add(item));
  return picked;
}

/** What the answers on one subject showed: the best of them, and the weakest where it differs. */
function finding(story: Story, place: string, subject: string, answers: Answered): string {
  if (!answers.length) return NO_EVIDENCE;
  if (answers.every(({ level }) => level === "none")) return `${NOT_REVIEWED} Ask about it in person.`;
  const ranked = (["strong", "partial", "poor"] as const).flatMap((level) => pick(answers, level, 1));
  if (!ranked.length) return `${story.name} left this unanswered, so it has to be asked about in person.`;
  const [best] = ranked;
  const last = ranked[ranked.length - 1];
  const before = story.found.get(subject);
  if (before) return `As described under ${before}, ${story.name} ${best.did}.${last === best ? "" : ` ${last.level === "poor" ? "Less well" : "In another answer"}, ${story.name} ${last.did}.`}`;
  story.found.set(subject, place);
  const left = answers.some(({ level }) => level === "open") ? " Not every question on this was answered." : "";
  return (last === best ? [best] : [best, last]).map((item) => told(story.name, item)).join(" ") + left;
}

/** Where each answer was given and how it did. Two alike are said once. */
const evidenceOf = (answers: Answered): Evidence[] =>
  unique(answers.filter(({ level }) => level !== "none").map(({ question, result, setting }) => `${setting ? `Case study, ${setting.title}` : question.type === "coding" ? `Coding task on ${question.skill}` : `Conceptual question on ${question.skill}`}: ${result}`)).map((text) =>
    observed(text.startsWith("Coding") ? "Coding" : "Assessment", text),
  );

const namesOf = (lines: Line[], fits: (grade: Match) => boolean) => lines.filter((line) => fits(line.grade)).map((line) => line.name);

/** What a list says as a whole: what was shown, what was not, and what nobody asked about. */
const LIST_REMARKS: Record<string, (name: string, shown: string[], thin: string[]) => string[]> = {
  must_have: (_, shown, thin) => [
    shown.length ? `The answers support ${listed(shown)}.` : "",
    thin.length ? `${listed(thin)} ${isAre(thin)} not shown firmly enough, and this job cannot go without ${thin.length > 1 ? "them" : "it"}.` : "",
  ],
  nice_to_have: (name, shown, thin) => [
    shown.length ? `${name} would also bring ${listed(shown)} to the team.` : "",
    thin.length ? `${listed(thin)} would have to grow in the role, and that alone is no reason to say no.` : "",
  ],
  capabilities: (name, shown, thin) => [
    shown.length ? `The way ${name} worked through the questions speaks for ${listed(shown)}.` : "",
    thin.length ? `${listed(thin)} ${isAre(thin)} hard to see in the answers, so ask for a real example.` : "",
  ],
  expected_outcomes: (name, shown, thin) => [
    shown.length ? `The answers suggest that ${name} would reach ${shown.length > 1 ? "these outcomes" : "this outcome"} of the role: ${quotedList(shown)}.` : "",
    thin.length ? `There is more to talk through before relying on ${quotedList(thin)}.` : "",
  ],
};
const LIST_LABELS: Record<string, string> = { must_have: "Must-have", nice_to_have: "Nice-to-have", capabilities: "Capabilities", expected_outcomes: "Expected outcomes" };
const UNSEEN: Record<string, string> = {
  must_have: "had no question in this assessment, and this job needs that settled before a decision",
  nice_to_have: "did not come up in this assessment, which says nothing about the candidate",
  capabilities: "could not be judged, because the assessment had no question there",
  expected_outcomes: "could not be graded, because no question reached that far",
};

/** What stands beside the answers for a skill of the job. */
interface Beside { resume: string; projects: ProjectEvidence[] }

function linesOf(story: Story, place: string, readings: SkillReading[], answers: Answered, beside: Beside | null): Line[] {
  return readings.map(({ name, grade, asked }) => {
    const own = answers.filter(({ question }) => asked.includes(question));
    return {
      name,
      grade: wordOf(grade),
      // An outcome is read from skills that have their own findings in the sections before it.
      finding: place === LIST_LABELS.expected_outcomes && own.length ? `Read from the answers on ${listed(unique(own.map(({ question }) => question.skill)))}, which are described above.` : finding(story, place, name, own),
      evidence: [...evidenceOf(own), ...(beside ? [{ source: "Resume", status: "Candidate-reported", text: beside.resume.includes(name.toLowerCase()) ? "Named there." : "Not mentioned." } as const, ...projectRows(beside.projects, name)] : [])],
    };
  });
}

/** One list of the job: its skills, or the outcomes expected of the role. */
function listGroup(story: Story, { key, grade, lines: readings }: GroupReading, answers: Answered, beside: Beside | null): Group {
  const label = LIST_LABELS[key];
  const lines = linesOf(story, label, readings, answers, beside);
  const unseen = namesOf(lines, (word) => word === "Not assessed");
  const said = LIST_REMARKS[key](story.name, namesOf(lines, (word) => rank(word) < 2), namesOf(lines, (word) => word !== "Not assessed" && rank(word) > 1));
  return { key, label, grade: wordOf(grade), remarks: [...said, unseen.length ? `${key === "expected_outcomes" ? quotedList(unseen) : listed(unseen)} ${UNSEEN[key]}.` : ""].filter(Boolean).join(" "), lines };
}

/** How one area went, in four wordings so that the areas of a section do not read alike. */
const WENT: Record<Match, string[]> = {
  "Highly Matching": ["held up well from start to finish", "brought out sound answers every time", "showed a sure hand", "left nothing important to ask about"],
  Matching: ["held up, with small points to talk through", "brought out sound answers for the most part", "showed good sense, if not always the best choice", "left only small points open"],
  "Partly Matching": ["held up only in part", "brought out sound answers and weak ones", "showed good sense in some places and not in others", "left as many questions open as it settled"],
  "Not Matching": ["did not hold up well enough for this job", "brought out answers that would cause trouble here", "showed too little to rely on", "left the main questions open"],
  "Not assessed": ["was not examined"],
};
/** What to ask in the interview about each working area. */
const AREA_ASKS: Record<string, (name: string) => string> = {
  functional_depth: (name) => `Ask ${name} to explain one professional decision in detail, and keep asking why.`,
  leadership: (name) => `Ask how ${name} has brought people with different views to one decision.`,
  execution: (name) => `Ask ${name} about a plan that met trouble and what was changed to save it.`,
  stakeholder_influence: (name) => `Ask whom ${name} last had to persuade, and what changed that person's mind.`,
  sector_context: (name) => `Ask which rules and habits of this sector ${name} has already worked with.`,
  business_model: (name) => `Ask ${name} to explain in a few sentences how this company earns its money.`,
  growth_stage: (name) => `Ask what ${name} would do differently where everything is growing fast.`,
  strategic_agenda: (name) => `Ask what ${name} knows about where this company wants to go, and how this role helps.`,
  business_impact: (name) => `Ask for one result with its figures before and after, and for what ${name} did to move it.`,
  delivery: (name) => `Ask ${name} about the last promise that was hard to keep, and how it was kept.`,
  scale: (name) => `Ask about the largest piece of work ${name} has carried, and what broke first as it grew.`,
  sustainability: (name) => `Ask what ${name} started that is still running today, and who looks after it.`,
};

/** One working area: a line for each skill that speaks to it. */
function areaGroup(story: Story, [, key, label]: readonly [Axis, string, string], place: number, reading: GroupReading, answers: Answered): Group {
  const { name } = story;
  const grade = wordOf(reading.grade);
  const lines = linesOf(story, label, reading.lines, answers, null);
  const ask = AREA_ASKS[key](name);
  if (!lines.length) return { key, label, grade, remarks: `No question in this assessment was about ${small(label)}, so it carries no grade and nothing is held against ${name}. ${ask}`, lines };
  const [best, ...rest] = [...lines].sort((a, b) => rank(a.grade) - rank(b.grade));
  const last = rest.at(-1);
  const seen = last && last.grade !== best.grade ? `For ${small(label)}, ${name} was strongest on ${best.name} and least sure on ${last.name}.` : `For ${small(label)}, ${listed(lines.map((line) => line.name))} ${WENT[best.grade][place]}.`;
  return { key, label, grade, remarks: rank(grade) > 1 ? `${seen} ${ask}` : seen, lines };
}

const PROBES: Record<ParameterKey, string[]> = {
  job_requirements: ["Show us a recent piece of work that used the main skill of this role. What did you build or prepare yourself?", "Which part of this job would you need to learn first, and how would you go about it?", "Tell us about a mistake in your own work. How did you find it, and what did you change?"],
  functional_alignment: ["Walk us through a problem at work that had no clear owner. What did you do first?", "Tell us about a time you had to choose between a quick answer and a thorough one. What decided it?", "Who depends on your work today, and how do you know that they get what they need?"],
  business_match: ["What do you understand about how this company earns its money, and where would your role help?", "Tell us about a decision where the customer and the budget wanted different things. What did you recommend?", "Which rule or duty in your field do people most often forget, and how do you keep to it?"],
  performance_outcomes: ["Tell us about a result you are proud of. What was it like before, and what stayed after you had finished?", "Describe a piece of work that ran late. When did you know, and whom did you tell?", "What would you want to have finished in your first months here, and how would we see it?"],
};
/** How each parameter is told: the verdict, the turn to what was weaker, and what to do in the interview. */
interface Telling {
  verdict: Record<Match, (name: string) => string>;
  /** Before the weak answers. */
  turn: string;
  /** Before answers that were half right, when none was weak. */
  short: string;
  /** When neither. */
  clean: string;
  open: (name: string, subjects: string) => string;
  talk: (name: string, subject: string) => string;
}
const TELLING: Record<ParameterKey, Telling> = {
  job_requirements: {
    verdict: {
      "Highly Matching": (name) => `${name} has what the job asks for, and the answers hold up against each other.`,
      Matching: (name) => `${name} covers most of what the job asks for, with a few places where the knowledge is thinner.`,
      "Partly Matching": (name) => `${name} covers a part of what the job asks for, and the rest would have to be learned here or seen in another way.`,
      "Not Matching": (name) => `${name} has not shown that the essentials of this job are in place.`,
      "Not assessed": () => NO_EVIDENCE,
    },
    turn: "The knowledge gave way elsewhere.",
    short: "Elsewhere the direction was right and the answer stopped short.",
    clean: "None of the answers here would have led the work in a wrong direction.",
    open: (name, subjects) => `${name} did not answer everything on ${subjects}, and a requirement that is seen only in part cannot be counted on.`,
    talk: (name, subject) => `The interview should begin with ${subject}. Have ${name} walk through one recent piece of work that needed it, and listen for what was decided and done in person and what was left to others.`,
  },
  functional_alignment: {
    verdict: {
      "Highly Matching": (name) => `${name} handles such situations with a steady hand, and one choice fits the next.`,
      Matching: (name) => `${name} handles most such situations well and would settle into this way of working.`,
      "Partly Matching": (name) => `${name} is sure of the way in some of these situations and not in others.`,
      "Not Matching": (name) => `The way ${name} worked through these situations would not yet hold in this job.`,
      "Not assessed": () => NO_EVIDENCE,
    },
    turn: "In other situations the judgement was weaker.",
    short: "Some choices were workable without being the best on offer.",
    clean: "No choice in this section would have made a situation worse.",
    open: (name, subjects) => `What ${name} would do about ${subjects} is not fully known, because not every question on it was answered.`,
    talk: (name, subject) => `To test this in person, take one real situation from ${name}'s own work that turned on ${subject} and follow it from the first sign of trouble to the end. What matters is the order of the steps, who was told and when.`,
  },
  business_match: {
    verdict: {
      "Highly Matching": (name) => `${name} thinks of what a decision does to customers, money and trust without being led there.`,
      Matching: (name) => `${name} usually sees what a decision means for customers and for cost, and now and then stops a step short of it.`,
      "Partly Matching": (name) => `${name} sees the business side of some decisions and misses it in others.`,
      "Not Matching": (name) => `${name} rarely connected a decision with what it would do to customers, cost or trust.`,
      "Not assessed": () => NO_EVIDENCE,
    },
    turn: "The cost to the business was overlooked in other answers.",
    short: "In some answers the business side was seen and not followed to its end.",
    clean: "Customers, cost and trust were kept in view throughout this section.",
    open: (name, subjects) => `On ${subjects} the reading is incomplete, because ${name} left a question open.`,
    talk: (name, subject) => `A good test is a choice this company has really faced around ${subject}. Describe it, ask what ${name} would want to know before deciding, and notice whether customers, cost and rules come up without a hint.`,
  },
  performance_outcomes: {
    verdict: {
      "Highly Matching": (name) => `${name} goes for results that last and brings other people along.`,
      Matching: (name) => `${name} mostly works towards results that last, with some choices that deserve a second look.`,
      "Partly Matching": (name) => `${name} would reach some results well and put others at risk on the way.`,
      "Not Matching": () => "The choices made here would put the results of this role at risk.",
      "Not assessed": () => NO_EVIDENCE,
    },
    turn: "Other choices would have worked against the result.",
    short: "A few choices would get there by a longer road.",
    clean: "Nothing chosen here would have cost the team a result.",
    open: (name, subjects) => `What ${name} left unanswered on ${subjects} keeps the picture incomplete.`,
    talk: (name, subject) => `Go through the outcomes expected of this role one by one and ask for the nearest thing ${name} has already done, beginning with ${subject}. Listen for what changed, how anybody could tell, and whether it lasted.`,
  },
};

/** What is said of the job's requirements when no question was about any of them. */
const NO_REQUIREMENT_SEEN = (name: string) =>
  `Insufficient evidence. The skills this job asks for could not be graded, so this section carries no grade and none should be read into that. The hiring team said that the work cannot be done without the Must-have skills, which makes them the first thing to settle. Ask ${name} to walk through a recent piece of work that needed the main skill. Listen for what was done in person, how it was checked and what ${name} would change now. A short practical task would settle more than a longer conversation.`;

/** The analysis of one parameter in words: why it matters here, what was strong, what was weaker and what to do about it. */
function remarksOn(story: Story, index: number, grade: Match, role: string, groups: Group[], answers: Answered): string {
  const { name } = story;
  const { key, label } = PARTS[index];
  const say = TELLING[key];
  if (answers.every(({ level }) => level === "none")) return NO_REQUIREMENT_SEEN(name);
  const has = (level: Level) => answers.some((item) => item.level === level);
  const weak: Level = has("poor") ? "poor" : "partial";
  const open = pick(answers, "open", 3);
  // The interview starts at a requirement that was not shown, or else at the answer that went least well.
  const needed = groups.find((group) => group.key === "must_have")?.lines ?? [];
  const missing = [...needed].sort((a, b) => rank(b.grade) - rank(a.grade)).find((line) => rank(line.grade) > 1);
  const subject = missing?.name ?? (["poor", "open", "partial", "strong"] as const).flatMap((level) => pick(answers, level, 1))[0].question.skill;
  if (!has("strong") && !has(weak)) {
    return [`${role} ${name} left every question on ${label} open, so nothing here can be judged and it counts as not shown.`, say.talk(name, subject)].join("\n\n");
  }
  /** The next two answers of a level, or where they were described when an earlier section has done so. */
  const tell = (level: Level, before: string) => {
    const next = fresh(story, answers, level, 2);
    return next.length ? next.map((item) => told(name, item)) : [`${before} ${listed(unique(pick(answers, level, 3).map(({ question }) => question.skill)))}, as described above.`];
  };
  return [
    [role, say.verdict[grade](name), ...(has("strong") ? tell("strong", `What speaks for ${name} on ${label} concerns`) : [noneAligned(label)])],
    [...(has(weak) ? [...(has("strong") ? [weak === "poor" ? say.turn : say.short] : []), ...tell(weak, `What was less sure on ${label} concerns`)] : [say.clean]), open.length ? say.open(name, listed(unique(open.map(({ question }) => question.skill)))) : ""],
    [say.talk(name, subject)],
  ].map((part) => part.filter(Boolean).join(" ")).join("\n\n");
}

function paperParameter(story: Story, index: number, grade: Match, role: string, groups: Group[], answers: Answered): ReportParameter {
  const { key, label } = PARTS[index];
  const aligned = pointsOf(answers, "strong");
  // The answers that went least well say what to ask first.
  const asks = (["poor", "open", "partial"] as const).flatMap((level) => pick(answers, level, 3).map(({ question }) => question.ask)).slice(0, 3);
  return parameter(
    index,
    grade,
    {
      remarks: remarksOn(story, index, grade, role, groups, answers),
      aligned: aligned.length || !answers.length ? aligned : [noneAligned(label)],
      partial: pointsOf(answers, "partial"),
      gaps: unique([...pointsOf(answers, "poor"), ...pointsOf(answers, "open")]).slice(0, 4),
      probes: [...asks, ...PROBES[key]].slice(0, 4),
    },
    groups,
    answers.filter(({ level }) => level !== "open" && level !== "none").length,
  );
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

/** The monitoring of a session taken in the demo, from what it recorded. */
function monitored(application: Application, startedAt: string | null): VHintReport["proctoring"] {
  const { sessionId, events } = readRuntime(application);
  return sessionId && startedAt ? proctoringSection(events ?? []) : NOT_CAPTURED;
}

/** The answers as a whole, before a missing Must-have holds the grade back. */
const IN_ALL: Record<Grade, string> = {
  "Very High": "Nearly every answer would stand in this job, and the judgement in the cases was strong.",
  High: "Most of the answers would stand in this job, and a few are worth talking through.",
  Medium: "Some of the answers would stand in this job and others would not, so the picture is uneven.",
  Low: "Few of the answers would stand in this job.",
};

/** The answer that speaks most for the candidate beside the one that speaks most against, the heavier side first. */
function weighed(name: string, against: boolean, high?: Answered[number], low?: Answered[number]): string {
  if (!high && !low) return `No answer of ${name}'s stood out, either as a strength or as a weakness.`;
  if (!high) return `Nothing in the answers stood out as a strength. ${told(name, low!)}`;
  if (!low) return told(name, high);
  return against ? `What weighs most is this. ${told(name, low)} There is also something to build on. ${told(name, high)}` : `${told(name, high)} The picture is less sure in another place. ${told(name, low)}`;
}

type Core = Pick<VHintReport, "overall" | "parameters" | "joining" | "stay" | "proctoring" | "transcript">;

/** The report of a paper sat in the demo: its own questions, answers and outcomes, and nothing beside them. */
function fromPaper(application: Application, held: Held, facts: Facts, setup: JobSetup): Core {
  const { paper, record } = held;
  const answers = answered(held);
  const reading = readPaper(paper, record.answers, setup);
  const [name] = facts.profile.name.split(" ");
  const resume = JSON.stringify([facts.profile.skills, facts.profile.experience]).toLowerCase();
  const story: Story = { name, told: new Set(), found: new Map() };
  /** The answers behind each parameter: those its own groups are graded from. */
  const behind = reading.parameters.map(({ groups }) => {
    const asked = new Set(groups.flatMap((group) => group.asked));
    return answers.filter(({ question }) => asked.has(question));
  });
  const parameters = reading.parameters.map(({ grade, groups: read }, index) => {
    const { key } = PARTS[index];
    const groups = read.map((group, place) =>
      group.key in LIST_LABELS ? listGroup(story, group, answers, key === "job_requirements" ? { resume, projects: facts.projects } : null) : areaGroup(story, AXES[key as keyof typeof AXES][place], place, group, answers),
    );
    return paperParameter(story, index, wordOf(grade), paper.role[index], groups, behind[index]);
  });
  const order = bestFirst(parameters);
  const [top, bottom] = [order[0], order[order.length - 1]];
  /** An answer that the remarks have not described yet, where there is one. */
  const next = (level: Level, parts: ReportParameter[]) => {
    const about = parts.flatMap((part) => behind[parameters.indexOf(part)]);
    return about.find((item) => item.level === level && !story.told.has(item)) ?? about.find((item) => item.level === level);
  };
  const [high, low] = [next("strong", order), next("poor", [...order].reverse())];
  // The weakest subjects first, and what the job needs and nobody asked about: what the next conversation is for.
  const lines = parameters.flatMap((part) => part.groups.filter((group) => group.key !== "expected_outcomes").flatMap((group) => group.lines));
  const needed = parameters[0].groups.find((group) => group.key === "must_have")?.lines ?? [];
  const having = (from: Line[], grade: Match) => namesOf(from, (word) => word === grade);
  const focus = unique([...having(lines, "Not Matching"), ...having(needed, "Not assessed"), ...having(lines, "Partly Matching")]);
  const grade = PHRASE[reading.overall];
  return {
    overall: {
      grade,
      recommendation: NEXT_STEP[reading.overall].words,
      narrative: [
        [
          `${name} sat the assessment for the ${facts.job.title} role. ${IN_ALL[reading.inAll]}`,
          top.grade === bottom.grade ? "The four parts of the analysis point the same way." : `${top.label} is the strongest part of the picture and ${bottom.label} the one to look at most closely.`,
        ].join(" "),
        weighed(name, rank(grade) > 1, high, low),
        NEXT_STEP[reading.overall].why,
      ].join("\n\n"),
      confidence: overallConfidence(parameters),
      radar: parameters.map(({ key, label, grade: word }) => ({ key, label, grade: word })),
      ...leading(parameters),
      focus: focus.length ? focus.slice(0, 5) : ["How the candidate would use these strengths in this role"],
      must_have_note: mustHaveNote(needed),
    },
    parameters,
    joining: outlook(name, "accept and join within the time this job allows", joiningStated(facts), ["What would have to be true about this role for you to accept it?", "Which other conversations are you in, and when do you expect to decide?"], joiningSignals(facts)),
    stay: outlook(name, "stay for the time this job hopes for", stayStated(facts), ["What would make you start looking again?", "What would you want to be responsible for in two years?"], staySignals(facts)),
    proctoring: monitored(application, record.startedAt),
    transcript: paperTranscript(answers),
  };
}

function written(dossier: Dossier, paper: Paper, facts: Facts, skills: JobSetup["skills"], outcomes: string[]): Core {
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
    parameter(0, WORD[grades.job], dossier.job, skillGroups(dossier, answers, facts, skills), paper.conceptual.length),
    parameter(1, WORD[grades.functional], dossier.functional, groupsOf("functional_alignment", dossier.functional.groups), count("functional_alignment")),
    parameter(2, WORD[grades.business], dossier.business, groupsOf("business_match", dossier.business.groups), count("business_match")),
    parameter(3, WORD[grades.outcomes], dossier.outcomes, [...groupsOf("performance_outcomes", dossier.outcomes.groups), ...outcomeGroup(dossier.outcomes.results, outcomes)], count("performance_outcomes")),
  ];
  const read = (value: Dossier["joining"], signals: Prediction["signals"]): Prediction => ({ grade: LIKELY[value.likelihood], ...value, signals, limits: LIMITS });
  return {
    overall: {
      grade: WORD[grades.overall],
      recommendation: NEXT_STEP[gradeOf(grades.overall)].words,
      narrative: dossier.narrative,
      confidence: overallConfidence(parameters),
      radar: parameters.map(({ key, label, grade }) => ({ key, label, grade })),
      ...leading(parameters),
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

/** The V-HINT Analysis of one application, or null before its assessment is graded. */
export function buildReport(state: DemoState, application: Application): VHintReport | null {
  const { job, setup, company } = inputsFor(state, application);
  const candidate = findCandidate(state, application.candidateId);
  const profile = candidate?.profile;
  const dossier = DOSSIERS[application.id];
  const earlier = EARLIER[application.id];
  const held = paperOf(application);
  if (!job || !profile || !application.assessment.report || (!dossier && !earlier && !held)) return null;

  const { analysis: settings, skills } = setup;
  const checks = state.hiring.checks.filter((check) => check.candidateId === application.candidateId);
  const employers = profile.experience.length ? profile.experience.map(({ company, title, from, to }) => ({ employer: company, title, from, to })) : checks.map(({ employer, title, from, to }) => ({ employer, title, from, to }));
  const outcomes = settings.outcomes.filter((text) => text.trim());
  const at = new Date(application.history.find((event) => event.stage === "Decision")?.at ?? application.appliedAt);
  const named = [...skills.must, ...skills.nice, ...skills.behavioural];
  const projects = projectEvidenceForSkills(projectsOf(candidate), named, at.getTime());
  const facts: Facts = { job, profile, settings, employers, answers: application.assessment.joinStay ?? {}, projects };
  const last = employers[0];
  const started = Number(employers.at(-1)?.from.match(/\d{4}/)?.[0]);
  const years = started ? at.getFullYear() - started : 0;

  return {
    report_version: "4.0",
    from_earlier_assessment: false,
    header: {
      title: "V-HINT Analysis Report",
      subtitle: "V-HINT Analysis · Candidate Intelligence Report",
      company: "Vivekium",
      legal_name: LEGAL_NAME,
      confidentiality: "CONFIDENTIAL · EMPLOYER VIEW",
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
      employer: company ?? "Vivekium customer",
      title: job.title,
      grade_level: settings.grade || setup.grade,
      location: `${settings.workMode || MODE[job.mode]}, ${settings.location || job.location}`,
      reporting_line: setup.reportingTo || null,
      compensation: settings.payMin && settings.payMax ? `${money(settings.payMin)} to ${money(settings.payMax)} a year` : null,
      joining_requirement: settings.joiningDays ? `Within ${settings.joiningDays} days` : null,
    },
    scale: SCALE,
    ...(held
      ? fromPaper(application, held, facts, setup)
      : earlier
        ? { ...earlierReport(earlier, profile, skills, outcomes, NEXT_STEP[gradeOf(earlier.grades.overall)].words), proctoring: proctoring(undefined) }
        : written(dossier, PAPERS[job.id], facts, skills, outcomes)),
    background: background(employers, checks),
  };
}
