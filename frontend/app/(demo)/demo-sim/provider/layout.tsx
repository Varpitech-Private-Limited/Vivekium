"use client";

import { Briefcase, Building2, CalendarDays, Coins, CreditCard, LifeBuoy, Settings, Tags } from "lucide-react";

import { useDemo } from "@/lib/demo-sim/store";
import { DemoShell } from "../_components/demo-shell";

const ROOT = "/demo-sim/provider";

export default function ProviderLayout({ children }: { children: React.ReactNode }) {
  const waiting = useDemo().supportThreads.filter((thread) => thread.status === "open").length;
  return (
    <DemoShell
      portal="provider"
      title="Provider Portal"
      nav={[
        { href: ROOT, label: "Customers", icon: Building2, exact: true },
        { href: `${ROOT}/bd`, label: "Business Development", icon: Briefcase },
        { href: `${ROOT}/billing`, label: "Billing", icon: CreditCard },
        { href: `${ROOT}/classification`, label: "Classification", icon: Tags },
        { href: `${ROOT}/bookings`, label: "Bookings", icon: CalendarDays },
        { href: `${ROOT}/support`, label: "Support", icon: LifeBuoy, badge: waiting },
        { href: `${ROOT}/cost`, label: "Cost", icon: Coins },
        { href: `${ROOT}/settings`, label: "Settings", icon: Settings },
      ]}
    >
      {children}
    </DemoShell>
  );
}
