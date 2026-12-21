/** The access contract's calls. Shapes and rules: `lib/job-access.ts`. */
import { apiDelete, apiGet, apiPatch, apiPost, apiPut } from "@/lib/api";
import type {
  AccessPolicy,
  Approval,
  ApprovalsClient,
  Approver,
  Colleague,
  CompanyAccessClient,
  JobApprovalsClient,
  JobPermission,
  JobTeam,
  JobTeamClient,
  RoleLimits,
} from "@/lib/job-access";

export function jobTeamClient(jobId: string): JobTeamClient {
  const base = `/jobs/${jobId}/team`;
  return {
    team: () => apiGet<JobTeam>(base),
    candidates: (query) =>
      apiGet<Colleague[]>(`${base}/candidates?q=${encodeURIComponent(query)}`),
    template: (jobRole, userId) =>
      apiGet<{ permissions: JobPermission[] }>(
        `${base}/template/${jobRole}${userId ? `?user_id=${userId}` : ""}`
      ).then(
        (answer) => answer.permissions
      ),
    add: (body) => apiPost(base, body),
    update: (assignmentId, body) => apiPatch(`${base}/${assignmentId}`, body),
    remove: (assignmentId) => apiDelete(`${base}/${assignmentId}`),
  };
}

const ACCESS = "/companies/me/access";

export const companyAccessClient: CompanyAccessClient = {
  limits: () => apiGet<{ roles: RoleLimits[] }>(`${ACCESS}/ceilings`).then((answer) => answer.roles),
  saveLimits: (role, denied) => apiPut(`${ACCESS}/ceilings`, { role, denied }),
  policy: () => apiGet<AccessPolicy>(`${ACCESS}/policy`),
  savePolicy: (policy) => apiPut<AccessPolicy>(`${ACCESS}/policy`, policy),
};

/** `linkId` narrows it to one application, for the final hiring decision. */
export function jobApprovalsClient(jobId: string, linkId?: string): JobApprovalsClient {
  return {
    policy: companyAccessClient.policy,
    requests: () =>
      apiGet<{ items: Approval[] }>(`/approvals?mine=false&job_id=${jobId}`).then((answer) =>
        answer.items.filter((item) => item.link_id === (linkId ?? null))
      ),
    approvers: (workflow) =>
      apiGet<Approver[]>(`/jobs/${jobId}/approvers?workflow_type=${workflow}`),
    request: (workflow_type, approver_user_ids) =>
      apiPost(`/jobs/${jobId}/approvals`, {
        workflow_type,
        approver_user_ids,
        ...(linkId ? { link_id: linkId } : {}),
      }),
  };
}

export const approvalsClient: ApprovalsClient = {
  mine: () => apiGet<{ items: Approval[] }>("/approvals?mine=true").then((answer) => answer.items),
  decide: (id, decision, reason) =>
    apiPost(`/approvals/${id}/decide`, reason ? { decision, reason } : { decision }),
};
