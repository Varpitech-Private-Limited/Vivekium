import Link from "next/link";

import { Button } from "@/components/ui/button";

import { ReportPreview } from "./report-preview";

/**
 * The cover of `/`: the promise, what Vivekium is, two actions and the
 * product itself. No drawing and nothing that moves (owner, 2026-12-21,
 * withdrawing U-11).
 */
export function LandingHero() {
  return (
    <section aria-labelledby="hero-title" className="px-4 pb-14 pt-28 sm:px-6 md:pb-20 lg:pb-28 lg:pt-36">
      <div className="mx-auto grid max-w-[1180px] gap-12 min-[1024px]:grid-cols-[minmax(0,1.05fr)_minmax(0,.95fr)] min-[1024px]:items-center min-[1024px]:gap-16">
        <div>
          <h1 id="hero-title" className="type-display text-ink">
            Acquire Human Intelligence, autonomously
          </h1>
          <p className="mt-6 text-lead-sm text-ink sm:text-lead [text-wrap:pretty]">
            Vivekium tells you who a candidate really is before you meet them. For every applicant who moves
            forward, your leaders receive a V-HINT Analysis (Vivekium&apos;s Human Intelligence Analysis): a
            clear account of how well the person matches the role, your function and your business, with the
            facts you need to decide.
          </p>
          <div className="mt-8 flex flex-wrap gap-3">
            <Button asChild size="xl">
              <Link href="/demo">Book a demo</Link>
            </Button>
            <Button asChild size="xl" variant="outline">
              <Link href="/report">See the V-HINT Analysis</Link>
            </Button>
          </div>
          <p className="mt-8 text-sm text-ink">
            By Applied Agentic AI · For Entry Level to CXO roles
          </p>
        </div>
        <ReportPreview />
      </div>
    </section>
  );
}
