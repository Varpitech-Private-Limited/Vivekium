// Demo backend routes: the V-HINT Analysis (/api/v2/vhint), the employer's
// access panel with its background verification section
// (/api/v2/report-access/links). See ../README.md. Shapes: backend/app/api/vhint.py,
// report_access.py, ai_feedback.py (the panel's decision on one employer check
// is handlers/jobs-candidates.ts); types: lib/vhint-report.ts,
// components/vhint/types.ts and components/report-access-panel.tsx. A link id here is the application id.
// The PDF is handlers/vhint-pdf.ts, built from `demoVHintReport`.
import type { ReportAccess } from "@/components/report-access-panel";
import type { JoinStayInputs, VHintListRow, VHintSettings } from "@/components/vhint/types";
import { findCandidate, findJob } from "@/lib/demo-sim/actions";
import { managersOf } from "@/lib/demo-sim/evaluation";
import { draftOutcomes, setupOf, visibleJobs } from "@/lib/demo-sim/hiring";
import { buildReport, PHRASE } from "@/lib/demo-sim/hiring-report";
import { JOB_LEVELS, LEVEL_DEFINITIONS, suggestLevel } from "@/lib/demo-sim/level";
import type { AgreedResultFields, AnalysisSettings, EmploymentCheck } from "@/lib/demo-sim/seed-hiring";
import { getState, newId, update } from "@/lib/demo-sim/store";
import { GRADES, type Application, type DemoState, type Grade } from "@/lib/demo-sim/types";
import { findStaff, holds, type StaffMember } from "@/lib/demo-sim/workspace";
import { toAnalysis } from "@/lib/demo-sim/analysis";
import type { ReportStateOut as ReportState, VHintReport, VHintReportOut } from "@/lib/vhint-report-v14";
import { refuse, reply, route } from "../router";
import { signedIn } from "../session";
import { requireSession } from "./auth";
import { CREDITS_WAITING, WRITING_FAILED } from "./candidate-misc";
import { readRuntime, sharingOf } from "./candidate-assessment";
import { demoRetention } from "./retention-period";
import { conversationNotes } from "../proctoring";
import { mayOn } from "./jobs-shared";
import "./assessment-transcript";

const V = "/api/v2/vhint";
const NOT_READY = "The V-HINT Analysis is not ready yet.";
const NO_PERMISSION = "You do not have permission to do this.";
const JOB_GRADES = ["Entry Level", "Junior", "Managerial", "Leadership", "CXO"];
const WORK_MODES = ["Work from office", "Work from home", "Hybrid"];
const DECISIONS = ["Shortlist", "Hold", "Not shortlisted"];
const VERDICTS = ["Accurate", "Partly accurate", "Not accurate"];
const SECTIONS = ["overall", "A", "B", "C", "D", "join_stay"];
const EMPHASIS: Record<string, Record<string, string>> = {
  "Entry Level": { A: "Highest", B: "Moderate", C: "Lower", D: "Moderate" },
  Junior: { A: "Highest", B: "Highest", C: "Lower", D: "Moderate" },
  Managerial: { A: "Moderate", B: "Highest", C: "Moderate", D: "Highest" },
  Leadership: { A: "Lower", B: "Moderate", C: "Highest", D: "Highest" },
  CXO: { A: "Lower", B: "Moderate", C: "Highest", D: "Highest" },
};
const DRIVERS = [
  ["growth", "Growth"],
  ["scope", "Scope"],
  ["pay_path", "Pay path"],
  ["manager_style", "Manager style"],
  ["learning", "Learning"],
  ["location_flexibility", "Location or flexibility"],
] as const;
const REQUIRED: [keyof JoinStayInputs, string][] = [
  ["stay_horizon_years", "how many years you want the person to stay"],
  ["needed_by_date", "the date you need the person in the seat"],
  ["max_notice_days", "the longest notice period you can accept"],
  ["notice_buyout_allowed", "whether you will buy out a notice period"],
  ["decision_days_after_final_round", "how quickly you can decide after the final round"],
];
const JOIN_STAY_KEYS = new Set<string>([...REQUIRED.map(([key]) => key), "notice_buyout_limit_inr", "role_offer", "past_leavers_note", "retention_note"]);

/** What the demo keeps beside the sample data's own fields. */
type Settings = AnalysisSettings & { sources?: string[]; kpiFile?: boolean };
type Kept = Application["assessment"] & { employerRequest?: "Pending" | "Accepted" | "Declined" };

const now = () => new Date().toISOString();
const words = (text: string) => text.trim().split(/\s+/).filter(Boolean).length;
const listed = (items: string[]) => (items.length === 1 ? items[0] : `${items.slice(0, -1).join(", ")} and ${items.at(-1)}`);

/** The company person signed in, or the refusal the server gives anyone else. */
function staff(state: DemoState): StaffMember {
  requireSession();
  const member = findStaff(state, signedIn()?.personaId ?? null);
  if (!member) throw refuse(403, "Org-portal session required");
  return member;
}

function need(state: DemoState, member: StaffMember, capability: string, id: string): void {
  if (!mayOn(state, member, id, capability)) throw refuse(403, NO_PERMISSION);
}

function jobOf(state: DemoState, member: StaffMember, jobId: string) {
  const job = visibleJobs(state, member).find((item) => item.id === jobId);
  if (!job) throw refuse(404, "Job not found");
  return job;
}

/** An application with a written analysis on a job this person may see. */
function analysed(state: DemoState, member: StaffMember, linkId: string): Application {
  const application = state.applications.find((item) => item.id === linkId);
  if (!application?.assessment.report || !visibleJobs(state, member).some((job) => job.id === application.jobId)) {
    throw refuse(404, NOT_READY);
  }
  return shared(application);
}

/** The application, or the 403 while its report is not shared. */
function shared(application: Application): Application {
  const { read } = sharingOf(application);
  if (read) throw refuse(403, read);
  return application;
}

/** Who may set how candidates are judged: the holder of the permission, or an
 * administrator while the job has no Hiring Manager (`api/vhint.py` `_stands_in`). */
const mayEditSettings = (state: DemoState, member: StaffMember, jobId: string) =>
  mayOn(state, member, jobId, "edit_job_philosophy") || (mayOn(state, member, jobId, "complete_evaluation_inputs") && managersOf(state, jobId).length === 0);

// ── Settings (spec sections 5 to 9, V-55) ───────────────────────────────────

function settingsOut(state: DemoState, member: StaffMember, jobId: string): VHintSettings & { locked_at: null } {
  const job = jobOf(state, member, jobId);
  const a = setupOf(state, jobId).analysis as Settings;
  const canEdit = mayEditSettings(state, member, jobId);
  const amount = (value: string) => (value.trim() === "" ? null : Number(value));
  return {
    job_title: job.title,
    job_grade: a.grade || null,
    emphasis: EMPHASIS[a.grade] ?? null,
    outcomes: a.outcomes
      .map((text, index) => ({ id: `o${index + 1}`, text, ...(a.results?.[index] ?? {}), source: a.sources?.[index] ?? "edited" }))
      .filter((item) => item.text.trim()),
    // Pay is shown only to people who may set it.
    pay_min_inr: canEdit ? amount(a.payMin) : null,
    pay_max_inr: canEdit ? amount(a.payMax) : null,
    joining_window_days: amount(a.joiningDays),
    work_mode: a.workMode || null,
    work_location: a.location || null,
    join_stay: canEdit ? a.joinStay : { ...a.joinStay, notice_buyout_limit_inr: null },
    kpi_file_attached: Boolean(a.kpiFile),
    lock_status: a.locked ? "Locked" : "Not locked",
    locked_at: null,
    can_edit: canEdit,
    results_confirmed: confirmedOf(a),
    grades_agreed: agreedOf(a),
    level_definitions: JOB_LEVELS.map((level) => ({ level, definition: LEVEL_DEFINITIONS[level] })),
    grade_meanings: GRADE_MEANINGS.map(([grade, meaning]) => ({ grade, meaning })),
    result_types: [...RESULT_TYPES],
    importance_choices: [...IMPORTANCE],
  };
}

// Build document sections 3 and 7 (`job_settings.py`): five agreed results the
// company confirms before publishing, and the meaning of the grades the team
// agrees before the lock. A seeded locked job reads as both.
const GRADE_MEANINGS: [string, string][] = [
  ["Very High", "Has done this alone, at this size, with a clear result"],
  ["High", "Has done this with a clear result, with some support or at a smaller size"],
  ["Medium", "Has done part of it, or gave a sound plan without having done it"],
  ["Low", "Asked clearly, with specific follow-ups, and still little or no proof"],
  ["Not enough information", "Not asked, no specific follow-up, or a system problem. This is not a negative finding"],
];
const RESULT_TYPES = ["Number", "Amount", "Time", "Quality level", "Date"];
const IMPORTANCE = ["High", "Medium", "Low"];
const RESULT_FIELDS: [keyof AgreedResultFields, string][] = [
  ["definition", "definition"], ["how_checked", "how it is checked"], ["result_type", "result type"], ["target", "target"], ["importance", "importance"],
];
const confirmedOf = (a: Settings) => a.resultsConfirmed ?? a.locked;
const agreedOf = (a: Settings) => a.gradesAgreed ?? a.locked;

/** What stops these results being confirmed, in words; empty when five complete results are there. */
function incompleteResults(a: Settings): string[] {
  const measures = a.outcomes.filter((text) => text.trim());
  if (measures.length !== 5) return [`exactly 5 agreed results (there are ${measures.length})`];
  return measures.flatMap((text, index) => {
    const missing = RESULT_FIELDS.filter(([key]) => !a.results?.[index]?.[key]?.trim()).map(([, words]) => words);
    return missing.length ? [`the ${missing.join(", ")} of "${text}"`] : [];
  });
}

/** Edit one job's settings, as the server's writer does. */
function editSettings(jobId: string, change: (settings: Settings, draft: DemoState, member: StaffMember) => void): VHintSettings {
  let out: VHintSettings | null = null;
  update((draft) => {
    const member = staff(draft);
    if (!mayEditSettings(draft, member, jobId)) throw refuse(403, NO_PERMISSION);
    jobOf(draft, member, jobId);
    const setup = draft.hiring.setups[jobId];
    if (!setup) throw refuse(404, "Job not found");
    change(setup.analysis as Settings, draft, member);
    out = settingsOut(draft, member, jobId);
  });
  return out!;
}

function missingForLock(a: Settings): string[] {
  const offers = a.joinStay.role_offer ?? {};
  return [
    ...(a.payMin.trim() && a.payMax.trim() ? [] : ["the pay range"]),
    ...REQUIRED.filter(([key]) => a.joinStay[key] === undefined || a.joinStay[key] === null).map(([, phrase]) => phrase),
    ...DRIVERS.filter(([key]) => !["Offered", "Partly", "Not offered"].includes(offers[key]?.level ?? "")).map(([, label]) => `what the role offers for ${label.toLowerCase()}`),
  ];
}

/** Validate a partial Join and Stay patch and merge it, as `join_stay.merge_inputs` does. */
function mergeJoinStay(current: JoinStayInputs, patch: unknown): JoinStayInputs {
  if (!patch || typeof patch !== "object") throw refuse(422, "Join and Stay answers must be an object.");
  const out: Record<string, unknown> = Object.fromEntries(Object.entries(current).filter(([, value]) => value !== null && value !== undefined));
  for (const [key, value] of Object.entries(patch as Record<string, unknown>)) {
    if (!JOIN_STAY_KEYS.has(key)) throw refuse(422, `Unknown Join and Stay field: ${key}.`);
    if (value === null || value === undefined || (typeof value === "string" && !value.trim())) {
      delete out[key];
      continue;
    }
    const whole = (low: number, high: number, sentence: string) => {
      if (!Number.isInteger(value) || (value as number) < low || (value as number) > high) throw refuse(422, sentence);
      return value;
    };
    if (key === "stay_horizon_years") out[key] = whole(1, 40, "Choose a number of years from 1 to 40.");
    else if (key === "max_notice_days") out[key] = whole(0, 365, "The longest notice period is 0 to 365 days.");
    else if (key === "decision_days_after_final_round") out[key] = whole(0, 90, "Days to decide after the final round is 0 to 90.");
    else if (key === "notice_buyout_limit_inr") out[key] = whole(0, Number.MAX_SAFE_INTEGER, "The buy-out limit is a whole amount in rupees, 0 or more.");
    else if (key === "needed_by_date") {
      if (typeof value !== "string" || !/^\d{4}-\d{2}-\d{2}$/.test(value)) throw refuse(422, "Give the date you need the person as YYYY-MM-DD.");
      out[key] = value;
    } else if (key === "notice_buyout_allowed") {
      if (typeof value !== "boolean") throw refuse(422, "Say yes or no: will you buy out a notice period?");
      out[key] = value;
    } else if (key === "role_offer") {
      const merged = { ...((out.role_offer as JoinStayInputs["role_offer"]) ?? {}) };
      for (const [driver, entry] of Object.entries(value as Record<string, { level?: string; example?: string | null }>)) {
        if (!DRIVERS.some(([name]) => name === driver)) throw refuse(422, `Unknown Join and Stay field: ${driver}.`);
        if (!entry?.level) delete merged[driver];
        else merged[driver] = { level: entry.level, example: entry.example?.trim() || null };
      }
      out[key] = merged;
    } else {
      if (typeof value !== "string" || words(value) > 60 || value.includes("\u2014")) {
        throw refuse(422, `${key === "past_leavers_note" ? "The note on people who left" : "The note on what keeps people"} is up to 60 words, without a long dash.`);
      }
      out[key] = value.trim();
    }
  }
  if (out.notice_buyout_allowed === false) delete out.notice_buyout_limit_inr;
  return out as JoinStayInputs;
}

interface SettingsIn {
  job_grade?: string | null;
  outcomes?: ({ text?: string; source?: string } & AgreedResultFields)[] | null;
  results_confirmed?: boolean;
  grades_agreed?: boolean;
  pay_min_inr?: number | null;
  pay_max_inr?: number | null;
  joining_window_days?: number | null;
  work_mode?: string | null;
  work_location?: string | null;
  join_stay?: Record<string, unknown> | null;
  reason?: string | null;
}

function saveSettings(a: Settings, body: SettingsIn): void {
  if (body.job_grade && !JOB_GRADES.includes(body.job_grade)) throw refuse(422, "Choose a job level: Entry Level, Junior, Managerial, Leadership or CXO.");
  if (body.work_mode && !WORK_MODES.includes(body.work_mode)) throw refuse(422, "Choose a work mode: Work from office, Work from home or Hybrid.");
  for (const key of ["pay_min_inr", "pay_max_inr", "joining_window_days"] as const) {
    if (typeof body[key] === "number" && (body[key] as number) < 0) throw refuse(422, "Amounts and days cannot be negative.");
  }
  const text = (value: number | null | undefined, kept: string) => (value === undefined ? kept : value === null ? "" : String(value));
  const payMin = text(body.pay_min_inr, a.payMin);
  const payMax = text(body.pay_max_inr, a.payMax);
  if (payMin && payMax && Number(payMin) > Number(payMax)) throw refuse(422, "The lower end of the pay range is above the upper end.");

  let outcomes = a.outcomes.filter((item) => item.trim());
  let sources = a.sources ?? [];
  if (body.outcomes) {
    if (body.outcomes.length > 5) throw refuse(422, "A job has exactly 5 performance outcomes.");
    outcomes = body.outcomes.map((item) => {
      const value = (item.text ?? "").trim();
      if (!value) throw refuse(422, "Each performance outcome needs a short description.");
      if (words(value) > 30) throw refuse(422, "Keep each performance outcome to 30 words or fewer.");
      if (value.includes("\u2014")) throw refuse(422, "Remove the long dash from the outcome.");
      return value;
    });
    sources = body.outcomes.map((item) => item.source ?? "edited");
    a.results = body.outcomes.map((item) => {
      const fields: AgreedResultFields = {};
      for (const [key] of RESULT_FIELDS) {
        const value = String(item[key] ?? "").trim();
        if (!value) continue;
        if (key === "result_type" && !RESULT_TYPES.includes(value)) throw refuse(422, `Choose a result type: ${RESULT_TYPES.join(", ")}.`);
        if (key === "importance" && !IMPORTANCE.includes(value)) throw refuse(422, "Choose an importance: High, Medium or Low.");
        if (value.includes("\u2014")) throw refuse(422, "Remove the long dash from the agreed result.");
        if (words(value) > (key === "target" ? 20 : 40)) throw refuse(422, `Keep the ${RESULT_FIELDS.find(([name]) => name === key)![1]} to ${key === "target" ? 20 : 40} words or fewer.`);
        fields[key] = value;
      }
      return fields;
    });
  }
  const grade = body.job_grade === undefined ? a.grade : body.job_grade ?? "";
  const joinStay = body.join_stay ? mergeJoinStay(a.joinStay, body.join_stay) : a.joinStay;
  const lockedChanged =
    grade !== a.grade ||
    JSON.stringify(outcomes) !== JSON.stringify(a.outcomes.filter((item) => item.trim())) ||
    JSON.stringify(joinStay) !== JSON.stringify(a.joinStay);
  if (a.locked && lockedChanged) {
    const reason = (body.reason ?? "").trim();
    if (!reason) throw refuse(422, "The settings are locked. A change needs a reason, and it starts a new version.");
    if (words(reason) > 60 || reason.includes("\u2014")) throw refuse(422, "Keep the reason to 60 words, without a long dash.");
    if (!grade || outcomes.length !== 5) throw refuse(422, "Locked settings keep a job level and exactly 5 performance outcomes.");
  }
  a.grade = grade;
  a.outcomes = Array.from({ length: 5 }, (_, index) => outcomes[index] ?? "");
  a.sources = sources;
  a.payMin = payMin;
  a.payMax = payMax;
  a.joiningDays = text(body.joining_window_days, a.joiningDays);
  if (body.work_mode !== undefined) a.workMode = body.work_mode ?? "";
  if (body.work_location !== undefined) a.location = (body.work_location ?? "").trim();
  a.joinStay = joinStay;
  if (body.results_confirmed === true) {
    const missing = incompleteResults(a);
    if (missing.length) throw refuse(422, `Before confirming, give ${missing.join("; ")}. The company sets each target.`);
    a.resultsConfirmed = true;
  } else if (body.results_confirmed === false) {
    if (a.locked) throw refuse(409, "The settings are already locked.");
    a.resultsConfirmed = false;
  }
  if (body.grades_agreed !== undefined) {
    if (a.locked) throw refuse(409, "The settings are already locked.");
    a.gradesAgreed = body.grades_agreed;
  }
}

route("GET", `${V}/jobs/:id/settings`, ({ params }) => {
  const state = getState();
  const member = staff(state);
  need(state, member, "view_company_jobs", params.id);
  return settingsOut(state, member, params.id);
});

route("PUT", `${V}/jobs/:id/settings`, ({ params, body }) => editSettings(params.id, (a) => saveSettings(a, (body ?? {}) as SettingsIn)));

route("POST", `${V}/jobs/:id/settings/lock`, ({ params }) =>
  editSettings(params.id, (a, draft, member) => {
    if (!a.grade || a.outcomes.filter((item) => item.trim()).length !== 5) {
      throw refuse(409, "Set the job level and exactly 5 performance outcomes before locking.");
    }
    if (a.locked) throw refuse(409, "The settings are already locked.");
    if (!confirmedOf(a)) throw refuse(409, "Confirm the 5 agreed results before locking.");
    if (!agreedOf(a)) throw refuse(409, "Agree the meaning of the grades before locking.");
    const missing = missingForLock(a);
    if (missing.length) throw refuse(409, `Answer the Join and Stay questions before locking: ${listed(missing)}.`);
    a.locked = true;
    a.lockedBy = member.name;
    a.onBehalf = managersOf(draft, params.id).length === 0;
    // The lock deletes the KPI or KRA file (spec section 6, step 4).
    a.kpiFile = false;
  }),
);

/** The level the title, duties and reporting line suggest while a job is created, by the server's fixed rules. */
route("POST", `${V}/level-suggestion`, ({ body }) => {
  requireSession();
  if (!holds(staff(getState()), "create_job")) throw refuse(403, NO_PERMISSION);
  const given = (body ?? {}) as { title?: string; duties?: string; reporting_to?: string };
  const level = suggestLevel(String(given.title ?? "").slice(0, 255), String(given.duties ?? "").slice(0, 6000), String(given.reporting_to ?? "").slice(0, 255));
  return { suggested_level: level, definition: level ? LEVEL_DEFINITIONS[level] : null };
});

/** Outcomes written for an unlocked job with a level, as the suggestion task writes them. */
function suggestOutcomes(params: Record<string, string>, source: "ai" | "kpi") {
  editSettings(params.id, (a, draft) => {
    if (!a.grade) throw refuse(409, "Save the job level first.");
    if (a.locked) throw refuse(409, "The settings are already locked.");
    const job = findJob(draft, params.id);
    if (job) a.outcomes = draftOutcomes(job);
    a.sources = a.outcomes.map(() => source);
    if (source === "kpi") a.kpiFile = true;
  });
  return reply(202, { task_id: newId("task") });
}

route("POST", `${V}/jobs/:id/settings/suggest-outcomes`, ({ params }) => suggestOutcomes(params, "ai"));
route("POST", `${V}/jobs/:id/settings/kpi-file`, ({ params }) => suggestOutcomes(params, "kpi"));

/** What the role offers for each driver, suggested from the JD for the manager to edit. */
const OFFER_SUGGESTIONS: Record<string, { level: string; example: string | null }> = {
  growth: { level: "Partly", example: "A path to a larger role as the team grows." },
  scope: { level: "Offered", example: "Owns the work named in the JD from start to finish." },
  pay_path: { level: "Partly", example: null },
  manager_style: { level: "Offered", example: "A weekly conversation and written decisions." },
  learning: { level: "Offered", example: "A yearly learning budget." },
  location_flexibility: { level: "Partly", example: "Office days are agreed in the team." },
};

route("POST", `${V}/jobs/:id/settings/suggest-join-stay`, ({ params }) => {
  editSettings(params.id, (a) => {
    if (a.locked) throw refuse(409, "The settings are already locked.");
    a.joinStay = { ...a.joinStay, role_offer: { ...OFFER_SUGGESTIONS, ...(a.joinStay.role_offer ?? {}) } };
  });
  return reply(202, { task_id: newId("task") });
});

// ── The candidate list and the report (spec sections 3, 10, 11) ─────────────

route("GET", `${V}/jobs/:id/analyses`, ({ params }): VHintListRow[] => {
  const state = getState();
  const member = staff(state);
  need(state, member, "view_candidate_reports", params.id);
  const job = jobOf(state, member, params.id);
  return state.applications
    .filter((item) => item.jobId === job.id && item.assessment.report && !sharingOf(item).read)
    .map((item) => {
      const { report } = item.assessment;
      const grades = report!.parameters;
      return {
        rank: GRADES.indexOf(report!.overall),
        row: {
          link_id: item.id,
          candidate_name: findCandidate(state, item.candidateId)?.profile.name ?? null,
          status: "Available" as const,
          detail: null,
          phrase: PHRASE[report!.overall],
          grades: {
            A: grades["Job-based requirements"].grade ?? "Not assessed",
            B: grades["Functional alignment"].grade ?? "Not assessed",
            C: grades["Business match"].grade ?? "Not assessed",
            D: grades["Performance outcomes"].grade ?? "Not assessed",
          },
          decision: state.hiring.decisions[item.id]?.choice ?? null,
        },
      };
    })
    .sort((a, b) => a.rank - b.rank || (a.row.candidate_name ?? "").localeCompare(b.row.candidate_name ?? ""))
    .map(({ row }) => row);
});

type Shown = true | string | { [key: string]: Shown };
const GRADED: Shown = { key: true, label: true, grade: true };
/** `without_detail` of services/vhint/reading.py: true is shown, a sentence stands in place of the value, and a key that is not here is emptied. */
const WITHOUT_DETAIL: { [key: string]: Shown } = {
  report_version: true,
  earlier_format: true,
  header: true,
  candidate: true,
  job: true,
  scale: true,
  summary: true,
  parts: {
    key: true, label: true, purpose: true, grade: true, groups: GRADED, remark: true,
    items: { key: true, name: true, kind: true, group: true, grade: true, proof: true, reason: true, reached: true },
    resume_claims: true,
  },
  join_stay: { note: true, join: { label: true, grade: true, remark: true, survey: true }, stay: { label: true, grade: true, remark: true, survey: true } },
  expects_offers: true,
  first_90_days: true,
  background: true,
  conversation_notes: { note: true, facts: true, remark: true, identity: true },
  clarity: true,
  questions_answers: { note: "The questions and answers are part of the detailed analysis, which your access does not include." },
};

function only(value: unknown, shown?: Shown): unknown {
  if (shown === true) return value;
  if (typeof shown === "string") return shown;
  if (Array.isArray(value)) return shown ? value.map((part) => only(part, shown)) : [];
  if (value && typeof value === "object") return Object.fromEntries(Object.entries(value).map(([key, part]) => [key, only(part, shown?.[key])]));
  return typeof value === "string" ? "" : null;
}

/** For somebody who may read the report and not the detailed analysis (`without_detail`). */
const withoutDetail = (report: VHintReport): VHintReport => only(report, WITHOUT_DETAIL) as VHintReport;

function reportFor(state: DemoState, member: StaffMember, application: Application): VHintReport {
  const built = buildReport(state, application);
  if (!built) throw refuse(404, NOT_READY);
  const analysis = toAnalysis(built, setupOf(state, application.jobId).analysis.joinStay.stay_horizon_years ?? 3);
  const report = mayOn(state, member, application.id, "view_bgv_findings")
    ? analysis
    : { ...analysis, background: { status: "Verification findings are not included in this copy.", employers: [], remark: "", note: "" } };
  return mayOn(state, member, application.id, "view_detailed_analysis") ? report : withoutDetail(report);
}

/** The report, the recorded decision and whether this person may record one. */
function responseFor(state: DemoState, member: StaffMember, application: Application): VHintReportOut {
  const decision = state.hiring.decisions[application.id];
  return {
    ...reportFor(state, member, application),
    job_id: application.jobId,
    decision: decision ? { choice: decision.choice, reason: decision.reason || null, at: decision.at } : null,
    can_decide: mayOn(state, member, application.id, "submit_hiring_recommendation"),
  };
}

/**
 * The V-HINT Analysis as the person signed in may read it; null when there is
 * none they may read. The id is the link id, which in the demo is the
 * application id.
 */
export function demoVHintReport(linkId: string, state: DemoState = getState()): VHintReport | null {
  const member = findStaff(state, signedIn()?.personaId ?? null);
  const application = state.applications.find((item) => item.id === linkId);
  if (!member || !application?.assessment.report || !mayOn(state, member, linkId, "view_candidate_reports")) return null;
  if (!visibleJobs(state, member).some((job) => job.id === application.jobId)) return null;
  return reportFor(state, member, application);
}

/** The Conversation notes on their own (`GET /proctoring/links/{id}/report`). */
route("GET", "/api/v2/proctoring/links/:id/report", ({ params }) => {
  const state = getState();
  const member = staff(state);
  need(state, member, "view_candidate_reports", params.id);
  const application = state.applications.find((item) => item.id === params.id);
  // Ready once the assessment is complete. A seeded one kept no session events: nothing was noted.
  if (!application || application.assessment.status !== "complete") {
    throw refuse(404, "The conversation notes are not ready");
  }
  const runtime = readRuntime(application);
  const at = runtime.interview?.startedAt ?? new Date().toISOString();
  return {
    candidate: findCandidate(state, application.candidateId)?.profile.name ?? "Candidate",
    assessment: `Tatva Assessment for ${findJob(state, application.jobId)?.title ?? "this role"}`,
    date_line: new Intl.DateTimeFormat("en-GB", { day: "numeric", month: "long", year: "numeric", timeZone: "Asia/Kolkata" }).format(new Date(at)),
    outcome: "Conversation completed.",
    ...conversationNotes(runtime.events ?? []),
    generated_at: runtime.interview?.finishedAt ?? at,
  };
});

route("GET", `${V}/links/:id`, ({ params }) => {
  const state = getState();
  const member = staff(state);
  need(state, member, "view_candidate_reports", params.id);
  return responseFor(state, member, analysed(state, member, params.id));
});

/**
 * The writer's milestones for `assessment_report`, in the order
 * `backend/app/services/activity/workflows.py` declares them, with the plain
 * sentences of `phrasing.py` (the demo has no facts for the detailed ones).
 */
export const WRITING_MILESTONES: [kind: string, text: string][] = [
  ["TASK_STARTED", "Opening this candidate's graded assessment to write the V-HINT Analysis."],
  ["DOCUMENT_PARSED", "Reading the answers this candidate gave during the assessment."],
  ["REQUIREMENTS_IDENTIFIED", "Listing every requirement, area and agreed result this job is graded on."],
  ["SKILLS_COMPARED", "Grading each requirement from the candidate's own answers, with its proof."],
  ["GAPS_IDENTIFIED", "Combining the grades by this job's rules and writing the summary page."],
  ["RECOMMENDATIONS_GENERATED", "Checking that every requirement has a grade and its reason before the report is released."],
  ["RESULTS_RECORDED", "Filing the V-HINT Analysis against this application."],
];
export const MILESTONE_MS = 6000;
// shortcut: held in memory, so a reload starts the writing again; move it to the store if a visit must resume.
const writingSince = new Map<string, number>();

/**
 * The block the real worker publishes, reached one milestone per MILESTONE_MS
 * since this report was first asked about. The seeded report being written
 * never opens, so it holds at the last milestone and never says it is done.
 */
function writingActivity(applicationId: string): NonNullable<ReportState["activity"]> {
  const since = writingSince.get(applicationId) ?? writingSince.set(applicationId, Date.now()).get(applicationId)!;
  const reached = Math.min(Math.floor((Date.now() - since) / MILESTONE_MS), WRITING_MILESTONES.length - 1);
  const operation_id = `vhint-activity:${applicationId}:demo`;
  const log = WRITING_MILESTONES.slice(0, reached + 1).map(([kind, text], index) => ({
    operation_id, task: "assessment_report", kind, sequence: index + 1, text, detail: "", source: "event", terminal: false,
  }));
  return { operation_id, task: "assessment_report", label: "Writing the V-HINT Analysis", state: "running", line: log.at(-1)!, log, dropped_after_terminal: 0 };
}

/** Where one report stands for this reader (`reading.state`). */
function standing(state: DemoState, id: string): ReportState {
  const member = staff(state);
  need(state, member, "view_candidate_reports", id);
  const { assessment } = shared(employerApplication(state, member, id));
  if (assessment.report) return { state: "ready", message: "The V-HINT Analysis is ready.", waiting_for: [] };
  if (assessment.unwritten === "failed") return { state: "failed", message: WRITING_FAILED, waiting_for: [] };
  if (assessment.unwritten === "credits") return { state: "waiting_for_credits", message: CREDITS_WAITING, waiting_for: [] };
  if (assessment.status === "complete") {
    // As on the server: no writing run has started while the session's record is still to come.
    if (assessment.unwritten === "session") {
      return { state: "being_written", message: "The V-HINT Analysis is being written. The record of the assessment session is added first.", waiting_for: [] };
    }
    return { state: "being_written", message: "The V-HINT Analysis is being written.", waiting_for: [], activity: writingActivity(id) };
  }
  return {
    state: "waiting",
    message: "There is no V-HINT Analysis yet.",
    waiting_for: [assessment.status === "in progress" ? "The candidate has not finished the assessment." : "The candidate has not started the assessment."],
  };
}

route("GET", `${V}/links/:id/state`, ({ params }): ReportState => standing(getState(), params.id));

/** Try again on a failed report: it is written again, so it reads as being written. As on the server, a report that has not failed is left as it is. */
route("POST", `${V}/links/:id/retry`, ({ params }): ReportState => {
  update((draft) => {
    const member = staff(draft);
    need(draft, member, "view_candidate_reports", params.id);
    const { assessment } = shared(employerApplication(draft, member, params.id));
    if (assessment.unwritten === "failed") assessment.unwritten = "writing";
  });
  return standing(getState(), params.id);
});

route("POST", `${V}/links/:id/manager-decision`, ({ params, body }) => {
  const { decision, reason } = (body ?? {}) as { decision?: string; reason?: string | null };
  let out: VHintReportOut | null = null;
  update((draft) => {
    const member = staff(draft);
    need(draft, member, "submit_hiring_recommendation", params.id);
    const application = analysed(draft, member, params.id);
    if (!decision || !DECISIONS.includes(decision)) throw refuse(422, "Choose Shortlist, Hold or Not shortlisted.");
    const given = (reason ?? "").trim();
    if (!given && decision === "Not shortlisted") throw refuse(422, "Give a short reason for Not shortlisted.");
    if (given && (words(given) > 25 || given.includes("\u2014"))) throw refuse(422, "Keep the reason to 25 words, without a long dash.");
    draft.hiring.decisions[application.id] = { choice: decision, reason: given, by: member.name, at: now() };
    out = responseFor(draft, member, application);
  });
  return out;
});

route("POST", `${V}/links/:id/feedback`, ({ params, body }) => {
  const state = getState();
  const member = staff(state);
  need(state, member, "give_ai_feedback", params.id);
  analysed(state, member, params.id);
  const { verdict, section, note } = (body ?? {}) as { verdict?: string; section?: string | null; note?: string | null };
  if (!verdict || !VERDICTS.includes(verdict)) throw refuse(422, "Choose Accurate, Partly accurate or Not accurate.");
  if (section && !SECTIONS.includes(section)) throw refuse(422, "Choose a part of the analysis from the list.");
  if (note && note.length > 2000) throw refuse(422, "Keep the note to 2000 characters.");
  // It goes to the Vivekium team and never changes the analysis.
  return reply(201, { message: "Thank you. Your feedback was sent to the Vivekium team." });
});

// ── Access and background verification (V-12, V-13, V-21) ──────────────────

const UNDERTAKING = "I will delete my copy when the job closes, and will not use it for another job or purpose.";

function employerStatus(check: EmploymentCheck): string {
  const verdict = check.decision?.verified;
  if (verdict === true) return "Employer confirmed";
  if (verdict === false) return "Differs";
  return check.answeredAt ? "Response received" : "Awaiting response";
}

function bgvSection(state: DemoState, member: StaffMember, application: Application): ReportAccess["bgv"] & Record<string, unknown> {
  const checks = state.hiring.checks.filter((check) => check.candidateId === application.candidateId && check.sentAt);
  const experienced = Boolean(findCandidate(state, application.candidateId)?.profile.experience.length);
  if (!checks.length) {
    return { state: experienced ? "Not started" : "No previous employer", day0: null, window_ends: null, summary_at: null, employers: [] };
  }
  const day0 = checks.map((check) => check.sentAt).sort()[0];
  const employers = checks.map((check) => ({
    verification_id: check.id,
    name: check.employer,
    asked: ["Experience", "Pay"],
    requests_sent: [check.sentAt],
    status: employerStatus(check),
    responded_at: check.answeredAt,
    late: false,
    confirmed: check.answeredAt
      ? {
          experience: check.answers.period && check.answers.title ? "Confirmed" : "Not confirmed",
          pay: check.answers.pay ? "Confirmed" : "Not confirmed",
        }
      : null,
  }));
  return {
    state: checks.every((check) => check.answeredAt) ? "Complete" : "In progress",
    day0,
    window_ends: new Date(new Date(day0).getTime() + 15 * 86_400_000).toISOString(),
    summary_at: null,
    // The findings are their own permission; the state alone is `view_bgv`.
    employers: mayOn(state, member, application.id, "view_bgv_findings") ? employers : [],
  };
}

function accessOut(state: DemoState, member: StaffMember, application: Application): ReportAccess {
  const { assessment } = application;
  const withdrawn = readRuntime(application).downloadWithdrawn;
  const choice = assessment.consentedAt ? (withdrawn ? "Withdrawn" : assessment.reportDownload ? "Consented" : "Did not consent") : null;
  const request = (assessment as Kept).employerRequest ?? null;
  const shared = sharingOf(application);
  const granted = shared.download === null;
  return {
    consent: { status: choice, at: assessment.consentedAt, employer_request: { sent: request !== null, status: request } } as ReportAccess["consent"],
    access: {
      viewable: shared.read === null,
      download_open: granted,
      message: shared.download,
      download_opens: granted ? assessment.consentedAt : null,
      download_closes: null,
      removal_at: null,
      copy_flag: null,
      can_request: choice !== null && !granted && request === null,
      undertaking: UNDERTAKING,
    } as ReportAccess["access"],
    bgv: mayOn(state, member, application.id, "view_bgv") ? bgvSection(state, member, application) : null,
    retention: demoRetention(state, application),
  };
}

/** The access panel and BGV section the report page shows the person signed in. */
export function demoReportAccess(linkId: string, state: DemoState = getState()): ReportAccess | null {
  const member = findStaff(state, signedIn()?.personaId ?? null);
  const application = state.applications.find((item) => item.id === linkId);
  if (!member || !application || !visibleJobs(state, member).some((job) => job.id === application.jobId)) return null;
  return accessOut(state, member, application);
}

function employerApplication(state: DemoState, member: StaffMember, linkId: string): Application {
  const application = state.applications.find((item) => item.id === linkId);
  if (!application || !visibleJobs(state, member).some((job) => job.id === application.jobId)) throw refuse(404, "Application not found");
  return application;
}

route("GET", "/api/v2/report-access/links/:id", ({ params }) => {
  const state = getState();
  const member = staff(state);
  need(state, member, "view_candidate_reports", params.id);
  return accessOut(state, member, employerApplication(state, member, params.id));
});

route("POST", "/api/v2/report-access/links/:id/request", ({ params, body }) => {
  let out: ReportAccess | null = null;
  update((draft) => {
    const member = staff(draft);
    need(draft, member, "download_reports", params.id);
    const application = employerApplication(draft, member, params.id);
    if ((body as { undertaking?: boolean } | null)?.undertaking !== true) throw refuse(422, "Tick the undertaking before sending the request.");
    if (!accessOut(draft, member, application).access.can_request) throw refuse(409, "A request has already been sent, or none is needed.");
    (application.assessment as Kept).employerRequest = "Pending";
    out = accessOut(draft, member, application);
  });
  return out;
});
