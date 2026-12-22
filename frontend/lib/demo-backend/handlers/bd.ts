// Demo backend routes: the Business Development portal (/bd). See ../README.md.
// Shapes follow backend/app/api/bd.py and lib/bd-types.ts.
import {
  BD_CAPABILITIES,
  PROGRESS_FLAGS,
  SOCIAL_SOURCES,
  SOCIAL_SOURCE_LABELS,
  type BDCustomer,
  type BDJobCard,
  type BDLead,
  type BDLeadFormValues,
  type BDSocialSource,
  type ConfidenceLabel,
} from "@/lib/bd-types";
import { addLead, customers, editLead, markProgress, saveLead, setAgreement, simulatedSearch } from "@/lib/demo-sim/bd";
import { getState, update } from "@/lib/demo-sim/store";
import type { DemoState } from "@/lib/demo-sim/types";
import { file, refuse, reply, route } from "../router";
import { requireSession } from "./auth";
import { ensureSamples } from "./provider-samples";

type Body = Record<string, unknown>;
const now = () => new Date().toISOString();
const text = (value: unknown) => (typeof value === "string" ? value.trim() : "");
const bodyOf = (body: unknown): Body => (body && typeof body === "object" ? (body as Body) : {});

/** The signed-in BD person (or the Provider, who may open these too). */
function bdUser() {
  const session = requireSession();
  if (session.user.role !== "bd" && session.user.role !== "super_admin") throw refuse(403, "This is for the Business Development team.");
  ensureSamples();
  return session.user;
}

function findLead(state: DemoState, id: string): BDLead {
  const lead = state.leads.find((item) => item.id === id);
  if (!lead) throw refuse(404, "Lead not found");
  return lead;
}

const leadOut = (id: string): BDLead => findLead(getState(), id);

function paging(query: URLSearchParams) {
  const page = Math.max(1, Number(query.get("page")) || 1);
  const pageSize = Math.min(100, Math.max(1, Number(query.get("page_size")) || 25));
  return { page, pageSize, cut: <T>(rows: T[]) => rows.slice((page - 1) * pageSize, page * pageSize) };
}

const matches = (needle: string, values: (string | null)[]) =>
  !needle || values.some((value) => value?.toLowerCase().includes(needle));

function sourceOf(channel: unknown, source: unknown): BDLeadFormValues["social_source"] {
  if (channel !== "personal" && channel !== "social") throw refuse(422, "channel must be personal or social");
  if (channel === "social") {
    if (!SOCIAL_SOURCES.includes(source as BDSocialSource)) {
      throw refuse(422, `A social lead needs a source: ${SOCIAL_SOURCES.map((item) => SOCIAL_SOURCE_LABELS[item]).join(", ")}.`);
    }
    return source as BDSocialSource;
  }
  if (source) throw refuse(422, "A personal lead has no social source.");
  return "direct";
}

/* Leads */

route("GET", "/bd/leads", ({ query }) => {
  bdUser();
  const channel = query.get("channel");
  const source = query.get("social_source");
  if (channel && channel !== "personal" && channel !== "social") throw refuse(422, "channel must be personal or social");
  if (source && !SOCIAL_SOURCES.includes(source as BDSocialSource)) {
    throw refuse(422, `social_source must be one of ${SOCIAL_SOURCES.join(", ")}`);
  }
  // `agreement=` (present, empty) is the undecided filter; absent is no filter.
  const agreementSet = query.has("agreement");
  const raw = (query.get("agreement") ?? "").toLowerCase();
  if (raw && !["true", "false", "1", "0", "yes", "no"].includes(raw)) throw refuse(422, "agreement must be true, false, or empty for undecided");
  const agreement = raw === "" ? null : ["true", "1", "yes"].includes(raw);
  const archived = query.get("include_archived") === "true";
  const needle = (query.get("search") ?? "").trim().toLowerCase();
  const rows = getState()
    .leads.filter(
      (lead) =>
        (!channel || lead.channel === channel) &&
        (!source || lead.social_source === source) &&
        (archived || !lead.archived_at) &&
        (!agreementSet || lead.agreement === agreement) &&
        matches(needle, [lead.company_name, lead.industry, lead.location, lead.contact_name, lead.contact_email, lead.contact_phone, lead.website]),
    )
    .sort((a, b) => b.created_at.localeCompare(a.created_at) || a.id.localeCompare(b.id));
  const { page, pageSize, cut } = paging(query);
  return { leads: cut(rows), total: rows.length, page, page_size: pageSize };
});

route("POST", "/bd/leads", ({ body }) => {
  const me = bdUser();
  const given = bodyOf(body);
  const values: BDLeadFormValues = {
    company_name: text(given.company_name),
    website: text(given.website),
    industry: text(given.industry),
    location: text(given.location),
    contact_name: text(given.contact_name),
    contact_email: text(given.contact_email),
    contact_phone: text(given.contact_phone),
    notes: text(given.notes),
    social_source: sourceOf(given.channel, given.social_source),
  };
  if (!values.company_name) throw refuse(422, "A lead needs a company name.");
  let id = "";
  update((draft) => {
    addLead(draft, values);
    const lead = draft.leads[0];
    // Owned by whoever added it, as on the server.
    Object.assign(lead, { owner_user_id: me.id, owner_name: me.full_name });
    id = lead.id;
  });
  return reply(201, leadOut(id));
});

route("PATCH", "/bd/leads/:id", ({ params, body }) => {
  bdUser();
  const lead = findLead(getState(), params.id);
  const given = bodyOf(body);
  const keys = ["company_name", "website", "industry", "location", "contact_name", "contact_email", "contact_phone", "notes", "social_source"];
  if (!keys.some((key) => key in given)) throw refuse(422, "Provide at least one field to update.");
  const pick = (key: keyof BDLeadFormValues) => (key in given ? text(given[key]) : (lead[key as keyof BDLead] as string | null) ?? "");
  let source: BDLeadFormValues["social_source"] = lead.social_source ?? "direct";
  if ("social_source" in given && given.social_source) {
    if (lead.channel === "personal") {
      throw refuse(422, "Only a social lead has a source. This lead came from personal reach, so it has none.");
    }
    source = sourceOf("social", given.social_source);
  }
  const values: BDLeadFormValues = {
    company_name: pick("company_name"),
    website: pick("website"),
    industry: pick("industry"),
    location: pick("location"),
    contact_name: pick("contact_name"),
    contact_email: pick("contact_email"),
    contact_phone: pick("contact_phone"),
    notes: pick("notes"),
    social_source: source,
  };
  if (!values.company_name) throw refuse(422, "A lead needs a company name.");
  update((draft) => saveLead(draft, params.id, values));
  return leadOut(params.id);
});

/** Archive: hidden from the list, nothing deleted. */
route("DELETE", "/bd/leads/:id", ({ params }) => {
  bdUser();
  findLead(getState(), params.id);
  update((draft) => editLead(draft, params.id, (lead) => void (lead.archived_at ??= now())));
  return leadOut(params.id);
});

route("POST", "/bd/leads/:id/restore", ({ params }) => {
  bdUser();
  findLead(getState(), params.id);
  update((draft) => editLead(draft, params.id, (lead) => void (lead.archived_at = null)));
  return leadOut(params.id);
});

route("PATCH", "/bd/leads/:id/progress", ({ params, body }) => {
  bdUser();
  findLead(getState(), params.id);
  const progress = bodyOf(bodyOf(body).progress);
  if (Object.keys(progress).length === 0) throw refuse(422, "Send at least one step.");
  update((draft) => {
    for (const flag of PROGRESS_FLAGS) if (flag in progress) markProgress(draft, params.id, flag, Boolean(progress[flag]));
  });
  return leadOut(params.id);
});

/** Signed makes the lead a customer, which the Provider Portal then lists. */
route("PATCH", "/bd/leads/:id/agreement", ({ params, body }) => {
  bdUser();
  const lead = findLead(getState(), params.id);
  const value = bodyOf(body).agreement;
  if (value !== true && value !== false && value !== null) throw refuse(422, "agreement must be true, false or null.");
  if (lead.agreement !== value) update((draft) => setAgreement(draft, params.id, value));
  return leadOut(params.id);
});

/* Customers */

function customerRows(query: URLSearchParams): BDCustomer[] {
  const needle = (query.get("search") ?? "").trim().toLowerCase();
  return customers(getState())
    .filter((lead) => matches(needle, [lead.company_name, lead.industry, lead.location, lead.contact_name, lead.contact_email, lead.contact_phone]))
    .sort((a, b) => (b.agreement_at ?? "").localeCompare(a.agreement_at ?? "") || a.company_name.localeCompare(b.company_name))
    .map((lead) => ({
      lead_id: lead.id,
      tenant_id: lead.tenant_id,
      company_name: lead.company_name,
      location: lead.location,
      industry: lead.industry,
      contact_name: lead.contact_name,
      contact_email: lead.contact_email,
      contact_phone: lead.contact_phone,
      website: lead.website,
      channel: lead.channel,
      social_source: lead.social_source,
      agreement_at: lead.agreement_at,
    }));
}

route("GET", "/bd/customers", ({ query }) => {
  bdUser();
  const rows = customerRows(query);
  const { page, pageSize, cut } = paging(query);
  return { customers: cut(rows), total: rows.length, page, page_size: pageSize };
});

const COLUMNS: [keyof BDCustomer, string][] = [
  ["company_name", "Company"],
  ["location", "Location"],
  ["industry", "Industry"],
  ["contact_name", "Contact Name"],
  ["contact_email", "Contact Email"],
  ["contact_phone", "Contact Phone"],
  ["website", "Website"],
  ["channel", "Channel"],
  ["social_source", "Source"],
  ["agreement_at", "Agreement Date"],
];

/** RFC 4180 quoting, so "Acme, Inc." stays one field. */
const csvField = (value: string) => (/[",\r\n]/.test(value) ? `"${value.replace(/"/g, '""')}"` : value);
export const csvLine = (values: (string | null)[]) => `${values.map((value) => csvField(value ?? "")).join(",")}\r\n`;

route("GET", "/bd/customers/export.csv", ({ query }) => {
  bdUser();
  const lines = [
    csvLine(COLUMNS.map(([, label]) => label)),
    ...customerRows(query).map((row) =>
      csvLine(COLUMNS.map(([key]) => (key === "agreement_at" ? (row.agreement_at?.slice(0, 10) ?? null) : (row[key] as string | null)))),
    ),
  ];
  return file(lines.join(""), `vivekium-bd-customers-${now().slice(0, 10)}.csv`, "text/csv; charset=utf-8");
});

/* Settings */

function profile() {
  const me = bdUser();
  const state = getState();
  const member = state.bdTeam.find((item) => item.id === me.id);
  const persona = state.personas.find((item) => item.id === me.id);
  return {
    user_id: me.id,
    name: member?.name ?? persona?.name ?? me.full_name,
    email: member?.email ?? persona?.email ?? me.email,
    phone: member?.phone || null,
    role: me.role,
    capabilities: me.role === "bd" ? Object.values(BD_CAPABILITIES) : ["*"],
  };
}

route("GET", "/bd/me", () => profile());

route("PATCH", "/bd/me", ({ body }) => {
  const me = bdUser();
  const given = bodyOf(body);
  if (!["name", "email", "phone"].some((key) => key in given)) throw refuse(422, "Provide at least one field to update.");
  const email = "email" in given ? text(given.email).toLowerCase() : null;
  if (email && getState().bdTeam.some((item) => item.email === email && item.id !== me.id)) {
    throw refuse(409, "Another account already uses that email address.");
  }
  update((draft) => {
    const member = draft.bdTeam.find((item) => item.id === me.id);
    const persona = draft.personas.find((item) => item.id === me.id);
    if ("name" in given) {
      const name = text(given.name);
      if (member) member.name = name;
      if (persona) persona.name = name;
      for (const lead of draft.leads) if (lead.owner_user_id === me.id) lead.owner_name = name;
    }
    if (email) {
      if (member) member.email = email;
      if (persona) persona.email = email;
    }
    if ("phone" in given && member) member.phone = text(given.phone);
  });
  return profile();
});

/* AI Reach */

const words = (value: string) => value.toLowerCase().split(/[^a-z0-9]+/).filter((word) => word.length > 2);

/** Similar roles from the demo's own customers: open jobs whose title shares words with the search. */
function similarToCustomers(state: DemoState, role: string, city: string): BDJobCard[] {
  const wanted = words(role);
  return state.jobs
    .filter((job) => job.status === "Open")
    .map((job) => {
      const title = words(job.title);
      const shared = wanted.filter((word) => title.includes(word)).length;
      return { job, shared };
    })
    .filter(({ shared }) => shared > 0)
    .sort((a, b) => b.shared - a.shared || a.job.title.localeCompare(b.job.title))
    .slice(0, 12)
    .map(({ job, shared }) => {
      const company = state.companies.find((item) => item.id === job.companyId);
      const site = state.workspaces.find((item) => item.companyId === job.companyId)?.website || `${job.companyId.replace(/^co-/, "")}.example`;
      const label: ConfidenceLabel =
        shared === wanted.length && job.location.toLowerCase() === city.toLowerCase()
          ? "Highly Matching"
          : shared === wanted.length
            ? "Matching"
            : "Partly Matching";
      return {
        job_title: job.title,
        company: company?.name ?? "A sample customer",
        city: job.location,
        industry: company?.industry ?? null,
        company_url: site,
        job_url: null,
        source_domain: site,
        contact_name: null,
        contact_role: null,
        contact_email: null,
        contact_phone: null,
        contact_source_url: null,
        confidence_label: label,
      };
    });
}

route("POST", "/bd/ai-reach/search", ({ body }) => {
  bdUser();
  const given = bodyOf(body);
  const query = { job_role: text(given.job_role), city: text(given.city), industry: text(given.industry), company: text(given.company) || null };
  for (const [key, label] of [["job_role", "Job role"], ["city", "City"], ["industry", "Industry"]] as const) {
    if (query[key].length < 2) throw refuse(422, `${label} needs at least 2 characters.`);
  }
  const similar = similarToCustomers(getState(), query.job_role, query.city);
  const internet = simulatedSearch({ role: query.job_role, city: query.city, industry: query.industry, company: query.company ?? "" });
  return {
    query,
    similar_to_customers: {
      status: "ok",
      message: similar.length ? null : "No matching roles were found in Vivekium's customer database for this search.",
      jobs: similar,
    },
    from_internet: {
      status: "ok",
      message: internet.length ? null : "No hiring companies were found on the web for this search.",
      jobs: internet,
    },
  };
});
