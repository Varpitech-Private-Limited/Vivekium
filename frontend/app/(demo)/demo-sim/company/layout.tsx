"use client";

import { usePathname } from "next/navigation";
import { Briefcase, LayoutDashboard, Mail, Users } from "lucide-react";

import { useDemo } from "@/lib/demo-sim/store";
import { DemoShell } from "../_components/demo-shell";
import { StaffGate } from "../_components/workspace";
import { MANAGEMENT_NAV } from "./management-nav";

const ROOT = "/demo-sim/company";

export default function CompanyLayout({ children }: { children: React.ReactNode }) {
  const state = useDemo();
  const me = state.personas.find((persona) => persona.id === state.session.company);
  const signedOut = /\/company\/(register|join)$/.test(usePathname());
  if (signedOut) return children;
  return (
    <DemoShell
      portal="company"
      title="Company Workspace"
      nav={[
        { href: ROOT, label: "Overview", icon: LayoutDashboard, exact: true },
        { href: `${ROOT}/jobs`, label: "Jobs", icon: Briefcase },
        { href: `${ROOT}/candidates`, label: "Candidates", icon: Users },
        ...MANAGEMENT_NAV,
        { href: `${ROOT}/emails`, label: "Emails", icon: Mail, badge: state.emails.filter((email) => email.to === me?.email && !email.read).length },
      ]}
    >
      <StaffGate>{children}</StaffGate>
    </DemoShell>
  );
}
