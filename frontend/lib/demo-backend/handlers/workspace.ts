// Demo backend routes: the Company Workspace's team, departments, permissions,
// invitations, role limits, approval rules and approvals. The rest of the
// workspace is in workspace-company.ts and workspace-billing.ts. See ../README.md.
import { demoApprovals, demoCompanyAccess, demoJobApprovals } from "@/lib/demo-sim/access";
import { findJob } from "@/lib/demo-sim/actions";
import { staffInvitation } from "@/lib/demo-sim/hiring";
import { getState } from "@/lib/demo-sim/store";
import type { DemoState } from "@/lib/demo-sim/types";
import {
  CAPABILITIES, acceptInvite, addDepartment, byRole, canEverHold, companyName, departmentsOf, editStaff, findStaff, holds, inviteStaff,
  manages, removeDepartment, renameDepartment, resendInvite, setActive, setPins, teamOf, transferOwnership,
  type StaffMember,
} from "@/lib/demo-sim/workspace";
import type { AccessPolicy, Approval } from "@/lib/job-access";
import { COMPANY_ROLE_LABELS, manageableRoles } from "@/lib/staff-roles";
import type { StaffRole } from "@/lib/types";
import { refuse, reply, route } from "../router";
import { signIn } from "../session";
import { requireSession } from "./auth";
import { approvalsFor } from "./jobs-shared";
import { attempt, change, fields, me, need, origin, passwordRule } from "./workspace-shared";
import "./workspace-company";
import "./workspace-billing";

const WEEK = 7 * 86_400_000;

/** When the open invitation was sent, and by whom, from the team's own history. */
function invitation(s: DemoState, member: StaffMember) {
  const entry = s.audit.find((item) => item.companyId === member.companyId && item.target === member.name && /^Invit/.test(item.summary));
  return { at: entry?.at ?? null, by: entry?.actor ?? null };
}

/** One row of GET /companies/me/staff (`StaffOut`). */
function staffOut(s: DemoState, viewer: StaffMember, member: StaffMember, extra: { invite_link?: string; email_dispatch?: "queued" } = {}) {
  const sent = member.status === "invited" ? invitation(s, member).at : null;
  return {
    id: member.id,
    email: member.email,
    full_name: member.name,
    phone: member.phone || null,
    role: member.role,
    role_title: member.roleTitle ?? null,
    status: member.status,
    approval_level: null,
    department_id: member.department,
    department_name: member.department,
    can_manage: viewer.id !== member.id && manages(viewer, member),
    created_at: null,
    invite_status: member.joined ? "accepted" : member.status === "invited" ? "pending" : null,
    invite_sent_at: sent,
    invite_expires_at: sent ? new Date(Date.parse(sent) + WEEK).toISOString() : null,
    invite_link: extra.invite_link ?? null,
    email_dispatch: extra.email_dispatch ?? null,
  };
}

const inviteLink = (id: string) => `${origin()}/join?invite=${encodeURIComponent(id)}`;

function colleague(s: DemoState, viewer: StaffMember, id: string): StaffMember {
  const member = findStaff(s, id);
  if (!member || member.companyId !== viewer.companyId) throw refuse(404, "This person is not in your company.");
  return member;
}

interface StaffBody {
  email: string;
  full_name: string;
  phone: string | null;
  role: StaffRole;
  role_title: string | null;
  department_id: string | null;
}

/* The team */

route("GET", "/companies/me/staff", () => {
  const viewer = me();
  need(viewer, "view_staff", "Your role cannot see the team.");
  const s = getState();
  return teamOf(s, viewer.companyId).map((member) => staffOut(s, viewer, member));
});

route("GET", "/companies/me/staff/audit", ({ query }) => {
  const viewer = me();
  need(viewer, "view_staff_audit", "Your role cannot read the team's history.");
  const offset = Math.max(0, Number(query.get("offset") ?? 0) || 0);
  const rows = getState()
    .audit.filter((entry) => entry.companyId === viewer.companyId)
    .sort((a, b) => b.at.localeCompare(a.at));
  return {
    entries: rows.slice(offset, offset + 25).map((entry) => ({
      id: entry.id, at: entry.at, action: "staff_change", summary: entry.summary, actor_name: entry.actor, target_name: entry.target,
    })),
    has_more: rows.length > offset + 25,
  };
});

route("POST", "/companies/me/staff", async ({ body }) => {
  const viewer = me();
  const given = fields<StaffBody>(body);
  let id = "";
  await change((draft) => {
    id = inviteStaff(draft, viewer.id, {
      name: given.full_name ?? "",
      email: given.email ?? "",
      phone: given.phone ?? "",
      role: given.role as StaffRole,
      roleTitle: given.role_title ?? undefined,
      department: given.department_id ?? null,
    });
  });
  const s = getState();
  return reply(201, staffOut(s, viewer, findStaff(s, id) as StaffMember, { invite_link: inviteLink(id), email_dispatch: "queued" }));
});

route("PUT", "/companies/me/staff/:id", async ({ params, body }) => {
  const viewer = me();
  const given = fields<StaffBody>(body);
  await change((draft) =>
    editStaff(draft, viewer.id, params.id, {
      name: given.full_name ?? "",
      phone: given.phone ?? "",
      role: given.role as StaffRole,
      roleTitle: given.role_title ?? undefined,
      department: given.department_id ?? null,
    }),
  );
  const s = getState();
  return staffOut(s, viewer, colleague(s, viewer, params.id));
});

/** Deactivating keeps the person and their history; reactivating gives the account back. */
for (const [method, path, active] of [["DELETE", "/companies/me/staff/:id", false], ["POST", "/companies/me/staff/:id/reactivate", true]] as const) {
  route(method, path, async ({ params }) => {
    const viewer = me();
    await change((draft) => setActive(draft, viewer.id, params.id, active));
    const s = getState();
    return staffOut(s, viewer, colleague(s, viewer, params.id));
  });
}

route("POST", "/companies/me/staff/:id/resend-invite", async ({ params }) => {
  const viewer = me();
  await change((draft) => resendInvite(draft, viewer.id, params.id));
  const s = getState();
  return staffOut(s, viewer, colleague(s, viewer, params.id), { invite_link: inviteLink(params.id), email_dispatch: "queued" });
});

route("POST", "/companies/me/staff/:id/transfer-ownership", async ({ params }) => {
  const viewer = me();
  await change((draft) => transferOwnership(draft, viewer.id, params.id));
  const s = getState();
  return staffOut(s, findStaff(s, viewer.id) as StaffMember, colleague(s, viewer, params.id));
});

/* One person's permissions (the permission matrix) */

function permissionsOut(s: DemoState, viewer: StaffMember, target: StaffMember) {
  const asActive = { ...target, status: "active" as const };
  return {
    user_id: target.id,
    role: target.role,
    full_name: target.name,
    email: target.email,
    all_capabilities: CAPABILITIES.filter((name) => canEverHold(target.role, name)),
    role_defaults: CAPABILITIES.filter((name) => byRole(target.role, name)),
    overrides: { ...target.pins },
    effective: CAPABILITIES.filter((name) => holds(asActive, name)),
    role_label: COMPANY_ROLE_LABELS[target.role],
    grantable: CAPABILITIES.filter((name) => holds(viewer, name)),
  };
}

route("GET", "/companies/me/staff/:id/permissions", ({ params }) => {
  const viewer = me();
  const s = getState();
  const target = colleague(s, viewer, params.id);
  if (viewer.id === target.id || !manages(viewer, target)) throw refuse(403, "You can only manage people below your own level.");
  return permissionsOut(s, viewer, target);
});

route("PATCH", "/companies/me/staff/:id/permissions", async ({ params, body }) => {
  const viewer = me();
  const { overrides } = fields<{ overrides: Record<string, boolean> }>(body);
  await change((draft) => setPins(draft, viewer.id, params.id, overrides ?? {}));
  const s = getState();
  return permissionsOut(s, viewer, colleague(s, viewer, params.id));
});

/* Departments: the department's name is its id here */

const department = (name: string, active = true) => ({ id: name, name, is_active: active });

route("GET", "/companies/departments", () => departmentsOf(getState(), me().companyId).map((name) => department(name)));

route("POST", "/companies/departments", async ({ body }) => {
  const viewer = me();
  const name = (fields<{ name: string }>(body).name ?? "").trim().replace(/\s+/g, " ");
  await change((draft) => addDepartment(draft, viewer.id, name));
  return reply(201, department(name));
});

route("PUT", "/companies/departments/:id", async ({ params, body }) => {
  const viewer = me();
  const name = (fields<{ name: string }>(body).name ?? "").trim().replace(/\s+/g, " ");
  if (!departmentsOf(getState(), viewer.companyId).includes(params.id)) throw refuse(404, "Department not found");
  await change((draft) => renameDepartment(draft, viewer.id, params.id, name));
  return department(name);
});

route("DELETE", "/companies/departments/:id", async ({ params }) => {
  const viewer = me();
  if (!departmentsOf(getState(), viewer.companyId).includes(params.id)) throw refuse(404, "Department not found");
  await change((draft) => removeDepartment(draft, viewer.id, params.id));
  return department(params.id, false);
});

/* Invitations: the /join page, before anybody is signed in */

/** The token is the person's id, or the id of the invitation email in the demo mailbox. */
function openInvitation(s: DemoState, token: string): StaffMember {
  const member = s.staff.find((item) => item.id === token) ?? staffInvitation(s, token)?.member;
  if (!member || member.status !== "invited") throw refuse(410, "This invitation was already used or is no longer open. Ask your company to send a new one.");
  return member;
}

route("GET", "/companies/invites/:token", ({ params }) => {
  const s = getState();
  const member = openInvitation(s, params.token);
  const sent = invitation(s, member);
  return {
    email: member.email,
    full_name: member.name,
    role: member.role,
    role_title: member.roleTitle ?? null,
    company_name: companyName(s, member.companyId),
    invited_by_name: sent.by,
    expires_at: new Date(Date.parse(sent.at ?? new Date().toISOString()) + WEEK).toISOString(),
    status: "pending",
  };
});

/** A password made here is checked and then forgotten: the demo signs in by choosing a person. */
route("POST", "/companies/invites/:token/setup-password", async ({ params, body }) => {
  const given = fields<{ password: string; full_name: string | null }>(body);
  const member = openInvitation(getState(), params.token);
  passwordRule(given.password);
  await change((draft) => acceptInvite(draft, member.id, given.full_name ?? undefined));
  signIn({ portal: "company", personaId: member.id });
  return requireSession();
});

route("POST", "/companies/invites/:token/accept", async ({ params }) => {
  requireSession();
  const s = getState();
  const member = openInvitation(s, params.token);
  await change((draft) => acceptInvite(draft, member.id));
  signIn({ portal: "company", personaId: member.id });
  return { accepted: true, role: member.role, company_name: companyName(s, member.companyId) };
});

/* Role limits and approval rules (company-wide) */

route("GET", "/companies/me/access/ceilings", async () => {
  me();
  return { roles: await demoCompanyAccess.limits() };
});

route("PUT", "/companies/me/access/ceilings", async ({ body }) => {
  const viewer = me();
  const { role, denied } = fields<{ role: StaffRole; denied: string[] }>(body);
  if (!role || !manageableRoles(viewer.role).includes(role)) throw refuse(403, "You can only set limits for roles below your own level.");
  await attempt(() => demoCompanyAccess.saveLimits(role, denied ?? []));
  return { roles: await demoCompanyAccess.limits() };
});

route("GET", "/companies/me/access/policy", () => {
  me();
  return demoCompanyAccess.policy();
});

route("PUT", "/companies/me/access/policy", ({ body }) => {
  me();
  return attempt(() => demoCompanyAccess.savePolicy(body as AccessPolicy));
});

/* Approvals */

/** Every request in the viewer's company, or one job's, in the product's shape. */
async function companyRequests(viewer: StaffMember, jobId: string | null): Promise<Approval[]> {
  const s = getState();
  const groups = new Map<string, [string, string | null]>();
  for (const item of s.access.approvals) {
    if (jobId && item.jobId !== jobId) continue;
    if (findJob(s, item.jobId)?.companyId !== viewer.companyId) continue;
    groups.set(`${item.jobId} ${item.applicationId}`, [item.jobId, item.applicationId]);
  }
  const lists = await Promise.all([...groups.values()].map(([job, link]) => demoJobApprovals(job, link).requests()));
  return lists.flat().sort((a, b) => b.requested_at.localeCompare(a.requested_at) || a.sequence - b.sequence);
}

route("GET", "/approvals", async ({ query }) => {
  const viewer = me();
  if (query.get("mine") !== "false") return { items: approvalsFor(getState(), viewer, await demoApprovals.mine()) };
  const jobId = query.get("job_id");
  if (jobId && findJob(getState(), jobId)?.companyId !== viewer.companyId) throw refuse(404, "Job not found");
  return { items: approvalsFor(getState(), viewer, await companyRequests(viewer, jobId)) };
});

route("POST", "/approvals/:id/decide", async ({ params, body }) => {
  me();
  const { decision, reason } = fields<{ decision: "approved" | "returned"; reason: string }>(body);
  if (decision !== "approved" && decision !== "returned") throw refuse(422, "Approve the request, or return it with a reason.");
  if (decision === "returned" && !reason?.trim()) throw refuse(422, "Say why you are returning it, so the person who asked can fix it.");
  await attempt(() => demoApprovals.decide(params.id, decision, reason?.trim() || undefined));
  const done = (await demoApprovals.mine()).find((item) => item.id === params.id);
  if (!done) throw refuse(404, "Approval not found");
  return done;
});

