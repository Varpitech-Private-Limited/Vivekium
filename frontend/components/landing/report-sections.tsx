import { ChevronDown } from "lucide-react";

import { Band, BandHeading } from "./band";
import { ReportPreview } from "./report-preview";

const CONTENTS = [
  {
    term: "Overall analysis",
    detail: "What your leaders read before anything else: how well the candidate matches the role, shown as a chart of the four parameters and a single phrase, with a suggested next round.",
  },
  {
    term: "The four parameters",
    detail: "Job-based requirements, Functional alignment, Business match and Performance outcomes, each graded on the same scale for every candidate and explained with the evidence behind it.",
  },
  {
    term: "Facts for the decision",
    detail: "Expected pay, notice period, work mode and location, set against what the role allows, so you know before an interview whether an offer can work.",
  },
  {
    term: "Join and Stay",
    detail: "How likely the candidate is to accept your offer and to stay in the role, so you can plan the appointment with confidence.",
  },
  {
    term: "Background verification status",
    detail: "Where the candidate's background verification stands, shown inside the same report rather than in a separate process weeks later.",
  },
] as const;

const PARAMETER_PANELS = [
  {
    name: "Job-based requirements",
    statement: "Confirm that the candidate meets what the role demands.",
    detail:
      "Read the candidate's qualifications, experience, responsibilities and skills against the must-haves your team set for the role. The V-HINT Analysis shows where the candidate meets each requirement, where they go beyond it and where a gap remains, so the shortlist is built on the role and not on how well a CV is presented.",
  },
  {
    name: "Functional alignment",
    statement: "See how the candidate fits the function's mandate and its leadership's expectations.",
    detail:
      "Understand the depth the candidate brings to the function, how they have worked with teams like yours, and whether their way of working matches what your functional head expects from this position. A strong specialist who would struggle inside your function is visible before the interview, not after the appointment.",
  },
  {
    name: "Business match",
    statement: "Know whether the candidate fits where your business is heading.",
    detail:
      "Compare the sectors, scale and pace the candidate has worked in with your business today and with the direction your leadership has set. This is how you appoint for the next few years of the business rather than for the last few years of the CV.",
  },
  {
    name: "Performance outcomes",
    statement: "Judge what the candidate can deliver after joining.",
    detail:
      "Set the candidate's past results against the outcomes this role will be judged on. The analysis shows which outcomes the candidate has already reached elsewhere and where your interview panel should look harder, so the interview starts where the report ends.",
  },
] as const;

const TRUST = [
  {
    term: "Your candidates stay yours",
    detail: "Your team sees the candidates who applied to your jobs. No other company can see them.",
  },
  {
    term: "Access set by role",
    detail: "Each person in your team sees what their work needs, from the recruiter to the CHRO.",
  },
  {
    term: "Reports tied to the job",
    detail: "Each V-HINT Analysis belongs to the job it was written for. Assessment data for a job is deleted thirty days after the job closes.",
  },
  {
    term: "Your people decide",
    detail: "Vivekium informs. Every decision about a candidate is made by your team.",
  },
] as const;

/** /report opens with what the report is, beside a render of it. */
export function ReportIntro() {
  return (
    <Band tone="canvas" labelledBy="report-title">
      <BandHeading as="h1" id="report-title" title="The V-HINT Analysis">
        <p>
          The V-HINT Analysis (Vivekium&apos;s Human Intelligence Analysis) is the report your leaders receive for
          every candidate who moves forward. It replaces a stack of CVs, screening notes and interview impressions
          with one clear, consistent account of the person: how well they match the role, the function and the
          business, what they are likely to deliver, and the facts that decide whether an offer can work.
        </p>
      </BandHeading>
      <div className="mt-12 grid gap-12 min-[1024px]:grid-cols-[minmax(0,1fr)_minmax(0,1fr)] min-[1024px]:items-start min-[1024px]:gap-16">
        <div>
          <h2 id="report-contents-title" className="font-display text-title text-ink">
            What every report contains
          </h2>
          <dl aria-labelledby="report-contents-title" className="mt-6 border-t border-border">
            {CONTENTS.map(({ term, detail }) => (
              <div key={term} className="border-b border-border py-5">
                <dt className="font-semibold text-ink">{term}</dt>
                <dd className="mt-1 text-ink">{detail}</dd>
              </div>
            ))}
          </dl>
        </div>
        <ReportPreview className="min-[1024px]:sticky min-[1024px]:top-24" />
      </div>
    </Band>
  );
}

/** The four parameters as full-width panels that open to their explanation. */
export function ParametersSection() {
  return (
    <Band tone="surface" labelledBy="parameters-title">
      <BandHeading id="parameters-title" title="Four parameters and an Overall analysis">
        <p>
          Every candidate is read against the same four parameters, in the same order, at every level from Entry
          Level to CXO. Together they answer the questions your leaders would ask if they had the time to study
          each candidate themselves. Open a parameter to see what it tells you.
        </p>
      </BandHeading>
      <div className="mt-12 border-t border-border">
        {PARAMETER_PANELS.map((panel) => (
          <details key={panel.name} className="group border-b border-border">
            <summary className="flex cursor-pointer list-none items-start justify-between gap-6 py-6 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring [&::-webkit-details-marker]:hidden">
              <span className="grid gap-1 md:grid-cols-[minmax(0,18rem)_minmax(0,1fr)] md:gap-8">
                <h3 className="font-display text-subheading text-ink">{panel.name}</h3>
                <span className="text-prose-lg text-ink">{panel.statement}</span>
              </span>
              <ChevronDown
                aria-hidden="true"
                className="mt-1 h-5 w-5 shrink-0 text-ink transition-transform duration-200 group-open:rotate-180 motion-reduce:transition-none"
              />
            </summary>
            <p className="pb-6 text-prose-lg text-ink md:pl-[20rem] md:pr-11">{panel.detail}</p>
          </details>
        ))}
      </div>
      <div className="mt-10 grid gap-2 md:grid-cols-[minmax(0,18rem)_minmax(0,1fr)] md:gap-8">
        <h3 className="font-display text-subheading text-ink">Overall analysis</h3>
        <p className="text-prose-lg text-ink">
          The Overall analysis brings the four parameters together. It describes how well the candidate matches
          the role in one phrase, draws the four parameters on one chart, and suggests the next round, so your
          leaders can compare a shortlist at a glance and go deeper where it matters.
        </p>
      </div>
    </Band>
  );
}

/** Two things that set the report apart. */
export function ReportDistinctions() {
  return (
    <Band tone="dark" labelledBy="unique-title">
      <div className="grid gap-12 min-[1024px]:grid-cols-2 min-[1024px]:gap-16">
        <BandHeading id="unique-title" title="Unique to each candidate and each role">
          <p>
            Each candidate&apos;s V-HINT Analysis is unique to that person and to the role they applied for. It is
            built from the requirements your leaders set and from what the candidate brings, so two candidates for
            the same role never receive the same assessment, and the same candidate is assessed afresh for a
            different role.
          </p>
        </BandHeading>
        <BandHeading id="bgv-title" title="Background verification in the same report">
          <p>
            The background verification status of every candidate is part of the V-HINT Analysis. Your team sees
            where verification stands next to the analysis itself, so the decision and the checks move together
            instead of in separate processes weeks apart.
          </p>
        </BandHeading>
      </div>
    </Band>
  );
}

/** What customers get for the care of their data. */
export function TrustSection() {
  return (
    <Band tone="canvas" labelledBy="trust-title">
      <BandHeading id="trust-title" title="Your data, handled with care">
        <p>
          Recruitment data is personal, and your candidates trust you with it. Vivekium is built so that your
          company keeps control of its candidates, its reports and its decisions.
        </p>
      </BandHeading>
      <dl className="mt-12 grid gap-x-16 border-t border-border md:grid-cols-2">
        {TRUST.map(({ term, detail }) => (
          <div key={term} className="border-b border-border py-6">
            <dt className="font-display text-subheading text-ink">{term}</dt>
            <dd className="mt-2 text-prose-lg text-ink">{detail}</dd>
          </div>
        ))}
      </dl>
      <p className="mt-8 text-prose-lg font-medium text-ink">
        Candidate data is handled with care, in line with India&apos;s Digital Personal Data Protection Act, 2023.
      </p>
    </Band>
  );
}
