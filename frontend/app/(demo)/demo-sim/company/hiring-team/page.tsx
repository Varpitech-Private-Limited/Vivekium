"use client";

import * as React from "react";
import { Crown, History, Pencil, Plus, RefreshCw, ShieldCheck, UserCheck } from "lucide-react";

import { ApprovalPolicyCard, RoleLimitsCard } from "@/components/access/company-access";
import { ConfirmButton } from "@/components/confirm-button";
import { EmptyState } from "@/components/page-primitives";
import { ReadOnlyNotice } from "@/components/permission-notice";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { demoCompanyAccess } from "@/lib/demo-sim/access";
import { moment } from "@/lib/demo-sim/format";
import {
  acceptInvite,
  manages,
  resendInvite,
  setActive,
  teamOf,
  titleOf,
  transferOwnership,
  type StaffMember,
} from "@/lib/demo-sim/workspace";
import { CompanyPage, useRun, useWorkspace } from "../../_components/workspace";
import { DepartmentsSection } from "./departments-section";
import { PermissionsDialog } from "./permissions-dialog";
import { StaffDialog } from "./staff-dialog";

const STATUS = { active: "Active", invited: "Invited", disabled: "Deactivated" } as const;

export default function StaffPage() {
  const { state, me, can } = useWorkspace();
  const { busy, run } = useRun();
  const [dialog, setDialog] = React.useState<{ kind: "person" | "permissions"; member: StaffMember | null } | null>(null);
  const team = me ? teamOf(state, me.companyId) : [];
  const canManage = can("manage_staff");
  const canSetRules = can("assign_roles");
  const changes = state.audit.filter((entry) => entry.team && entry.companyId === me?.companyId);
  const activeCount = team.filter((member) => member.status !== "disabled").length;
  if (!me) return null;

  const controls = (member: StaffMember) => (
    <div className="flex flex-wrap gap-2">
      <Button variant="outline" size="sm" disabled={busy} aria-label={`Edit ${member.name}`} onClick={() => setDialog({ kind: "person", member })}>
        <Pencil aria-hidden="true" /> Edit
      </Button>
      <Button variant="outline" size="sm" disabled={busy} aria-label={`Permissions for ${member.name}`} onClick={() => setDialog({ kind: "permissions", member })}>
        <ShieldCheck aria-hidden="true" /> Permissions
      </Button>
      {member.status === "invited" ? (
        <>
          <Button variant="outline" size="sm" disabled={busy} aria-label={`Send the invitation to ${member.name} again`} onClick={() => void run((draft) => resendInvite(draft, me.id, member.id), { title: "Invitation sent again", description: "See it under Every email, from the demo's front page." })}>
            <RefreshCw aria-hidden="true" /> Resend
          </Button>
          <Button variant="outline" size="sm" disabled={busy} aria-label={`Demo: accept the invitation as ${member.name}`} onClick={() => void run((draft) => acceptInvite(draft, member.id), { title: `${member.name} has joined`, description: "You can now view the workspace as them." })}>
            <UserCheck aria-hidden="true" /> Demo: accept invitation
          </Button>
        </>
      ) : null}
      {member.status === "disabled" ? (
        <Button variant="outline" size="sm" disabled={busy} aria-label={`Reactivate ${member.name}`} onClick={() => void run((draft) => setActive(draft, me.id, member.id, true), { title: "Team member reactivated", description: member.name })}>
          Reactivate
        </Button>
      ) : (
        <ConfirmButton
          variant="outline"
          size="sm"
          disabled={busy}
          aria-label={`Deactivate ${member.name}`}
          title={`Deactivate ${member.name}?`}
          description="They lose access to this workspace immediately. Their jobs, notes and history stay. You can reactivate them later."
          confirmLabel="Deactivate"
          onConfirm={() => void run((draft) => setActive(draft, me.id, member.id, false), { title: "Team member deactivated", description: member.name })}
        >
          Deactivate
        </ConfirmButton>
      )}
      {member.status === "active" && can("transfer_ownership") ? (
        <ConfirmButton
          variant="outline"
          size="sm"
          disabled={busy}
          aria-label={`Transfer ownership to ${member.name}`}
          title={`Make ${member.name} the Company Owner?`}
          description="They take over the company's one owner account and you become a Company Admin, who cannot manage leaders or other admins. Only the new owner can give it back."
          confirmLabel="Transfer ownership"
          onConfirm={() => void run((draft) => transferOwnership(draft, me.id, member.id), { title: `${member.name} is now the Company Owner`, description: "You are now a Company Admin." })}
        >
          <Crown aria-hidden="true" /> Transfer ownership
        </ConfirmButton>
      ) : null}
    </div>
  );

  return (
    <CompanyPage
      title="Hiring Team"
      needs={["view_staff"]}
      description={`${activeCount} team member${activeCount === 1 ? "" : "s"} with an account.${canManage ? " Manage roles and permissions for the people below your level." : ""}`}
      actions={
        canManage ? (
          <Button onClick={() => setDialog({ kind: "person", member: null })}>
            <Plus aria-hidden="true" /> Add team member
          </Button>
        ) : null
      }
    >
      <ReadOnlyNotice
        canEdit={canManage}
        resource="the team"
        className="mb-6"
        message={`You are ${titleOf(me)}. Only the Company Owner, a Company Admin and the HR Head can invite people, change roles or permissions, and deactivate accounts.`}
      />
      {canManage && me.role !== "client" ? <p className="mb-6 max-w-prose text-sm">You manage people below your own level. The Company Owner looks after admins, the HR Head and leaders.</p> : null}
      <DepartmentsSection me={me} />
      <Tabs defaultValue="team">
        <TabsList className="h-auto max-w-full flex-wrap justify-start">
          <TabsTrigger value="team">Team</TabsTrigger>
          {canSetRules ? <TabsTrigger value="limits">Role limits</TabsTrigger> : null}
          {canSetRules ? <TabsTrigger value="approvals">Approvals</TabsTrigger> : null}
          {can("view_staff_audit") ? <TabsTrigger value="audit">Audit log</TabsTrigger> : null}
        </TabsList>
        {canSetRules ? <TabsContent value="limits"><RoleLimitsCard client={demoCompanyAccess} /></TabsContent> : null}
        {canSetRules ? <TabsContent value="approvals"><ApprovalPolicyCard client={demoCompanyAccess} /></TabsContent> : null}
        <TabsContent value="team">
          <ul className="divide-y divide-border rounded-xl border border-border bg-surface" aria-label="Team members">
            {team.map((member) => {
              return (
                <li key={member.id} className="space-y-3 p-4 sm:p-5">
                  <div className="flex flex-wrap items-start justify-between gap-3">
                    <div className="min-w-0 text-sm">
                      <p className="text-subheading font-semibold">{member.name}{member.id === me.id ? " (you)" : ""}</p>
                      <p className="break-all">{member.email}</p>
                      {member.department ? <p className="mt-1">{member.department}</p> : null}
                    </div>
                    <div className="flex flex-wrap gap-2">
                      <Badge variant="brand">{titleOf(member)}</Badge>
                      <Badge variant="outline">{STATUS[member.status]}</Badge>
                    </div>
                  </div>
                  {manages(me, member) ? controls(member) : null}
                </li>
              );
            })}
          </ul>
        </TabsContent>
        {can("view_staff_audit") ? (
          <TabsContent value="audit">
            {changes.length === 0 ? (
              <EmptyState icon={History} title="No team changes yet" description="Invitations, role changes and account changes will be listed here." />
            ) : (
              <ol aria-label="Team changes, newest first" className="space-y-2">
                {changes.map((entry) => (
                  <li key={entry.id} className="rounded-md border border-border bg-surface px-3 py-2 text-sm">
                    <p className="break-words"><span className="font-semibold">{entry.target}</span>: {entry.summary}</p>
                    <p className="text-xs">By {entry.actor}, <time dateTime={entry.at}>{moment(entry.at)}</time></p>
                  </li>
                ))}
              </ol>
            )}
          </TabsContent>
        ) : null}
      </Tabs>
      {dialog?.kind === "person" ? <StaffDialog actor={me} member={dialog.member} onClose={() => setDialog(null)} /> : null}
      {dialog?.kind === "permissions" && dialog.member ? <PermissionsDialog actor={me} member={dialog.member} onClose={() => setDialog(null)} /> : null}
    </CompanyPage>
  );
}
