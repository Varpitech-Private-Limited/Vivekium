"use client";

// Company Workspace shell. Navigation and every backend action are capability
// driven; the four-level hierarchy controls those capabilities per person.

import * as React from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";

import {
  Briefcase,
  CheckCheck,
  Compass,
  CreditCard,
  FileText,
  Gauge,
  LayoutDashboard,
  LifeBuoy,
  Settings,
  ShieldCheck,
  Users,
  Users2,
  AlertTriangle,
} from "lucide-react";

import { APPROVE_CAPABILITIES } from "@/lib/job-access";
import { CAP } from "@/lib/permissions";
import { usePermissions } from "@/lib/use-permissions";
import { apiGet } from "@/lib/api";
import { billingOverview } from "@/lib/shell-events";
import type { BillingOverview } from "@/lib/types";
import { AppShell, type NavItem } from "@/components/app-shell";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";

function CreditStatusAlert() {
  const { can } = usePermissions();
  const canView = can(CAP.viewBilling);
  const canPurchase = can(CAP.manageBilling);
  const [credits, setCredits] = React.useState<BillingOverview["credits"] | null>(null);
  const [acknowledged, setAcknowledged] = React.useState(false);
  // The Billing page reads the same overview and announces it, also after a
  // purchase, so this asks only where no page has answered.
  const onBillingPage = usePathname() === "/org/billing";
  const known = React.useRef(false);
  const adopt = React.useCallback((result: BillingOverview) => {
    known.current = true;
    if (result.credits.unlimited) {
      setCredits(null);
      return;
    }
    setCredits(result.credits);
    const key = `pickready-credit-alert:${result.credits.balance_subunits}`;
    setAcknowledged(window.sessionStorage.getItem(key) === "acknowledged");
  }, []);
  React.useEffect(() => billingOverview.listen(adopt), [adopt]);

  React.useEffect(() => {
    if (!canView || onBillingPage || known.current) return;
    let active = true;
    apiGet<BillingOverview>("/billing/overview")
      .then((result) => {
        if (active) adopt(result);
      })
      .catch(() => {
        // The billing page remains the explicit diagnostic surface. A failed
        // alert fetch never invents a healthy balance.
      });
    return () => {
      active = false;
    };
  }, [canView, onBillingPage, adopt]);

  if (!credits || (!credits.low_balance && !credits.exhausted)) return null;
  const acknowledge = () => {
    window.sessionStorage.setItem(
      `pickready-credit-alert:${credits.balance_subunits}`,
      "acknowledged"
    );
    setAcknowledged(true);
  };
  return (
    <>
      <div className="mb-5 flex flex-wrap items-center gap-3 rounded-xl border border-amber-600 bg-amber-50 p-4 text-amber-950 dark:bg-amber-950/50 dark:text-amber-50">
        <AlertTriangle className="h-5 w-5" aria-hidden="true" />
        <p className="min-w-0 flex-1 basis-52 text-sm font-medium">
          {credits.alert_message}
        </p>
        <Button asChild size="sm" variant="outline">
          <Link href="/org/billing">{canPurchase ? "Buy reports" : "View report balance"}</Link>
        </Button>
      </div>
      <Dialog open={!acknowledged} onOpenChange={(open) => !open && acknowledge()}>
        <DialogContent className="max-w-md">
          <DialogHeader>
            <DialogTitle className="flex items-center gap-2">
              <AlertTriangle className="h-5 w-5 text-amber-600" aria-hidden="true" />
              {credits.exhausted
                ? "Reports used up"
                : (credits.warning_level ?? 0) >= 2
                  ? "Critical: 10 reports or fewer remaining"
                  : "Reports running low"}
            </DialogTitle>
            <DialogDescription>{credits.alert_message}</DialogDescription>
          </DialogHeader>
          <DialogFooter>
            <Button variant="outline" onClick={acknowledge}>Acknowledge</Button>
            <Button asChild>
              <Link href="/org/billing">{canPurchase ? "Buy reports" : "View billing"}</Link>
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </>
  );
}

export default function OrgLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  const { can: hasCapability } = usePermissions();

  // Company Profile first, then the Hiring Team, then the rest (owner
  // 2026-12-21, W-72). Groups are what the sidebar prints as headings.
  const leaders =
    hasCapability(CAP.authorLeadershipIntelligence) ||
    hasCapability(CAP.viewLeadershipIntelligence) ||
    hasCapability(CAP.completeEvaluationInputs);

  const nav = [
    // Company Profile (2026-07-27 spec section 3.2): the About, Work Life and
    // Benefits sections every new job snapshots into its JD.
    { href: "/org/profile", label: "Company Profile", icon: FileText, group: "Company" },
    // The team list is a READ (view_staff): a CEO or MD reads the whole team,
    // and only a holder of manage_staff sees the controls on it.
    hasCapability(CAP.viewStaff)
      ? { href: "/org/hiring-team", label: "Hiring Team", icon: Users, group: "Company" }
      : null,
    // A GSTIN certificate and a signed agreement are the company's legal
    // instruments, not recruitment data. A read (view_compliance_documents).
    hasCapability(CAP.viewComplianceDocuments)
      ? { href: "/org/compliance", label: "Compliance", icon: ShieldCheck, group: "Company" }
      : null,
    // A leader writes their own (author); a company-wide reader reads (view).
    leaders
      ? { href: "/org/leadership", label: "Leadership Intelligence", icon: Compass, group: "Hiring" }
      : null,
    { href: "/org/jobs", label: "Jobs", icon: Briefcase, group: "Hiring" },
    // NOT gated here, deliberately: the route is authorized by
    // `view_candidate_ratings`, which the client-side `ALL_CAPABILITIES` list
    // does not carry, so `hasCapability` cannot see it. The page asks the
    // server what this person may do and renders scoped or full.
    { href: "/org/candidates", label: "Candidates", icon: Users2, group: "Hiring" },
    APPROVE_CAPABILITIES.some(hasCapability)
      ? { href: "/org/approvals", label: "Approvals", icon: CheckCheck, group: "Hiring" }
      : null,
    { href: "/org/dashboard", label: "Dashboard", icon: LayoutDashboard, group: "Insights" },
    hasCapability(CAP.viewIntelligenceDashboards)
      ? { href: "/org/intelligence", label: "Intelligence", icon: Gauge, group: "Insights" }
      : null,
    // Read-only for the staff roles, so a recruiter whose invitations stopped
    // sending can SEE the report balance; only `manage_billing` changes it.
    hasCapability(CAP.viewBilling)
      ? { href: "/org/billing", label: "Billing", icon: CreditCard, group: "Account" }
      : null,
    // Support (2026-09-10), `open_support_threads`, revocable per tenant.
    hasCapability("open_support_threads")
      ? { href: "/org/support", label: "Support", icon: LifeBuoy, group: "Account" }
      : null,
    { href: "/org/settings", label: "Settings", icon: Settings, group: "Account" },
  ].filter((item) => item !== null) as NavItem[];

  return (
    <AppShell title="Company Workspace" nav={nav} searchRecords>
      <CreditStatusAlert />
      {children}
    </AppShell>
  );
}
