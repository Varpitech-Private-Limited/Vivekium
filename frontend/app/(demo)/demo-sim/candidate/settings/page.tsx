"use client";

import * as React from "react";
import Link from "next/link";

import { DetailItem, Section } from "@/components/page-primitives";
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
  AlertDialogTrigger,
} from "@/components/ui/alert-dialog";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Switch } from "@/components/ui/switch";
import { useToast } from "@/components/ui/toast";
import { deleteCandidate } from "@/lib/demo-sim/actions";
import { day } from "@/lib/demo-sim/format";
import { act } from "@/lib/demo-sim/store";
import { DemoPage } from "../../_components/demo-shell";
import { ThemeCard } from "../../_components/theme-card";
import { useCandidate } from "../../_components/use-candidate";

const WORD = "DELETE";

export default function SettingsPage() {
  const { candidate, state } = useCandidate();
  const { toast } = useToast();
  const [typed, setTyped] = React.useState("");
  const { emailUpdates, keepProfile, confirmedAt } = state.candidateSettings;

  const set = (change: Partial<typeof state.candidateSettings>) =>
    void act((draft) => {
      Object.assign(draft.candidateSettings, change);
    }).then(() => toast({ title: "Setting saved" }));

  return (
    <DemoPage title="Settings" description="Your account, how the product looks, and how long your profile is kept.">
      <div className="mx-auto max-w-3xl space-y-6">
        <Section title="Account" actions={<Button asChild size="sm" variant="outline"><Link href="/demo-sim/candidate/profile">Edit profile</Link></Button>}>
          <dl className="grid gap-4 sm:grid-cols-2">
            <DetailItem label="Name">{candidate.profile.name}</DetailItem>
            <DetailItem label="Email">{candidate.profile.email}</DetailItem>
            <DetailItem label="Phone">{candidate.profile.phone || "Not added"}</DetailItem>
          </dl>
        </Section>

        <ThemeCard />

        <Section title="Email updates" description="Updates always appear in the portal. Choose whether they also reach your mailbox.">
          <div className="flex items-center justify-between gap-4">
            <Label htmlFor="email-updates">Email me when an application changes</Label>
            <Switch id="email-updates" checked={emailUpdates} onCheckedChange={(on) => set({ emailUpdates: on })} />
          </div>
        </Section>

        <Section title="Keeping your profile" description="Every six months we ask whether you would like your profile kept.">
          <div className="flex items-center justify-between gap-4">
            <Label htmlFor="keep-profile">Keep my profile for future roles</Label>
            <Switch id="keep-profile" checked={keepProfile} onCheckedChange={(on) => set({ keepProfile: on })} />
          </div>
          <p className="mt-4 text-sm">
            {keepProfile ? `Last confirmed on ${day(confirmedAt)}.` : "Your profile will be removed when your last application closes."}
          </p>
          {keepProfile ? (
            <Button className="mt-4" size="sm" variant="outline" onClick={() => set({ confirmedAt: new Date().toISOString() })}>
              Confirm again today
            </Button>
          ) : null}
        </Section>

        <Section title="Delete my account" description="Removes your profile, applications, messages and assessments. This cannot be undone.">
          <AlertDialog onOpenChange={() => setTyped("")}>
            <AlertDialogTrigger asChild>
              <Button variant="destructive">Delete my account</Button>
            </AlertDialogTrigger>
            <AlertDialogContent>
              <AlertDialogHeader>
                <AlertDialogTitle>Delete this sample account?</AlertDialogTitle>
                <AlertDialogDescription>
                  Every application in progress is cancelled. Type {WORD} to confirm. Resetting the demo brings John Doe back.
                </AlertDialogDescription>
              </AlertDialogHeader>
              <Label htmlFor="delete-word">Type {WORD}</Label>
              <Input id="delete-word" autoComplete="off" value={typed} onChange={(event) => setTyped(event.target.value)} />
              <AlertDialogFooter>
                <AlertDialogCancel>Keep my account</AlertDialogCancel>
                <AlertDialogAction
                  disabled={typed !== WORD}
                  onClick={() => void act((draft) => deleteCandidate(draft, candidate.id)).then(() => toast({ title: "Account deleted" }))}
                >
                  Delete account
                </AlertDialogAction>
              </AlertDialogFooter>
            </AlertDialogContent>
          </AlertDialog>
        </Section>
      </div>
    </DemoPage>
  );
}
