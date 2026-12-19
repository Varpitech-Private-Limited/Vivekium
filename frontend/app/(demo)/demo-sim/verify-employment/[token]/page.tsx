"use client";

// The previous employer's form. Every required statement needs a yes or a no,
// because a box nobody ticked looks the same as one nobody read.
import * as React from "react";
import Link from "next/link";
import { useParams } from "next/navigation";

import { InlineError, LoadingRows } from "@/components/page-primitives";
import { Button } from "@/components/ui/button";
import { findCandidate } from "@/lib/demo-sim/actions";
import { answerCheck, CHECK_DONE } from "@/lib/demo-sim/hiring";
import { CHECK_ITEMS } from "@/lib/demo-sim/seed-hiring";
import { useDemo, useLoaded } from "@/lib/demo-sim/store";
import { EntryCard } from "../../_components/entry-card";
import { useAction } from "../../company/jobs/_parts/use-action";

export default function VerifyEmploymentPage() {
  const { token } = useParams<{ token: string }>();
  const state = useDemo();
  const loaded = useLoaded();
  const { busy, error, run } = useAction();
  const [answers, setAnswers] = React.useState<Record<string, boolean>>({});
  const [done, setDone] = React.useState(false);

  const check = state.hiring.checks.find((item) => item.token === token);
  const candidate = findCandidate(state, check?.candidateId ?? null);
  const emails = <Button asChild variant="outline"><Link href="/demo-sim/emails">See every email</Link></Button>;

  if (!loaded) return <EntryCard title="Employment verification" description="Opening the form."><LoadingRows rows={4} label="Loading the form" /></EntryCard>;
  if (!check || !candidate) {
    return <EntryCard title="Employment verification" description="This link is not valid. Check that you opened the whole link from your email.">{emails}</EntryCard>;
  }
  if (check.answeredAt) {
    return (
      <EntryCard title={done ? "Thank you" : "Employment verification"} description={done ? "Your response has been recorded. Nothing further is needed, and this link no longer works." : CHECK_DONE}>
        <p className="text-sm">In this demo, the answers now appear under Background verification in the candidate&apos;s analysis.</p>
        {emails}
      </EntryCard>
    );
  }

  const left = CHECK_ITEMS.filter((item) => item.required && !(item.key in answers)).length;
  const { name } = candidate.profile;
  return (
    <EntryCard title={`Employment verification for ${name}`} description={`${name} has named ${check.employer} as an employer. Please confirm each statement below. This takes under two minutes, and the link works once.`}>
      <dl className="space-y-1 text-sm">
        <div><dt className="inline font-medium">Job title stated: </dt><dd className="inline">{check.title}</dd></div>
        <div><dt className="inline font-medium">Employment period stated: </dt><dd className="inline">{check.from} to {check.to}</dd></div>
      </dl>
      <ul className="space-y-5">
        {CHECK_ITEMS.map((item) => (
          <li key={item.key} role="group" aria-labelledby={`item-${item.key}`} className="space-y-2">
            <p id={`item-${item.key}`} className="text-sm font-medium">{item.label}{item.required ? null : <span className="ml-2 text-xs font-normal">Optional</span>}</p>
            <div className="flex flex-wrap gap-2">
              {[true, false].map((value) => (
                <Button key={String(value)} size="sm" variant={answers[item.key] === value ? "default" : "outline"} aria-pressed={answers[item.key] === value} onClick={() => setAnswers({ ...answers, [item.key]: value })}>
                  {value ? "Confirm" : "Cannot confirm"}
                </Button>
              ))}
            </div>
          </li>
        ))}
      </ul>
      <InlineError>{error}</InlineError>
      <Button size="lg" disabled={busy !== null || left > 0} onClick={() => void run("send", "Response recorded", (draft) => answerCheck(draft, token, answers)).then(setDone)}>
        {busy ? "Submitting" : left ? `Answer ${left} more to submit` : "Submit verification"}
      </Button>
    </EntryCard>
  );
}
