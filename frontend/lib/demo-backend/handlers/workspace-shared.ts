// What the Company Workspace routes share: who is asking, what they may do,
// and turning a demo-sim refusal into the refusal the server sends.
import { getState, update } from "@/lib/demo-sim/store";
import type { WorkspaceExtras } from "@/lib/demo-sim/seed-workspace";
import { storedBlob } from "../blobs";
import type { Company, DemoState } from "@/lib/demo-sim/types";
import { findStaff, holds, type StaffMember, type Workspace } from "@/lib/demo-sim/workspace";
import { DemoRefusal, refuse } from "../router";
import { requireSession } from "./auth";

/** The signed-in company person. Also made the viewer `lib/demo-sim/access.ts` reads. */
export function me(): StaffMember {
  const { user } = requireSession();
  const member = findStaff(getState(), user.id);
  if (!member || member.status !== "active") throw refuse(403, "This is part of the Company Workspace.");
  if (getState().session.company !== member.id) {
    update((draft) => {
      draft.session.company = member.id;
    });
  }
  return member;
}

export function need(member: StaffMember, capability: string, sentence = "Your role does not include this."): void {
  if (!holds(member, capability)) throw refuse(403, sentence);
}

/** Runs a demo-sim action; the sentence it refuses with becomes the server's refusal. */
export async function attempt<T>(work: () => T | Promise<T>): Promise<T> {
  try {
    return await work();
  } catch (error) {
    if (error instanceof DemoRefusal) throw error;
    const message = error instanceof Error ? error.message : String(error);
    throw refuse(/^(Only|Your role|You can only)/.test(message) ? 403 : 409, message);
  }
}

/** `update`, refused as the server would refuse. Nothing is saved when the recipe throws. */
export const change = (recipe: (draft: DemoState) => void) => attempt(() => update(recipe));

export type MoreWorkspace = Workspace & WorkspaceExtras;

export const workspaceOf = (s: DemoState, companyId: string) =>
  (s.workspaces.find((item) => item.companyId === companyId) ?? null) as MoreWorkspace | null;

export const companyOf = (s: DemoState, companyId: string) =>
  s.companies.find((item) => item.id === companyId) ?? (() => { throw refuse(404, "Company not found"); })();

/** The body's fields, typed by the caller. */
export const fields = <T>(body: unknown) => (body ?? {}) as Partial<T>;

/** The same rule the product's password field shows. */
export function passwordRule(password: string | undefined): void {
  if (!password || password.length < 8 || !/[A-Z]/.test(password) || !/[a-z]/.test(password) || !/\d/.test(password)) {
    throw refuse(422, "Use at least 8 characters with an uppercase letter, a lowercase letter and a number.");
  }
}

/** The company's public address, by the one slug rule (services/employer_pages.py). */
export const companySlug = (company: Company) =>
  company.name.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "").slice(0, 130);

/** The uploaded logo, while its file is held. */
export const logoOf = (s: DemoState, companyId: string) => {
  const logo = workspaceOf(s, companyId)?.logo;
  return logo && storedBlob(logo.key) ? logo : null;
};

/** The logo's address relative to the API base, or null for a company with none. */
export function logoPath(s: DemoState, companyId: string): string | null {
  const logo = logoOf(s, companyId);
  return logo && `/companies/logos/${companyId}?v=${logo.key.slice(-12)}`;
}

export const origin = () => (typeof window === "undefined" ? "https://demo.vivekium.com" : window.location.origin);
