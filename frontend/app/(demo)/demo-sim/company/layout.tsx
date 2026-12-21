"use client";

import { usePathname } from "next/navigation";
import { Briefcase, CheckCheck, LayoutDashboard, Mail, Users } from "lucide-react";

import { useDemo } from "@/lib/demo-sim/store";
import { findStaff, holds } from "@/lib/demo-sim/workspace";
import { DemoShell } from "../_components/demo-shell";
import { StaffGate } from "../_components/workspace";
import { companyNav } from "./management-nav";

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
        ...companyNav(
          [
            { href: ROOT, label: "Overview", icon: LayoutDashboard, exact: true },
            { href: `${ROOT}/jobs`, label: "Jobs", icon: Briefcase },
            { href: `${ROOT}/candidates`, label: "Candidates", icon: Users },
            { href: `${ROOT}/approvals`, label: "Approvals", icon: CheckCheck },
          ],
          holds(findStaff(state, state.session.company), "author_leadership_intelligence"),
        ),
        { href: `${ROOT}/emails`, label: "Emails", icon: Mail, badge: state.emails.filter((email) => email.to === me?.email && !email.read).length },
      ]}
    >
      <StaffGate>{children}</StaffGate>
    </DemoShell>
  );
}
