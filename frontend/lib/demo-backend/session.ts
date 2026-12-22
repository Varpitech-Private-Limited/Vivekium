// Who is signed in to the demo. The demo hub (`/` on the demo host) signs a
// visitor in as one of the sample people; the product's own pages then ask
// GET /auth/me like anywhere else.
import type { Capability, Role, User } from "@/lib/types";
import { getState } from "@/lib/demo-sim/store";
import type { DemoState, Portal } from "@/lib/demo-sim/types";
import { CAPABILITIES, findStaff, holds } from "@/lib/demo-sim/workspace";

const KEY = "vivekium-demo-who";

/** What a Business Development member holds, as the server grants it. */
const BD_CAPABILITIES: Capability[] = ["manage_bd_leads", "view_bd_customers", "use_ai_reach"];

export interface DemoWho {
  portal: Portal;
  personaId: string;
}

export function signedIn(): DemoWho | null {
  if (typeof window === "undefined") return null;
  try {
    const raw = window.localStorage.getItem(KEY);
    return raw ? (JSON.parse(raw) as DemoWho) : null;
  } catch {
    return null;
  }
}

export function signIn(who: DemoWho): void {
  window.localStorage.setItem(KEY, JSON.stringify(who));
}

export function signOut(): void {
  window.localStorage.removeItem(KEY);
}

/** Where each portal lands, as in the product. */
export const HOME: Record<Portal, string> = {
  candidate: "/portal",
  company: "/org",
  bd: "/bd",
  provider: "/admin",
};

/** The user and capabilities GET /auth/me returns for the person signed in. */
export function sessionUser(state: DemoState = getState()): { user: User; capabilities: Capability[] } | null {
  const who = signedIn();
  if (!who) return null;
  const persona = state.personas.find((item) => item.id === who.personaId);
  if (!persona) return null;
  const base = {
    id: persona.id,
    full_name: persona.name,
    email: persona.email,
    email_verified: true,
    phone_verified: true,
    password_enabled: false,
  };
  if (who.portal === "company") {
    const member = findStaff(state, persona.id);
    const role: Role = member?.role ?? "recruiter";
    return {
      user: { ...base, role, tenant_id: member?.companyId ?? null, workspace_name: persona.organisation },
      capabilities: CAPABILITIES.filter((capability) => holds(member, capability)),
    };
  }
  const role: Role = who.portal === "candidate" ? "candidate" : who.portal === "bd" ? "bd" : "super_admin";
  return {
    user: { ...base, role, tenant_id: null, workspace_name: persona.organisation },
    capabilities: who.portal === "provider" ? ["*"] : who.portal === "bd" ? BD_CAPABILITIES : [],
  };
}

/** The signed-in persona id, or a 401 for the page to handle as the product does. */
export function whoOrNull(): DemoWho | null {
  return signedIn();
}
