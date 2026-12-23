// Session endpoints: who is signed in, sign out, workspaces.
import { blankProfile } from "@/lib/demo-sim/seed";
import { getState, update } from "@/lib/demo-sim/store";
import { companyName, findStaff } from "@/lib/demo-sim/workspace";
import { refuse, reply, route } from "../router";
import { sessionUser, signIn, signOut } from "../session";

export function requireSession() {
  const session = sessionUser();
  if (!session) throw refuse(401, "Not signed in.");
  return session;
}

route("GET", "/auth/me", () => requireSession());
route("POST", "/auth/refresh", () => (sessionUser() ? reply(204) : reply(401, { detail: "Not signed in." })));
route("POST", "/auth/logout", () => {
  signOut();
  return reply(204);
});

/** The company seats held under the signed-in person's email, for the workspace switcher. */
function seatsOf(email: string) {
  const s = getState();
  return s.staff
    .filter((member) => member.email.toLowerCase() === email.toLowerCase() && member.status === "active" && s.personas.some((item) => item.id === member.id))
    .map((member) => ({ user_id: member.id, role: member.role, tenant_id: member.companyId, tenant_name: companyName(s, member.companyId), portal: "org" }));
}

route("POST", "/auth/workspaces", () => {
  const { user } = requireSession();
  return { contexts: seatsOf(user.email), context_token: `demo-context-${user.id}` };
});

route("POST", "/auth/select-context", ({ body }) => {
  const { user } = requireSession();
  const { user_id: chosen } = (body ?? {}) as { user_id?: string };
  if (!chosen || !seatsOf(user.email).some((seat) => seat.user_id === chosen) || !findStaff(getState(), chosen)) {
    throw refuse(403, "This workspace is not one of yours.");
  }
  signIn({ portal: "company", personaId: chosen });
  return requireSession();
});

/** Sign in as the candidate with this address, making the account when `name` is given. */
export function enterCandidate(email: string, name: string) {
  const address = email.toLowerCase();
  update((draft) => {
    const known = draft.personas.find((item) => item.portal === "candidate" && item.email.toLowerCase() === address);
    const id = known?.id ?? `cand-${crypto.randomUUID().slice(0, 8)}`;
    if (!known) {
      if (!name) throw refuse(403, "No candidate workspace is linked to this account");
      draft.personas.push({ id, portal: "candidate", name, role: "Candidate", email: address, organisation: "Looking for a role", about: "Signed up on the demo." });
      draft.candidates.unshift({ id, profile: blankProfile(name, address) });
    }
    signIn({ portal: "candidate", personaId: id });
  });
  return requireSession();
}

// The token is the sample account itself (lib/firebase-auth.ts).
route("POST", "/auth/firebase/session", ({ body }) => {
  const { id_token: token, captcha_purpose: purpose } = (body ?? {}) as { id_token?: string; captcha_purpose?: string };
  const { email, name } = JSON.parse(token ?? "{}") as { email?: string; name?: string };
  if (!email) throw refuse(401, "Your sign-in could not be confirmed. Please sign in again.");
  if (purpose?.startsWith("candidate")) return enterCandidate(email, name ?? "");
  const [seat] = seatsOf(email);
  if (!seat) throw refuse(403, "No company workspace is linked to this account");
  signIn({ portal: "company", personaId: seat.user_id });
  return requireSession();
});
