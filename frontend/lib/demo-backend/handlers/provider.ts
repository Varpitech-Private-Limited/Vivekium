// Demo backend routes: the Provider Portal (/provider, /admin, and the
// Provider's billing overview). See ../README.md. Shapes follow
// backend/app/api/provider.py, admin.py, support.py and billing.py.
import type { Booking, BookingView } from "@/components/bookings/booking";
import { listBookings, markOutcome } from "@/lib/demo-sim/bookings";
import {
  COST_FLAG,
  KIND_LABEL,
  costSummary,
  customerRecords,
  deleteBDMember,
  editCustomer,
  inviteOwner,
  isLocked,
  onboardCustomer,
  providerName,
  saveBDMember,
  setArchived,
  setBDActive,
  type CustomerRecord,
} from "@/lib/demo-sim/provider";
import { getState, update } from "@/lib/demo-sim/store";
import type { DemoState } from "@/lib/demo-sim/types";
import {
  EMAIL,
  balance,
  companyName,
  documentSlots,
  emailInvite,
  kindOf,
  ownerOf,
  record,
  replySupport,
  reportsUsed,
  type BDMember,
  type Kind,
  type SupportCase,
} from "@/lib/demo-sim/workspace";
import type { Customer, CustomerDetail, PrimaryContact, SupportThreadStatus } from "@/lib/types";
import { DemoRefusal, refuse, reply, route } from "../router";
import { requireSession } from "./auth";
import { ensureSamples } from "./provider-samples";

type Body = Record<string, unknown>;
const now = () => new Date().toISOString();
const text = (value: unknown) => (typeof value === "string" ? value.trim() : "");
const bodyOf = (body: unknown): Body => (body && typeof body === "object" ? (body as Body) : {});
const DAY = 86_400_000;

function provider() {
  const session = requireSession();
  if (session.user.role !== "super_admin") throw refuse(403, "This is for the Vivekium Provider team.");
  ensureSamples();
  return session.user;
}

/** Run a demo-sim action; a refusal it throws becomes the server's answer. */
function attempt(status: number, recipe: (draft: DemoState) => void): void {
  try {
    update(recipe);
  } catch (error) {
    if (error instanceof DemoRefusal) throw error;
    throw refuse(status, error instanceof Error ? error.message : String(error));
  }
}

/* Customers */

const slug = (name: string) => name.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "");

function findCustomer(state: DemoState, id: string): CustomerRecord {
  const found = customerRecords(state).find((item) => item.id === id);
  if (!found) throw refuse(404, "Customer not found");
  return found;
}

function contactOf(state: DemoState, id: string): PrimaryContact {
  const owner = ownerOf(state, id);
  if (!owner) return {};
  return { user_id: owner.id, name: owner.name, email: owner.email, phone: owner.phone || null, landline: null, status: owner.status };
}

function customerOut(state: DemoState, item: CustomerRecord): Customer {
  const lead = state.leads.find((row) => row.id === item.id);
  const posted = item.jobs.filter((job) => job.status !== "Draft");
  const cutoff = Date.now() - 30 * DAY;
  return {
    id: item.id,
    name: item.name,
    industry: item.industry === "Not set" ? null : item.industry,
    website_domain: item.workspace?.website || lead?.website || null,
    domain: item.workspace?.website || lead?.website || `${slug(item.name)}.example`,
    status: item.workspace?.archivedAt ? "archived" : "active",
    archived_at: item.workspace?.archivedAt ?? null,
    created_at: item.workspace?.createdAt ?? item.signedAt ?? lead?.created_at ?? now(),
    notes: item.workspace?.notes || null,
    primary_contact: contactOf(state, item.id),
    team_size: item.team.filter((member) => member.status !== "disabled").length,
    analytics: {
      jobs_posted: posted.length,
      jobs_closed: item.jobs.filter((job) => job.status === "Closed").length,
      jobs_ongoing: item.jobs.filter((job) => job.status === "Open").length,
      total_candidates_interacted: item.candidates,
      jobs_last_30_days: posted.filter((job) => job.postedAt && Date.parse(job.postedAt) >= cutoff).length,
    },
  };
}

function detailOut(id: string): CustomerDetail {
  const state = getState();
  const item = findCustomer(state, id);
  const company = state.companies.find((row) => row.id === id);
  return {
    ...customerOut(state, item),
    culture: company?.culture || null,
    details: company?.about || state.leads.find((row) => row.id === id)?.notes || null,
    team: item.team
      .filter((member) => member.status !== "disabled")
      .slice(0, 10)
      .map((member) => ({ id: member.id, name: member.name, email: member.email, role: member.role, status: member.status })),
    compliance_documents: documentSlots(item.workspace),
  };
}

route("GET", "/provider/customers", ({ query }) => {
  provider();
  const status = query.get("status") ?? "active";
  if (!["active", "archived", "all"].includes(status)) throw refuse(422, "status must be active, archived or all");
  const needle = (query.get("search") ?? "").trim().toLowerCase();
  const state = getState();
  const rows = customerRecords(state)
    .map((item) => customerOut(state, item))
    .filter((row) => status === "all" || row.status === status)
    .filter(
      (row) =>
        !needle ||
        [row.name, row.industry, row.primary_contact.name, row.primary_contact.email].some((value) => value?.toLowerCase().includes(needle)),
    )
    .sort((a, b) => b.created_at.localeCompare(a.created_at) || a.id.localeCompare(b.id));
  const page = Math.max(1, Number(query.get("page")) || 1);
  const pageSize = Math.min(100, Math.max(1, Number(query.get("page_size")) || 25));
  return { customers: rows.slice((page - 1) * pageSize, page * pageSize), total: rows.length, page, page_size: pageSize };
});

route("GET", "/provider/customers/:id", ({ params }) => {
  provider();
  return detailOut(params.id);
});

route("GET", "/provider/customers/:id/analytics", ({ params }) => {
  provider();
  const state = getState();
  return customerOut(state, findCustomer(state, params.id)).analytics;
});

route("PATCH", "/provider/customers/:id", ({ params, body }) => {
  provider();
  const current = detailOut(params.id);
  const given = bodyOf(body);
  const pick = (key: "industry" | "website_domain" | "notes") => (key in given ? text(given[key]) : (current[key] ?? ""));
  attempt(422, (draft) => editCustomer(draft, params.id, { industry: pick("industry"), website: pick("website_domain"), notes: pick("notes") }));
  return detailOut(params.id);
});

route("PATCH", "/provider/customers/:id/archive", ({ params, query }) => {
  provider();
  findCustomer(getState(), params.id);
  const archived = (query.get("archived") ?? "true") !== "false";
  attempt(422, (draft) => setArchived(draft, params.id, archived));
  return detailOut(params.id);
});

/** Set or change the Company Owner: add, resend, correct, or move sign-in to a new address. */
route("PUT", "/provider/customers/:id/primary-contact", ({ params, body }) => {
  provider();
  const given = bodyOf(body);
  const email = text(given.email).toLowerCase();
  const name = text(given.full_name);
  const phone = text(given.phone);
  if (!EMAIL.test(email)) throw refuse(422, "Enter a valid email address.");
  const state = getState();
  const customer = findCustomer(state, params.id);
  const owner = ownerOf(state, params.id);
  if (customer.team.some((member) => member.email.toLowerCase() === email && member.id !== owner?.id)) {
    throw refuse(409, `${email} already belongs to another member of ${customer.name}`);
  }
  let inviteSent = true;
  let rebound = false;
  attempt(409, (draft) => {
    if (!owner) {
      inviteOwner(draft, params.id, { name: name || email.split("@")[0], email });
      const added = ownerOf(draft, params.id);
      if (added && phone) added.phone = phone;
      return;
    }
    const member = draft.staff.find((item) => item.id === owner.id);
    if (!member) return;
    const bound = member.status === "active";
    const changed = member.email.toLowerCase() !== email;
    if (name) member.name = name;
    member.phone = phone;
    if (changed) {
      member.email = email;
      if (bound) {
        rebound = true;
        member.status = "invited";
        member.joined = false;
      }
    }
    inviteSent = !bound || changed;
    if (inviteSent) emailInvite(draft, member, providerName(draft));
    record(draft, {
      companyId: params.id,
      team: true,
      actor: providerName(draft),
      target: member.name,
      summary: rebound ? `Sign-in moved to ${email}.` : inviteSent ? "Join link sent." : "Contact details changed.",
    });
  });
  return { contact: contactOf(getState(), params.id), invite_sent: inviteSent, rebound };
});

/** The account trail: Provider and team changes, plus the jobs and applications behind them. */
route("GET", "/provider/customers/:id/activity", ({ params, query }) => {
  provider();
  const state = getState();
  const customer = findCustomer(state, params.id);
  const limit = Math.min(200, Math.max(1, Number(query.get("limit")) || 50));
  const offset = Math.max(0, Number(query.get("offset")) || 0);
  const roleOf = (actor: string) =>
    state.staff.find((member) => member.companyId === params.id && member.name === actor)?.role ?? (actor === providerName(state) ? "Vivekium Provider" : null);
  const base = { resource_type: null, resource_id: null, job_id: null, application_id: null, candidate_id: null, previous_state: null, agent_name: null, exceptional: false };
  const rows = [
    ...state.audit
      .filter((entry) => entry.companyId === params.id)
      .map((entry) => ({
        ...base,
        id: entry.id,
        at: entry.at,
        actor_user_id: null,
        actor_role: roleOf(entry.actor),
        action: `${entry.target}: ${entry.summary}`,
        resource_type: entry.team ? "staff" : "tenant",
        new_state: { by: entry.actor },
      })),
    ...customer.jobs
      .filter((job) => job.postedAt)
      .map((job) => ({
        ...base,
        id: `act-${job.id}`,
        at: job.postedAt,
        actor_user_id: null,
        actor_role: "recruitment_manager",
        action: "job_published",
        resource_type: "job",
        resource_id: job.id,
        job_id: job.id,
        new_state: { title: job.title, status: job.status },
      })),
    ...state.applications
      .filter((application) => customer.jobs.some((job) => job.id === application.jobId))
      .map((application) => ({
        ...base,
        id: `act-${application.id}`,
        at: application.appliedAt,
        actor_user_id: application.candidateId,
        actor_role: "candidate",
        action: "candidate_applied",
        resource_type: "application",
        resource_id: application.id,
        job_id: application.jobId,
        application_id: application.id,
        candidate_id: application.candidateId,
        new_state: { stage: application.stage },
      })),
  ].sort((a, b) => b.at.localeCompare(a.at));
  return { customer_id: params.id, items: rows.slice(offset, offset + limit), limit, offset };
});

/** Every filed document opens the one sample page. */
route("GET", "/provider/compliance-documents/:id/download", async () => {
  provider();
  const response = await fetch("/demo/sample-document.pdf");
  if (!response.ok) throw refuse(404, "Document not found");
  return reply(200, await response.blob(), { "Content-Type": "application/pdf" });
});

/** Onboard a customer and invite its Company Owner. */
route("POST", "/admin/tenants", ({ body }) => {
  provider();
  const given = bodyOf(body);
  const values = {
    name: text(given.name),
    email: text(given.client_email),
    industry: text(given.industry),
    culture: text(given.culture),
    about: text(given.details),
  };
  if (customerRecords(getState()).some((item) => item.name.toLowerCase() === values.name.toLowerCase())) {
    throw refuse(409, `A company named "${values.name}" already exists`);
  }
  attempt(422, (draft) => onboardCustomer(draft, values));
  const state = getState();
  const company = state.companies.find((item) => item.name === values.name);
  if (!company) throw refuse(500, "The customer was not saved.");
  const owner = ownerOf(state, company.id);
  const workspace = state.workspaces.find((item) => item.companyId === company.id);
  return reply(201, {
    tenant: {
      id: company.id,
      name: company.name,
      domain: `${slug(company.name)}.example`,
      spf_dkim_status: "pending",
      created_at: workspace?.createdAt ?? now(),
      industry: company.industry,
      culture: company.culture,
      details: company.about || null,
      client_email: owner?.email ?? null,
      client_name: owner?.name ?? null,
    },
    client_user: { id: owner?.id, tenant_id: company.id, role: "client", email: owner?.email ?? null, phone: null, full_name: owner?.name ?? null, status: "invited" },
  });
});

/* Business Development team */

const bdOut = (member: BDMember) => ({
  id: member.id,
  email: member.email,
  full_name: member.name === "Name not set" ? null : member.name,
  phone: member.phone || null,
  status: member.status,
  created_at: member.at,
  signed_in: member.signedIn,
});

function findBD(state: DemoState, id: string): BDMember {
  const member = state.bdTeam.find((item) => item.id === id);
  if (!member) throw refuse(404, "Business Development user not found");
  return member;
}

route("GET", "/admin/bd-users", () => {
  provider();
  return [...getState().bdTeam].sort((a, b) => a.at.localeCompare(b.at) || a.email.localeCompare(b.email)).map(bdOut);
});

route("POST", "/admin/bd-users", ({ body }) => {
  provider();
  const given = bodyOf(body);
  const email = text(given.email).toLowerCase();
  if (getState().bdTeam.some((item) => item.email === email)) throw refuse(409, `${email} already holds a Business Development account`);
  attempt(422, (draft) => saveBDMember(draft, null, { name: text(given.full_name), email, phone: text(given.phone) }));
  const added = getState().bdTeam.find((item) => item.email === email);
  if (!added) throw refuse(500, "The account was not saved.");
  return reply(201, bdOut(added));
});

route("PATCH", "/admin/bd-users/:id", ({ params, body }) => {
  provider();
  const member = findBD(getState(), params.id);
  const given = bodyOf(body);
  if (given.status === "disabled" || given.status === "active") {
    update((draft) => setBDActive(draft, params.id, given.status === "active"));
  } else if (given.status !== undefined) {
    throw refuse(422, "status must be active or disabled");
  }
  if (["email", "full_name", "phone"].some((key) => given[key] !== undefined)) {
    const email = given.email !== undefined ? text(given.email).toLowerCase() : member.email;
    if (getState().bdTeam.some((item) => item.email === email && item.id !== params.id)) {
      throw refuse(409, `${email} already holds a Business Development account`);
    }
    attempt(422, (draft) =>
      saveBDMember(draft, params.id, {
        name: given.full_name !== undefined ? text(given.full_name) : member.name,
        email,
        phone: given.phone !== undefined ? text(given.phone) : member.phone,
      }),
    );
  }
  return bdOut(findBD(getState(), params.id));
});

route("DELETE", "/admin/bd-users/:id", ({ params, query }) => {
  provider();
  const member = findBD(getState(), params.id);
  const confirm = (query.get("confirm") ?? "").trim().toLowerCase();
  if (confirm !== "delete" && confirm !== member.email.toLowerCase()) {
    throw refuse(400, "Confirmation does not match the account's email address");
  }
  const released = getState().leads.filter((lead) => lead.owner_user_id === params.id).length;
  update((draft) => deleteBDMember(draft, params.id));
  return { id: member.id, email: member.email, leads_released: released };
});

/* Cost and billing */

/** Invented rate, rupees to the dollar. */
const USD_TO_INR = 85;

route("GET", "/admin/cost/assessments", () => {
  provider();
  const summary = costSummary(getState());
  const money = (inr: number, count: number) =>
    count > 0 ? { status: "available" as const, usd: Math.round((inr / USD_TO_INR) * 100) / 100, inr } : { status: "unavailable" as const, reason: "no assessments were completed in this period" };
  const breakdown = (row: { assessments: number; total: number }) => ({
    assessments: row.assessments,
    total_spend: money(row.total, row.assessments),
    average_per_assessment: money(row.assessments ? Math.round((row.total / row.assessments) * 100) / 100 : 0, row.assessments),
  });
  const average = summary.total.assessments ? summary.total.total / summary.total.assessments : 0;
  const calls = summary.total.assessments * 14;
  return {
    month: now().slice(0, 7),
    ...breakdown(summary.total),
    synthesis_spend: money(Math.round(summary.total.total * 0.3), summary.total.assessments),
    alert: summary.total.assessments
      ? { threshold_inr: COST_FLAG, exceeded: average > COST_FLAG, average_inr: Math.round(average * 100) / 100 }
      : { threshold_inr: COST_FLAG, exceeded: null, reason: "no assessments were completed this month" },
    by_pricing_tier: (["STEM", "NON_STEM"] as const).map((kind, index) => ({ pricing_tier: kind, ...breakdown(summary.byKind[index]) })),
    by_client: getState()
      .companies.map((company, index) => ({ tenant_id: company.id, tenant_name: company.name, ...breakdown(summary.byCustomer[index]) }))
      .filter((row) => row.assessments > 0),
    coverage: {
      calls,
      calls_with_usage: Math.max(calls - 3, 0),
      calls_reporting_cache: Math.round(calls * 0.6),
      input_tokens: calls * 4_200,
      output_tokens: calls * 650,
      cached_input_tokens: calls * 1_900,
    },
    prompt_cache: {
      cached_input_tokens: calls * 1_900,
      calls_reporting_cache: Math.round(calls * 0.6),
      saving: { status: "unavailable", reason: "no cached-input rate is on file, so cache hits are counted but not discounted" },
    },
    fx: { usd_to_inr: USD_TO_INR, basis: "a fixed sample rate, not a live quote" },
    cost_basis: "sample figures invented for the demo, from invented per-report rates",
  };
});

route("GET", "/billing/provider/overview", ({ query }) => {
  provider();
  const skip = Math.max(0, Number(query.get("skip")) || 0);
  const limit = Math.min(100, Math.max(1, Number(query.get("limit")) || 25));
  return customerRecords(getState())
    .sort((a, b) => a.name.localeCompare(b.name))
    .slice(skip, skip + limit)
    .map((item) => {
      const reports = balance(item.workspace);
      return { tenant_id: item.id, customer_name: item.name, balance_subunits: reports * 60, balance_credits: String(reports), in_deficit: reports < 0 };
    });
});

/* Classification */

route("GET", "/provider/classification/review-queue", () => {
  provider();
  const state = getState();
  return state.classifications
    .filter((item) => !item.overridden)
    .flatMap((item) => {
      const job = state.jobs.find((row) => row.id === item.jobId);
      if (!job) return [];
      return [
        {
          job_id: job.id,
          tenant_id: job.companyId,
          customer_name: companyName(state, job.companyId),
          title: job.title,
          role_classification: item.kind,
          classification_confidence: item.confidence,
          classification_signals: item.signals,
          classification_locked: isLocked(state, job.id),
          classification_overridden: item.overridden,
          created_at: item.at,
        },
      ];
    })
    .sort((a, b) => b.created_at.localeCompare(a.created_at));
});

route("POST", "/provider/jobs/:id/reclassify", ({ params, body }) => {
  provider();
  const given = bodyOf(body);
  const kind = given.role_classification;
  const reason = text(given.reason);
  if (kind !== "STEM" && kind !== "NON_STEM") throw refuse(422, "role_classification must be STEM or NON_STEM");
  if (!reason) throw refuse(422, "Enter a reason. It is kept in the activity log.");
  const state = getState();
  const job = state.jobs.find((row) => row.id === params.id);
  if (!job) throw refuse(404, "Job not found");
  if (isLocked(state, job.id)) {
    throw refuse(
      409,
      "Classification is locked: candidates have already completed assessments against this job. Log the dispute and compensate with a report adjustment; never reclassify retroactively.",
    );
  }
  update((draft) => {
    let item = draft.classifications.find((row) => row.jobId === job.id);
    if (!item) {
      item = { jobId: job.id, kind: kindOf(draft, job), confidence: "Medium", signals: [], overridden: false, at: now() };
      draft.classifications.push(item);
    }
    item.kind = kind;
    item.overridden = true;
    record(draft, { companyId: job.companyId, team: false, actor: providerName(draft), target: job.title, summary: `Reclassified as ${KIND_LABEL[kind]}. ${reason}` });
  });
  return { job_id: job.id, role_classification: kind, credit_cost_per_report: 1.0, classification_overridden: true };
});

route("GET", "/provider/classification/split", () => {
  provider();
  const state = getState();
  const kinds = (jobs: CustomerRecord["jobs"], kind: Kind) => jobs.filter((job) => kindOf(state, job) === kind).length;
  return customerRecords(state)
    .sort((a, b) => a.name.localeCompare(b.name))
    .map((item) => ({
      tenant_id: item.id,
      customer_name: item.name,
      stem_jobs: kinds(item.jobs, "STEM"),
      non_stem_jobs: kinds(item.jobs, "NON_STEM"),
      stem_credits_consumed: reportsUsed(item.workspace, "STEM"),
      non_stem_credits_consumed: reportsUsed(item.workspace, "NON_STEM"),
    }));
});

/* Demo bookings */

route("GET", "/provider/bookings", ({ query }) => {
  provider();
  const view = (query.get("view") ?? "upcoming") as BookingView;
  if (!["upcoming", "past", "cancelled"].includes(view)) throw refuse(422, "view must be upcoming, past or cancelled");
  const limit = Math.max(1, Number(query.get("limit")) || 20);
  const offset = Math.max(0, Number(query.get("offset")) || 0);
  return listBookings(getState().bookings, view, Math.floor(offset / limit));
});

route("PATCH", "/provider/bookings/:id/outcome", ({ params, body }) => {
  provider();
  const outcome = bodyOf(body).outcome;
  if (outcome !== "held" && outcome !== "no_show") throw refuse(422, "outcome must be held or no_show");
  if (!getState().bookings.some((item) => item.id === params.id)) throw refuse(404, "Booking not found");
  attempt(409, (draft) => markOutcome(draft, params.id, outcome));
  return getState().bookings.find((item) => item.id === params.id) as Booking;
});

/* Support */

const STATUSES: SupportThreadStatus[] = ["open", "awaiting_customer", "resolved"];
const MOVES: Record<SupportThreadStatus, SupportThreadStatus[]> = {
  open: ["awaiting_customer", "resolved"],
  awaiting_customer: ["open", "resolved"],
  resolved: ["open", "awaiting_customer"],
};

function threadOut(state: DemoState, thread: SupportCase) {
  const last = thread.messages[thread.messages.length - 1];
  return {
    id: thread.id,
    subject: thread.subject,
    status: thread.status,
    created_at: thread.createdAt,
    last_message_at: last?.created_at ?? thread.createdAt,
    message_count: thread.messages.length,
    tenant_id: thread.companyId,
    tenant_name: companyName(state, thread.companyId),
    assigned_to: thread.assignedTo ? (state.personas.find((item) => item.name === thread.assignedTo)?.id ?? `staff-${slug(thread.assignedTo)}`) : null,
    assigned_to_name: thread.assignedTo,
  };
}

function findThread(state: DemoState, id: string): SupportCase {
  const thread = state.supportThreads.find((item) => item.id === id);
  if (!thread) throw refuse(404, "Thread not found");
  return thread;
}

const threadDetail = (id: string) => {
  const state = getState();
  const thread = findThread(state, id);
  return { ...threadOut(state, thread), messages: thread.messages };
};

route("GET", "/provider/support/threads", ({ query }) => {
  provider();
  const status = query.get("status");
  if (status && !STATUSES.includes(status as SupportThreadStatus)) {
    throw refuse(422, `'${status}' is not a support thread status; expected one of ${JSON.stringify(STATUSES)}`);
  }
  const tenant = query.get("tenant_id");
  const state = getState();
  const rows = state.supportThreads
    .filter((thread) => (!status || thread.status === status) && (!tenant || thread.companyId === tenant))
    .map((thread) => threadOut(state, thread))
    .sort((a, b) => b.last_message_at.localeCompare(a.last_message_at) || a.id.localeCompare(b.id));
  const page = Math.max(1, Number(query.get("page")) || 1);
  const pageSize = Math.min(100, Math.max(1, Number(query.get("page_size")) || 25));
  const totalPages = Math.max(1, Math.ceil(rows.length / pageSize));
  return {
    items: rows.slice((page - 1) * pageSize, page * pageSize),
    total: rows.length,
    page,
    page_size: pageSize,
    total_pages: totalPages,
    has_next: page < totalPages,
    has_previous: page > 1,
    open_total: state.supportThreads.filter((thread) => thread.status === "open").length,
  };
});

route("GET", "/provider/support/threads/:id", ({ params }) => {
  provider();
  return threadDetail(params.id);
});

route("POST", "/provider/support/threads/:id/messages", ({ params, body }) => {
  provider();
  findThread(getState(), params.id);
  const message = text(bodyOf(body).body);
  if (!message) throw refuse(422, "Write a message first.");
  attempt(404, (draft) => replySupport(draft, params.id, "staff", providerName(draft), message));
  const thread = findThread(getState(), params.id);
  return reply(201, thread.messages[thread.messages.length - 1]);
});

route("PATCH", "/provider/support/threads/:id", ({ params, body }) => {
  provider();
  const thread = findThread(getState(), params.id);
  const target = bodyOf(body).status as SupportThreadStatus;
  if (!STATUSES.includes(target)) throw refuse(422, `'${String(target)}' is not a support thread status; expected one of ${JSON.stringify(STATUSES)}`);
  if (!MOVES[thread.status].includes(target)) {
    throw refuse(409, `a support thread cannot move from '${thread.status}' to '${target}'; allowed from '${thread.status}': ${JSON.stringify(MOVES[thread.status])}`);
  }
  update((draft) => {
    const row = draft.supportThreads.find((item) => item.id === params.id);
    if (row) row.status = target;
  });
  return threadOut(getState(), findThread(getState(), params.id));
});
