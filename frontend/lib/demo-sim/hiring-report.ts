// The V-HINT report (4.0) of one application, in the contract's shape. Each
// finished sample assessment has a written dossier over the paper its job
// used: the dossier says what was chosen and what it showed, and this file
// lays both out with the profile, the employer checks and the job's settings.
// Words only.
// shortcut: an assessment finished live in the demo has no dossier, so its
// report states the sample grades and the answers, and nothing was read into them.
import { DOSSIERS, gradeOf } from "@/lib/demo-backend/content/reports";
import { PAPERS } from "@/lib/demo-backend/content/question-sets";
import type { Axis, CasePart, Dossier, Letter, Paper, Written } from "@/lib/demo-backend/content/types";
import {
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
import { mustHaveEvidence } from "./assessment";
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
const CASE_GRADE: Record<string, Match> = { S: "Highly Matching", A: "Matching", K: "Partly Matching", X: "Not Matching", N: "Not assessed" };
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

function skillGroups(dossier: Dossier, paper: Sat, profile: CandidateProfile, skills: Record<"must" | "nice" | "behavioural", string[]>): Group[] {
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
      finding: mark === "N" ? "The candidate left this open, so it is not graded." : `Chose to ${small(chosen(part, mark))}.`,
      evidence: [observed("Assessment", `Case study: ${study.title}. ${part.why}`)],
    }));

function outcomeGroup(dossier: Dossier, outcomes: string[]): Group[] {
  const lines = outcomes.map((name, index): Line => {
    const [letter, finding] = dossier.outcomes.results[index] ?? (["U", NO_EVIDENCE] as [Letter, string]);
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

/** Why a missing Must-have holds the overall grade back, as services/vhint/grading.py says it. */
function mustHaveNote(lines: Line[]): string | null {
  const failed = lines.filter((line) => line.grade === "Not Matching").map((line) => line.name);
  if (failed.length) return `The assessment did not show ${listed(failed)}, which this job needs. Without it the overall grade cannot be above Partly Matching, whatever else is strong.`;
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
    { label: "Motivation for the opportunity", reading: quoted(facts, /stay in a role/i) ?? (searchStatus ? `The profile reads: ${searchStatus}.` : NOT_EVIDENCED) },
    { label: "Compensation expectation and offer", reading: expected === null ? `No amount was given. The profile reads: ${expectedSalary || "nothing"}.` : `Expects ${expectedSalary} a year. ${against}` },
    { label: "Role and career expectation", reading: `${workMode ? `Prefers this way of working: ${workMode}.` : "No way of working was named."} The job is ${mode.toLowerCase()}, ${settings.location || job.location}. ${quoted(facts, /move to the job/i) ?? ""}`.trim() },
    { label: "Notice period and availability", reading: noticePeriod ? `Stated as: ${noticePeriod}.${window} ${quoted(facts, /soon could you join/i) ?? ""}`.trim() : NOT_EVIDENCED },
    { label: "Competing options", reading: quoted(facts, /stop you/i) ?? NOT_EVIDENCED },
  ];
}

function staySignals(facts: Facts): Prediction["signals"] {
  const offer = facts.settings.joinStay.role_offer ?? {};
  const fits = (rows: [string, string][]) => {
    const said = rows.flatMap(([key, label]) => (offer[key] ? [`${label}: ${OFFERED[offer[key].level] ?? "not set"}`] : []));
    return said.length ? `What this role gives. ${said.join("; ")}.` : NOT_EVIDENCED;
  };
  return [
    { label: "Career motivation and direction", reading: quoted(facts, /stay in a role/i) ?? NOT_EVIDENCED },
    { label: "Role scope and growth", reading: fits([["growth", "Growth"], ["scope", "Scope"], ["learning", "Learning"]]) },
    { label: "Leadership and work environment", reading: fits([["manager_style", "Manager style"], ["location_flexibility", "Location or flexibility"]]) },
    { label: "Tenure and transitions", reading: facts.employers.length ? `${facts.employers.map((row) => `${row.employer}, ${row.from} to ${row.to}`).join("; ")}.` : "No previous employer." },
    { label: "Expectations and what the role offers", reading: fits([["pay_path", "Pay path"]]) },
  ];
}

// ── Integrity and background ────────────────────────────────────────────────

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
    review_note: flagged ? "Something the monitoring recorded needs a person to look at it. It changes no grade in this analysis and does not decide anything about the candidate." : null,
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

// ── An assessment finished live, without a dossier ──────────────────────────

const LIVE_NOTE = "This part was graded from the answers as they were given, without written findings.";

function livePart(index: number, grade: Match, note: string, job: Job, groups: Group[]): ReportParameter {
  const { label } = PARTS[index];
  return {
    ...parameter(index, "M", { remarks: "", aligned: [], partial: [], gaps: [], probes: [] }, groups, 0),
    grade,
    remarks: `${note} ${LIVE_NOTE} Read the grade for ${label} as a first impression, and rely on the questions and answers at the end of this report. For the ${job.title} role, ask for one recent piece of work that bears on this part. Find out what the candidate decided personally, who else was involved, what changed afterwards and how anybody could tell. Weigh that conversation before the final decision, beside the parts of this report that do carry evidence of their own.`,
    probes: [
      "Tell us about one recent piece of work of this kind. What did you decide yourself?",
      "Who else was involved, and what would they say about your part in it?",
      "What would you do differently if you started it again?",
    ],
  };
}

const LIVE_OUTLOOK: Omit<Prediction, "signals"> = {
  grade: "Not assessed",
  likelihood: "Not assessed",
  statement: "Not assessed yet.",
  rationale: "What the candidate stated is listed below. It was not weighed against what this role offers, so there is no reading, and that is not held against the candidate.",
  unknowns: [],
  probes: ["What would have to be true about this role for you to accept it?", "Which other conversations are you in, and when do you expect to decide?", "What would make you start looking again?"],
  limits: LIMITS,
};

type Core = Pick<VHintReport, "overall" | "parameters" | "joining" | "stay" | "proctoring" | "transcript">;

function live(application: Application, facts: Facts, must: string[]): Core {
  const report = application.assessment.report!;
  const answered = application.assessment.turns.filter((turn) => turn.answer);
  const SHOWN = { Demonstrated: "Matching", "Partly shown": "Partly Matching", "Not shown": "Not Matching" } as const;
  const FOUND = { Demonstrated: "Named and used in the answers.", "Partly shown": "On the resume. It did not come up in the answers.", "Not shown": "Not seen in the answers or on the resume." } as const;
  const skills = mustHaveEvidence(must, facts.profile, answered).map(({ name, status }): Line => ({
    name,
    grade: SHOWN[status],
    finding: FOUND[status],
    evidence: status === "Partly shown" ? [{ source: "Resume", status: "Candidate-reported", text: "Named on the resume." }] : [observed("Assessment", FOUND[status])],
  }));
  const parameters = PARAMETERS.map((name, index) => {
    const { grade, note } = report.parameters[name];
    const groups: Group[] = index === 0 && skills.length ? [{ key: "must_have", label: "Must-have", grade: PHRASE[grade], remarks: note, lines: skills }] : [{ key: "answers", label: "What the answers showed", grade: PHRASE[grade], remarks: note, lines: [] }];
    return livePart(index, PHRASE[grade], note, facts.job, groups);
  });
  return {
    overall: {
      grade: PHRASE[report.overall],
      recommendation: NEXT_STEP[report.overall].words,
      narrative: `${report.summary}\n\n${LIVE_NOTE} ${NEXT_STEP[report.overall].why}`,
      confidence: "Limited evidence",
      radar: parameters.map(({ key, label, grade }) => ({ key, label, grade })),
      strengths: [],
      gaps: [],
      focus: parameters.filter((part) => part.grade !== "Highly Matching").map((part) => part.label),
      must_have_note: mustHaveNote(skills),
    },
    parameters,
    joining: { ...LIVE_OUTLOOK, signals: joiningSignals(facts) },
    stay: { ...LIVE_OUTLOOK, signals: staySignals(facts) },
    proctoring: NOT_CAPTURED,
    transcript: {
      note: "The questions put to the candidate and the answers as recorded, in the order they were given.",
      sections: answered.length
        ? [{
            key: "answers",
            label: "Questions and answers",
            items: answered.map((turn, index) => ({ number: index + 1, kind: "Written answer", case_title: null, situation: null, question: turn.question, code: null, answer: turn.answer!, answer_code: null, result: null, correct_answer: null, explanation: null })),
          }]
        : [],
    },
  };
}

function written(dossier: Dossier, paper: Paper, facts: Facts, skills: Parameters<typeof skillGroups>[3], outcomes: string[]): Core {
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
    parameter(3, grades.outcomes, dossier.outcomes, [...groupsOf("performance_outcomes", dossier.outcomes.groups), ...outcomeGroup(dossier, outcomes)], count("performance_outcomes")),
  ];
  const outlook = (value: Dossier["joining"], signals: Prediction["signals"]): Prediction => ({ grade: LIKELY[value.likelihood], ...value, signals, limits: LIMITS });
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
    joining: outlook(dossier.joining, joiningSignals(facts)),
    stay: outlook(dossier.stay, staySignals(facts)),
    proctoring: proctoring(dossier.flagged),
    transcript: transcript(answers),
  };
}

const money = (amount: string) => `Rs. ${Number(amount).toLocaleString("en-IN")}`;

/** The V-HINT report of one application, or null before its assessment is graded. */
export function buildReport(state: DemoState, application: Application): VHintReport | null {
  const job = findJob(state, application.jobId);
  const profile = findCandidate(state, application.candidateId)?.profile;
  if (!job || !profile || !application.assessment.report) return null;

  const setup = setupOf(state, job.id);
  const { analysis: settings, skills } = setup;
  const checks = state.hiring.checks.filter((check) => check.candidateId === application.candidateId);
  const employers = profile.experience.length ? profile.experience.map(({ company, title, from, to }) => ({ employer: company, title, from, to })) : checks.map(({ employer, title, from, to }) => ({ employer, title, from, to }));
  const facts: Facts = { job, profile, settings, employers, answers: application.assessment.joinStay ?? {} };
  const dossier = DOSSIERS[application.id];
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
      legal_name: "Varpitech Private Limited",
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
    ...(dossier ? written(dossier, PAPERS[job.id], facts, skills, settings.outcomes.filter((text) => text.trim())) : live(application, facts, skills.must)),
    background: background(employers, checks),
  };
}
