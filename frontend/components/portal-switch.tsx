/**
 * The three ways in, side by side, so nobody has to hunt for theirs: company
 * teams, candidates and Vivekium Staff (owner 2026-12-21, W-73).
 */
import Link from "next/link";
import { Building2, ShieldCheck, UserRound } from "lucide-react";

import type { SignInSurface } from "@/components/login-flow";
import { cn } from "@/lib/utils";

const PORTALS = [
  { surface: "company", label: "Company", name: "Company login", href: "/company/login", icon: Building2 },
  { surface: "candidate", label: "Candidate", name: "Candidate sign in", href: "/login", icon: UserRound },
  { surface: "staff", label: "Vivekium Staff", name: "Vivekium Staff sign in", href: "/login?portal=staff", icon: ShieldCheck },
] as const;

export function PortalSwitch({ current }: { current: SignInSurface }) {
  return (
    <nav
      aria-label="Choose how you sign in"
      className="grid grid-cols-3 gap-1.5 rounded-2xl border border-border bg-canvas p-1.5"
    >
      {PORTALS.map((portal) => (
        <Link
          key={portal.surface}
          href={portal.href}
          aria-label={portal.name}
          aria-current={portal.surface === current ? "page" : undefined}
          className={cn(
            "flex flex-col items-center gap-1.5 rounded-xl px-2 py-3 text-center text-xs font-semibold leading-tight transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
            portal.surface === current ? "bg-brand-600 text-white shadow-brand" : "hover:bg-secondary",
          )}
        >
          <portal.icon className="h-5 w-5" aria-hidden="true" />
          {portal.label}
        </Link>
      ))}
    </nav>
  );
}
