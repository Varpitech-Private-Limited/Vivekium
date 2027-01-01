/** The two ways in: a company's team and a candidate (owner, 2026-12-23). */
import Link from "next/link";
import { Building2, UserRound } from "lucide-react";

import { cn } from "@/lib/utils";

const PORTALS = [
  {
    surface: "company",
    label: "Company",
    detail: "Access for companies registered with Vivekium.",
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

export function PortalSwitch({
  current,
  carry,
}: {
  current: (typeof PORTALS)[number]["surface"];
  /** Adds what the address carries (the destination, the chosen plan) to a link. */
  carry: (path: string) => string;
}) {
  return (
    <nav aria-label="Choose how you sign in" className="grid gap-3 sm:grid-cols-2">
      {PORTALS.map((portal) => (
        <Link
          key={portal.surface}
          href={carry(portal.href)}
          // The whole page, so the switch is instant and shows no loader.
          prefetch
          aria-current={portal.surface === current ? "page" : undefined}
          className={cn(
            "grid grid-cols-[1.25rem_minmax(0,1fr)] content-start gap-x-3 gap-y-1 rounded-xl border p-4 transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 motion-reduce:transition-none",
            portal.surface === current ? "border-brand-600 bg-brand-600 text-white" : "border-border bg-canvas hover:border-ink",
          )}
        >
          <portal.icon className="mt-0.5 h-5 w-5" aria-hidden="true" />
          <span className="font-semibold">{portal.label}</span>
          <span className="col-span-full [--auth-text:1rem] md:[--auth-text:1.09375rem]">{portal.detail}</span>
        </Link>
      ))}
    </nav>
  );
}
