"use client";

// Register your company (owner spec 2026-09-29, sections 2.2 and 5).
//
// Details and a security check -> a security code from the company mailbox ->
// the paid Starter pilot -> a password -> the company workspace. The SERVER
// decides every step: `GET /company-onboarding/state` says where this browser's
// registration stands (from a short-lived, httpOnly onboarding cookie the
// code step sets), so a reload lands on the right step and nothing here is a
// source of truth. The browser's payment callback proves nothing by itself:
// the server checks Razorpay's signature, and the password step is refused
// until a paid purchase exists.
//
// There is no Google here. The Company Super Admin signs in with an email and
// a password, like every company role.

import * as React from "react";
import { Eye, EyeOff, Loader2, MailCheck } from "lucide-react";
import { useRouter } from "next/navigation";

import { ApiError, apiGet, apiPost } from "@/lib/api";
import { demoModeEnabled } from "@/lib/demo-mode";
import { apiErrorMessage } from "@/lib/validation-errors";
import { loadFirebase } from "@/lib/firebase-lazy";
import { friendlyAuthError } from "@/lib/firebase-session";
import { useAuth } from "@/lib/auth-context";
import { openOrderCheckout } from "@/lib/razorpay";
import { formatInr, usePublicPlans, type BillingPlan } from "@/lib/billing-plans";
import { currentChosenPlan, planPaymentPath, withPlan } from "@/lib/chosen-plan";
import { FIRST_TIME_PURCHASE, planValidity } from "@/lib/plan-terms";
import type {
  AuthSession,
  OnboardingState,
} from "@/lib/types";
import { AuthLink, AuthShell, REQUIRED_LABEL, RequiredLegend } from "@/components/auth-shell";
import { INDUSTRIES } from "@/lib/industries";
import { InlineError, LoadingRows } from "@/components/page-primitives";
import {
  PasswordRules,
  isPasswordValid,
  passwordRules,
} from "@/components/password-rules";
import { Button } from "@/components/ui/button";
import { backoffDelay } from "@/lib/visible-poll";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";

const BASE = "/company-onboarding";

type Details = {
  first_name: string;
  last_name: string;
  email: string;
  phone: string;
  company_name: string;
  industry: string;
  industry_other: string;
};

const EMPTY_DETAILS: Details = {
  first_name: "",
  last_name: "",
  email: "",
  phone: "",
  company_name: "",
  industry: "",
  industry_other: "",
};

/** The server's sentence when it gave one, else `fallback`. */
function sentence(error: unknown, fallback: string): string {
  if (error instanceof ApiError && error.message) return error.message;
  return fallback;
}

/** How long to wait for the server to see a payment whose verify call failed. */
const CONFIRM_ATTEMPTS = 12;
const CONFIRM_BASE_MS = 1500;
const PAYMENT_UNCONFIRMED =
  "Razorpay has your payment, but we could not confirm it yet. Do not pay again. Reload this page in a minute, or contact support if it stays here.";

const SELECT_CLASS =
  "flex h-10 w-full rounded-lg border border-input bg-surface px-3 py-2 text-sm transition-[border-color,box-shadow] duration-150 hover:border-field-hover focus:border-brand-600 focus:outline-none focus:ring-2 focus:ring-ring/30 disabled:cursor-not-allowed disabled:opacity-50";

export function CompanyRegisterFlow() {
  const router = useRouter();
  const { setSession } = useAuth();
  const [state, setState] = React.useState<OnboardingState | null>(null);
  const [loadError, setLoadError] = React.useState<string | null>(null);
  const [error, setError] = React.useState<string | null>(null);
  const [notice, setNotice] = React.useState<string | null>(null);
  const [busy, setBusy] = React.useState(false);
  // Razorpay took the payment but our verify call failed: never offer a second
  // purchase until the server says the first one settled.
  const [paymentPending, setPaymentPending] = React.useState(false);
  const alive = React.useRef(true);
  React.useEffect(() => {
    alive.current = true; // React Strict Mode mounts, cleans up and mounts again.
    return () => void (alive.current = false);
  }, []);
  const [resuming, setResuming] = React.useState(false);
  const [details, setDetails] = React.useState<Details>(EMPTY_DETAILS);
  const [pendingEmail, setPendingEmail] = React.useState("");
  const [code, setCode] = React.useState("");
  const { plans, error: plansError, reload: reloadPlans } = usePublicPlans();
  const [password, setPassword] = React.useState("");
  const [showPassword, setShowPassword] = React.useState(false);
  const [existingSignIn, setExistingSignIn] = React.useState(false);
  const rules = passwordRules(password);

  const loadState = React.useCallback(async () => {
    setLoadError(null);
    try {
      setState(await apiGet<OnboardingState>(`${BASE}/state`));
    } catch (failure) {
      setLoadError(sentence(failure, "We could not load your registration. Refresh to try again."));
    }
  }, []);

  React.useEffect(() => {
    void loadState();
  }, [loadState]);

  const run = (action: () => Promise<void>) => {
    if (busy) return;
    setBusy(true);
    setError(null);
    setNotice(null);
    void action()
      .catch((failure) => setError(sentence(failure, "That did not go through. Please try again.")))
      .finally(() => setBusy(false));
  };

  const field = (key: keyof Details) => ({
    value: details[key],
    disabled: busy,
    // Every details field is required; submitDetails says which is missing.
    "aria-required": true,
    onChange: (event: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) =>
      setDetails((current) => ({ ...current, [key]: event.target.value })),
  });

  const finish = (session: AuthSession, path = "/org") => {
    setSession(session.user, session.capabilities ?? []);
    router.replace(path);
  };

  const submitDetails = (event: React.FormEvent) => {
    event.preventDefault();
    const required: Array<keyof Details> = [
      "first_name", "last_name", "email", "phone", "company_name", "industry",
    ];
    if (required.some((key) => !details[key].trim())) {
      setError("Fill in every field to register your company.");
      return;
    }
    if (details.industry === "Other" && !details.industry_other.trim()) {
      setError("Tell us your industry when you choose Other.");
      return;
    }
    if (demoModeEnabled() && !password.trim()) {
      setError("Enter a password.");
      return;
    }
    run(async () => {
      if (demoModeEnabled()) {
        try {
          // The demo asks for no payment on the way, so the chosen plan is next.
          const plan = currentChosenPlan();
          finish(
            await apiPost<AuthSession>(`${BASE}/demo`, {
              ...details,
              industry_other:
                details.industry === "Other" ? details.industry_other : null,
              password,
            }),
            plan ? planPaymentPath(plan) : undefined
          );
        } catch (failure) {
          if (failure instanceof ApiError && failure.status === 409) {
            setError(apiErrorMessage(failure));
            return;
          }
          throw failure;
        }
        return;
      }
      await apiPost(`${BASE}/register`, {
        ...details,
        industry_other: details.industry === "Other" ? details.industry_other : null,
      });
      setPendingEmail(details.email.trim());
      setState({ stage: "verify_email", email: details.email.trim() });
    });
  };

  const submitResume = (event: React.FormEvent) => {
    event.preventDefault();
    if (!pendingEmail.trim()) {
      setError("Enter the email address you registered with.");
      return;
    }
    run(async () => {
      await apiPost(`${BASE}/code/resend`, { email: pendingEmail.trim() });
      setResuming(false);
      setState({ stage: "verify_email", email: pendingEmail.trim() });
    });
  };

  const email = state?.email ?? pendingEmail;

  const submitCode = (event: React.FormEvent) => {
    event.preventDefault();
    if (!code.trim()) {
      setError("Enter the six-digit security code from the email.");
      return;
    }
    run(async () => {
      const next = await apiPost<OnboardingState>(`${BASE}/code/verify`, {
        email,
        code: code.trim(),
      });
      setCode("");
      setState(next);
    });
  };

  const resend = () =>
    run(async () => {
      await apiPost(`${BASE}/code/resend`, { email });
      setNotice("A new security code is on its way. Use the newest email.");
    });

  /** Ask the server until it has seen the payment (its webhook settles it too). */
  const confirmPayment = async () => {
    setPaymentPending(true);
    for (let attempt = 0; attempt < CONFIRM_ATTEMPTS && alive.current; attempt += 1) {
      await new Promise((resolve) => setTimeout(resolve, backoffDelay(CONFIRM_BASE_MS, attempt)));
      if (!alive.current) return;
      try {
        const next = await apiGet<OnboardingState>(`${BASE}/state`);
        if (next.stage !== "choose_pack") {
          setState(next);
          setPaymentPending(false);
          return;
        }
      } catch {
        // The server may still be waking; the next attempt asks again.
      }
    }
    if (alive.current) setError(PAYMENT_UNCONFIRMED);
  };

  const buy = (plan: BillingPlan) =>
    run(async () => {
      const order = await apiPost<{
        razorpay_order_id: string; razorpay_key_id: string; total_inr: number;
        settled?: boolean;
      }>(`${BASE}/purchase`, { plan_id: plan.id });
      if (order.settled) {
        // Payments are off: the server granted the plan, so go to the next step.
        setState(await apiGet<OnboardingState>(`${BASE}/state`));
        return;
      }
      await new Promise<void>((resolve, reject) => {
        void openOrderCheckout({
          keyId: order.razorpay_key_id,
          orderId: order.razorpay_order_id,
          amountInr: order.total_inr,
          name: "Vivekium",
          description: `${plan.name} plan`,
          prefill: { email, name: state?.first_name ?? undefined },
          onSuccess: (payload) => {
            apiPost<OnboardingState>(`${BASE}/purchase/verify`, payload)
              .then((next) => {
                setState(next);
                resolve();
              })
              .catch(() => {
                // The money is with Razorpay: this is not a failed purchase.
                void confirmPayment();
                resolve();
              });
          },
          onDismiss: () => resolve(),
        }).then((opened) => {
          if (!opened) {
            reject(
              new Error(
                "Checkout could not open. Check that your browser is not blocking payment scripts, then retry."
              )
            );
          }
        });
      });
    });

  const submitPassword = (event: React.FormEvent) => {
    event.preventDefault();
    if (existingSignIn) {
      if (!password) {
        setError("Enter your existing password.");
        return;
      }
      run(async () => {
        try {
          const { firebaseAuth, signInWithEmailAndPassword } = await loadFirebase();
          const credential = await signInWithEmailAndPassword(firebaseAuth, email, password);
          finish(
            await apiPost<AuthSession>(`${BASE}/activate`, {
              id_token: await credential.user.getIdToken(),
            })
          );
        } catch (failure) {
          if (failure instanceof ApiError) throw failure;
          throw new Error(friendlyAuthError(failure) ?? "That password did not work.");
        }
      });
      return;
    }
    if (!isPasswordValid(rules)) {
      setError("Use at least 8 characters with an uppercase letter, a lowercase letter and a number.");
      return;
    }
    run(async () => {
      try {
        finish(await apiPost<AuthSession>(`${BASE}/activate`, { password }));
      } catch (failure) {
        if (failure instanceof ApiError && failure.status === 409) {
          // The address already has a sign-in: finish with it instead.
          setExistingSignIn(true);
          setPassword("");
        }
        throw failure;
      }
    });
  };

  if (!state && !loadError) {
    return (
      <AuthShell backToHome title="Register your company">
        <LoadingRows rows={3} label="Loading your registration" />
      </AuthShell>
    );
  }

  if (loadError || !state) {
    return (
      <AuthShell backToHome title="Register your company" description={loadError}>
        <Button size="lg" className="w-full" onClick={() => void loadState()}>
          Try again
        </Button>
      </AuthShell>
    );
  }

  // Only after the first answer above, so the server never renders it.
  const wanted = currentChosenPlan();
  const loginHref = withPlan("/company/login", wanted);
  const footer = (
    <p>
      Already registered? <AuthLink href={loginHref}>Client login</AuthLink>
    </p>
  );

  if (state.stage === "done") {
    return (
      <AuthShell
        backToHome
        title="Your company is ready"
        description="Your registration is finished. Sign in with your email and password."
      >
        <Button asChild size="lg" className="w-full">
          <a href={loginHref}>Go to company login</a>
        </Button>
      </AuthShell>
    );
  }

  if (state.stage === "details" && resuming) {
    return (
      <AuthShell
        backToHome
        title="Continue your registration"
        description="Enter the email address you registered with and we will send a new security code."
        footer={footer}
      >
        <form className="space-y-4" onSubmit={submitResume}>
          <div className="space-y-1.5">
            <Label htmlFor="resume-email">Company email</Label>
            <Input
              id="resume-email"
              type="email"
              autoComplete="email"
              value={pendingEmail}
              disabled={busy}
              onChange={(event) => setPendingEmail(event.target.value)}
            />
          </div>
          <Button size="lg" className="w-full" disabled={busy}>
            {busy ? <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" /> : null}
            Send a security code
          </Button>
        </form>
        <p className="text-center text-sm">
          <button type="button" className="font-semibold underline" onClick={() => setResuming(false)}>
            Start a new registration instead
          </button>
        </p>
        {error ? <InlineError>{error}</InlineError> : null}
      </AuthShell>
    );
  }

  if (state.stage === "details") {
    return (
      <AuthShell
        backToHome
        title="Register your company"
        description="Create your company workspace. You will be its Company Super Admin and can invite your team after your first payment."
        footer={footer}
      >
        <form className="space-y-4" onSubmit={submitDetails}>
          <RequiredLegend />
          <div className="grid gap-4 sm:grid-cols-2">
            <div className="space-y-1.5">
              <Label htmlFor="reg-first" className={REQUIRED_LABEL}>First name</Label>
              <Input id="reg-first" autoComplete="given-name" {...field("first_name")} />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="reg-last" className={REQUIRED_LABEL}>Last name</Label>
              <Input id="reg-last" autoComplete="family-name" {...field("last_name")} />
            </div>
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="reg-email" className={REQUIRED_LABEL}>Company email</Label>
            <Input id="reg-email" type="email" autoComplete="email" {...field("email")} />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="reg-phone" className={REQUIRED_LABEL}>Mobile number</Label>
            <Input
              id="reg-phone"
              type="tel"
              autoComplete="tel"
              placeholder="+91 98765 43210"
              {...field("phone")}
            />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="reg-company" className={REQUIRED_LABEL}>Company name</Label>
            <Input id="reg-company" autoComplete="organization" {...field("company_name")} />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="reg-industry" className={REQUIRED_LABEL}>Industry</Label>
            <select id="reg-industry" className={SELECT_CLASS} {...field("industry")}>
              <option value="" disabled>
                Choose an industry
              </option>
              {INDUSTRIES.map((industry) => (
                <option key={industry} value={industry}>
                  {industry}
                </option>
              ))}
            </select>
          </div>
          {details.industry === "Other" ? (
            <div className="space-y-1.5">
              <Label htmlFor="reg-industry-other" className={REQUIRED_LABEL}>Your industry</Label>
              <Input id="reg-industry-other" {...field("industry_other")} />
            </div>
          ) : null}
          {demoModeEnabled() ? (
            <div className="space-y-1.5">
              <Label htmlFor="reg-demo-password" className={REQUIRED_LABEL}>Password</Label>
              <div className="relative">
                <Input
                  id="reg-demo-password"
                  type={showPassword ? "text" : "password"}
                  autoComplete="new-password"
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
          ) : null}
          <Button size="lg" className="w-full" disabled={busy}>
            {busy ? <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" /> : null}
            {demoModeEnabled() ? "Create demo workspace" : "Send security code"}
          </Button>
        </form>
        <p className="text-center text-sm">
          Already started?{" "}
          <button
            type="button"
            className="font-semibold underline"
            onClick={() => {
              setError(null);
              setResuming(true);
            }}
          >
            Continue your registration
          </button>
        </p>
        {error ? <InlineError>{error}</InlineError> : null}
      </AuthShell>
    );
  }

  if (state.stage === "verify_email") {
    return (
      <AuthShell
        backToHome
        title="Check your email"
        description="Enter the six-digit security code we sent to your company email. It expires in ten minutes."
        footer={footer}
      >
        <div className="flex items-start gap-3 rounded-xl border border-border bg-brand-100/50 px-4 py-3">
          <MailCheck className="mt-0.5 h-4 w-4 shrink-0 text-violet-600" aria-hidden="true" />
          <p className="min-w-0 truncate text-sm font-semibold">{email}</p>
        </div>
        <form className="space-y-4" onSubmit={submitCode}>
          <div className="space-y-1.5">
            <Label htmlFor="reg-code">Security code</Label>
            <Input
              id="reg-code"
              inputMode="numeric"
              autoComplete="one-time-code"
              maxLength={6}
              value={code}
              disabled={busy}
              onChange={(event) => setCode(event.target.value.replace(/\D/g, ""))}
            />
          </div>
          <Button size="lg" className="w-full" disabled={busy}>
            {busy ? <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" /> : null}
            Verify email
          </Button>
        </form>
        <p className="text-center text-sm">
          No email?{" "}
          <button type="button" className="font-semibold underline" disabled={busy} onClick={resend}>
            Send a new security code
          </button>
        </p>
        {notice ? <p role="status" className="text-center text-sm">{notice}</p> : null}
        {error ? <InlineError>{error}</InlineError> : null}
      </AuthShell>
    );
  }

  if (state.stage === "choose_pack") {
    // The plan Buy Now was pressed for comes first, on its own row.
    const chosen = plans?.plans.find((plan) => plan.id === wanted);
    return (
      <AuthShell
        backToHome
        title={chosen ? `Pay for the ${chosen.name} plan` : "Choose your plan"}
        description={`A paid plan activates ${state.company_name ?? "your company"}. You buy a fixed number of credits.`}
        footer={footer}
      >
        {plans ? (
          <div className="grid gap-4 sm:grid-cols-2">
            {[...plans.plans]
              .sort((a, b) => Number(b === chosen) - Number(a === chosen))
              .map((plan) => (
                <div
                  key={plan.id}
                  className={`rounded-xl border bg-surface p-5 ${plan === chosen ? "border-2 border-brand-600 sm:col-span-2" : "border-border"}`}
                >
                  <h2 className="text-heading">{plan.name}</h2>
                  <p className="mt-2 [--auth-text:1.5rem] font-semibold tabular-nums">{formatInr(plan.price_inr)}</p>
                  <p className="mt-2 text-sm">{plan.credits.toLocaleString("en-IN")} credits</p>
                  <p className="mt-3 text-sm">GST: {formatInr(plan.gst_inr)}. Due today: {formatInr(plan.total_inr)}.</p>
                  <p className="mt-2 text-sm">{plan.one_time ? `${FIRST_TIME_PURCHASE}. ` : ""}{planValidity(plan)}</p>
                  <Button
                    className="mt-5 w-full"
                    variant={chosen && plan !== chosen ? "outline" : "default"}
                    disabled={busy || paymentPending}
                    onClick={() => buy(plan)}
                  >
                    {busy ? "Opening checkout..." : `Buy ${plan.name}`}
                  </Button>
                </div>
              ))}
          </div>
        ) : plansError ? (
          <InlineError
            action={<Button variant="outline" onClick={() => void reloadPlans()}>Try again</Button>}
          >
            The current prices could not be loaded.
          </InlineError>
        ) : (
          <LoadingRows rows={2} label="Loading plans" />
        )}
        {paymentPending && !error ? (
          <p role="status" className="mt-4 text-sm">
            Razorpay has your payment. We are confirming it. Do not pay again.
          </p>
        ) : null}
        {notice ? <p role="status" className="mt-4 text-sm">{notice}</p> : null}
        {error ? <InlineError>{error}</InlineError> : null}
      </AuthShell>
    );
  }

  // set_password
  return (
    <AuthShell
      backToHome
      title="Set your password"
      description="Payment confirmed. Set the password you will use to sign in to your company workspace."
      footer={footer}
    >
      <form className="space-y-4" onSubmit={submitPassword}>
        <div className="space-y-1.5">
          <Label htmlFor="reg-login-email">Email address</Label>
          <Input id="reg-login-email" type="email" autoComplete="username" value={email} readOnly aria-readonly="true" />
        </div>
        <div className="space-y-1.5">
          <Label htmlFor="reg-password">
            {existingSignIn ? "Your existing password" : "Create a password"}
          </Label>
          <div className="relative">
            <Input
              id="reg-password"
              type={showPassword ? "text" : "password"}
              autoComplete={existingSignIn ? "current-password" : "new-password"}
              value={password}
              disabled={busy}
              className="pr-11"
              onChange={(event) => setPassword(event.target.value)}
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
          {existingSignIn ? null : <PasswordRules rules={rules} />}
        </div>
        <Button size="lg" className="w-full" disabled={busy}>
          {busy ? <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" /> : null}
          {existingSignIn ? "Sign in and open workspace" : "Set password and open workspace"}
        </Button>
      </form>
      {error ? <InlineError>{error}</InlineError> : null}
    </AuthShell>
  );
}
