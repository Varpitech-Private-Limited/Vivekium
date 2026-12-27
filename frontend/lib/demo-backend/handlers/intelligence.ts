// Demo backend routes: the Intelligence Dashboard, HR Configuration, expenses,
// a job's requisition, offer outcomes and the company dashboard's stage table.
// The counting lives in lib/demo-sim/intelligence.ts; this file is the API's
// shape, permissions and refusals (backend/app/api/intelligence.py, dashboard.py).
import {
  addConfiguration, addExpense, configuration, context, detail, endConfiguration, endSlot, expenses,
  filterChoices, IntelligenceRefusal, overview, putRequisition, readFilters, recordOffer, recordOutcome, requisition,
  requisitionOptions, voidExpense,
} from "@/lib/demo-sim/intelligence";
import { getState } from "@/lib/demo-sim/store";
import { visibleJobs } from "@/lib/demo-sim/hiring";
import { findStaff, holds } from "@/lib/demo-sim/workspace";
import { refuse, reply, route, type Handler } from "../router";
import { integrityHold, mayOn } from "./jobs-shared";
import { requireSession } from "./auth";
import { PIPELINE_ORDER, STAGE_LABELS } from "./intelligence-dictionary";
import { statusOf } from "./jobs-candidates";

/** The company member signed in, or the refusal a non-workspace account gets. */
function member() {
  const { user } = requireSession();
  const me = findStaff(getState(), user.id);
  if (!me) throw refuse(403, "Org-portal session required");
  return me;
}

/** A refusal from the counting module becomes the server's own reply. */
const answer = (handler: Handler): Handler => async (request) => {
  try {
    return await handler(request);
  } catch (error) {
    if (error instanceof IntelligenceRefusal) throw refuse(error.status, error.message);
    throw error;
  }
};

function viewer() {
  const me = member();
  if (!holds(me, "view_intelligence_dashboards")) throw refuse(403, "Missing capability: view_intelligence_dashboards");
  return me;
}

const body = (value: unknown) => (value && typeof value === "object" ? (value as Record<string, unknown>) : {});

route("GET", "/intelligence/overview", answer(({ query }) => overview(context(getState(), viewer(), readFilters(query)))));
route("GET", "/intelligence/metrics/:id", answer(({ params, query }) => detail(context(getState(), viewer(), readFilters(query)), params.id, query.get("segment_by"), query.get("word"))));
route("GET", "/intelligence/filters", answer(() => filterChoices(context(getState(), viewer()))));

route("GET", "/intelligence/configuration", answer(() => configuration(context(getState(), viewer()))));
route("POST", "/intelligence/configuration", answer(({ body: sent }) => {
  const me = member();
  addConfiguration(getState(), me, body(sent));
  return reply(201, configuration(context(getState(), me)));
}));
route("POST", "/intelligence/configuration/:id/end", answer(({ params, body: sent }) => {
  const me = member();
  endConfiguration(getState(), me, params.id, body(sent).effective_to as string | undefined);
  return configuration(context(getState(), me));
}));

route("GET", "/intelligence/expenses", answer(() => expenses(context(getState(), viewer()))));
route("POST", "/intelligence/expenses", answer(({ body: sent }) => {
  const me = member();
  addExpense(getState(), me, body(sent));
  return reply(201, expenses(context(getState(), me)));
}));
route("POST", "/intelligence/expenses/:id/void", answer(({ params, body: sent }) => {
  const me = member();
  voidExpense(getState(), me, params.id, body(sent).reason);
  return expenses(context(getState(), me));
}));

route("GET", "/intelligence/requisition-options", answer(() => {
  const me = member();
  if (!holds(me, "create_job") && !holds(me, "edit_job_description")) throw refuse(403, "Not permitted: create_job");
  return requisitionOptions(context(getState(), me));
}));
route("GET", "/intelligence/jobs/:id/requisition", answer(({ params }) => {
  const me = member();
  if (!holds(me, "view_company_jobs")) throw refuse(403, "Missing capability: view_company_jobs");
  return requisition(context(getState(), me), params.id);
}));
route("PUT", "/intelligence/jobs/:id/requisition", answer(({ params, body: sent }) => {
  const me = member();
  putRequisition(getState(), me, params.id, body(sent));
  return requisition(context(getState(), me), params.id);
}));
route("POST", "/intelligence/jobs/:id/slots/:slot/:act", answer(({ params, body: sent }) => {
  const me = member();
  endSlot(getState(), me, params.id, params.slot, params.act, body(sent).reason);
  return requisition(context(getState(), me), params.id);
}));

route("POST", "/intelligence/applications/:id/offer", answer(({ params, body: sent }) => {
  const s = getState();
  const application = s.applications.find((item) => item.id === params.id);
  // Joining moves the stage, so an open integrity finding holds it. Who may move it is `recordOffer`'s answer.
  const held = application && body(sent).event === "joined" && mayOn(s, member(), params.id, "update_pipeline_status") ? integrityHold(s, application) : null;
  if (held) throw refuse(403, held);
  return recordOffer(s, member(), params.id, body(sent));
}));
route("POST", "/intelligence/applications/:id/outcome", answer(({ params, body: sent }) => reply(201, recordOutcome(getState(), member(), params.id, body(sent)))));

/** People per pipeline stage, per published job, with a totals row (`GET /dashboard/summary`). */
route("GET", "/dashboard/summary", ({ query }) => {
  const me = member();
  if (!holds(me, "view_dashboard")) throw refuse(403, "Missing capability: view_dashboard");
  const state = getState();
  const jobId = query.get("job_id");
  const jobs = visibleJobs(state, me)
    .filter((job) => job.status !== "Draft" && (!jobId || job.id === jobId))
    .sort((a, b) => (b.postedAt || "").localeCompare(a.postedAt || ""));
  if (jobId && !jobs.length) throw refuse(404, "Job not found");
  const stagesOf = (counts: Map<string, number>) => PIPELINE_ORDER.map((status) => ({ status, label: STAGE_LABELS[status] ?? status, count: counts.get(status) ?? 0 }));
  const totals = new Map<string, number>();
  const rows = jobs.map((job) => {
    const counts = new Map<string, number>();
    for (const application of state.applications.filter((item) => item.jobId === job.id)) {
      const status = statusOf(state, application);
      counts.set(status, (counts.get(status) ?? 0) + 1);
      totals.set(status, (totals.get(status) ?? 0) + 1);
    }
    return { job_id: job.id, title: job.title, stages: stagesOf(counts), total: [...counts.values()].reduce((a, b) => a + b, 0) };
  });
  return { jobs: rows, totals: stagesOf(totals), total: [...totals.values()].reduce((a, b) => a + b, 0) };
});
