"use client";

import * as React from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";

import { Button } from "@/components/ui/button";
import { findCandidate } from "@/lib/demo-sim/actions";
import { JOHN } from "@/lib/demo-sim/seed";
import { act, useDemo } from "@/lib/demo-sim/store";
import { EntryCard } from "../_components/entry-card";

export default function SignInPage() {
  const router = useRouter();
  const account = findCandidate(useDemo(), JOHN)?.profile;
  const [busy, setBusy] = React.useState(false);

  const signIn = async () => {
    setBusy(true);
    await act((draft) => {
      draft.session.candidate = JOHN;
    });
    router.push("/demo-sim/candidate");
  };

  return (
    <EntryCard title="Sign in" description="The demo never asks for a password. Choose the sample account to carry on.">
      {account ? (
        <Button size="lg" className="w-full" disabled={busy} onClick={() => void signIn()}>
          {busy ? "Signing in" : `Continue as ${account.name}`}
        </Button>
      ) : (
        <p className="text-sm">There is no sample account right now because it was deleted.</p>
      )}
      <p className="text-sm">
        New here? <Link className="font-medium underline underline-offset-4" href="/demo-sim/sign-up">Create a sample profile</Link>
      </p>
    </EntryCard>
  );
}
