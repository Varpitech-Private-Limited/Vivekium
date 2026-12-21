/**
 * The three ways in, in the owner's words (2026-12-21): Varpitech's own team,
 * a client's team, and a candidate.
 */
import Link from "next/link";
import { Building2, ShieldCheck, UserRound } from "lucide-react";

import type { SignInSurface } from "@/components/login-flow";
import { cn } from "@/lib/utils";

const PORTALS = [
  {
    surface: "staff",
    label: "Varpitech",
    detail: "Access for Varpitech's internal team and authorised administrators.",
    href: "/login?portal=staff",
    icon: ShieldCheck,
  },
  {
    surface: "company",
    label: "Client",
    detail: "Access for organisations that have purchased a Vivekium plan and received their credentials.",
    href: "/company/login",
    icon: Building2,
  },
  {
    surface: "candidate",
    label: "Candidate",
    detail: "Access for candidates invited to participate in the Vivekium process.",
    href: "/login",
    icon: UserRound,
  },
] as const;

export function PortalSwitch({ current }: { current: SignInSurface }) {
  return (
    <nav
      aria-label="Choose how you sign in"
      className="grid gap-2 sm:grid-cols-3"
    >
      {PORTALS.map((portal) => (
        <Link
          key={portal.surface}
          href={portal.href}
          aria-current={portal.surface === current ? "page" : undefined}
          className={cn(
            "grid grid-cols-[1.25rem_minmax(0,1fr)] content-start gap-x-3 gap-y-1 rounded-xl border p-4 transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 motion-reduce:transition-none",
            portal.surface === current ? "border-brand-600 bg-brand-600 text-white" : "border-border bg-canvas hover:border-ink",
          )}
        >
          <portal.icon className="mt-0.5 h-5 w-5" aria-hidden="true" />
          <span className="font-semibold">{portal.label}</span>
          <span className="col-span-full text-body-sm">{portal.detail}</span>
        </Link>
      ))}
    </nav>
  );
}
