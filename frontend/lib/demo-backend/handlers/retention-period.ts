// How long the company may keep the records (owner, 2026-12-29), as
// `backend/app/services/retention_period.py` answers it: the candidate's
// question on the Privacy Consent page and before the assessment, the label
// under the V-HINT status and the Consent box of the candidate's page.
// The demo leaves out one server rule: a selected candidate waiting to join.
// A close that can still be removed shows nothing, as on the server.
import { findCompany, findJob } from "@/lib/demo-sim/actions";
import { setupOf } from "@/lib/demo-sim/hiring";
import type { Application, Assessment, DemoState } from "@/lib/demo-sim/types";
import type { ReportAccess } from "@/components/report-access-panel";
import type { RetentionPeriodValue, RetentionPeriods } from "@/lib/types";
import { getState } from "@/lib/demo-sim/store";
import { refuse, route } from "../router";
import { change, me, mine, myApplication, now, pipelineStatus } from "./candidate-common";
import { validityOf } from "./jobs-shared";

const RECORDS = ["V-HINT report", "interview answers", "background verification"];
const QUESTION =
  "If you do not become an employee of this company, how long may it keep your V-HINT report, interview answers and background verification?";
const NOTE = "The period starts on the day the job closes.";
const PERIODS: Record<RetentionPeriodValue, [string, number]> = {
  none: ["Do not keep", 0],
  "3_months": ["3 months", 3],
  "6_months": ["6 months", 6],
};

type Kept = Assessment & { keepPeriods?: { period: RetentionPeriodValue; at: string }[] };
const latest = (application: Application) => (application.assessment as Kept).keepPeriods?.at(-1) ?? null;

function deleteBy(closedAt: string, months: number): string {
  const day = new Date(closedAt);
  const end = new Date(Date.UTC(day.getUTCFullYear(), day.getUTCMonth() + months + 1, 0));
  return new Date(Date.UTC(end.getUTCFullYear(), end.getUTCMonth(), Math.min(day.getUTCDate(), end.getUTCDate())))
    .toISOString()
    .slice(0, 10);
}

const dayWords = (iso: string) =>
  new Date(`${iso}T00:00:00Z`).toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric", timeZone: "UTC" });

function standing(state: DemoState, application: Application) {
  const answer = latest(application);
  // Shown only once the close is final: the demo's remove-close refuses exactly
  // when the 30 days are over (the demo has no purge).
  const setup = setupOf(state, application.jobId);
  const closedAt = setup.closedAt && validityOf(setup).state === "over" ? setup.closedAt : null;
  if (pipelineStatus(state, application) === "joined") return { label: "Employee record", period: null, delete_by: null, answer };
  const started = application.assessment.status !== "invited" && application.assessment.status !== "not invited";
  if (!answer) {
    const notAsked = started || Boolean(closedAt);
    const label = notAsked ? "Not asked" : "Consent pending";
    return { label, period: null, delete_by: notAsked && closedAt ? deleteBy(closedAt, 0) : null, answer };
  }
  if (!closedAt) return { label: "Consent given", period: null, delete_by: null, answer };
  const [words, months] = PERIODS[answer.period];
  const date = deleteBy(closedAt, months);
  return { label: `Delete by ${dayWords(date)}`, period: words, delete_by: date, answer };
}

/** The label under the V-HINT status of the candidates list. */
export const demoConsentLabel = (state: DemoState, application: Application) => standing(state, application).label;

/** The read-only Consent box of the candidate's page. */
export function demoRetention(state: DemoState, application: Application): ReportAccess["retention"] {
  const { label, period, delete_by, answer } = standing(state, application);
  return { label, statement: QUESTION, records: RECORDS, period, consented_at: answer?.at ?? null, delete_by };
}

function periodsOut(state: DemoState): RetentionPeriods {
  return {
    question: QUESTION,
    note: NOTE,
    options: (Object.keys(PERIODS) as RetentionPeriodValue[]).map((value) => ({ value, label: PERIODS[value][0] })),
    applications: mine(state).map((application) => {
      const job = findJob(state, application.jobId);
      return {
        link_id: application.id,
        job_title: job?.title ?? "",
        company_name: findCompany(state, job?.companyId)?.name ?? null,
        period: latest(application)?.period ?? null,
        decided_at: latest(application)?.at ?? null,
      };
    }),
  };
}

route("GET", "/portal/me/retention-periods", () => {
  const state = getState();
  me(state);
  return periodsOut(state);
});

route("PUT", "/portal/me/retention-periods/:id", ({ params, body }) => {
  const period = (body as { period?: string } | null)?.period;
  if (!period || !(period in PERIODS)) throw refuse(422, "Choose Do not keep, 3 months or 6 months.");
  return change((draft) => {
    const kept = myApplication(draft, params.id).assessment as Kept;
    (kept.keepPeriods ??= []).push({ period: period as RetentionPeriodValue, at: now() });
    return periodsOut(draft);
  });
});
