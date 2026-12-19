"use client";

import { Building2 } from "lucide-react";

import { DemoShell } from "../_components/demo-shell";

export default function ProviderLayout({ children }: { children: React.ReactNode }) {
  return (
    <DemoShell portal="provider" title="Provider Portal" nav={[{ href: "/demo-sim/provider", label: "Customers", icon: Building2, exact: true }]}>
      {children}
    </DemoShell>
  );
}
