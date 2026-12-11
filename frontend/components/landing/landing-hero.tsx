import Link from "next/link";

import { Button } from "@/components/ui/button";
import SketchCityHero from "@/components/ui/sketch-city-hero";

import { KiteChart } from "./grade-visuals";
import { type SampleCandidate } from "./sample-analysis";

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

/** The cover of `/`: the rule book's promise over the city drawing. */
export function LandingHero() {
  return (
    <SketchCityHero
      eyebrow="Humalligence · For the leaders who own the hire"
      headline={["Acquire Human Intelligence.", "Autonomously."]}
      tagline="Evidence-based. Business-matched. Applied agentic AI."
      note="Nothing is assessed until your team has locked the role."
      height="max(100svh, 46rem)"
      actions={
        <>
          <Button asChild size="xl">
            <Link href="/demo">Book Demo</Link>
          </Button>
          <Button asChild size="xl" variant="outline">
            <Link href="/report">See a sample analysis</Link>
          </Button>
        </>
      }
    />
  );
}
