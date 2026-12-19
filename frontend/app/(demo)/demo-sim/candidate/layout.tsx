"use client";

import * as React from "react";
import { useRouter } from "next/navigation";
import { BellRing, Briefcase, ListChecks, Mail, MessagesSquare, Settings, ShieldCheck, UserRound } from "lucide-react";

import { EmptyState, MAIN_CONTENT_ID } from "@/components/page-primitives";
import { Button } from "@/components/ui/button";
import { findCandidate } from "@/lib/demo-sim/actions";
import { JOHN } from "@/lib/demo-sim/seed";
import { update, useDemo } from "@/lib/demo-sim/store";
import { DemoShell } from "../_components/demo-shell";
import { CandidateProvider } from "../_components/use-candidate";

const ROOT = "/demo-sim/candidate";

export default function CandidateLayout({ children }: { children: React.ReactNode }) {
  const state = useDemo();
  const router = useRouter();
  const candidate = findCandidate(state, state.session.candidate);

  if (!candidate) {
    const deleted = !state.candidates.some((c) => c.id === JOHN);
    return (
      <main id={MAIN_CONTENT_ID} className="mx-auto max-w-2xl px-4 py-16">
        <h1 className="sr-only">Candidate Portal</h1>
        <EmptyState
          icon={UserRound}
          title={deleted ? "This sample profile has been deleted" : "You are signed out"}
          description={deleted ? "Create a new sample profile to carry on as a candidate." : "Sign in to see your applications and messages."}
          action={
            <Button onClick={() => router.push(deleted ? "/demo-sim/sign-up" : "/demo-sim/sign-in")}>
              {deleted ? "Create a profile" : "Sign in"}
            </Button>
          }
        />
      </main>
    );
  }

  const { name, email } = candidate.profile;
  return (
    <CandidateProvider value={candidate}>
      <DemoShell
        portal="candidate"
        title="Candidate Portal"
        person={{ name, detail: email }}
        signOut={() => {
          update((draft) => {
            draft.session.candidate = null;
          });
          router.push("/demo-sim/sign-in");
        }}
        nav={[
          { href: ROOT, label: "New Jobs", icon: Briefcase, exact: true },
          { href: `${ROOT}/applications`, label: "Applied Jobs", icon: ListChecks },
          { href: `${ROOT}/updates`, label: "Updates", icon: BellRing, badge: state.notices.filter((n) => n.to === candidate.id && !n.read).length },
          { href: `${ROOT}/messages`, label: "Messages", icon: MessagesSquare, badge: state.threads.filter((t) => t.candidateId === candidate.id && t.unreadByCandidate).length },
          { href: `${ROOT}/emails`, label: "Emails", icon: Mail, badge: state.emails.filter((e) => e.to === email && !e.read).length },
          { href: `${ROOT}/profile`, label: "My Profile", icon: UserRound },
          { href: `${ROOT}/privacy`, label: "Privacy and consent", icon: ShieldCheck },
          { href: `${ROOT}/settings`, label: "Settings", icon: Settings },
        ]}
      >
        {children}
      </DemoShell>
    </CandidateProvider>
  );
}
