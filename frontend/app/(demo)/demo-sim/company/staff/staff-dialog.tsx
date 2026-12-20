"use client";

import * as React from "react";

import { RolePicker, customSeats } from "@/components/role-picker";
import { InlineError } from "@/components/page-primitives";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { FormField } from "@/components/ui/form";
import { Input } from "@/components/ui/input";
import { useDemo } from "@/lib/demo-sim/store";
import { EMAIL, departmentsOf, editStaff, inviteStaff, managersFor, teamOf, type StaffMember } from "@/lib/demo-sim/workspace";
import { isPlausiblePhone, manageableRoles, requiresDepartment } from "@/lib/staff-roles";
import type { StaffRole } from "@/lib/types";
import { ChoiceField } from "../../_components/record-editor";
import { useRun } from "../../_components/workspace";

const NOBODY = "Nobody";

/** Invite somebody when `member` is null, and otherwise change them. */
export function StaffDialog({ actor, member, onClose }: { actor: StaffMember; member: StaffMember | null; onClose: () => void }) {
  const state = useDemo();
  const { busy, run } = useRun();
  const roles = manageableRoles(actor.role);
  const [values, setValues] = React.useState({
    name: member?.name ?? "",
    email: member?.email ?? "",
    phone: member?.phone ?? "",
    role: (member?.role ?? "recruiter") as StaffRole,
    role_title: member?.roleTitle ?? "",
    department: member?.department ?? "",
    reportsTo: member?.reportsTo ?? null,
  });
  const [custom, setCustom] = React.useState(false);
  const [checked, setChecked] = React.useState(false);
  const managers = member ? managersFor(state, member, values.role) : [];
  // A manager who is not possible for the new role is dropped, as saving would.
  const manager = managers.find((person) => person.id === values.reportsTo);

  const errors = {
    name: values.name.trim() ? null : "Enter a name.",
    email: member || EMAIL.test(values.email.trim()) ? null : "Enter a valid email address.",
    phone: isPlausiblePhone(values.phone) ? null : "Enter a phone number, such as +91 90000 00000.",
    title: custom && !values.role_title.trim() ? "Enter a role name." : null,
    department: !requiresDepartment(values.role) || values.department ? null : "Choose the department they lead.",
  };

  const save = async (event: React.FormEvent) => {
    event.preventDefault();
    setChecked(true);
    if (Object.values(errors).some(Boolean)) return;
    const { role_title: roleTitle, ...rest } = values;
    const next = { ...rest, roleTitle, department: values.department || null, reportsTo: manager?.id ?? null };
    const ok = member
      ? await run((draft) => editStaff(draft, actor.id, member.id, next), { title: "Team member updated", description: next.name })
      : await run((draft) => void inviteStaff(draft, actor.id, next), { title: "Invitation sent", description: "It is under Every email, from the demo's front page. Use the demo control beside their name to accept it." });
    if (ok) onClose();
  };

  return (
    <Dialog open onOpenChange={(open) => !open && !busy && onClose()}>
      <DialogContent className="max-h-[90vh] overflow-y-auto">
        <DialogHeader>
          <DialogTitle>{member ? "Edit team member" : "Add team member"}</DialogTitle>
          <DialogDescription>
            {member ? "Change their details, role or manager. A new role applies at once." : "They set up their own sign-in from the invitation sent to this address. In this demo nothing is delivered."}
          </DialogDescription>
        </DialogHeader>
        <form onSubmit={save} noValidate className="space-y-4">
          <FormField label="Name" htmlFor="staff-name" required error={checked ? errors.name : null}>
            <Input id="staff-name" value={values.name} onChange={(event) => setValues({ ...values, name: event.target.value })} />
          </FormField>
          {member ? null : (
            <FormField label="Email" htmlFor="staff-email" required error={checked ? errors.email : null}>
              <Input id="staff-email" type="email" value={values.email} onChange={(event) => setValues({ ...values, email: event.target.value })} />
            </FormField>
          )}
          <FormField label="Phone" htmlFor="staff-phone" required error={checked ? errors.phone : null}>
            <Input id="staff-phone" type="tel" value={values.phone} onChange={(event) => setValues({ ...values, phone: event.target.value })} />
          </FormField>
          <RolePicker
            id="staff-role"
            roles={roles}
            value={values}
            teamTitles={customSeats(teamOf(state, actor.companyId).map((person) => ({ role: person.role as StaffRole, role_title: person.roleTitle })))}
            custom={custom}
            onCustomChange={setCustom}
            onChange={({ role, role_title }) => setValues((now) => ({ ...now, role, role_title }))}
          />
          <InlineError>{checked ? errors.title : null}</InlineError>
          {requiresDepartment(values.role) ? (
            <FormField label="Department" htmlFor="staff-department" required error={checked ? errors.department : null}>
              <ChoiceField id="staff-department" value={values.department} options={departmentsOf(state, actor.companyId)} onChange={(department) => setValues({ ...values, department })} />
            </FormField>
          ) : null}
          {member ? (
            <FormField label="Reports to" htmlFor="staff-manager" hint="Someone at the same level or higher. It is for display and gives no permission.">
              <ChoiceField
                id="staff-manager"
                value={manager?.name ?? NOBODY}
                options={[NOBODY, ...managers.map((person) => person.name)]}
                onChange={(name) => setValues({ ...values, reportsTo: managers.find((person) => person.name === name)?.id ?? null })}
              />
            </FormField>
          ) : null}
          <DialogFooter className="gap-2">
            <Button type="button" variant="outline" disabled={busy} onClick={onClose}>Cancel</Button>
            <Button type="submit" disabled={busy}>{busy ? "Saving" : member ? "Save changes" : "Send invitation"}</Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}
