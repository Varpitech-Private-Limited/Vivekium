"use client";

import * as React from "react";
import { Pencil, Plus, Trash2 } from "lucide-react";

import { ConfirmButton } from "@/components/confirm-button";
import { Section } from "@/components/page-primitives";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { useDemo } from "@/lib/demo-sim/store";
import { addDepartment, departmentsOf, headsOf, holds, removeDepartment, renameDepartment, type StaffMember } from "@/lib/demo-sim/workspace";
import { useRun } from "../../_components/workspace";

/** The one place departments are added, renamed and removed. Readers see the list. */
export function DepartmentsSection({ me }: { me: StaffMember }) {
  const state = useDemo();
  const { busy, run } = useRun();
  const [name, setName] = React.useState("");
  const [editing, setEditing] = React.useState<{ from: string; to: string } | null>(null);
  const canManage = holds(me, "manage_departments");
  const departments = departmentsOf(state, me.companyId);

  const add = async (event: React.FormEvent) => {
    event.preventDefault();
    if (name.trim() && (await run((draft) => addDepartment(draft, me.id, name), { title: "Department added", description: name.trim() }))) setName("");
  };
  const rename = async (event: React.FormEvent) => {
    event.preventDefault();
    if (editing?.to.trim() && (await run((draft) => renameDepartment(draft, me.id, editing.from, editing.to), { title: "Department renamed", description: editing.to.trim() }))) setEditing(null);
  };

  return (
    <Section
      className="mb-8"
      title="Departments"
      description="Set these up first. Every job belongs to a department, and each department head writes for theirs."
      contentClassName="space-y-4 text-sm"
    >
      {canManage ? (
        <form onSubmit={add} className="flex max-w-md gap-2">
          <Input aria-label="New department name" maxLength={255} value={name} onChange={(event) => setName(event.target.value)} />
          <Button type="submit" disabled={busy || !name.trim()}><Plus aria-hidden="true" /> Add department</Button>
        </form>
      ) : null}
      {departments.length === 0 ? <p>No departments yet.</p> : null}
      <ul aria-label="Departments" className="divide-y divide-border">
        {departments.map((department) => (
          <li key={department} className="flex flex-wrap items-center justify-between gap-2 py-2">
            {editing?.from === department ? (
              <form onSubmit={rename} className="flex flex-1 flex-wrap gap-2">
                <Input autoFocus className="min-w-0 flex-1" aria-label={`New name for ${department}`} maxLength={255} value={editing.to} onChange={(event) => setEditing({ from: department, to: event.target.value })} />
                <Button type="submit" size="sm" disabled={busy || !editing.to.trim()}>Save</Button>
                <Button type="button" size="sm" variant="outline" disabled={busy} onClick={() => setEditing(null)}>Cancel</Button>
              </form>
            ) : (
              <>
                <div>
                  <p className="font-medium">{department}</p>
                  <p className="text-xs">{headsOf(state, me.companyId, department).map((head) => head.name).join(", ") || "No department head yet"}</p>
                </div>
                {canManage ? (
                  <div className="flex gap-2">
                    <Button variant="ghost" size="sm" disabled={busy} aria-label={`Rename ${department}`} onClick={() => setEditing({ from: department, to: department })}>
                      <Pencil aria-hidden="true" /> Rename
                    </Button>
                    <ConfirmButton
                      variant="ghost"
                      size="sm"
                      disabled={busy}
                      aria-label={`Remove ${department}`}
                      title={`Remove ${department}?`}
                      description="It leaves the lists you choose from. Jobs already in it keep it, and adding the name again brings it back."
                      confirmLabel="Remove"
                      onConfirm={() => void run((draft) => removeDepartment(draft, me.id, department), { title: "Department removed", description: department })}
                    >
                      <Trash2 aria-hidden="true" /> Remove
                    </ConfirmButton>
                  </div>
                ) : null}
              </>
            )}
          </li>
        ))}
      </ul>
    </Section>
  );
}
