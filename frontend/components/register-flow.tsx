"use client";

import * as React from "react";
import { Eye, EyeOff, Loader2 } from "lucide-react";
import { useRouter, useSearchParams } from "next/navigation";

import { ApiError, apiPost } from "@/lib/api";
import { firebaseAttempt, useCandidateSignUp, useInvitation } from "@/lib/candidate-sign-up";
import { isDemoRuntime } from "@/lib/demo-backend/runtime";
import { demoModeEnabled } from "@/lib/demo-mode";
import { loadedFirebase, loadFirebase, useFirebaseOnIntent } from "@/lib/firebase-lazy";
import {
  friendlyAuthError,
  isAlreadyHaveAccount,
  isContextsResponse,
  ROLE_LABEL,
  selectContext,
  type FirebaseExchangeResult,
} from "@/lib/firebase-session";
import { homePathForRole, useAuth } from "@/lib/auth-context";
import { MOBILE_REFUSED, canonicalMobile } from "@/lib/candidate-account-rules";
import { currentNextPath, safeNextPath, withNext } from "@/lib/next-destination";
import { useTypedBeforeHydration } from "@/lib/typed-before-hydration";
import type { AuthContextsResponse, AuthSession } from "@/lib/types";
import { AuthDivider, AuthLink, AuthShell, REQUIRED_LABEL, RequiredLegend } from "@/components/auth-shell";
import { CandidateMobilePage, MobileField, UsernameNotice } from "@/components/candidate-sign-up-parts";
import { InlineError } from "@/components/page-primitives";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { GoogleMark } from "@/components/google-mark";
import {
  PasswordRules,
  isPasswordValid,
  passwordRules,
} from "@/components/password-rules";

const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

/** Shown once on sign-up, with no tick (owner, 2026-12-30). A company sees the
 *  background verification only through the candidate's share to that company
 *  (`bgv_share_consents`). */
export const BGV_NOTICE =
  "Your background verification stays in your account until you delete the account. A company can see it only with your consent.";

export function RegisterFlow() {
  const router = useRouter();
  // From the router, not the address bar: the server renders this link too.
  const nextPath = safeNextPath(useSearchParams().get("next"));
  const { setSession } = useAuth();
  useFirebaseOnIntent(true);
  const [name, setName] = React.useState("");
  const invitation = useInvitation(nextPath);
  const [typedEmail, setEmail] = React.useState("");
  // From an invitation the address is the invited one and cannot be changed
  // here; the server refuses any other for it.
  const email = invitation.email ?? typedEmail;
  const [mobile, setMobile] = React.useState("");
  const [password, setPassword] = React.useState("");
  useTypedBeforeHydration({
    "register-name": setName,
    "register-email": setEmail,
    "register-mobile": setMobile,
    "register-password": setPassword,
  });
  const [showPassword, setShowPassword] = React.useState(false);
  const [contexts, setContexts] = React.useState<AuthContextsResponse | null>(
    null
  );
  const [busy, setBusy] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);
  const rules = passwordRules(password);
  const passwordValid = isPasswordValid(rules);

  const finish = React.useCallback(
    (session: AuthSession) => {
      setSession(session.user, session.capabilities ?? []);
      // Registering from an assessment invitation must land on the assessment,
      // not on the jobs board.
      router.replace(currentNextPath() ?? homePathForRole(session.user.role));
    },
    [router, setSession]
  );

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

  const registerPassword = (event: React.FormEvent) => {
    event.preventDefault();
    if (!name.trim()) {
      setError("Enter your full name.");
      return;
    }
    if (!EMAIL_RE.test(email.trim())) {
      setError("Enter a valid email address.");
      return;
    }
    if (!canonicalMobile(mobile)) {
      setError(MOBILE_REFUSED);
      return;
    }
    if (!demoModeEnabled() && !passwordValid) {
      setError(
        "Use at least 8 characters with uppercase, lowercase, and a number."
      );
      return;
    }
    run(async () => {
      // The demo host answers sign-up in the browser: Firebase is never called there.
      if (demoModeEnabled() || isDemoRuntime()) {
        try {
          await signUp.submit(
            {
              send: (details) =>
                apiPost<FirebaseExchangeResult>("/auth/demo/session", {
                  email: email.trim(),
                  password,
                  portal: "candidate",
                  full_name: name.trim(),
                  ...details,
                }),
              abandon: async () => undefined,
            },
            { mobile: mobile.trim() }
          );
          return;
        } catch (failure) {
          if (
            isDemoRuntime() ||
            isAlreadyHaveAccount(failure) ||
            !(
              failure instanceof ApiError &&
              (failure.status === 409 || failure.status === 404)
            )
          ) {
            throw failure;
          }
        }
        if (!passwordValid) {
          setError(
            "Use at least 8 characters with uppercase, lowercase, and a number."
          );
          return;
        }
      }
      const { createUserWithEmailAndPassword, firebaseAuth, updateProfile } = await loadFirebase();
      const credential = await createUserWithEmailAndPassword(
        firebaseAuth,
        email.trim(),
        password
      );
      await updateProfile(credential.user, { displayName: name.trim() });
      await signUp.submit(
        firebaseAttempt(credential.user, "candidate_register", true),
        { mobile: mobile.trim() }
      );
    });
  };

  const registerGoogle = () => {
    // The popup must open on the click itself or the browser blocks it.
    run(async () => {
      // Loaded by now unless the click came first; the await is the fallback.
      const { createCandidateGoogleProvider, firebaseAuth, isNewFirebaseUser, signInWithPopup } =
        loadedFirebase() ?? (await loadFirebase());
      const credential = await signInWithPopup(
        firebaseAuth,
        createCandidateGoogleProvider()
      );
      // The mobile number is asked next, and no account exists until it is given.
      await signUp.submit(
        firebaseAttempt(
          credential.user,
          "candidate_register",
          isNewFirebaseUser(credential)
        )
      );
    });
  };

  const chooseContext = (userId: string) =>
    run(async () => {
      if (!contexts) return;
      finish(await selectContext(contexts.context_token, userId));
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

  return (
    <AuthShell
      backToHome
      title={contexts ? "Choose your workspace" : "Create your account"}
      description={
        contexts
          ? "Your invited email belongs to more than one workspace."
          : "Create a candidate account to apply for jobs. Company team members join through the invitation their admin sends."
      }
      footer={
        contexts ? null : (
          <>
            Already registered?{" "}
            <AuthLink href={withNext("/login", nextPath)}>
              Sign in
            </AuthLink>
          </>
        )
      }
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
        </div>
      ) : (
        <div className="space-y-5">
          <Button
            type="button"
            variant="outline"
            size="lg"
            className="w-full"
            disabled={busy}
            onClick={registerGoogle}
          >
            <GoogleMark />
            Continue with Google
          </Button>

          <AuthDivider />

          {/* "dialog": as on the sign-in form, nothing is sent before the scripts run. */}
          <form method="dialog" className="space-y-4" onSubmit={registerPassword}>
            <RequiredLegend />
            <div className="space-y-1.5">
              <Label htmlFor="register-name" className={REQUIRED_LABEL}>Full name</Label>
              <Input
                id="register-name"
                autoComplete="name"
                placeholder="Priya Sharma"
                value={name}
                disabled={busy}
                onChange={(event) => setName(event.target.value)}
                required
              />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="register-email" className={REQUIRED_LABEL}>Email address</Label>
              <Input
                id="register-email"
                type="email"
                autoComplete="email"
                placeholder="you@company.com"
                value={email}
                disabled={busy || invitation.loading}
                readOnly={invitation.email !== null}
                className={invitation.email !== null ? "bg-muted text-muted-foreground" : undefined}
                aria-describedby="register-username"
                onChange={(event) => setEmail(event.target.value)}
                required
              />
              <UsernameNotice id="register-username" />
            </div>
            <MobileField id="register-mobile" value={mobile} disabled={busy} onChange={setMobile} />
            <div className="space-y-1.5">
              <Label htmlFor="register-password" className={REQUIRED_LABEL}>Password</Label>
              <div className="relative">
                <Input
                  id="register-password"
                  type={showPassword ? "text" : "password"}
                  autoComplete="new-password"
                  value={password}
                  disabled={busy}
                  className="pr-11"
                  aria-describedby="password-requirements"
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
              <PasswordRules id="password-requirements" rules={rules} />
            </div>
            <Button
              size="lg"
              className="w-full"
              disabled={busy || (!demoModeEnabled() && !passwordValid)}
            >
              {busy ? (
                <>
                  <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
                  Creating account
                </>
              ) : (
                "Create account"
              )}
            </Button>
          </form>
          <p className="text-sm text-muted-foreground">{BGV_NOTICE}</p>
        </div>
      )}

      {error ? <InlineError>{error}</InlineError> : null}
    </AuthShell>
  );
}
