"use client";

import * as React from "react";
import { Pencil, Plus, Trash2, UserCheck } from "lucide-react";

import { EmptyState } from "@/components/page-primitives";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { FormField } from "@/components/ui/form";
import { Input } from "@/components/ui/input";
import { day } from "@/lib/demo-sim/format";
import { deleteBDMember, saveBDMember, setBDActive, signInBDMember } from "@/lib/demo-sim/provider";
import { useDemo } from "@/lib/demo-sim/store";
import { EMAIL, type BDMember } from "@/lib/demo-sim/workspace";
import { DataTable } from "../../_components/data-table";
import { DemoPage } from "../../_components/demo-shell";
import { useRun } from "../../_components/workspace";

const STATUS = { invited: "Invited", active: "Active", disabled: "Disabled" } as const;

function MemberDialog({ member, onClose }: { member: BDMember | null; onClose: () => void }) {
  const { busy, run } = useRun();
  const [values, setValues] = React.useState({ name: member?.name ?? "", email: member?.email ?? "", phone: member?.phone ?? "" });
  const [checked, setChecked] = React.useState(false);
  const valid = EMAIL.test(values.email.trim());

  const save = async (event: React.FormEvent) => {
    event.preventDefault();
    setChecked(true);
    if (!valid) return;
    const done = member
      ? { title: "Details updated", description: values.email }
      : { title: "Account added", description: "Use the demo control beside their name to sign them in." };
    if (await run((draft) => saveBDMember(draft, member?.id ?? null, values), done)) onClose();
  };

  return (
    <Dialog open onOpenChange={(open) => !open && !busy && onClose()}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>{member ? "Edit Business Development member" : "Add a Business Development member"}</DialogTitle>
          <DialogDescription>
            {member ? "A new email moves their sign-in, so the account is invited again." : "This reserves the account. No password is set here."}
          </DialogDescription>
        </DialogHeader>
        <form onSubmit={save} noValidate className="space-y-4">
          <FormField label="Work email" htmlFor="bd-email" required hint="The address they will sign in with." error={checked && !valid ? "Enter a valid work email address." : null}>
            <Input id="bd-email" type="email" value={values.email} onChange={(event) => setValues({ ...values, email: event.target.value })} />
          </FormField>
          <FormField label="Full name" htmlFor="bd-name">
            <Input id="bd-name" value={values.name} onChange={(event) => setValues({ ...values, name: event.target.value })} />
          </FormField>
          <FormField label="Phone" htmlFor="bd-phone">
            <Input id="bd-phone" type="tel" value={values.phone} onChange={(event) => setValues({ ...values, phone: event.target.value })} />
          </FormField>
          <DialogFooter className="gap-2">
            <Button type="button" variant="outline" disabled={busy} onClick={onClose}>Cancel</Button>
            <Button type="submit" disabled={busy}>{busy ? "Saving" : member ? "Save changes" : "Add member"}</Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}

function DeleteDialog({ member, onClose }: { member: BDMember; onClose: () => void }) {
  const { busy, run } = useRun();
  const [typed, setTyped] = React.useState("");
  return (
    <Dialog open onOpenChange={(open) => !open && !busy && onClose()}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Delete {member.name}&apos;s account?</DialogTitle>
          <DialogDescription>
            This cannot be undone, except by resetting the demo. Leads they own stay on the board without an owner. Disable keeps their leads and can be reversed.
          </DialogDescription>
        </DialogHeader>
        <FormField label={`Type ${member.email} to confirm`} htmlFor="bd-delete">
          <Input id="bd-delete" autoComplete="off" value={typed} onChange={(event) => setTyped(event.target.value)} />
        </FormField>
        <DialogFooter className="gap-2">
          <Button variant="outline" disabled={busy} onClick={onClose}>Cancel</Button>
          <Button
            variant="destructive"
            disabled={busy || typed.trim().toLowerCase() !== member.email.toLowerCase()}
            onClick={async () => {
              if (await run((draft) => deleteBDMember(draft, member.id), { title: "Account deleted", description: "Their leads are now unassigned." })) onClose();
            }}
          >
            {busy ? "Deleting" : "Delete account"}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

export default function BusinessDevelopmentTeamPage() {
  const state = useDemo();
  const { busy, run } = useRun();
  const [dialog, setDialog] = React.useState<{ kind: "edit" | "delete"; member: BDMember | null } | null>(null);

  const controls = (member: BDMember) => {
    const disabled = member.status === "disabled";
    return (
      <div className="flex flex-wrap gap-2">
        <Button variant="outline" size="sm" aria-label={`Edit ${member.name}`} onClick={() => setDialog({ kind: "edit", member })}>
          <Pencil aria-hidden="true" /> Edit
        </Button>
        {member.status === "invited" ? (
          <Button
            variant="outline"
            size="sm"
            disabled={busy}
            aria-label={`Demo: first sign-in as ${member.name}`}
            onClick={() => void run((draft) => signInBDMember(draft, member.id), { title: `${member.name} has signed in`, description: "You can now use the Business Development portal as them." })}
          >
            <UserCheck aria-hidden="true" /> Demo: first sign-in
          </Button>
        ) : null}
        <Button
          variant="outline"
          size="sm"
          disabled={busy}
          aria-label={`${disabled ? "Enable" : "Disable"} ${member.name}`}
          onClick={() =>
            void run((draft) => setBDActive(draft, member.id, disabled), {
              title: disabled ? "Account enabled" : "Account disabled",
              description: disabled ? `${member.name} can sign in again.` : `${member.name} cannot sign in. Their leads are untouched.`,
            })
          }
        >
          {disabled ? "Enable" : "Disable"}
        </Button>
        <Button variant="outline" size="sm" aria-label={`Delete ${member.name}`} onClick={() => setDialog({ kind: "delete", member })}>
          <Trash2 aria-hidden="true" /> Delete
        </Button>
      </div>
    );
  };

  return (
    <DemoPage
      title="Business Development"
      description="Vivekium's own sales team. Adding someone reserves the account until they first sign in."
      actions={<Button onClick={() => setDialog({ kind: "edit", member: null })}><Plus aria-hidden="true" /> Add member</Button>}
    >
      {state.bdTeam.length === 0 ? (
        <EmptyState title="No Business Development accounts yet" description="Add a member to give them the Business Development portal." />
      ) : (
        <DataTable
          label="Business Development team"
          columns={["Name", "Email", "Phone", "Leads", "Status", "Signed in", "Added", "Actions"]}
          rows={state.bdTeam.map((member) => ({
            key: member.id,
            cells: [
              member.name,
              <span key="email" className="break-all">{member.email}</span>,
              member.phone || "Not set",
              state.leads.filter((lead) => lead.owner_user_id === member.id && !lead.archived_at).length,
              <Badge key="status" variant={member.status === "active" ? "brand" : "outline"}>{STATUS[member.status]}</Badge>,
              member.signedIn ? "Yes" : "Not yet",
              day(member.at),
              <React.Fragment key="controls">{controls(member)}</React.Fragment>,
            ],
          }))}
        />
      )}
      {dialog?.kind === "edit" ? <MemberDialog member={dialog.member} onClose={() => setDialog(null)} /> : null}
      {dialog?.kind === "delete" && dialog.member ? <DeleteDialog member={dialog.member} onClose={() => setDialog(null)} /> : null}
    </DemoPage>
  );
}
