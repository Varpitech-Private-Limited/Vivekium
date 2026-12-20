"use client";

// The four seats of a job's hiring team: Recruiter, Hiring Manager, HR Head
// and Functional Head, each a name and an email. A name can be picked from
// the company's people (the email fills in) or typed. Internal to the
// company: nothing here reaches the public JD or a candidate.

import * as React from "react";

import { Input } from "@/components/ui/input";
import { apiGet } from "@/lib/api";
import { HIRING_TEAM_ROLES, type HiringTeamMember } from "@/lib/types";

interface Person {
  full_name: string | null;
  email: string;
}

/** Every seat, in order, with the stored person or blanks. */
export function teamSeats(team?: HiringTeamMember[] | null): HiringTeamMember[] {
  return HIRING_TEAM_ROLES.map(
    ({ role }) =>
      team?.find((member) => member.role === role) ?? { role, name: "", email: "" },
  );
}

export function HiringTeamFields({
  value,
  onChange,
  idPrefix = "team",
}: {
  value: HiringTeamMember[];
  onChange: (next: HiringTeamMember[]) => void;
  idPrefix?: string;
}) {
  const [people, setPeople] = React.useState<Person[]>([]);

  React.useEffect(() => {
    let cancelled = false;
    // Suggestions only: a caller who may not list the team types the names.
    apiGet<Person[]>("/companies/me/staff")
      .then((rows) => {
        if (!cancelled) setPeople(Array.isArray(rows) ? rows : []);
      })
      .catch(() => {
        if (!cancelled) setPeople([]);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const listId = `${idPrefix}-people`;
  const update = (index: number, patch: Partial<HiringTeamMember>) =>
    onChange(value.map((member, i) => (i === index ? { ...member, ...patch } : member)));

  return (
    <div role="group" aria-label="Hiring team">
      <datalist id={listId}>
        {people
          .filter((person) => person.full_name)
          .map((person) => (
            <option key={person.email} value={person.full_name ?? ""}>
              {person.email}
            </option>
          ))}
      </datalist>
      <table className="w-full table-fixed border-collapse text-sm">
        <thead>
          <tr className="text-left">
            <th scope="col" className="w-1/4 pb-2 pr-3 font-semibold">Role</th>
            <th scope="col" className="w-[37.5%] pb-2 pr-3 font-semibold">Name</th>
            <th scope="col" className="w-[37.5%] pb-2 font-semibold">Email</th>
          </tr>
        </thead>
        <tbody>
          {value.map((member, index) => {
            const label = HIRING_TEAM_ROLES.find((seat) => seat.role === member.role)?.label;
            return (
              <tr key={member.role} className="align-top">
                <th scope="row" className="py-1.5 pr-3 text-left font-medium">
                  {label}
                </th>
                <td className="py-1.5 pr-3">
                  <Input
                    id={`${idPrefix}-${member.role}-name`}
                    aria-label={`${label} name`}
                    list={listId}
                    value={member.name}
                    onChange={(e) => {
                      const name = e.target.value;
                      const match = people.find((person) => person.full_name === name);
                      update(index, match ? { name, email: match.email } : { name });
                    }}
                  />
                </td>
                <td className="py-1.5">
                  <Input
                    id={`${idPrefix}-${member.role}-email`}
                    aria-label={`${label} email`}
                    type="email"
                    value={member.email}
                    onChange={(e) => update(index, { email: e.target.value })}
                  />
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

/** Read-only view of the team, for the job page. */
export function HiringTeamList({ team }: { team?: HiringTeamMember[] | null }) {
  const seats = teamSeats(team);
  return (
    <table className="w-full table-fixed border-collapse text-sm">
      <thead>
        <tr className="text-left">
          <th scope="col" className="w-1/4 pb-2 pr-3 font-semibold">Role</th>
          <th scope="col" className="w-[37.5%] pb-2 pr-3 font-semibold">Name</th>
          <th scope="col" className="w-[37.5%] pb-2 font-semibold">Email</th>
        </tr>
      </thead>
      <tbody>
        {seats.map((member) => (
          <tr key={member.role} className="border-t border-border align-top">
            <th scope="row" className="py-2 pr-3 text-left font-medium">
              {HIRING_TEAM_ROLES.find((seat) => seat.role === member.role)?.label}
            </th>
            <td className="break-words py-2 pr-3">{member.name || "Not named"}</td>
            <td className="break-words py-2">{member.email || "Not named"}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
