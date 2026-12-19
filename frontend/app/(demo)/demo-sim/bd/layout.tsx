"use client";

import { Building2, Send, Settings, Sparkles, UserRoundSearch } from "lucide-react";

import { TooltipProvider } from "@/components/ui/tooltip";
import { DemoShell } from "../_components/demo-shell";
import { BDGate } from "../_components/workspace";

const ROOT = "/demo-sim/bd";

export default function BDLayout({ children }: { children: React.ReactNode }) {
  return (
    <TooltipProvider delayDuration={200}>
      <DemoShell
        portal="bd"
        title="Business Development"
        nav={[
          { href: ROOT, label: "BD Reach", icon: UserRoundSearch, exact: true },
          { href: `${ROOT}/ai-reach`, label: "AI Reach", icon: Sparkles },
          { href: `${ROOT}/customers`, label: "Customers", icon: Building2 },
          { href: `${ROOT}/outbox`, label: "Outbox", icon: Send },
          { href: `${ROOT}/settings`, label: "Settings", icon: Settings },
        ]}
      >
        <BDGate>{children}</BDGate>
      </DemoShell>
    </TooltipProvider>
  );
}
