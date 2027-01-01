// Session endpoints: who is signed in, sign out, workspaces.
import { readInviteToken } from "@/lib/demo-sim/emails";
import { blankProfile } from "@/lib/demo-sim/seed";
import { getState, update } from "@/lib/demo-sim/store";
import type { DemoState, Persona } from "@/lib/demo-sim/types";
import { companyName, findStaff } from "@/lib/demo-sim/workspace";
import { ALREADY_HAVE_ACCOUNT, MOBILE_REFUSED, canonicalMobile, type SignUpDetails } from "@/lib/candidate-account-rules";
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

// ── One candidate, one account (services/candidate_signup.py) ──────────────

/** The application a demo invitation link opens, the address it is for, and whether that address was corrected since. */
export function invitedApplication(state: DemoState, token: string) {
  const link = readInviteToken(token);
  const application = state.applications.find((item) => item.id === link.application);
  const person = application && state.candidates.find((item) => item.id === application.candidateId);
  return application && person ? { application, person, email: person.profile.email, replaced: !link.sentTo(person.profile.email) } : null;
}

/** The mobile a candidate account holds: given at sign-up, or from the sample profile. */
const mobileOf = (state: DemoState, persona: Persona) =>
  canonicalMobile(persona.mobile ?? state.candidates.find((item) => item.id === persona.id)?.profile.phone ?? "");

/** The number in its one form, or the refusal the product gives. */
export function claimMobile(state: DemoState, value: string, ownId?: string): string {
  const mobile = canonicalMobile(value);
  if (!mobile) throw refuse(422, MOBILE_REFUSED);
  const holders = state.personas.filter((item) => item.portal === "candidate" && item.id !== ownId);
  if (holders.some((item) => mobileOf(state, item) === mobile)) throw refuse(409, ALREADY_HAVE_ACCOUNT);
  return mobile;
}

/**
 * Sign in as the candidate with this address. A new one is made when `name` is
 * given, and only once the mobile number is: until then the answer is the next
 * question, as the product's exchange answers.
 */
export function enterCandidate(email: string, name: string, details: SignUpDetails) {
  const address = email.toLowerCase();
  const state = getState();
  let id = state.personas.find((item) => item.portal === "candidate" && item.email.toLowerCase() === address)?.id;
  if (!id) {
    if (!name) throw refuse(403, "No candidate workspace is linked to this account");
    if (details.invite) {
      const invited = invitedApplication(state, details.invite);
      if (!invited || invited.replaced) throw refuse(422, "This invitation link no longer works. Open the link in the latest email from the hiring team, or ask them to send it again.");
      if (invited.email.toLowerCase() !== address) {
        throw refuse(422, "Please use the email address your invitation was sent to. No account was created.");
      }
    }
    if (!details.mobile?.trim()) return { step: "mobile" as const };
    const mobile = claimMobile(state, details.mobile);
    // A person a company uploaded has a record and no account yet: it becomes theirs.
    const uploaded = state.candidates.find((item) => item.profile.email.toLowerCase() === address);
    const onResume = canonicalMobile(uploaded?.profile.phone ?? "");
    if (onResume && onResume !== mobile && !details.mobile_confirmed) return { step: "confirm_mobile" as const };
    const made = uploaded?.id ?? `cand-${crypto.randomUUID().slice(0, 8)}`;
    update((draft) => {
      draft.personas.push({ id: made, portal: "candidate", name, role: "Candidate", email: address, organisation: "Looking for a role", about: "Signed up on the demo.", mobile });
      if (!uploaded) draft.candidates.unshift({ id: made, profile: blankProfile(name, address) });
    });
    id = made;
  }
  signIn({ portal: "candidate", personaId: id });
  return requireSession();
}

// The token is the sample account itself (lib/firebase-auth.ts).
route("POST", "/auth/firebase/session", ({ body }) => {
  const { id_token: token, captcha_purpose: purpose, ...details } = (body ?? {}) as SignUpDetails & { id_token?: string; captcha_purpose?: string };
  const { email, name } = JSON.parse(token ?? "{}") as { email?: string; name?: string };
  if (!email) throw refuse(401, "Your sign-in could not be confirmed. Please sign in again.");
  if (purpose?.startsWith("candidate")) return enterCandidate(email, name ?? "", details);
  const [seat] = seatsOf(email);
  if (!seat) throw refuse(403, "No company workspace is linked to this account");
  signIn({ portal: "company", personaId: seat.user_id });
  return requireSession();
});
