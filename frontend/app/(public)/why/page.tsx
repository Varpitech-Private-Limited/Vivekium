import type { Metadata } from "next";
import Link from "next/link";

import { AgentChain } from "@/components/landing/agent-chain";
import { Button } from "@/components/ui/button";
import { publicPageMetadata } from "@/lib/site";

export const metadata: Metadata = publicPageMetadata({
  path: "/why",
  title: "Why",
  description:
    "A job description names the role. Your business defines what it needs. Vivekium reads both, then reads the person.",
});

const NOT = [
  "An ATS that only tracks.",
  "A feature catalogue.",
  "An assessment platform.",
  "A system that hires from the JD alone.",
  "A tool that removes the human.",
];

const BUT = [
  "Starts only after the role is understood with the people who own it.",
  "Reads, interacts, assesses, and recommends from the business need.",
  "Hands you an evidence-based report with the probes for the interview.",
  "Includes portable verification of experience and compensation from the previous two employers.",
  "No limits on jobs, recruiters, or candidates.",
  "Capacity rolls for three months.",
  "The agents do the repetitive work.",
  "Your team keeps the decision.",
];

const LENSES = [
  { name: "Business Match", from: "from the MD or CEO." },
  { name: "Functional Match", from: "from the functional head." },
  { name: "Job Match", from: "from the hiring manager." },
];

export default function WhyPage() {
  return (
    <main id="main">
      <section className="mx-auto max-w-6xl px-6 py-16 lg:px-10 lg:py-24">
        <p className="type-eyebrow text-teal-700">Why</p>
        <h1 className="mt-5 max-w-4xl type-display">
          Most hiring systems are busy. Few are informed.
        </h1>
        <p className="mt-6 max-w-2xl type-lead">
          A job description names the role. Your business defines what it needs.
          Vivekium reads both, then reads the person.
        </p>
      </section>

      <section
        aria-labelledby="not-this"
        className="border-y border-border bg-surface/45"
      >
        <div className="mx-auto max-w-6xl px-6 py-16 lg:px-10">
          <h2 id="not-this" className="type-section-title">
            Not this. This.
          </h2>
          <div className="mt-10 grid gap-5 min-[900px]:grid-cols-2">
            <article className="border border-border bg-surface p-7">
              <p className="type-eyebrow text-muted-foreground">Not</p>
              <ul className="mt-5 space-y-3">
                {NOT.map((text) => (
                  <li key={text} className="type-prose-lg flex gap-4 text-muted-foreground">
                    <span aria-hidden="true" className="mt-[0.7em] h-1.5 w-1.5 shrink-0 bg-muted-foreground" />
                    <span>{text}</span>
                  </li>
                ))}
              </ul>
            </article>
            <article className="border border-navy-900 bg-navy-900 p-7 text-white">
              <p className="type-eyebrow text-white/70">But</p>
              <ul className="mt-5 space-y-3">
                {BUT.map((text) => (
                  <li key={text} className="type-prose-lg flex gap-4 text-white">
                    <span aria-hidden="true" className="mt-[0.7em] h-1.5 w-1.5 shrink-0 bg-teal-400" />
                    <span>{text}</span>
                  </li>
                ))}
              </ul>
            </article>
          </div>
        </div>
      </section>

      <section
        aria-labelledby="lenses"
        className="mx-auto max-w-6xl px-6 py-16 lg:px-10 lg:py-24"
      >
        <h2 id="lenses" className="type-section-title">
          Three lenses. One report.
        </h2>
        <ul className="mt-10 grid gap-5 min-[900px]:grid-cols-3">
          {LENSES.map((lens) => (
            <li key={lens.name} className="border border-border bg-surface p-7">
              <p className="type-eyebrow text-teal-700">{lens.name}</p>
              <p className="mt-3 type-prose-lg">{lens.from}</p>
            </li>
          ))}
        </ul>
        <p className="mt-8 max-w-2xl type-prose-lg">
          Overall Match is one phrase, always in words, never a number.
        </p>
      </section>

      <section
        aria-labelledby="agents"
        className="border-y border-border bg-surface/45"
      >
        <div className="mx-auto max-w-6xl px-6 py-16 lg:px-10 lg:py-24">
          <h2 id="agents" className="max-w-3xl type-section-title">
            Seven agents. One chain. Your decision at the end.
          </h2>
          <div className="mt-12">
            <AgentChain />
          </div>
        </div>
      </section>

      <section className="mx-auto max-w-6xl px-6 py-16 text-center lg:px-10 lg:py-24">
        <p className="type-section-title">
          Vivekium informs the decision. People make it.
        </p>
        <div className="mt-8">
          <Button asChild size="lg">
            <Link href="/demo">Book Demo</Link>
          </Button>
        </div>
      </section>
    </main>
  );
}
