import Link from "next/link";

import { Button } from "@/components/ui/button";

import { Band } from "./band";
import { KiteChart } from "./grade-visuals";
import { SAMPLE_CANDIDATES, type SampleCandidate } from "./sample-analysis";

/** The Overall analysis card: kite, phrase and next-round suggestion, all in words. */
export function OverallCard({ candidate, label }: { candidate: SampleCandidate; label: string }) {
  return (
    <article className="rounded-xl border border-border bg-surface p-5 sm:p-6">
      <p className="type-eyebrow text-teal-700">{label}</p>
      <h3 className="mt-3 font-display text-title text-ink">{candidate.name}</h3>
      <p className="text-sm text-muted-foreground">{candidate.role}</p>
      <div className="mt-4">
        <KiteChart grades={candidate.grades} />
      </div>
      <dl className="mt-4 grid gap-3 border-t border-border pt-4 text-sm">
        <div className="flex flex-wrap justify-between gap-x-4 gap-y-1">
          <dt className="text-muted-foreground">Overall analysis</dt>
          <dd className="font-semibold text-ink">{candidate.overall}</dd>
        </div>
        <div className="flex flex-wrap justify-between gap-x-4 gap-y-1">
          <dt className="text-muted-foreground">Next round</dt>
          <dd className="font-semibold text-ink">{candidate.nextRound}</dd>
        </div>
      </dl>
    </article>
  );
}

/** The cover: the promise on the left, a fictional sample card on the right (below on phones). */
export function LandingHero() {
  return (
    <Band tone="canvas" labelledBy="hero-title" className="pt-28 md:pt-32 lg:pt-36">
      <div className="grid items-center gap-10 min-[920px]:grid-cols-[1.15fr_.85fr] min-[920px]:gap-16">
        <div>
          <p className="type-eyebrow text-teal-700">Humalligence · For the leaders who own the hire</p>
          <h1 id="hero-title" className="mt-4 type-display text-ink">
            Acquire Human Intelligence. Autonomously.
          </h1>
          <p className="mt-6 type-lead text-ink">Evidence-based. Business-matched. Applied agentic AI.</p>
          <div className="mt-8 flex flex-wrap gap-3">
            <Button asChild size="xl">
              <Link href="/#demo">Book Demo</Link>
            </Button>
            <Button asChild size="xl" variant="outline">
              <Link href="/#report">See a sample analysis</Link>
            </Button>
          </div>
          <p className="mt-6 text-sm text-muted-foreground">
            Nothing is assessed until your team has locked the role.
          </p>
        </div>
        <OverallCard candidate={SAMPLE_CANDIDATES[0]} label="V-HINT Analysis · Sample · fictional candidate" />
      </div>
    </Band>
  );
}
