"use client";

import * as React from "react";

import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { CAPABILITIES, byRole, canEverHold, capabilityLabel, holds, setPins, type StaffMember } from "@/lib/demo-sim/workspace";
import { COMPANY_ROLE_LABELS } from "@/lib/staff-roles";
import { useRun } from "../../_components/workspace";

const CHOICES: { label: string; value: boolean | undefined }[] = [
  { label: "Follows role", value: undefined },
  { label: "Grant", value: true },
  { label: "Revoke", value: false },
];

/** Three states, because "allowed by the role" and "granted to this person" are different facts. */
export function PermissionsDialog({ actor, member, onClose }: { actor: StaffMember; member: StaffMember; onClose: () => void }) {
  const { busy, run } = useRun();
  const [pins, setDraft] = React.useState(member.pins);
  const role = COMPANY_ROLE_LABELS[member.role];

  const choose = (name: string, value: boolean | undefined) => {
    const next = { ...pins };
    if (value === undefined) delete next[name];
    else next[name] = value;
    setDraft(next);
  };

  return (
    <Dialog open onOpenChange={(open) => !open && !busy && onClose()}>
      <DialogContent className="max-h-[90vh] max-w-3xl overflow-y-auto">
        <DialogHeader>
          <DialogTitle>Permissions, {member.name}</DialogTitle>
          <DialogDescription>
            Follows role keeps the {role} default. Grant or revoke to set one permission for this person only. Some permissions can never be given to a {role}.
          </DialogDescription>
        </DialogHeader>
        <ul className="divide-y divide-border">
          {CAPABILITIES.map((name) => {
            const possible = canEverHold(member.role, name);
            const allowed = possible && (pins[name] ?? byRole(member.role, name));
            const label = capabilityLabel(name);
            return (
              <li key={name} className="flex flex-wrap items-center justify-between gap-3 py-3 text-sm">
                <div className="min-w-0 flex-1 basis-52">
                  <p className="font-medium">{label}</p>
                  <p className="text-xs">
                    {allowed ? "Allowed" : "Not allowed"}
                    {!possible ? `. Never part of the ${role} role` : pins[name] === undefined ? ", follows role" : pins[name] ? ", granted to this person" : ", revoked for this person"}
                  </p>
                </div>
                {possible ? (
                  <div role="group" aria-label={label} className="flex flex-wrap gap-1">
                    {CHOICES.map((choice) => (
                      <Button
                        key={choice.label}
                        type="button"
                        size="sm"
                        variant={pins[name] === choice.value ? "default" : "outline"}
                        aria-pressed={pins[name] === choice.value}
                        disabled={busy || (choice.value === true && !holds(actor, name))}
                        title={choice.value === true && !holds(actor, name) ? "You can only grant permissions you hold yourself." : undefined}
                        onClick={() => choose(name, choice.value)}
                      >
                        {choice.label}
                      </Button>
                    ))}
                  </div>
                ) : null}
              </li>
            );
          })}
        </ul>
        <DialogFooter className="gap-2">
          <Button variant="outline" disabled={busy} onClick={onClose}>Cancel</Button>
          <Button
            disabled={busy}
            onClick={async () => {
              if (await run((draft) => setPins(draft, actor.id, member.id, pins), { title: "Permissions saved", description: member.name })) onClose();
            }}
          >
            {busy ? "Saving" : "Save permissions"}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
