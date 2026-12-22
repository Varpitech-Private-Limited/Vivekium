// Session endpoints: who is signed in, sign out, workspaces.
import { getState } from "@/lib/demo-sim/store";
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

// The demo has no Firebase: Google sign-in says so instead of failing silently.
route("POST", "/auth/firebase/session", () => {
  throw refuse(400, "Google sign-in is not part of the demo. Choose a sample person on the demo home page, or sign up with an email address.");
});
