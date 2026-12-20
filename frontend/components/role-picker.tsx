"use client";

/**
 * The role a person is added with, in the company's own words (W-54).
 *
 * A ROLE decides what somebody may see and do; a TITLE is only what the
 * company calls the seat. Founder and Chairman are the CEO role under another
 * name, CFO, CHRO, CTO and CXO are the Functional Head role, and "Custom role"
 * names any role in the company's own words. The server holds the rule
 * (`role_hierarchy.clean_title`) and refuses a title that borrows another
 * role's name.
 */
import * as React from "react";

import type { StaffRole } from "@/lib/types";
import {
  COMPANY_ROLE_LABELS,
  PRESET_TITLES,
  WORKS_LIKE_LABELS,
  roleGroups,
  seatTitle,
} from "@/lib/staff-roles";
import { FormField } from "@/components/ui/form";
import { Input } from "@/components/ui/input";
import {
  Select,
  SelectContent,
  SelectGroup,
  SelectItem,
  SelectLabel,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";

export interface Seat {
  role: StaffRole;
  /** "" uses the role's own name. */
  role_title: string;
}

const CUSTOM = "custom";
const keyOf = (seat: Seat) => `${seat.role}|${seat.role_title}`;

export function RolePicker({
  id,
  roles,
  value,
  onChange,
  teamTitles,
  custom,
  onCustomChange,
}: {
  id: string;
  /** The roles this person may give, from `manageableRoles`. */
  roles: StaffRole[];
  value: Seat;
  onChange: (seat: Seat) => void;
  /** Titles already on the team, so a custom role is named once. */
  teamTitles: Seat[];
  /** Whether a new role name is being typed. */
  custom: boolean;
  onCustomChange: (custom: boolean) => void;
}) {
  const groups = React.useMemo(() => roleGroups(roles, teamTitles), [roles, teamTitles]);
  const seats = groups.flatMap((group) => group.seats);

  return (
    <>
      <FormField label="Role" htmlFor={id} required>
        <Select
          value={custom ? CUSTOM : keyOf(value)}
          onValueChange={(key) => {
            if (key === CUSTOM) {
              onCustomChange(true);
              onChange({ ...value, role_title: "" });
              return;
            }
            const seat = seats.find((item) => keyOf(item) === key);
            if (!seat) return;
            onCustomChange(false);
            onChange(seat);
          }}
        >
          <SelectTrigger id={id}>
            <SelectValue />
          </SelectTrigger>
          <SelectContent>
            {groups.map((group) => (
              <SelectGroup key={group.label}>
                <SelectLabel>{group.label}</SelectLabel>
                {group.seats.map((seat) => (
                  <SelectItem key={keyOf(seat)} value={keyOf(seat)}>
                    {seatTitle(seat)}
                  </SelectItem>
                ))}
              </SelectGroup>
            ))}
            <SelectGroup>
              <SelectLabel>Your own</SelectLabel>
              <SelectItem value={CUSTOM}>Custom role</SelectItem>
            </SelectGroup>
          </SelectContent>
        </Select>
      </FormField>
      {custom ? (
        <div className="grid gap-4 sm:grid-cols-2">
          <FormField label="Role name" htmlFor={`${id}-title`} required>
            <Input
              id={`${id}-title`}
              maxLength={60}
              placeholder="Group President"
              value={value.role_title}
              onChange={(event) => onChange({ ...value, role_title: event.target.value })}
            />
          </FormField>
          <FormField
            label="Works like"
            htmlFor={`${id}-base`}
            required
            hint="Decides what they can see and do."
          >
            <Select
              value={value.role}
              onValueChange={(role) => onChange({ ...value, role: role as StaffRole })}
            >
              <SelectTrigger id={`${id}-base`}>
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                {/* CEO and MD work alike, so a custom leader needs one entry. */}
                {roles
                  .filter((role) => role !== "md" || value.role === "md")
                  .map((role) => (
                    <SelectItem key={role} value={role}>
                      {WORKS_LIKE_LABELS[role] ?? COMPANY_ROLE_LABELS[role]}
                    </SelectItem>
                  ))}
              </SelectContent>
            </Select>
          </FormField>
        </div>
      ) : null}
    </>
  );
}

/** Every title the team already uses that the list does not offer by itself. */
export function customSeats(
  members: { role: StaffRole; role_title?: string | null }[]
): Seat[] {
  const seen = new Map<string, Seat>();
  for (const { role, role_title } of members) {
    if (!role_title || PRESET_TITLES[role]?.includes(role_title)) continue;
    const seat = { role, role_title };
    seen.set(keyOf(seat), seat);
  }
  return [...seen.values()];
}
