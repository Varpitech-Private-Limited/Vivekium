"use client";

// What every company and provider page shares: who is viewing, what they may
// do, and one way to run a change that may be refused.
import * as React from "react";
import Link from "next/link";

import { ErrorState } from "@/components/page-primitives";
import { Button } from "@/components/ui/button";
import { useToast } from "@/components/ui/toast";
import { act, useDemo } from "@/lib/demo-sim/store";
import type { DemoState } from "@/lib/demo-sim/types";
import { findStaff, holds } from "@/lib/demo-sim/workspace";
import { COMPANY_ROLE_LABELS } from "@/lib/staff-roles";
import { DemoPage } from "./demo-shell";

export function useWorkspace() {
  const state = useDemo();
  const me = findStaff(state, state.session.company);
  return {
    state,
    me,
    company: state.companies.find((item) => item.id === me?.companyId),
    workspace: state.workspaces.find((item) => item.companyId === me?.companyId),
    can: (capability: string) => holds(me, capability),
  };
}

/** Runs a change after the usual pause. A refusal becomes a message and nothing is saved. */
export function useRun() {
  const { toast } = useToast();
  const [busy, setBusy] = React.useState(false);
  const run = async (recipe: (draft: DemoState) => void, done?: { title: string; description?: string }): Promise<boolean> => {
    setBusy(true);
    try {
      await act(recipe);
      if (done) toast(done);
      return true;
    } catch (error) {
      toast({ title: "That was not done", description: error instanceof Error ? error.message : undefined, variant: "destructive" });
      return false;
    } finally {
      setBusy(false);
    }
  };
  return { busy, run };
}

/** A company page that only some roles may open, and says so to the rest. */
export function CompanyPage({
  title,
  description,
  actions,
  needs,
  children,
}: {
  title: string;
  description?: string;
  actions?: React.ReactNode;
  /** Any one of these permissions opens the page. */
  needs: string[];
  children: React.ReactNode;
}) {
  const { me, can } = useWorkspace();
  if (needs.some(can)) return <DemoPage title={title} description={description} actions={actions}>{children}</DemoPage>;
  return (
    <DemoPage title={title} description={description}>
      <ErrorState
        title={`${title} is not part of your access`}
        description={me ? `${me.name} is signed in as ${COMPANY_ROLE_LABELS[me.role]}. The Company Owner can open this page, and chooses who else may.` : undefined}
      />
    </DemoPage>
  );
}

function Closed({ name, href, where }: { name: string; href: string; where: string }) {
  return (
    <DemoPage title="Signed out">
      <ErrorState
        title={`${name} can no longer sign in`}
        description="This account was turned off. Choose another person above, or turn the account back on."
        action={<Button asChild variant="outline"><Link href={href}>{where}</Link></Button>}
      />
    </DemoPage>
  );
}

/** Stops a deactivated team member at the door, as signing in would. */
export function StaffGate({ children }: { children: React.ReactNode }) {
  const { me } = useWorkspace();
  return me?.status === "disabled" ? <Closed name={me.name} href="/demo-sim" where="Choose another person" /> : children;
}

/** The same for the Business Development team, which the Provider looks after. */
export function BDGate({ children }: { children: React.ReactNode }) {
  const state = useDemo();
  const member = state.bdTeam.find((item) => item.id === state.session.bd);
  return member && member.status !== "disabled" ? children : <Closed name={member?.name ?? "This person"} href="/demo-sim/provider/bd" where="Open the team in the Provider portal" />;
}
