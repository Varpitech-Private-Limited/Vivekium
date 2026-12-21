"use client";

/** Permissions as switches under their areas: a person's on a job, a role's in the company. */
import * as React from "react";
import { Lock } from "lucide-react";

import { Label } from "@/components/ui/label";
import { Switch } from "@/components/ui/switch";
import { byGroup } from "@/lib/job-access";

export interface PermissionRow {
  code: string;
  label: string;
  group: string;
  on: boolean;
  /** The server's reason it cannot be changed here. */
  locked: string | null;
}

export function PermissionSwitches({
  rows,
  disabled,
  onChange,
}: {
  rows: PermissionRow[];
  disabled?: boolean;
  onChange: (code: string, on: boolean) => void;
}) {
  const base = React.useId();
  return (
    <div className="space-y-5">
      {byGroup(rows).map(([group, items]) => (
        <fieldset key={group}>
          <legend className="text-sm font-semibold">{group}</legend>
          <ul className="mt-1 divide-y divide-border">
            {items.map(({ code, label, on, locked }) => {
              const id = `${base}-${code}`;
              return (
                <li key={code} className="flex items-start justify-between gap-4 py-2.5">
                  <div className="min-w-0">
                    <Label htmlFor={id}>{label}</Label>
                    {locked ? (
                      <p id={`${id}-why`} className="mt-1 flex items-start gap-1.5 text-xs">
                        <Lock className="mt-0.5 h-3 w-3 shrink-0" aria-hidden="true" />
                        {locked}
                      </p>
                    ) : null}
                  </div>
                  <Switch
                    id={id}
                    checked={on}
                    disabled={disabled || Boolean(locked)}
                    aria-describedby={locked ? `${id}-why` : undefined}
                    onCheckedChange={(next) => onChange(code, next)}
                  />
                </li>
              );
            })}
          </ul>
        </fieldset>
      ))}
    </div>
  );
}
