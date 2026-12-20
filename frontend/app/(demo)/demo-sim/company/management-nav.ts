import { BarChart3, Compass, CreditCard, FileText, Gauge, LifeBuoy, Settings, ShieldCheck, Users } from "lucide-react";

import type { DemoNavItem } from "../_components/demo-shell";

const LEADERSHIP = { href: "/demo-sim/company/leadership", label: "Leadership Intelligence", icon: Compass };

/** Shown to every role: a page that is not part of somebody's access says why. */
const MANAGEMENT_NAV: DemoNavItem[] = [
  { href: "/demo-sim/company/dashboard", label: "Dashboard", icon: BarChart3 },
  { href: "/demo-sim/company/staff", label: "Departments and Staff", icon: Users },
  { href: "/demo-sim/company/profile", label: "Company Profile", icon: FileText },
  LEADERSHIP,
  { href: "/demo-sim/company/intelligence", label: "Intelligence", icon: Gauge },
  { href: "/demo-sim/company/billing", label: "Billing", icon: CreditCard },
  { href: "/demo-sim/company/compliance", label: "Compliance", icon: ShieldCheck },
  { href: "/demo-sim/company/support", label: "Support", icon: LifeBuoy },
  { href: "/demo-sim/company/settings", label: "Settings", icon: Settings },
];

/** A leader's own page comes first for them. */
export const companyNav = (work: DemoNavItem[], writes: boolean): DemoNavItem[] =>
  writes ? [LEADERSHIP, ...work, ...MANAGEMENT_NAV.filter((item) => item !== LEADERSHIP)] : [...work, ...MANAGEMENT_NAV];
