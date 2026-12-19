"use client";

import * as React from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";

import { InlineError } from "@/components/page-primitives";
import { Button } from "@/components/ui/button";
import { FormField } from "@/components/ui/form";
import { Input } from "@/components/ui/input";
import { signUp } from "@/lib/demo-sim/actions";
import { act, latency, useDemo } from "@/lib/demo-sim/store";
import { EntryCard } from "../_components/entry-card";

const CODE = "123456";

/** Register, confirm a sample code, arrive at an empty profile. */
export default function SignUpPage() {
  const router = useRouter();
  const { consents } = useDemo();
  const [step, setStep] = React.useState<"details" | "code">("details");
  const [name, setName] = React.useState("John Doe");
  const [email, setEmail] = React.useState("john.doe@example.com");
  const [agreed, setAgreed] = React.useState(false);
  const [code, setCode] = React.useState("");
  const [error, setError] = React.useState<string | null>(null);
  const [busy, setBusy] = React.useState(false);

  const submit = async (event: React.FormEvent) => {
    event.preventDefault();
    if (step === "details") {
      if (!name.trim()) return setError("Enter a name.");
      if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email.trim())) return setError("Enter a valid email address.");
      if (!agreed) return setError("Agree to the notice to create a profile.");
      setError(null);
      setBusy(true);
      await latency();
      setBusy(false);
      return setStep("code");
    }
    if (code.trim() !== CODE) return setError(`That is not the code. The sample code is ${CODE}.`);
    setError(null);
    setBusy(true);
    await act((draft) => signUp(draft, name.trim(), email.trim()));
    router.push("/demo-sim/candidate/profile");
  };

  return (
    <EntryCard
      title={step === "details" ? "Create a profile" : "Check your email"}
      description={step === "details" ? "This replaces the sample candidate with a new, empty profile." : `The product would email you a code. In this demo it is ${CODE}.`}
    >
      <form onSubmit={submit} noValidate className="space-y-5">
        {step === "details" ? (
          <>
            <FormField label="Full name" htmlFor="signup-name" required hint="Please keep it fictional. It stays in this browser.">
              <Input id="signup-name" value={name} maxLength={120} onChange={(event) => setName(event.target.value)} />
            </FormField>
            <FormField label="Email" htmlFor="signup-email" required>
              <Input id="signup-email" type="email" value={email} maxLength={200} onChange={(event) => setEmail(event.target.value)} />
            </FormField>
            <div className="space-y-3 rounded-md border border-border bg-muted/40 p-4 text-sm leading-6">
              <p className="font-medium">What you are agreeing to</p>
              <ul className="list-disc space-y-2 pl-5">
                {consents.map((consent) => <li key={consent.key}>{consent.text}</li>)}
              </ul>
              <label className="flex gap-3 font-medium">
                <input type="checkbox" className="mt-1 h-4 w-4 shrink-0" checked={agreed} onChange={(event) => setAgreed(event.target.checked)} />
                <span>I have read this and I agree. I can withdraw each one later.</span>
              </label>
            </div>
          </>
        ) : (
          <FormField label="Security code" htmlFor="signup-code" required>
            <Input id="signup-code" inputMode="numeric" autoComplete="off" value={code} maxLength={6} onChange={(event) => setCode(event.target.value)} />
          </FormField>
        )}
        <InlineError>{error}</InlineError>
        <Button type="submit" size="lg" className="w-full" disabled={busy}>
          {busy ? "One moment" : step === "details" ? "Continue" : "Create profile"}
        </Button>
      </form>
      <p className="text-sm">
        Already have a profile? <Link className="font-medium underline underline-offset-4" href="/demo-sim/sign-in">Sign in</Link>
      </p>
    </EntryCard>
  );
}
