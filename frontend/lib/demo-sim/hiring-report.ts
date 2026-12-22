// The V-HINT Analysis in the shape the product's own report view draws, and the
// evidence behind it in three groups. Words only.
// shortcut: the words come from the sample grades and the candidate's own
// answers, not from a reading of them; the demo has no model.
import type { VHintParameter, VHintReport } from "@/components/vhint/types";
import { findCandidate, findJob } from "./actions";
import { mustHaveEvidence, mustHaveGrade } from "./assessment";
import { day } from "./format";
import { NEXT_STEP, setupOf, workspace } from "./hiring";
import { CHECK_ITEMS, REPORT_FACTS, type EmploymentCheck } from "./seed-hiring";
import { holds } from "./workspace";
import { NARRATIVES } from "@/lib/demo-backend/content";
import type { NarrativeSub, VHintNarrative } from "@/lib/demo-backend/content/types";
import { PARAMETERS, type Application, type CandidateProfile, type DemoState, type Grade, type Job, type Parameter } from "./types";

const KEYS = ["A", "B", "C", "D"] as const;
/** The overall phrase for a sample grade, where no written analysis exists. */
export const PHRASE: Record<Grade, string> = { "Very High": "Highly Matching", High: "Matching", Medium: "Partly Matching", Low: "Not Matching" };
/** The sub-parameters in the spec's order with its labels (backend/app/services/vhint/spec.py SUB_PARAMETERS). */
const SUB_PARAMETERS = {
  A: [
    ["qualification", "Qualification"],
    ["experience_years", "Experience in years"],
    ["responsibilities", "Responsibilities"],
    ["must_have_skills", "Must-have skills"],
    ["nice_to_have_skills", "Nice-to-have skills"],
    ["capabilities_at_grade", "Capabilities at the job level"],
  ],
  B: [
    ["function_knowledge", "Function knowledge"],
    ["practices_process_fit", "Practices and process fit"],
    ["function_stakeholders", "Working with the function's stakeholders"],
  ],
  C: [
    ["business_context", "Business context"],
    ["business_priorities", "Business priorities"],
    ["working_environment", "Working environment"],
  ],
} as const;

const PROBES: Record<Parameter, string[]> = {
  "Job-based requirements": ["Which part of this work have you done alone, start to finish?", "Show us something you made and explain one choice in it.", "Which of the skills here would you need help with first?"],
  "Functional alignment": ["Which teams did your work depend on, and how did you keep them informed?", "Tell us about a process you changed and who had to agree.", "How do you hand work over to someone else?"],
  "Business match": ["What did your last company need most from your work?", "When did a business priority change your plan?", "What do you want to know about our customers?"],
  "Performance outcomes": ["Which result are you proudest of, and how was it judged?", "Tell us about a target you missed. What happened next?", "What would you try to finish first here?"],
};

const REMARKS: Record<Grade, string> = {
  "Very High": "Specific, with a clear result.",
  High: "A real example, explained clearly.",
  Medium: "Relevant, though mostly general.",
  Low: "Too brief to read much from.",
};

/** How many of the five outcomes the sample reads as reached. */
const REACHED: Record<Grade, number> = { "Very High": 5, High: 4, Medium: 2, Low: 0 };
const FIT: Record<string, string> = { Offered: "Fits", Partly: "Partly fits", "Not offered": "Falls short" };
const DRIVER_LABELS: Record<string, string> = {
  growth: "Growth",
  scope: "Scope",
  pay_path: "Pay path",
  manager_style: "Manager style",
  learning: "Learning",
  location_flexibility: "Location or flexibility",
};
/** The top three drivers when the analysis does not name the candidate's own. */
const DEFAULT_DRIVERS = ["growth", "scope", "manager_style"];
const YEARS = ["", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten"];
/** "Likely to stay for three years": the employer's horizon in words. */
const horizon = (years: number) => `Likely to stay for ${YEARS[years] ?? years} ${years === 1 ? "year" : "years"}`;
const AT_OFFER = "Asked for at the offer stage";
const NOT_ANSWERED = "Not answered";
const NOT_SET = "Job requirement not set";
/** The settings' words for a job's way of working. */
const MODE: Record<Job["mode"], string> = { Office: "Work from office", Remote: "Work from home", Hybrid: "Hybrid" };
/** "20 LPA", "1.1 Cr" or "2000000" as rupees a year, or null when it names no amount. */
function lakhs(text: string): number | null {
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

function tenure(profile: CandidateProfile, checks: EmploymentCheck[]) {
  const rows = profile.experience.length
    ? profile.experience.map((job) => ({ employer: job.company, from: job.from, to: job.to }))
    : checks.map(({ employer, from, to }) => ({ employer, from, to }));
  return rows.map((row) => ({
    ...row,
    reason: "",
    source: checks.some((check) => check.employer === row.employer && check.answers.period) ? "Confirmed by employer" : "From the candidate",
  }));
}

type SubKey = keyof typeof SUB_PARAMETERS;
type EvidenceSub = NarrativeSub & { evidence?: { name: string; status: string }[] };

/** One parameter's sub-parameters, in the spec's order, each with its word, full text and evidence. */
function subsOf(narrative: VHintNarrative, key: SubKey): NonNullable<VHintReport["parameters"]["A"]["sub"]> {
  const subs = narrative.parameters[key].subs as Record<string, EvidenceSub>;
  return SUB_PARAMETERS[key].map(([name, label]) => {
    const sub = subs[name];
    // The pie's rows use the same three words as the backend's evidence.
    return { key: name, label, grade: sub.grade, text: sub.text, ...(sub.evidence ? { evidence: sub.evidence.map((row) => ({ name: row.name, status: row.status })) } : {}) };
  });
}

/** The written analysis, all of it, over the sample data's report: the phrase, the
 * recommendation, every sub-parameter, the five outcomes and Join and Stay. */
function withNarrative(report: VHintReport, linkId: string): VHintReport {
  const narrative = NARRATIVES[linkId];
  if (!narrative) return report;
  const { A, B, C, D } = narrative.parameters;
  const base = (key: (typeof KEYS)[number]) => {
    const { sub: _sub, outcomes: _outcomes, expected_at_grade: _expected, ...rest } = report.parameters[key];
    return { ...rest, grade: narrative.parameters[key].grade, summary: narrative.parameters[key].summary, probes: [...narrative.parameters[key].probes] };
  };
  const parameters: VHintReport["parameters"] = {
    A: { ...base("A"), sub: subsOf(narrative, "A"), expected_at_grade: A.expected_at_grade },
    B: { ...base("B"), sub: subsOf(narrative, "B") },
    C: { ...base("C"), sub: subsOf(narrative, "C") },
    D: { ...base("D"), outcomes: D.outcomes.map((outcome, index) => ({ id: `o${index + 1}`, text: outcome.text, status: outcome.status, description: outcome.description })) },
  };
  const section = report.join_stay;
  return {
    ...report,
    job: { ...report.job, grade: narrative.job_level },
    overall: {
      phrase: narrative.phrase,
      recommendation: narrative.recommendation,
      summary: narrative.overall,
      focus: [...narrative.focus],
      first_questions: [...narrative.first_questions],
      must_have_cap_applied: A.subs.must_have_skills.evidence.some((row) => row.status === "Not shown"),
    },
    parameters,
    qa: Object.fromEntries(KEYS.map((key) => [key, narrative.parameters[key].qa.map((row) => ({ ...row }))])),
    join_stay: section && {
      ...section,
      join: { ...section.join, grade: narrative.join.grade, paragraph: narrative.join.paragraph },
      stay: { ...section.stay, grade: narrative.stay.grade, paragraph: narrative.stay.paragraph, next_round_questions: [...narrative.next_round_questions] },
    },
  };
}

/** The V-HINT Analysis of one application: the sample data's, with its written analysis over it where one exists. */
export function buildReport(state: DemoState, application: Application): VHintReport | null {
  const built = sampleReport(state, application);
  return built && withNarrative(built, application.id);
}

function sampleReport(state: DemoState, application: Application): VHintReport | null {
  const job = findJob(state, application.jobId);
  const profile = findCandidate(state, application.candidateId)?.profile;
  const { report, turns, joinStay } = application.assessment;
  if (!job || !profile || !report) return null;

  const setup = setupOf(state, job.id);
  const { analysis } = setup;
  const { preferences } = profile;
  const checks = state.hiring.checks.filter((check) => check.candidateId === application.candidateId);
  const decision = state.hiring.decisions[application.id];

  const evidence = mustHaveEvidence(setup.skills.must, profile, turns);
  const focus = PARAMETERS.filter((name) => report.parameters[name].grade !== "Very High");

  const parameter = (name: Parameter): VHintParameter => {
    const { grade, note } = report.parameters[name];
    const base: VHintParameter = { label: name, grade, emphasis: "Moderate", summary: note, probes: PROBES[name] };
    if (name === "Job-based requirements" && evidence.length) {
      base.sub = [{ key: "must_have_skills", label: "Must-have skills", grade: mustHaveGrade(evidence), text: "What the answers and the resume show for each skill this role needs.", evidence }];
    }
    if (name === "Performance outcomes") {
      base.outcomes = analysis.outcomes.filter(Boolean).map((text, index) => {
        const reached = index < REACHED[grade];
        return {
          id: String(index),
          text,
          status: reached ? "Reached" : grade === "Low" ? "Not reached" : "Not clear",
          description: reached ? "The answers describe a comparable result." : "The answers do not say enough about this. Ask in person.",
        };
      });
    }
    return base;
  };

  const notice = preferences.noticePeriod.trim();
  const days = noticeDays(notice);
  const facts = REPORT_FACTS[application.id] ?? {};
  const limit = Number(analysis.joiningDays || 0);
  const mode = analysis.workMode || MODE[job.mode];
  const wantedMode = `${mode}, ${analysis.location || job.location}`;
  const low = Number(analysis.payMin) || 0;
  const high = Number(analysis.payMax) || 0;
  const rupees = (amount: number) => `Rs. ${amount.toLocaleString("en-US")}`;
  const payRange = low && high ? `${rupees(low)} to ${rupees(high)}` : low || high ? rupees(low || high) : NOT_SET;
  const expected = lakhs(preferences.expectedSalary);
  const payFit = !low && !high ? NOT_SET : !preferences.expectedSalary.trim() ? NOT_ANSWERED : expected === null ? "Could not compare" : expected < low ? "Below range" : high && expected > high ? "Above range" : "Within range";
  const answer = (about: RegExp) => Object.entries(joinStay ?? {}).find(([question, text]) => about.test(question) && text.trim())?.[1] ?? null;
  const ownWords = answer(/stay/i);
  const obstacle = answer(/stop you/i);
  const years = analysis.joinStay.stay_horizon_years;
  const offer = analysis.joinStay.role_offer ?? {};

  return {
    job_id: job.id,
    job: { title: job.title, grade: analysis.grade || setup.grade },
    candidate: { name: profile.name },
    date: day(application.history.find((event) => event.stage === "Decision")?.at ?? application.appliedAt),
    lock_status: analysis.locked ? "Locked" : "Not locked",
    overall: {
      phrase: PHRASE[report.overall],
      recommendation: NEXT_STEP[report.overall].words,
      summary: report.summary,
      focus,
      first_questions: (focus.length ? focus : PARAMETERS).slice(0, 3).map((name) => PROBES[name][0]),
      must_have_cap_applied: evidence.some((item) => item.status === "Not shown"),
    },
    parameters: Object.fromEntries(KEYS.map((key, index) => [key, parameter(PARAMETERS[index])])) as VHintReport["parameters"],
    qa: Object.fromEntries(
      KEYS.map((key, index) => [
        key,
        turns
          .filter((turn) => turn.topic === index && turn.answer)
          .map((turn) => ({ question: turn.question, answer: turn.answer ?? "", v_hint_remark: REMARKS[report.parameters[PARAMETERS[index]].grade] })),
      ]),
    ),
    proof: facts.proof ? { attached: true, note: facts.proof } : { attached: false, note: null },
    facts: {
      expected_pay: { value: preferences.expectedSalary || NOT_ANSWERED, vs_requirement: payFit },
      notice: {
        value: notice || NOT_ANSWERED,
        vs_requirement: !limit ? NOT_SET : !notice ? NOT_ANSWERED : days === null ? "Could not compare" : days <= limit ? "Within the joining window" : "Longer than required",
      },
      work_mode_location: {
        value: `${preferences.workMode || NOT_ANSWERED}${profile.city ? `, ${profile.city}` : ""}`,
        vs_requirement: !preferences.workMode ? NOT_ANSWERED : MODE[preferences.workMode as Job["mode"]] === mode || preferences.workMode === mode ? "Matches" : "Does not match",
      },
      current_pay: preferences.currentSalary || NOT_ANSWERED,
      documents: facts.documents ?? { pan: AT_OFFER, aadhaar: AT_OFFER, pf_uan: AT_OFFER },
      resignation_acceptance: profile.experience.length ? AT_OFFER : "Not applicable: no previous employer",
      requirements: { pay_range: payRange, joining_window: limit ? `Within ${limit} days` : NOT_SET, work_mode_location: wantedMode },
    },
    decision: decision ? { choice: decision.choice, reason: decision.reason || null, at: decision.at } : null,
    can_decide: holds(workspace(state).me, "submit_hiring_recommendation"),
    join_stay: {
      title: "Join and Stay",
      footnote: "Based on what the candidate told us. Not a promise.",
      join: {
        line: "Likely to join",
        grade: days === null ? "Not assessed" : obstacle || days > (limit || 60) ? "Medium" : "High",
        paragraph: days === null
          ? "The candidate has not given a notice period."
          : obstacle
            ? `They mentioned something that could get in the way: ${obstacle}`
            : `They gave their notice period as ${notice.toLowerCase()} and named nothing that would stop them.`,
      },
      stay: {
        line: years ? horizon(years) : "Likely to stay",
        grade: ownWords ? "High" : "Not assessed",
        paragraph: ownWords
          ? "What they want from a role is set beside what this role offers."
          : "The candidate did not answer this part, which does not count against them.",
        own_words: ownWords,
        drivers: ownWords
          ? (facts.drivers ?? DEFAULT_DRIVERS).filter((key) => offer[key]).map((key) => ({ key, label: DRIVER_LABELS[key], fit: FIT[offer[key].level] ?? "Not set" }))
          : [],
        tenure: tenure(profile, checks),
        next_round_questions: ["What would make you turn this role down?", "What made you leave the last role you left?"],
      },
    },
  };
}

export interface EvidenceLine {
  text: string;
  source: string;
}

/** The same facts in three groups, so a reader knows what each one rests on. */
export function evidenceOf(state: DemoState, application: Application): Record<"said" | "confirmed" | "interpreted", EvidenceLine[]> {
  const { report, turns } = application.assessment;
  const notice = findCandidate(state, application.candidateId)?.profile.preferences.noticePeriod;
  return {
    said: [
      ...turns.filter((turn) => turn.answer && turn.kind === "main").slice(0, 3).map((turn) => ({ text: turn.answer ?? "", source: "Assessment answer" })),
      ...(notice ? [{ text: `Notice period: ${notice}`, source: "Profile" }] : []),
    ],
    confirmed: state.hiring.checks
      .filter((check) => check.candidateId === application.candidateId)
      .flatMap((check) => CHECK_ITEMS.filter((item) => check.answers[item.key]).map((item) => ({ text: item.label, source: check.employer }))),
    interpreted: report
      ? PARAMETERS.map((name) => ({ text: `${name}: ${report.parameters[name].grade}. ${report.parameters[name].note}`, source: "Our reading of the answers" }))
      : [],
  };
}

/** The whole analysis as plain text, for the download. */
export function reportText(report: VHintReport): string {
  const lines = [
    `V-HINT Analysis: ${report.candidate.name}`,
    `${report.job.title}, ${report.job.grade}. ${report.date}. ${report.lock_status}.`,
    "",
    `Overall analysis: ${report.overall.phrase}. ${report.overall.recommendation}. ${report.overall.summary}`,
    "",
    ...KEYS.map((key) => `${report.parameters[key].label}: ${report.parameters[key].grade}. ${report.parameters[key].summary}`),
    "",
    ...(report.join_stay ? [report.join_stay.join, report.join_stay.stay].map((line) => `${line.line}: ${line.grade}. ${line.paragraph}`) : []),
    "",
    report.decision ? `Decision: ${report.decision.choice}. ${report.decision.reason ?? ""}` : "No decision recorded yet.",
    "",
    "Sample data from a demo.",
  ];
  return lines.join("\n");
}
