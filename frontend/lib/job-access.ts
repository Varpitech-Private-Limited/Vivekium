/**
 * The access contract the screens read (docs/architecture/
 * JOB_ACCESS_AND_INTELLIGENCE.md section 2): who is on a job, what they may do
 * there, each role's limits, and approvals.
 *
 * Types and pure rules only. The calls are in `job-access-client.ts`; the demo
 * answers the same interfaces from the browser, so this file and
 * `components/access/` may not import `lib/api`.
 */
import { CAP } from "@/lib/permissions";

/** One permission of one person on one job, in the server's words. */
export interface JobPermission {
  code: string;
  label: string;
  /** The area it is listed under. */
  group: string;
  allowed: boolean;
  /** `job` was set for this person on this job; the rest follow their role. */
  source: "template" | "job" | "ceiling";
  /** Why it cannot be changed by the person looking, or null. */
  locked_reason: string | null;
  /** Whether the person looking may switch it on. Switching off needs no more. */
  can_grant: boolean;
}

export interface JobTeamMember {
  assignment_id: string;
  user_id: string;
  name: string;
  email: string | null;
  title: string;
  job_role: string;
  job_role_label: string;
  permissions: JobPermission[];
  assigned_at: string;
  assigned_by_name: string | null;
  can_edit: boolean;
}

export interface JobTeam {
  members: JobTeamMember[];
  can_manage: boolean;
  job_roles: { key: string; label: string }[];
}

export interface Colleague {
  user_id: string;
  name: string;
  email: string | null;
  title: string;
  /** The job role their account role serves in. */
  suggested_job_role: string | null;
}

export interface TeamChange {
  job_role: string;
  /** Only what was changed: everything else stays as it is. */
  permissions: Record<string, boolean>;
}

/** The team of one job. */
export interface JobTeamClient {
  team(): Promise<JobTeam>;
  candidates(query: string): Promise<Colleague[]>;
  /** The role's defaults, as they would be for this person. */
  template(jobRole: string, userId?: string): Promise<JobPermission[]>;
  add(body: TeamChange & { user_id: string }): Promise<unknown>;
  update(assignmentId: string, body: TeamChange): Promise<unknown>;
  remove(assignmentId: string): Promise<unknown>;
}

/** What the person may do on one job. */
export interface JobAccess {
  permissions: string[];
  job_role: string | null;
  reach: "assigned" | "company";
}

export interface RoleLimits {
  role: string;
  label: string;
  can_edit: boolean;
  capabilities: {
    code: string;
    label: string;
    group: string;
    allowed_by_product: boolean;
    denied: boolean;
  }[];
}

export interface AccessPolicy {
  requisition_approval_required: boolean;
  framework_approval_required: boolean;
  decision_approval_required: boolean;
  requester_may_approve: boolean;
}

/** The company's own rules above every job. */
export interface CompanyAccessClient {
  limits(): Promise<RoleLimits[]>;
  saveLimits(role: string, denied: string[]): Promise<unknown>;
  policy(): Promise<AccessPolicy>;
  savePolicy(policy: AccessPolicy): Promise<AccessPolicy>;
}

export type WorkflowType = "requisition" | "framework" | "hiring_decision" | "offer";

/** The product's own names for them (docs: recruiter vocabulary). */
export const WORKFLOW_LABELS: Record<WorkflowType, string> = {
  requisition: "Requisition",
  framework: "Skills and outcomes",
  hiring_decision: "Final hiring decision",
  offer: "Offer",
};

export interface Approval {
  id: string;
  workflow_type: WorkflowType;
  job_id: string;
  job_title: string;
  /** The application it is about, for a hiring decision or an offer. */
  link_id: string | null;
  candidate_name: string | null;
  requested_by_name: string | null;
  requested_at: string;
  due_at: string | null;
  status: "pending" | "approved" | "returned" | "cancelled";
  sequence: number;
  /** The person looking is the approver; otherwise they asked for it. */
  mine: boolean;
  /** Theirs, and its turn has come. */
  can_decide: boolean;
  approver_name: string | null;
  reason: string | null;
}

export interface ApprovalsClient {
  mine(): Promise<Approval[]>;
  decide(id: string, decision: "approved" | "returned", reason?: string): Promise<unknown>;
}

export type Approver = Pick<Colleague, "user_id" | "name" | "title">;

/** The approvals of one job, or of one application on it. */
export interface JobApprovalsClient {
  policy(): Promise<AccessPolicy>;
  requests(): Promise<Approval[]>;
  /** The colleagues who can give this approval on this job. */
  approvers(workflow: WorkflowType): Promise<Approver[]>;
  request(workflow: WorkflowType, approverIds: string[]): Promise<unknown>;
}

export const APPROVAL_STATUS: Record<Approval["status"], string> = {
  pending: "Waiting",
  approved: "Approved",
  returned: "Returned",
  cancelled: "Cancelled",
};

/** Any of these opens the approvals page. */
export const APPROVE_CAPABILITIES = [
  CAP.approveRequisition,
  CAP.approveFramework,
  CAP.approveDecision,
];

/** What to send for a person: every answer now shown that they do not have yet. */
export function changedPermissions(
  before: JobPermission[],
  shown: Record<string, boolean>
): Record<string, boolean> {
  return Object.fromEntries(
    before
      .filter(({ code, allowed }) => (shown[code] ?? allowed) !== allowed)
      .map(({ code }) => [code, shown[code]])
  );
}

/** Rows under the area the server gave each, in the server's order. */
export function byGroup<T extends { group: string }>(rows: T[]): [string, T[]][] {
  const groups = new Map<string, T[]>();
  for (const row of rows) groups.set(row.group, [...(groups.get(row.group) ?? []), row]);
  return [...groups];
}

export const errorStatus = (error: unknown): number | undefined =>
  (error as { status?: number } | null)?.status;

export const errorText = (error: unknown): string =>
  error instanceof Error ? error.message : "That did not work. Try again.";
