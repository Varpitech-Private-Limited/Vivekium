// The V-HINT Analysis in the shape the product's own report view draws, and the
// evidence behind it in three groups. Words only.
// shortcut: the words come from the sample grades and the candidate's own
// answers, not from a reading of them; the demo has no model.
import type { VHintParameter, VHintReport } from "@/components/vhint/types";
import { findCandidate, findJob } from "./actions";
import { day } from "./format";
import { NEXT_STEP, setupOf, workspace } from "./hiring";
import { CHECK_ITEMS, type EmploymentCheck } from "./seed-hiring";
import { holds } from "./workspace";
import { PARAMETERS, type Application, type CandidateProfile, type DemoState, type Grade, type Parameter } from "./types";

const KEYS = ["A", "B", "C", "D"] as const;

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
const DRIVERS = [["growth", "Growth"], ["scope", "Scope"], ["manager_style", "Manager style"]] as const;
const NOT_ANSWERED = "Not answered";
const NOT_SET = "Job requirement not set";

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

export function buildReport(state: DemoState, application: Application): VHintReport | null {
  const job = findJob(state, application.jobId);
  const profile = findCandidate(state, application.candidateId)?.profile;
  const { report, turns, joinStay } = application.assessment;
  if (!job || !profile || !report) return null;

  const setup = setupOf(state, job.id);
  const { analysis } = setup;
  const { preferences } = profile;
  const checks = state.hiring.checks.filter((check) => check.candidateId === application.candidateId);
  const decision = state.hiring.decisions[application.id];

  const spoken = turns.map((turn) => turn.answer ?? "").join(" ").toLowerCase();
  const written = JSON.stringify([profile.skills, profile.experience]).toLowerCase();
  const evidence = setup.skills.must.map((name) => ({
    name,
    status: spoken.includes(name.toLowerCase()) ? "Demonstrated" : written.includes(name.toLowerCase()) ? "Partly shown" : "Not shown",
  }));
  const focus = PARAMETERS.filter((name) => report.parameters[name].grade !== "Very High");

  const parameter = (name: Parameter): VHintParameter => {
    const { grade, note } = report.parameters[name];
    const base: VHintParameter = { label: name, grade, emphasis: "Moderate", summary: note, probes: PROBES[name] };
    if (name === "Job-based requirements" && evidence.length) {
      base.sub = [{ key: "must_have_skills", label: "Must-have skills", grade, text: "What the answers and the resume show for each skill this role needs.", evidence }];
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
  const days = Number(notice.match(/\d+/)?.[0] ?? 0);
  const limit = Number(analysis.joiningDays || 0);
  const wantedMode = `${analysis.workMode || job.mode}, ${analysis.location || job.location}`;
  const pay = analysis.payMin ? "Compare with the job's range at the offer stage" : NOT_SET;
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
      phrase: report.overall,
      recommendation: NEXT_STEP[report.overall].words,
      summary: report.summary,
      focus,
      first_questions: (focus.length ? focus : PARAMETERS).slice(0, 3).map((name) => PROBES[name][0]),
      must_have_cap_applied: false,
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
    proof: { attached: false, note: null },
    facts: {
      expected_pay: { value: preferences.expectedSalary || NOT_ANSWERED, vs_requirement: pay },
      notice: {
        value: notice || NOT_ANSWERED,
        vs_requirement: !limit ? NOT_SET : !days ? "Ask the candidate" : days <= limit ? "Within the joining window" : "Longer than the joining window",
      },
      work_mode_location: {
        value: `${preferences.workMode || NOT_ANSWERED}${profile.city ? `, ${profile.city}` : ""}`,
        vs_requirement: preferences.workMode === (analysis.workMode || job.mode) ? "Same way of working as the job" : "Ask about the way of working",
      },
      current_pay: preferences.currentSalary || NOT_ANSWERED,
      documents: { pan: "Asked for at the offer stage", aadhaar: "Asked for at the offer stage", pf_uan: "Asked for at the offer stage" },
      resignation_acceptance: "Asked for at the offer stage",
      requirements: { pay_range: pay, joining_window: limit ? `Up to ${limit} days` : NOT_SET, work_mode_location: wantedMode },
    },
    decision: decision ? { choice: decision.choice, reason: decision.reason || null, at: decision.at } : null,
    can_decide: holds(workspace(state).me, "decide_profile"),
    join_stay: {
      title: "Join and Stay",
      footnote: "Based on what the candidate told us. Not a promise.",
      join: {
        line: "Likely to join",
        grade: !days ? "Not assessed" : obstacle || days > (limit || 60) ? "Medium" : "High",
        paragraph: !days
          ? "The candidate has not given a notice period."
          : obstacle
            ? `They mentioned something that could get in the way: ${obstacle}`
            : `They gave their notice period as ${notice.toLowerCase()} and named nothing that would stop them.`,
      },
      stay: {
        line: years ? `Likely to stay for ${years === 1 ? "one year" : `${years} years`}` : "Likely to stay",
        grade: ownWords ? "High" : "Not assessed",
        paragraph: ownWords
          ? "What they want from a role is set beside what this role offers."
          : "The candidate did not answer this part, which does not count against them.",
        own_words: ownWords,
        drivers: ownWords ? DRIVERS.filter(([key]) => offer[key]).map(([key, label]) => ({ key, label, fit: FIT[offer[key].level] ?? "Not set" })) : [],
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
