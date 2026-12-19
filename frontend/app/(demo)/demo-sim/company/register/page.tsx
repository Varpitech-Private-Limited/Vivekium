"use client";

import * as React from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";

import { InlineError, LoadingRows } from "@/components/page-primitives";
import { Button } from "@/components/ui/button";
import { FormField } from "@/components/ui/form";
import { Input } from "@/components/ui/input";
import { registerCompany } from "@/lib/demo-sim/hiring";
import { PLANS } from "@/lib/demo-sim/seed-workspace";
import { latency, useLoaded } from "@/lib/demo-sim/store";
import { inr } from "@/lib/demo-sim/workspace";
import { EntryCard } from "../../_components/entry-card";
import { SELECT, useAction } from "../jobs/_parts/use-action";

const CODE = "123456";
const [TRIAL] = PLANS;
const INDUSTRIES = ["Technology", "Healthcare", "Manufacturing", "Financial services", "Retail", "Education", "Other"];
const TITLES = {
  details: ["Register your company", "Create a company workspace. You will own it and can invite your team."],
  code: ["Check your email", `The product would email you a security code. In this demo it is ${CODE}.`],
  plan: ["Choose your plan", "A plan gives a company its reports. Every new company can start with one Trial. Nothing is charged here."],
  done: ["Your company is ready", "Your registration is finished. No password is needed in this demo."],
} as const;

/** Details, a sample code, a sample plan, then the new owner's workspace. */
export default function RegisterPage() {
  const router = useRouter();
  const loaded = useLoaded();
  const { busy, error, run } = useAction();
  const [step, setStep] = React.useState<keyof typeof TITLES>("details");
  const [given, setGiven] = React.useState({ name: "Jamie Sample", email: "jamie.sample@example.com", company: "", industry: INDUSTRIES[0] });
  const [code, setCode] = React.useState("");
  const [problem, setProblem] = React.useState<string | null>(null);
  const [waiting, setWaiting] = React.useState(false);

  const next = async (event: React.FormEvent) => {
    event.preventDefault();
    if (step === "details") {
      if (!given.name.trim()) return setProblem("Enter your name.");
      if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(given.email.trim())) return setProblem("Enter a valid email address.");
      if (!given.company.trim()) return setProblem("Enter the company name.");
    } else if (code.trim() !== CODE) {
      return setProblem(`That is not the code. The sample code is ${CODE}.`);
    }
    setProblem(null);
    setWaiting(true);
    await latency();
    setWaiting(false);
    setStep(step === "details" ? "code" : "plan");
  };

  const start = async () => {
    const clean = { ...given, name: given.name.trim(), email: given.email.trim(), company: given.company.trim() };
    if (await run("register", `${clean.company} is registered`, (draft) => registerCompany(draft, clean))) setStep("done");
  };
  const field = (key: "name" | "email" | "company", label: string, hint?: string) => (
    <FormField label={label} htmlFor={`register-${key}`} required hint={hint}>
      <Input id={`register-${key}`} type={key === "email" ? "email" : "text"} maxLength={160} value={given[key]} onChange={(event) => setGiven({ ...given, [key]: event.target.value })} />
    </FormField>
  );
  const [title, description] = TITLES[step];

  return (
    <EntryCard title={title} description={description}>
      {!loaded ? <LoadingRows rows={3} label="Loading registration" /> : null}
      {loaded && (step === "details" || step === "code") ? (
        <form onSubmit={next} noValidate className="space-y-5">
          {step === "details" ? (
            <>
              {field("name", "Full name", "Please keep it fictional. It stays in this browser.")}
              {field("email", "Company email")}
              {field("company", "Company name")}
              <FormField label="Industry" htmlFor="register-industry">
                <select id="register-industry" className={SELECT} value={given.industry} onChange={(event) => setGiven({ ...given, industry: event.target.value })}>
                  {INDUSTRIES.map((item) => <option key={item}>{item}</option>)}
                </select>
              </FormField>
            </>
          ) : (
            <FormField label="Security code" htmlFor="register-code" required>
              <Input id="register-code" inputMode="numeric" autoComplete="off" maxLength={6} value={code} onChange={(event) => setCode(event.target.value)} />
            </FormField>
          )}
          <InlineError>{problem}</InlineError>
          <Button type="submit" size="lg" className="w-full" disabled={waiting}>{waiting ? "One moment" : "Continue"}</Button>
        </form>
      ) : null}
      {step === "plan" ? (
        <div className="space-y-4">
          <section aria-labelledby="pilot" className="space-y-2 rounded-xl border border-border p-5 text-sm">
            <h2 id="pilot" className="text-subheading font-semibold">{TRIAL.name}</h2>
            <p>{TRIAL.reports} reports for {inr(TRIAL.price)} plus GST. Each V-HINT Analysis uses one. Other plans are on the Billing page.</p>
          </section>
          <InlineError>{error}</InlineError>
          <div className="flex flex-wrap gap-2">
            <Button size="lg" disabled={busy !== null} onClick={() => void start()}>{busy ? "Setting up" : "Simulate buying the Trial"}</Button>
            {error ? <Button size="lg" variant="outline" onClick={() => setStep("details")}>Change the details</Button> : null}
          </div>
        </div>
      ) : null}
      {step === "done" ? <Button size="lg" className="w-full" onClick={() => router.push("/demo-sim/company")}>Open the workspace</Button> : null}
      {step === "details" ? <p className="text-sm">Already registered? <Link className="font-medium underline underline-offset-4" href="/demo-sim">Choose a person to sign in as</Link></p> : null}
    </EntryCard>
  );
}
