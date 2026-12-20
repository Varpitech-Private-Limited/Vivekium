"use client";

import * as React from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";

import { InlineError, LoadingRows } from "@/components/page-primitives";
import { Button } from "@/components/ui/button";
import { FormField } from "@/components/ui/form";
import { Input } from "@/components/ui/input";
import { acceptInvitation, staffInvitation } from "@/lib/demo-sim/hiring";
import { getState, useDemo, useLoaded } from "@/lib/demo-sim/store";
import { companyHome, titleOf } from "@/lib/demo-sim/workspace";
import { EntryCard } from "../../_components/entry-card";
import { useAction } from "../jobs/_parts/use-action";

export default function JoinPage() {
  return (
    <React.Suspense fallback={<LoadingRows label="Checking your invitation" />}>
      <Join />
    </React.Suspense>
  );
}

/** Accept a staff invitation. The link in the email carries that email's id. */
function Join() {
  const invite = useSearchParams().get("invite");
  const state = useDemo();
  const found = staffInvitation(state, invite);
  const loaded = useLoaded();
  const router = useRouter();
  const { busy, error, run } = useAction();
  const [edited, setEdited] = React.useState<string | null>(null);
  const [checked, setChecked] = React.useState(false);

  if (!loaded) return <EntryCard title="Join your team" description="Checking your invitation."><LoadingRows rows={3} label="Loading your invitation" /></EntryCard>;
  if (!found || !invite) {
    return (
      <EntryCard title="Invitation unavailable" description="This link is incomplete or no longer valid. Open the invitation from its email, or ask for a new one.">
        <Button asChild size="lg" className="w-full"><Link href="/demo-sim/emails">See every email</Link></Button>
      </EntryCard>
    );
  }
  const { email, member } = found;
  const joined = member.status === "active";
  const name = edited ?? email.toName;

  const accept = async (event: React.FormEvent) => {
    event.preventDefault();
    setChecked(true);
    if (!name.trim()) return;
    if (await run("join", joined ? "Welcome back" : `You joined ${email.data.company}`, (draft) => acceptInvitation(draft, invite, name.trim()))) router.push(companyHome(getState(), member.id));
  };
  return (
    <EntryCard title={`Join ${email.data.company}`} description={joined ? `${member.name} has already joined.` : `${email.data.inviter} invited you as ${titleOf(member)}. No password is needed in this demo.`}>
      <form onSubmit={accept} noValidate className="space-y-5">
        <FormField label="Full name" htmlFor="join-name" required error={checked && !name.trim() ? "Enter your name." : null}>
          <Input id="join-name" maxLength={120} readOnly={joined} value={joined ? member.name : name} onChange={(event) => setEdited(event.target.value)} />
        </FormField>
        <FormField label="Email address" htmlFor="join-email" hint="The invitation belongs to this address.">
          <Input id="join-email" type="email" readOnly value={email.to} />
        </FormField>
        <InlineError>{error}</InlineError>
        <Button type="submit" size="lg" className="w-full" disabled={busy !== null}>{busy ? "Joining" : joined ? "Open the workspace" : "Accept and join"}</Button>
      </form>
    </EntryCard>
  );
}
