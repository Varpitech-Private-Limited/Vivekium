/**
 * The customer team's roles, as the Staff page offers them (the leadership
 * release, 2026-09-29, spec 11 and 12).
 *
 * A MIRROR of `services/role_hierarchy` for the one thing a form needs before
 * it can ask the server anything: which roles to put in the Role dropdown.
 * The server is the authority and refuses anything this gets wrong
 * (`ensure_can_manage`, 403); what this buys is not offering a choice that
 * would be refused. Each staff row carries the server's own `can_manage`, so
 * the table's controls never read this file.
 *
 * Two shapes, as on the server:
 *   - the operational CHAIN, where a role manages every role strictly below
 *     it (Company Owner, then Company Admin beside HR Head, then Recruiter,
 *     Hiring Manager, Interviewer);
 *   - the leadership LEAVES (CEO, MD, Functional Head), directly beneath the
 *     Company Owner, managed by the owner and nobody else, managing nobody.
 */
import type { Role, StaffRole } from "@/lib/types";

/** The one place a company role gets its name (docs/ROLES.md; the server's copy
 * is `role_hierarchy.ROLE_LABELS`). */
export const COMPANY_ROLE_LABELS: Record<StaffRole | "client", string> = {
  client: "Company Owner",
  recruitment_manager: "Company Admin",
  hr_manager: "HR Head",
  recruiter: "Recruiter",
  hiring_manager: "Hiring Manager",
  interview_manager: "Interviewer",
  ceo: "CEO",
  md: "MD",
  functional_head: "Functional Head",
};

/** Other names a company gives a leadership seat. The seat works exactly like
 * its role: Founder and Chairman write for the whole company as a CEO does, the
 * rest for one department as a Functional Head does (W-54). */
export const PRESET_TITLES: Partial<Record<StaffRole, readonly string[]>> = {
  ceo: ["Founder", "Chairman"],
  functional_head: ["CFO", "CHRO", "CTO", "CXO"],
};

/** What a custom role can work like, where the role's own name would mislead. */
export const WORKS_LIKE_LABELS: Partial<Record<StaffRole, string>> = {
  ceo: "Company leader",
  functional_head: "Department head",
};

type Seat = { role: StaffRole; role_title: string };

/** What a person's seat is called: the company's name for it, or the role's. */
export function seatTitle(seat: {
  role: StaffRole | "client";
  role_title?: string | null;
}): string {
  return seat.role_title || COMPANY_ROLE_LABELS[seat.role] || seat.role;
}

/** The Role dropdown: hiring roles, company leaders, department heads, each with
 * the names the team already gave one. Only what `roles` allows. */
export function roleGroups(
  roles: readonly StaffRole[],
  teamTitles: readonly Seat[]
): { label: string; seats: Seat[] }[] {
  const seatsOf = (role: StaffRole) => ({
    plain: { role, role_title: "" },
    named: [
      ...(PRESET_TITLES[role] ?? []).map((role_title) => ({ role, role_title })),
      ...teamTitles.filter((seat) => seat.role === role),
    ],
  });
  const group = (label: string, members: readonly StaffRole[], namedFirst = false) => {
    const held = members.filter((role) => roles.includes(role)).map(seatsOf);
    const plain = held.map((seat) => seat.plain);
    const named = held.flatMap((seat) => seat.named);
    return { label, seats: namedFirst ? [...named, ...plain] : [...plain, ...named] };
  };
  return [
    group("Hiring team", CHAIN_ORDER),
    group("Company leaders", ["ceo", "md"], true),
    group("Department heads", ["functional_head"]),
  ].filter((item) => item.seats.length > 0);
}

/** The chain, top to bottom. The number is the rank; lower outranks higher. */
const CHAIN_RANK: Partial<Record<Role, number>> = {
  client: 0,
  recruitment_manager: 1,
  hr_manager: 1,
  recruiter: 2,
  hiring_manager: 3,
  interview_manager: 4,
};

/** The leadership leaves, in the order the dropdown lists them. */
export const LEADERSHIP_ROLES: readonly StaffRole[] = ["ceo", "md", "functional_head"];

const CHAIN_ORDER: readonly StaffRole[] = [
  "recruitment_manager",
  "hr_manager",
  "recruiter",
  "hiring_manager",
  "interview_manager",
];

/** Whether this role belongs to exactly one department (spec 13.2). The
 * server holds the same rule in `role_hierarchy.DEPARTMENT_SCOPED_ROLES` and
 * in a database CHECK. */
export function requiresDepartment(role: StaffRole): boolean {
  return role === "functional_head";
}

/** Every role `actor` may create or move somebody into, in dropdown order. */
export function manageableRoles(actor: Role | null | undefined): StaffRole[] {
  if (!actor) return [];
  if ((LEADERSHIP_ROLES as readonly string[]).includes(actor)) return [];
  const actorRank = CHAIN_RANK[actor];
  if (actorRank === undefined) return [];
  const chain = CHAIN_ORDER.filter((role) => (CHAIN_RANK[role] ?? -1) > actorRank);
  return actor === "client" ? [...chain, ...LEADERSHIP_ROLES] : chain;
}

/** Whether `report` may report to `manager`: the same level or higher, and a
 * leader to the Company Owner only. The server refuses the rest. */
export function canReportTo(report: StaffRole, manager: Role): boolean {
  if ((LEADERSHIP_ROLES as readonly string[]).includes(report)) {
    return manager === "client";
  }
  const managerRank = CHAIN_RANK[manager];
  return managerRank !== undefined && managerRank <= (CHAIN_RANK[report] ?? -1);
}

/** A plausible mobile number: digits, an optional leading plus, spaces and
 * dashes, at most the twenty characters the server stores. */
export function isPlausiblePhone(value: string): boolean {
  const trimmed = value.trim();
  return trimmed.length <= 20 && /^\+?[0-9][0-9\s-]{6,18}$/.test(trimmed);
}
