// Demo backend routes: the company profile, compliance documents, Leadership
// Intelligence, support conversations, each person's mailbox and the password
// change. See ../README.md.
import { getState } from "@/lib/demo-sim/store";
import type { DemoState } from "@/lib/demo-sim/types";
import {
  documentSlots, emptySeats, fileDocument, holds, headsOf, leaderInput, leadersOf, openSupport, removeDocument, replySupport, saveLeadership, saveOnBehalf,
  seatInput, titleOf, workspaceFor, type LeadershipInput, type StaffMember, type SupportCase,
} from "@/lib/demo-sim/workspace";
import { EMPLOYEE_BANDS, type CompanyFacts, type ComplianceDocumentType } from "@/lib/types";
import { textPdf } from "@/lib/demo-sim/pdf";
import { findUpload, storedBlob, type DemoUpload } from "../blobs";
import { file, refuse, reply, route } from "../router";
import { requireSession } from "./auth";
import { logoPath, change, companyOf, fields, me, need, origin, passwordRule, workspaceOf, type MoreWorkspace } from "./workspace-shared";

/** The upload a form names, or the refusal the server gives (services/direct_uploads.py). */
function claimed(form: FormData | null, kind: string): DemoUpload {
  const upload = findUpload(String(form?.get("upload_id") ?? ""));
  if (upload?.kind !== kind) throw refuse(404, "That upload was not found. Please upload the file again.");
  return upload;
}

/* Company profile */

function profileOut(s: DemoState, companyId: string) {
  const company = companyOf(s, companyId);
  const workspace = workspaceOf(s, companyId);
  return {
    tenant_id: companyId,
    company_name: company.name,
    industry: company.industry || null,
    website: workspace?.website || null,
    headquarters: company.location || null,
    branches: workspace?.branches || null,
    employee_band: workspace?.employeeBand || null,
    logo_url: logoPath(s, companyId),
    about_company: company.about || null,
    work_life: company.culture || null,
    benefits: company.benefits || null,
  };
}

function saveFacts(viewer: StaffMember, body: unknown) {
  const facts = fields<CompanyFacts>(body);
  const name = facts.company_name?.trim();
  if (!name) throw refuse(422, "Enter the company name.");
  if (facts.employee_band && !(EMPLOYEE_BANDS as readonly string[]).includes(facts.employee_band)) throw refuse(422, "Choose the company size from the list.");
  return change((draft) => {
    const company = companyOf(draft, viewer.companyId);
    Object.assign(company, { name, industry: facts.industry?.trim() ?? "", location: facts.headquarters?.trim() ?? "" });
    const workspace = workspaceFor(draft, viewer.companyId) as MoreWorkspace;
    workspace.website = facts.website?.trim() ?? "";
    workspace.branches = facts.branches?.trim() ?? "";
    workspace.employeeBand = facts.employee_band ?? "";
  });
}

route("GET", "/companies/me/profile", () => profileOut(getState(), me().companyId));

route("PUT", "/companies/me/profile/facts", async ({ body }) => {
  const viewer = me();
  need(viewer, "edit_company_profile", "Your role can read the company profile but not change it.");
  await saveFacts(viewer, body);
  return profileOut(getState(), viewer.companyId);
});

route("PATCH", "/companies/me/profile", async ({ body }) => {
  const viewer = me();
  need(viewer, "edit_company_profile", "Your role can read the company profile but not change it.");
  const sent = (body ?? {}) as Record<string, string | null>;
  await change((draft) => {
    const company = companyOf(draft, viewer.companyId);
    // A section not sent stays as it is; null clears it.
    if ("about_company" in sent) company.about = sent.about_company?.trim() ?? "";
    if ("work_life" in sent) company.culture = sent.work_life?.trim() ?? "";
    if ("benefits" in sent) company.benefits = sent.benefits?.trim() ?? "";
  });
  return profileOut(getState(), viewer.companyId);
});

/** Set the logo, or clear it; the job page then shows it, or the initials again. */
async function setLogo(logo: MoreWorkspace["logo"]) {
  const viewer = me();
  need(viewer, "edit_company_profile", "Your role can read the company profile but not change it.");
  await change((draft) => {
    (workspaceFor(draft, viewer.companyId) as MoreWorkspace).logo = logo;
  });
  return profileOut(getState(), viewer.companyId);
}

route("POST", "/companies/me/profile/logo", ({ form }) => {
  const upload = claimed(form, "company-logo");
  return setLogo({ key: upload.key, type: upload.contentType });
});

route("DELETE", "/companies/me/profile/logo", () => setLogo(undefined));

/** What the research step drafts for a sample company: written for the demo, from the company's own facts. */
function researched(s: DemoState, companyId: string) {
  const company = companyOf(s, companyId);
  const workspace = workspaceOf(s, companyId);
  const site = workspace?.website?.replace(/^https?:\/\//, "").replace(/\/$/, "");
  const where = company.location ? ` Its main office is in ${company.location}${workspace?.branches ? `, with teams in ${workspace.branches}` : ""}.` : "";
  return {
    status: "ready" as const,
    about_company: `${company.name} works in ${company.industry ? company.industry.toLowerCase() : "its industry"}.${where} ${company.about}`.trim(),
    work_life: company.culture
      ? `${company.culture} New joiners are given a named buddy for their first month and a written plan for their first ninety days.`
      : "Teams agree their plans in writing and review them every two weeks.",
    benefits: company.benefits
      ? `${company.benefits} Leave is shown on the careers page in days, not as a policy name.`
      : "The careers page lists health cover and leave; check them with the company before publishing.",
    sources: site ? [`https://${site}/about`, `https://${site}/careers`] : [],
    degraded: false,
    message: null,
    empty_state_keys: {},
    section_messages: {},
  };
}

route("POST", "/companies/me/profile/research", async ({ body }) => {
  const viewer = me();
  need(viewer, "edit_company_profile", "Your role can read the company profile but not change it.");
  await saveFacts(viewer, body);
  return reply(202, { task_id: `research-${viewer.companyId}`, profile: profileOut(getState(), viewer.companyId) });
});

route("GET", "/companies/me/profile/research/:task", ({ params }) => {
  const viewer = me();
  if (params.task !== `research-${viewer.companyId}`) throw refuse(404, "Research not found");
  return researched(getState(), viewer.companyId);
});

/* Compliance documents */

/** What the company has filed. A document whose file went with the tab is not filed: the page asks for it again. */
const filed = (companyId: string) => (workspaceOf(getState(), companyId)?.documents ?? []).filter((item) => !item.key || storedBlob(item.key));
const slots = (companyId: string) => documentSlots(filed(companyId));
const DOCUMENT_TYPES = documentSlots([]).map((slot) => slot.document_type);

route("GET", "/companies/me/compliance-documents", () => {
  const viewer = me();
  need(viewer, "view_compliance_documents", "Your role cannot see the company's documents.");
  return slots(viewer.companyId);
});

route("POST", "/companies/me/compliance-documents", async ({ form }) => {
  const viewer = me();
  need(viewer, "manage_compliance_documents", "Your role can read the company's documents but not file them.");
  const type = String(form?.get("document_type") ?? "") as ComplianceDocumentType;
  if (!DOCUMENT_TYPES.includes(type)) throw refuse(422, "Choose one of the six document types.");
  const upload = claimed(form, "compliance-document");
  await change((draft) =>
    fileDocument(draft, viewer.companyId, type, viewer.name, { fileName: upload.filename, size: upload.sizeBytes, key: upload.key }),
  );
  return reply(201, slots(viewer.companyId));
});

route("DELETE", "/companies/me/compliance-documents/:type", async ({ params }) => {
  const viewer = me();
  need(viewer, "manage_compliance_documents", "Your role can read the company's documents but not remove them.");
  await change((draft) => removeDocument(draft, viewer.companyId, params.type as ComplianceDocumentType));
  return slots(viewer.companyId);
});

route("GET", "/companies/me/compliance-documents/:type/download", ({ params }) => {
  const viewer = me();
  need(viewer, "view_compliance_documents", "Your role cannot see the company's documents.");
  const s = getState();
  const row = filed(viewer.companyId).find((item) => item.type === params.type);
  if (!row) throw refuse(404, "Document not found");
  const label = documentSlots([]).find((slot) => slot.document_type === params.type)?.label ?? "Document";
  const stored = row.key ? storedBlob(row.key) : undefined;
  return file(stored ?? textPdf([label, "", companyOf(s, viewer.companyId).name, `Filed by ${row.by}`, "", "Sample document. This company is invented."]), row.fileName, stored?.type || "application/pdf");
});

/* Leadership Intelligence */

const NOT_A_LEADER = "Leadership Intelligence is written by your company's leaders and department heads. Your role can read it but not write it.";
const NO_DEPARTMENT = "Your account has no department, so there is nothing to write yet. Ask your company's Super Admin to assign your department.";

const departmentRef = (name: string | null) => (name ? { id: name, name } : null);

function profileOfInput(input: LeadershipInput | undefined) {
  if (!input) return null;
  return {
    id: input.id,
    version: input.version,
    saved_by: input.savedBy,
    saved_at: input.at,
    goals: input.goals,
    requirements: input.requirements,
    ideal_person: input.ideal,
    lines_not_used: input.notUsed,
    used_ai_draft: input.usedDraft,
    on_behalf: Boolean(input.onBehalf),
  };
}

function leadershipMe(s: DemoState, viewer: StaffMember) {
  const canAuthor = holds(viewer, "author_leadership_intelligence");
  const missingDepartment = canAuthor && viewer.role === "functional_head" && !viewer.department;
  return {
    can_author: canAuthor && !missingDepartment,
    refusal: !canAuthor ? NOT_A_LEADER : missingDepartment ? NO_DEPARTMENT : null,
    author_label: canAuthor ? titleOf(viewer) : null,
    department: departmentRef(viewer.department),
    profile: canAuthor ? profileOfInput(leaderInput(s, viewer)) : null,
  };
}

route("GET", "/leadership/me", () => leadershipMe(getState(), me()));

route("PUT", "/leadership/me", async ({ body }) => {
  const viewer = me();
  const given = fields<{ goals: string; requirements: string; ideal_person: string; ai_draft_sources: string[] | null }>(body);
  await change((draft) =>
    saveLeadership(draft, viewer.id, {
      goals: given.goals?.trim() ?? "",
      requirements: given.requirements?.trim() ?? "",
      ideal: given.ideal_person?.trim() ?? "",
      usedDraft: Boolean(given.ai_draft_sources?.length),
    }),
  );
  return leadershipMe(getState(), viewer);
});

route("POST", "/leadership/me/draft", () => {
  const viewer = me();
  if (!holds(viewer, "author_leadership_intelligence")) throw refuse(403, NOT_A_LEADER);
  return reply(202, { task_id: `draft-${viewer.id}` });
});

/** A draft from what the company already wrote: its profile and its open jobs. Not presented as AI. */
route("GET", "/leadership/me/draft/:task", ({ params }) => {
  const viewer = me();
  if (params.task !== `draft-${viewer.id}`) throw refuse(404, "Draft not found");
  const s = getState();
  const company = companyOf(s, viewer.companyId);
  const jobs = s.jobs.filter((job) => job.companyId === viewer.companyId && job.status === "Open" && (!viewer.department || job.department === viewer.department));
  const whose = viewer.department ? `The ${viewer.department} team` : company.name;
  return {
    status: "drafted",
    fields: {
      goals: `${whose} is hiring for ${jobs.length ? jobs.map((job) => job.title).join(", ") : "its next roles"}.\nEvery new person should make the work easier to hand over, not harder.`,
      requirements: `${company.culture || "Decisions are written down so others can act on them."}\nShow work that was finished and kept running, not only started.`,
      ideal_person: jobs.length
        ? `Can take one piece of work in ${jobs[0].department} from a written brief to a result the team uses within three months.`
        : "Can take one piece of work from a written brief to a result the team uses within three months.",
    },
    sources: [
      { key: "company_profile", label: "Your company profile" },
      ...(jobs.length ? [{ key: "open_jobs", label: "Your open jobs" }] : []),
    ],
    message: "The demo drafts this from your company profile and open jobs. Read it and change it before you save.",
    generated_by_ai: false,
  };
});

/** The leadership roles nobody holds, for an administrator to complete. */
const seatsOut = (s: DemoState, viewer: StaffMember) => ({
  seats: emptySeats(s, viewer.companyId).map((name) => {
    const input = seatInput(s, viewer.companyId, name);
    // What a leader wrote themselves stays theirs: only that it exists, and when.
    const readable = input?.onBehalf || holds(viewer, "view_leadership_intelligence");
    return {
      label: name ? `Head of ${name}` : "Company leader",
      department: departmentRef(name),
      saved_at: input?.at ?? null,
      profile: readable ? profileOfInput(input) : null,
    };
  }),
});
const NOT_AN_ADMINISTRATOR = "Only a company administrator completes an input for an empty role.";

route("GET", "/leadership/on-behalf", () => {
  const viewer = me();
  need(viewer, "complete_evaluation_inputs", NOT_AN_ADMINISTRATOR);
  return seatsOut(getState(), viewer);
});

route("PUT", "/leadership/on-behalf", async ({ body }) => {
  const viewer = me();
  need(viewer, "complete_evaluation_inputs", NOT_AN_ADMINISTRATOR);
  const given = fields<{ department_id: string | null; goals: string; requirements: string; ideal_person: string }>(body);
  await change((draft) =>
    saveOnBehalf(draft, viewer.id, given.department_id ?? null, {
      goals: given.goals?.trim() ?? "",
      requirements: given.requirements?.trim() ?? "",
      ideal: given.ideal_person?.trim() ?? "",
      usedDraft: false,
    }),
  );
  return seatsOut(getState(), viewer);
});

route("GET", "/leadership/company", () => {
  const viewer = me();
  need(viewer, "view_leadership_intelligence", NOT_A_LEADER);
  const s = getState();
  const leaders = leadersOf(s, viewer.companyId);
  const departments = (workspaceOf(s, viewer.companyId)?.departments ?? []).flatMap((name) => {
    const [head] = headsOf(s, viewer.companyId, name);
    const input = s.leadership.find((item) => item.companyId === viewer.companyId && item.department === name);
    if (!head && !input) return [];
    return [{ label: head ? titleOf(head) : "Functional Head", name: head?.name ?? "", department: departmentRef(name), profile: profileOfInput(input) }];
  });
  return {
    company: leaders.company.map((leader) => ({ label: titleOf(leader), name: leader.name, department: null, profile: profileOfInput(leaderInput(s, leader)) })),
    departments,
  };
});

/* Support: the customer's own conversations */

const lastAt = (thread: SupportCase) => thread.messages.at(-1)?.created_at ?? thread.createdAt;

const threadOut = (thread: SupportCase) => ({
  id: thread.id,
  subject: thread.subject,
  status: thread.status,
  created_at: thread.createdAt,
  last_message_at: lastAt(thread),
  message_count: thread.messages.length,
});

function ownThread(s: DemoState, viewer: StaffMember, id: string): SupportCase {
  const thread = s.supportThreads.find((item) => item.id === id && item.companyId === viewer.companyId);
  if (!thread) throw refuse(404, "Thread not found");
  return thread;
}

function supporter(): StaffMember {
  const viewer = me();
  need(viewer, "open_support_threads", "Your role cannot write to support.");
  return viewer;
}

route("GET", "/support/threads", ({ query }) => {
  const viewer = supporter();
  const page = Math.max(1, Number(query.get("page") ?? 1) || 1);
  const size = Math.max(1, Number(query.get("page_size") ?? 20) || 20);
  const all = getState()
    .supportThreads.filter((item) => item.companyId === viewer.companyId)
    .sort((a, b) => lastAt(b).localeCompare(lastAt(a)));
  const pages = Math.max(1, Math.ceil(all.length / size));
  return {
    items: all.slice((page - 1) * size, page * size).map(threadOut),
    total: all.length,
    page,
    page_size: size,
    total_pages: pages,
    has_next: page < pages,
    has_previous: page > 1,
  };
});

route("GET", "/support/threads/:id", ({ params }) => {
  const thread = ownThread(getState(), supporter(), params.id);
  return { ...threadOut(thread), messages: thread.messages };
});

route("POST", "/support/threads", async ({ body }) => {
  const viewer = supporter();
  const given = fields<{ subject: string; body: string }>(body);
  if (!given.subject?.trim() || !given.body?.trim()) throw refuse(422, "Write a subject and a message.");
  let id = "";
  await change((draft) => {
    id = openSupport(draft, viewer.id, given.subject ?? "", given.body ?? "");
  });
  const thread = ownThread(getState(), viewer, id);
  return reply(201, { ...threadOut(thread), messages: thread.messages });
});

route("POST", "/support/threads/:id/messages", async ({ params, body }) => {
  const viewer = supporter();
  const text = fields<{ body: string }>(body).body?.trim();
  if (!text) throw refuse(422, "Write a message.");
  ownThread(getState(), viewer, params.id);
  await change((draft) => replySupport(draft, params.id, "customer", viewer.name, text));
  return reply(201, ownThread(getState(), viewer, params.id).messages.at(-1));
});

/* Each person's own mailbox (W-70) */

const PROVIDERS = ["google", "microsoft"] as const;
const mailboxId = (viewer: StaffMember) => `mailbox-${viewer.id}`;

route("GET", "/mailboxes", () => {
  const viewer = me();
  const own = viewer.mailbox;
  return {
    mailboxes: own
      ? [{ id: mailboxId(viewer), provider: own.provider, email: own.email, display_name: viewer.name, status: "active", reads_replies: true, needs_reconnect: false }]
      : [],
    available: [...PROVIDERS],
  };
});

/** The provider's consent screen is simulated as approved: the mailbox connects at once. */
route("POST", "/mailboxes/connect", async ({ body }) => {
  const viewer = me();
  need(viewer, "connect_own_mailbox", "Your role cannot connect a mailbox.");
  const provider = fields<{ provider: string }>(body).provider;
  if (!PROVIDERS.includes(provider as (typeof PROVIDERS)[number])) throw refuse(422, "Choose Google or Microsoft.");
  await change((draft) => {
    const self = draft.staff.find((item) => item.id === viewer.id);
    if (self) self.mailbox = { email: viewer.email, provider: provider as string };
  });
  // The card accepts only an https address; on the laptop's http demo host the page says so and the mailbox is connected on reload.
  return { authorization_url: `${origin()}/org/settings/email?mailbox=connected&replies=on` };
});

route("DELETE", "/mailboxes/:id", async ({ params }) => {
  const viewer = me();
  if (params.id !== mailboxId(viewer) || !viewer.mailbox) throw refuse(404, "Mailbox not found");
  await change((draft) => {
    const self = draft.staff.find((item) => item.id === viewer.id);
    if (self) self.mailbox = null;
  });
  return reply(204);
});

/* Changing a password: the code is simulated, and nothing is stored */

route("POST", "/auth/password-change/request", () => {
  const { user } = requireSession();
  return { message: `We sent a six-digit code to ${user.email}. In the demo, any six digits work.` };
});

route("POST", "/auth/password-change/verify", ({ body }) => {
  requireSession();
  if (!/^\d{6}$/.test(fields<{ code: string }>(body).code?.trim() ?? "")) throw refuse(422, "Enter the six-digit code from the email.");
  return { change_token: "demo-password-change" };
});

route("POST", "/auth/password-change/complete", ({ body }) => {
  requireSession();
  const given = fields<{ change_token: string; password: string }>(body);
  if (given.change_token !== "demo-password-change") throw refuse(410, "This code has expired. Ask for a new one.");
  passwordRule(given.password);
  return { message: "Your password was changed." };
});
