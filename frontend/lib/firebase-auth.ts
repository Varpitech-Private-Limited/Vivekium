// Signing in through Firebase, for the pages a demo visitor reaches (register,
// apply, join, company registration). On the product each function is
// Firebase's own. On the demo host Firebase is never called: the answer is a
// sample account in this browser, and its token names it for the demo backend
// (lib/demo-backend/handlers/auth.ts).
import * as firebase from "firebase/auth";
import type { Auth, AuthProvider, User, UserCredential } from "firebase/auth";

import { isDemoRuntime } from "@/lib/demo-backend/runtime";

/** The account the demo's "Continue with Google" chooses. */
const GOOGLE_ACCOUNT = { email: "google.sample@example.com", name: "Sample Google Account" };

function demoCredential(email: string, name = ""): UserCredential {
  const user = {
    email,
    displayName: name,
    getIdToken: async () => JSON.stringify({ email, name: user.displayName }),
    // Nothing was made, so there is nothing to remove.
    delete: async () => undefined,
  };
  return { user, providerId: null, operationType: "signIn" } as unknown as UserCredential;
}

export const signInWithPopup = async (auth: Auth, provider: AuthProvider): Promise<UserCredential> =>
  isDemoRuntime() ? demoCredential(GOOGLE_ACCOUNT.email, GOOGLE_ACCOUNT.name) : firebase.signInWithPopup(auth, provider);

export const signInWithEmailAndPassword = async (auth: Auth, email: string, password: string): Promise<UserCredential> =>
  isDemoRuntime() ? demoCredential(email) : firebase.signInWithEmailAndPassword(auth, email, password);

export const createUserWithEmailAndPassword = async (auth: Auth, email: string, password: string): Promise<UserCredential> =>
  isDemoRuntime() ? demoCredential(email) : firebase.createUserWithEmailAndPassword(auth, email, password);

/** Whether Firebase made this user just now. The demo never leaves one behind. */
export const isNewFirebaseUser = (credential: UserCredential): boolean =>
  !isDemoRuntime() && (firebase.getAdditionalUserInfo(credential)?.isNewUser ?? false);

export async function updateProfile(user: User, profile: { displayName?: string | null }): Promise<void> {
  if (isDemoRuntime()) Object.assign(user, profile);
  else await firebase.updateProfile(user, profile);
}
