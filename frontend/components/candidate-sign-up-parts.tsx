"use client";

import * as React from "react";
import { Loader2 } from "lucide-react";

import type { OpenQuestion } from "@/lib/candidate-sign-up";
import { MOBILE_REFUSED, canonicalMobile, type SignUpDetails } from "@/lib/candidate-account-rules";
import { AUTH_TITLE_ID, AuthShell, REQUIRED_LABEL } from "@/components/auth-shell";
import { InlineError } from "@/components/page-primitives";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";

/** Under the email box wherever a candidate creates an account (owner, 2026-12-31). */
export function UsernameNotice({ id }: { id: string }) {
  return (
    <div id={id} className="!mt-3 space-y-1 rounded-xl bg-violet-50 px-5 py-4">
      <p className="font-semibold text-ink">Your email is your username</p>
      <p>
        Please use the same email address on which the employer contacted you about this job. It will remain your
        username for as long as you use Vivekium, and it cannot be changed. Vivekium allows only one account for each
        candidate.
      </p>
    </div>
  );
}

export function MobileField({
  id,
  value,
  disabled,
  onChange,
}: {
  id: string;
  value: string;
  disabled: boolean;
  onChange: (value: string) => void;
}) {
  return (
    <div className="space-y-1.5">
      <Label htmlFor={id} className={REQUIRED_LABEL}>Mobile number</Label>
      <Input
        id={id}
        type="tel"
        autoComplete="tel"
        placeholder="+91 98765 43210"
        value={value}
        disabled={disabled}
        onChange={(event) => onChange(event.target.value)}
        required
      />
    </div>
  );
}

interface StepProps {
  question: OpenQuestion;
  busy: boolean;
  onAnswer: (details: SignUpDetails) => void;
  onCorrect: () => void;
  onCancel: () => void;
}

const MOBILE_TITLE = "Add your mobile number";
const MOBILE_TEXT = "Your account is created after you add your mobile number.";
const CONFIRM_TITLE = "Is this number correct?";
const CONFIRM_TEXT = "It is different from the mobile number on your resume.";

/** The form was replaced: focus goes to the new heading, so it is read out. */
function useHeadingFocus(id: string, step: OpenQuestion["step"]) {
  React.useEffect(() => document.getElementById(id)?.focus(), [id, step]);
}

/** The questions between a sign-in and a new candidate account. */
export function CandidateMobileStep({ question, busy, onAnswer, onCorrect, onCancel }: StepProps) {
  const [mobile, setMobile] = React.useState(question.mobile);
  const [error, setError] = React.useState<string | null>(null);

  const cancel = (
    <Button type="button" variant="ghost" className="w-full" disabled={busy} onClick={onCancel}>
      Use a different account
    </Button>
  );

  if (question.step === "confirm_mobile") {
    return (
      <div className="space-y-4">
        <p className="text-center font-semibold text-ink">{question.mobile}</p>
        <Button
          type="button"
          size="lg"
          className="w-full"
          disabled={busy}
          onClick={() => onAnswer({ mobile: question.mobile, mobile_confirmed: true })}
        >
          {busy ? <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" /> : null}
          Yes, continue
        </Button>
        <Button type="button" variant="outline" size="lg" className="w-full" disabled={busy} onClick={onCorrect}>
          Correct the number
        </Button>
        {cancel}
      </div>
    );
  }

  return (
    <form
      noValidate
      className="space-y-4"
      onSubmit={(event) => {
        event.preventDefault();
        const readable = canonicalMobile(mobile) !== null;
        setError(readable ? null : MOBILE_REFUSED);
        if (readable) onAnswer({ mobile: mobile.trim() });
      }}
    >
      <MobileField id="step-mobile" value={mobile} disabled={busy} onChange={setMobile} />
      {error ? <InlineError>{error}</InlineError> : null}
      <Button size="lg" className="w-full" disabled={busy}>
        {busy ? <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" /> : null}
        Continue
      </Button>
      {cancel}
    </form>
  );
}

/** The step in place of a page's own form. */
export function CandidateMobilePage({ error, ...step }: StepProps & { error: string | null }) {
  const confirming = step.question.step === "confirm_mobile";
  useHeadingFocus(AUTH_TITLE_ID, step.question.step);
  return (
    <AuthShell
      title={confirming ? CONFIRM_TITLE : MOBILE_TITLE}
      description={confirming ? CONFIRM_TEXT : MOBILE_TEXT}
    >
      <CandidateMobileStep {...step} />
      {error ? <InlineError>{error}</InlineError> : null}
    </AuthShell>
  );
}

/** The same step inside the apply page, which has its own frame. */
export function CandidateMobileSection(step: StepProps) {
  const confirming = step.question.step === "confirm_mobile";
  useHeadingFocus("mobile-step", step.question.step);
  return (
    <section aria-labelledby="mobile-step" className="space-y-4">
      <div className="space-y-1">
        <h2 id="mobile-step" tabIndex={-1} className="text-title-sm outline-none">{confirming ? CONFIRM_TITLE : MOBILE_TITLE}</h2>
        <p>{confirming ? CONFIRM_TEXT : MOBILE_TEXT}</p>
      </div>
      <CandidateMobileStep {...step} />
    </section>
  );
}
