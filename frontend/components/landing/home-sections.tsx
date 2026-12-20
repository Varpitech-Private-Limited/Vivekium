import Link from "next/link";

import { Button } from "@/components/ui/button";

import { Band, BandHeading } from "./band";
import { CompareTable } from "./compare-table";

const BEFORE_AFTER = [
  [
    "Shortlisting",
    "Recruiters read every CV by hand and filter on keywords that miss good people and let weak ones through.",
    "Every resume is matched to your job description, and an AI pre-assessment matches each applicant to the role before your team spends time on them.",
  ],
  [
    "Assessment",
    "Generic tests and screening calls that look the same for a junior analyst and a business head.",
    "An AI assessment built for the role and its level, so each candidate is assessed on what matters for that position.",
  ],
  [
    "What leaders read",
    "A ranking or a score with no explanation, and a CV they have to interpret themselves.",
    "A V-HINT Analysis: an Overall analysis, four parameters, the facts for the decision and a suggested next round.",
  ],
  [
    "Background checks",
    "Run separately, weeks later, often after an offer has already gone out.",
    "Background verification status sits inside the same report as the analysis.",
  ],
  [
    "The decision",
    "Made on instinct, the last interview and whoever spoke most convincingly.",
    "Made by your people, on evidence they can read, question and defend.",
  ],
] as const;

const JOURNEY = [
  {
    title: "Define the role with your leaders",
    body: "Tell Vivekium about your business, the function and the role: what it is accountable for, what good performance looks like and where the business is heading. Your team reviews and confirms the role. Nothing reaches a candidate until you do.",
  },
  {
    title: "Match every resume to the job description",
    body: "Each resume is matched against your job description, and an AI pre-assessment matches every applicant to the role itself. Your team sees at once who is worth taking forward, and why, without reading every CV by hand.",
  },
  {
    title: "Assess each shortlisted candidate",
    body: "Shortlisted candidates take an AI assessment built for your role and its level. Each candidate's V-HINT Analysis is unique to that person and that role, so two candidates for the same position never receive the same assessment.",
  },
  {
    title: "Read the V-HINT Analysis",
    body: "For each candidate you receive one report: the Overall analysis, a grade for each of the four parameters, the facts for the decision, Join and Stay, and the background verification status.",
  },
  {
    title: "Decide with your people",
    body: "Your leaders read the evidence, challenge it and make the call. Vivekium informs every decision. Your people make it.",
  },
] as const;

const CONTENTS = [
  ["Overall analysis", "How well the candidate matches the role, with a suggested next round."],
  ["Four parameters", "Job-based requirements, Functional alignment, Business match and Performance outcomes, each graded and explained."],
  ["Facts for the decision", "Pay, notice period, location and the other facts that decide whether an offer can work."],
  ["Join and Stay", "How likely the candidate is to accept an offer and to stay in the role."],
  ["Background verification", "The status of the candidate's background verification, in the same report."],
  ["Unique to the candidate", "Every analysis is written for one person and one role, never from a template."],
] as const;

/** Why appointments go wrong, and what changes with Vivekium. */
export function ProblemSection() {
  return (
    <Band tone="surface" labelledBy="problem-title">
      <BandHeading id="problem-title" title="Why the right appointment is so hard to make">
        <p>
          A CV tells you what a person has done. It does not tell you whether they fit what your business needs
          now, how they work inside a function like yours, or what they are likely to deliver once they join.
          Recruiters spend days screening, interview panels start from zero, and leaders are asked to decide with
          little more than a shortlist and a feeling. When an appointment goes wrong, the cost is months of lost
          work, a team that has to absorb it, and a search that starts again.
        </p>
        <p>
          Vivekium changes what reaches your leaders. Instead of a pile of CVs and a ranking with no reasons, they
          receive a considered analysis of each candidate against the role, the function and the business, ready
          before any interview.
        </p>
      </BandHeading>
      <div className="mt-12">
        <CompareTable
          caption="How filling a role changes with Vivekium"
          columns={["Area", "Without Vivekium", "With Vivekium"]}
          rows={BEFORE_AFTER}
        />
      </div>
    </Band>
  );
}

/** The customer's view of a role, from definition to decision. */
export function JourneySection() {
  return (
    <Band tone="canvas" labelledBy="journey-title">
      <BandHeading id="journey-title" title="How a role moves through Vivekium">
        <p>
          Vivekium works alongside the way your company already fills roles. Your team stays in charge at every
          point: you define the role, you confirm it, and you make the decision. Vivekium does the reading,
          matching and assessing in between, so that every candidate who reaches your leaders arrives with a
          complete, comparable analysis.
        </p>
      </BandHeading>
      <ol aria-label="How a role moves through Vivekium" className="mt-12">
        {JOURNEY.map((step, i) => (
          <li
            key={step.title}
            className="relative grid grid-cols-[2.75rem_minmax(0,1fr)] gap-x-5 pb-10 last:pb-0 md:grid-cols-[2.75rem_minmax(0,18rem)_minmax(0,1fr)] md:gap-x-8"
          >
            {i < JOURNEY.length - 1 ? (
              <span aria-hidden="true" className="absolute bottom-0 left-[1.375rem] top-11 w-px bg-border" />
            ) : null}
            <span
              aria-hidden="true"
              className="relative grid h-11 w-11 place-items-center rounded-full border border-ink bg-canvas font-semibold text-ink"
            >
              {i + 1}
            </span>
            <h3 className="pt-2 font-display text-subheading text-ink">{step.title}</h3>
            <p className="col-start-2 mt-2 text-prose-lg text-ink md:col-start-3 md:mt-0 md:pt-2">{step.body}</p>
          </li>
        ))}
      </ol>
    </Band>
  );
}

/** What the V-HINT Analysis holds, with the way into /report. */
export function ReportTeaser() {
  return (
    <Band tone="dark" labelledBy="teaser-title">
      <BandHeading id="teaser-title" title="Everything your leaders need to decide, in one report">
        <p>
          The V-HINT Analysis is the document your leaders read before they meet a candidate. It brings together
          everything that matters for the decision, graded consistently across candidates so that a shortlist can
          be compared fairly, and written so that a CEO, a functional head and a recruiter can all act on it.
        </p>
      </BandHeading>
      <dl className="mt-12 grid border-t border-border sm:grid-cols-2 lg:grid-cols-3">
        {CONTENTS.map(([term, detail]) => (
          <div key={term} className="border-b border-border py-6 sm:pr-8">
            <dt className="font-display text-subheading text-ink">{term}</dt>
            <dd className="mt-2 text-ink">{detail}</dd>
          </div>
        ))}
      </dl>
      <Link
        href="/report"
        className="band-cta mt-10 inline-flex min-h-11 items-center justify-center rounded-lg px-6 font-medium focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 focus-visible:ring-offset-transparent"
      >
        Explore the V-HINT Analysis
      </Link>
    </Band>
  );
}

/** The closing action, shared by every marketing page. */
export function CtaBand() {
  return (
    <Band tone="surface" labelledBy="cta-title">
      <div className="grid gap-8 min-[1024px]:grid-cols-[minmax(0,1fr)_auto] min-[1024px]:items-end">
        <BandHeading id="cta-title" title="See Vivekium on a role you are filling">
          <p>
            Book a product demo with the Vivekium team. We walk you through the platform and a V-HINT Analysis,
            and answer your questions about your roles, your team and your plans.
          </p>
        </BandHeading>
        <div className="flex flex-wrap gap-3">
          <Button asChild size="xl">
            <Link href="/demo">Book a demo</Link>
          </Button>
          <Button asChild size="xl" variant="outline">
            <Link href="/investment">See plans</Link>
          </Button>
        </div>
      </div>
    </Band>
  );
}
