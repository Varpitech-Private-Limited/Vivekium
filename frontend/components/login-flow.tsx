"use client";

import * as React from "react";
import { Eye, EyeOff, Loader2 } from "lucide-react";
import { useRouter, useSearchParams } from "next/navigation";

import { ApiError, apiPost, isNetworkError } from "@/lib/api";
import { firebaseAttempt, useCandidateSignUp, useInvitation } from "@/lib/candidate-sign-up";
import { demoModeEnabled } from "@/lib/demo-mode";
import {
  friendlyAuthError,
  isAlreadyHaveAccount,
  isContextsResponse,
  ROLE_LABEL,
  selectContext,
  type ExchangePurpose,
  type FirebaseExchangeResult,
} from "@/lib/firebase-session";
import { homePathForRole, useAuth } from "@/lib/auth-context";
import { chosenPlan, currentChosenPlan, planPaymentPath, withPlan } from "@/lib/chosen-plan";
import { currentNextPath, safeNextPath, withNext } from "@/lib/next-destination";
import { productOrigin } from "@/lib/site";
import type { AuthContextsResponse, AuthSession, Role } from "@/lib/types";
import { apiErrorMessage } from "@/lib/validation-errors";
import { AuthDivider, AuthShell, NewToVivekium } from "@/components/auth-shell";
import { CandidateMobilePage } from "@/components/candidate-sign-up-parts";
import { InlineError } from "@/components/page-primitives";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { GoogleMark } from "@/components/google-mark";
import { ForgotPassword } from "@/components/forgot-password";
import { PortalSwitch } from "@/components/portal-switch";
import { useTypedBeforeHydration } from "@/lib/typed-before-hydration";
import { useWakeOnIntent } from "@/lib/wake-on-intent";

/**
 * Which sign-in page this is. The public pages offer two ways in, company and
 * candidate (owner 2026-12-23). `staff` is the staff host's own page
 * (app/(auth)/staff/login), which offers no choice and which nothing links to.
 *
 * Google is offered to candidates ONLY. Every other account signs in with an
 * email and password.
 */
export type SignInSurface = "candidate" | "company" | "staff";

/**
 * The Firebase SDK, loaded after the page rather than with it: on phones and
 * Safari it opens its sign-in iframe and Google's gapi as soon as it starts.
 * The first focus, key press or touch starts the load, and a page that offers
 * Google also starts it once the page is idle, because the popup must open
 * from the click itself. A failed load is forgotten, so the next try reloads.
 */
type FirebaseSdk = [typeof import("firebase/auth"), typeof import("@/lib/firebase")];
let firebaseSdk: FirebaseSdk | null = null;
let firebaseLoad: Promise<FirebaseSdk> | null = null;
function loadFirebase(): Promise<FirebaseSdk> {
  firebaseLoad ??= Promise.all([import("firebase/auth"), import("@/lib/firebase")]).then(
    (loaded) => (firebaseSdk = loaded),
    (failure: unknown) => {
      firebaseLoad = null;
      throw failure;
    },
  );
  return firebaseLoad;
}

const INTENT = ["focusin", "keydown", "pointerdown", "touchstart"] as const;

/** Starts the SDK load on the first sign of intent, or when idle if `idle`. */
function useFirebaseOnIntent(idle: boolean): void {
  React.useEffect(() => {
    let timer: number | undefined;
    let stopped = false;
    const stop = () => {
      if (stopped) return;
      stopped = true;
      for (const type of INTENT) document.removeEventListener(type, start, true);
      window.removeEventListener("load", later);
      window.clearTimeout(timer);
    };
    const start = () => {
      stop();
      void loadFirebase().catch(() => undefined);
    };
    const later = () => {
      timer = window.setTimeout(start, 1000);
    };
    for (const type of INTENT) document.addEventListener(type, start, true);
    if (idle) {
      if (document.readyState === "complete") later();
      else window.addEventListener("load", later);
    }
    return stop;
  }, [idle]);
}

const PURPOSE: Record<SignInSurface, ExchangePurpose> = {
  candidate: "candidate_login",
  company: "company_login",
  staff: "staff_login",
};

/**
 * `/login`: the candidate sign-in page. `?portal=org` is the company page's
 * sign-in; the company page itself lives at /company/login.
 * `?portal=candidate`, which invitation links carry, is the candidate page.
 */
export function LoginPageFlow() {
  const surface = useSearchParams().get("portal") === "org" ? "company" : "candidate";
  return <LoginFlow key={surface} surface={surface} />;
}

export function LoginFlow({ surface }: { surface: SignInSurface }) {
  const router = useRouter();
  const { user, setSession } = useAuth();
  useWakeOnIntent();
  useFirebaseOnIntent(surface === "candidate");
  const purpose = PURPOSE[surface];
  const [email, setEmail] = React.useState("");
  const [password, setPassword] = React.useState("");
  useTypedBeforeHydration({ "login-email": setEmail, "login-password": setPassword });
  const [showPassword, setShowPassword] = React.useState(false);
  const [contexts, setContexts] = React.useState<AuthContextsResponse | null>(
    null
  );
  const [resetOpen, setResetOpen] = React.useState(false);
  const [busy, setBusy] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);

  const leaving = React.useRef(false);
  const open = React.useCallback(
    (role: Role) => {
      leaving.current = true;
      // Read at finish time rather than from a hook: the flow can rewrite the
      // URL between mount and completion. `currentNextPath` is the shared
      // same-origin guard (lib/next-destination). A company that pressed Buy
      // Now goes on to pay for that plan; for anybody else the plan is nothing.
      const home = homePathForRole(role);
      const plan = home.startsWith("/org") ? currentChosenPlan() : null;
      const path = currentNextPath() ?? (plan ? planPaymentPath(plan) : home);
      // On the business site the workspace is on the product host (V-51). The
      // path is appended after a fixed origin, so `next` cannot change host.
      const product = productOrigin();
      if (product) window.location.assign(`${product}${path}`);
      else router.replace(path);
    },
    [router]
  );
  const finish = React.useCallback(
    (session: AuthSession) => {
      leaving.current = true;
      setSession(session.user, session.capabilities ?? []);
      open(session.user.role);
    },
    [open, setSession]
  );

  // From the router, not the address bar: the server renders these links too.
  const params = useSearchParams();
  const nextPath = safeNextPath(params.get("next"));
  const plan = chosenPlan(params);

  // From an assessment invitation the invited address is filled in.
  const invitation = useInvitation(surface === "candidate" ? nextPath : null);
  React.useEffect(() => {
    if (invitation.email) setEmail((typed) => typed || (invitation.email ?? ""));
  }, [invitation.email]);

  // Buy Now from a company that is already signed in: straight to payment.
  // A candidate or staff session stays here, to sign in as the company.
  React.useEffect(() => {
    if (surface !== "company" || !plan || !user || leaving.current) return;
    if (homePathForRole(user.role).startsWith("/org")) open(user.role);
  }, [surface, plan, user, open]);

  const resolve = React.useCallback(
    (result: FirebaseExchangeResult) => {
      if (isContextsResponse(result)) {
        setContexts(result);
        return;
      }
      finish(result);
    },
    [finish]
  );

  const signUp = useCandidateSignUp(invitation, resolve);

  const run = (action: () => Promise<void>) => {
    if (busy) return;
    setBusy(true);
    setError(null);
    void action()
      .catch((authError) => {
        const message = friendlyAuthError(authError);
        if (message) setError(message);
      })
      .finally(() => setBusy(false));
  };

  const passwordSignIn = (event: React.FormEvent) => {
    event.preventDefault();
    if (!email.trim() || !password) {
      setError("Enter your email and password.");
      return;
    }
    run(async () => {
      if (demoModeEnabled()) {
        try {
          await signUp.submit({
            send: (details) =>
              apiPost<FirebaseExchangeResult>("/auth/demo/session", {
                email: email.trim(),
                password,
                portal: surface,
                ...details,
              }),
            abandon: async () => undefined,
          });
          return;
        } catch (failure) {
          if (isAlreadyHaveAccount(failure)) throw failure;
          if (
            surface === "company" &&
            failure instanceof ApiError &&
            (failure.status === 403 || isNetworkError(failure))
          ) {
            setError(apiErrorMessage(failure));
            return;
          }
          const fallThrough =
            failure instanceof ApiError &&
            (failure.status === 409 ||
              failure.status === 404 ||
              (failure.status === 403 && surface === "staff"));
          if (!fallThrough) throw failure;
        }
      }
      const [{ signInWithEmailAndPassword }, { firebaseAuth }] = await loadFirebase();
      const credential = await signInWithEmailAndPassword(
        firebaseAuth,
        email.trim(),
        password
      );
      await signUp.submit(firebaseAttempt(credential.user, purpose, false));
    });
  };

  const googleSignIn = () => {
    // The popup must open on the click itself or the browser blocks it.
    run(async () => {
      // Loaded by now unless the click came first; the await is the fallback.
      const [{ getAdditionalUserInfo, signInWithPopup }, { createCandidateGoogleProvider, firebaseAuth }] =
        firebaseSdk ?? (await loadFirebase());
      const credential = await signInWithPopup(
        firebaseAuth,
        createCandidateGoogleProvider()
      );
      // A brand-new candidate is asked for a mobile number before an account exists.
      await signUp.submit(
        firebaseAttempt(
          credential.user,
          purpose,
          getAdditionalUserInfo(credential)?.isNewUser ?? false
        )
      );
    });
  };

  /**
   * Finalize the workspace choice. A `context_token` is single use and short
   * lived; once it is spent or expired the person signs in again.
   */
  const chooseContext = (userId: string) =>
    run(async () => {
      if (!contexts) return;
      try {
        finish(await selectContext(contexts.context_token, userId));
      } catch (failure) {
        setContexts(null);
        throw failure;
      }
    });

  if (signUp.question) {
    return (
      <CandidateMobilePage
        question={signUp.question}
        busy={busy}
        error={error}
        onAnswer={(details) => run(() => signUp.answer(details))}
        onCorrect={signUp.correct}
        onCancel={() => run(signUp.cancel)}
      />
    );
  }

  const footer = contexts ? null : surface === "candidate" ? (
    <NewToVivekium href={withNext("/register", nextPath)}>Create your account</NewToVivekium>
  ) : surface === "company" ? (
    <div className="space-y-3">
      <NewToVivekium href={withPlan("/company/register", plan)}>Register your company</NewToVivekium>
      <p>
        Joining a team? Use the invitation email your company admin sent you.
      </p>
    </div>
  ) : undefined;

  return (
    <AuthShell
      backToHome={surface !== "staff"}
      title={contexts ? "Choose your workspace" : surface === "staff" ? "Sign in" : "Login to Vivekium"}
      description={
        contexts
          ? "This email belongs to more than one Vivekium workspace."
          : surface === "staff"
            ? "Use your work email address and password."
            : "Choose the access route that matches your role."
      }
      footer={footer}
    >
      {contexts ? (
        <div className="space-y-3">
          {contexts.contexts.map((context) => (
            <button
              key={context.user_id}
              type="button"
              disabled={busy}
              onClick={() => chooseContext(context.user_id)}
              className="w-full rounded-xl border border-border bg-surface px-4 py-3 text-left shadow-card transition-colors duration-150 hover:border-brand-600/50 hover:bg-brand-100/60 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 disabled:pointer-events-none disabled:opacity-50"
            >
              <span className="block text-sm font-semibold">
                {context.tenant_name ?? "Vivekium"}
              </span>
              <span className="mt-0.5 block text-xs">
                {ROLE_LABEL[context.role] ?? context.role}
              </span>
            </button>
          ))}
          <Button
            variant="ghost"
            className="w-full"
            disabled={busy}
            onClick={() => setContexts(null)}
          >
            Use a different account
          </Button>
        </div>
      ) : (
        <div className="space-y-5">
          {!resetOpen ? (
            <>
              {surface === "staff" ? null : <PortalSwitch current={surface} carry={(path) => withPlan(withNext(path, nextPath), plan)} />}
              {surface === "candidate" ? (
                <>
                  <Button
                    type="button"
                    variant="outline"
                    size="lg"
                    className="w-full"
                    disabled={busy}
                    onClick={googleSignIn}
                  >
                    <GoogleMark />
                    Continue with Google
                  </Button>
                  <AuthDivider />
                </>
              ) : null}

              {/* "dialog": before the scripts have run, a submit does nothing. The
                  default would reload the page with the fields in its address. */}
              <form method="dialog" className="space-y-4" onSubmit={passwordSignIn}>
                <div className="space-y-1.5">
                  <Label htmlFor="login-email">Email address</Label>
                  <Input
                    id="login-email"
                    type="email"
                    autoComplete="email"
                    placeholder="you@company.com"
                    value={email}
                    disabled={busy}
                    onChange={(event) => setEmail(event.target.value)}
                    required
                  />
                </div>
                <div className="space-y-1.5">
                  <Label htmlFor="login-password">Password</Label>
                  <div className="relative">
                    <Input
                      id="login-password"
                      type={showPassword ? "text" : "password"}
                      autoComplete="current-password"
                      value={password}
                      disabled={busy}
                      className="pr-11"
                      onChange={(event) => setPassword(event.target.value)}
                      required
                    />
                    <button
                      type="button"
                      className="absolute inset-y-0 right-0 flex w-11 items-center justify-center rounded-r-lg focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                      onClick={() => setShowPassword((visible) => !visible)}
                      aria-label={showPassword ? "Hide password" : "Show password"}
                    >
                      {showPassword ? (
                        <EyeOff className="h-4 w-4" aria-hidden="true" />
                      ) : (
                        <Eye className="h-4 w-4" aria-hidden="true" />
                      )}
                    </button>
                  </div>
                </div>
                <Button size="lg" className="w-full" disabled={busy}>
                  {busy ? (
                    <>
                      <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
                      Signing in
                    </>
                  ) : (
                    "Sign in"
                  )}
                </Button>
              </form>
            </>
          ) : null}
          <ForgotPassword
            initialEmail={email}
            idPrefix="login"
            onOpenChange={(open) => {
              setResetOpen(open);
              setError(null);
            }}
          />
        </div>
      )}

      {error ? <InlineError>{error}</InlineError> : null}
    </AuthShell>
  );
}
