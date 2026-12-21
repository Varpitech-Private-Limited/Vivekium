import Link from "next/link";
import {
  Building2,
  ClipboardList,
  FileSearch,
  FileText,
  MessagesSquare,
  RefreshCw,
  Scale,
  Target,
} from "lucide-react";

import { Button } from "@/components/ui/button";

import { Band, BandHeading } from "./band";
import { CompareTable } from "./compare-table";
import { ReportPreview } from "./report-preview";
import { StepExplorer } from "./step-explorer";
import { ActivityGlyph, ContextArt } from "./visuals";

const PROCESS = [
  {
    icon: <Building2 />,
    label: "Understand",
    title: "Understand the business context",
    body: "The process establishes the organisational context and the outcomes the business needs to achieve, so Human Intelligence is considered against the direction of the organisation.",
  },
  {
    icon: <Target />,
    label: "Define",
    title: "Translate needs into role expectations",
    body: "The organisational context is translated into a clear view of the opportunity, its responsibilities and the expectations that matter for success.",
  },
  {
    icon: <ClipboardList />,
    label: "Prepare",
    title: "Build the assessment framework",
    body: "A relevant evaluation framework is prepared so that the intelligence gathered is connected to the opportunity rather than a generic checklist.",
  },
  {
    icon: <MessagesSquare />,
    label: "Engage",
    title: "Engage and understand the individual",
    body: "Candidate interaction is designed to explore relevant experience, capabilities and examples, with follow-up exploration where further understanding is needed.",
  },
  {
    icon: <Scale />,
    label: "Analyse",
    title: "Analyse alignment and contribution",
    body: "Information gathered is considered against the opportunity and organisational context, identifying areas of alignment, strengths, gaps and questions for further consideration.",
  },
  {
    icon: <FileSearch />,
    label: "Examine",
    title: "Bring evidence into the picture",
    body: "Relevant information and available evidence are considered to help distinguish supported observations from matters that need further validation.",
  },
  {
    icon: <FileText />,
    label: "Synthesise",
    title: "Present the V-HINT Analysis",
    body: "The connected intelligence is brought together in a structured report, with an overall view, supporting insights and considerations for human decision-makers.",
  },
  {
    icon: <RefreshCw />,
    label: "Continuous",
    title: "Human decisions. Organisational learning",
    body: "Vivekium informs the process. The organisation retains decision-making accountability and can use outcomes to improve future understanding.",
  },
] as const;

const APPROACHES = [
  ["Focuses on automating activities and workflows.", "Focuses on applying intelligence to organisational problems."],
  [
    "Emphasises speed, productivity and process execution.",
    "Emphasises understanding people in the context of organisational needs.",
  ],
  ["Connects tasks, tools and workflows.", "Connects relevant human evidence to meaningful organisational decisions."],
] as const;

const CONTENTS = [
  ["Job-based Requirements", "Understand role-related capabilities and relevant evidence."],
  ["Functional Alignment", "Understand relevant functional experience and contribution."],
  ["Business Match", "Consider the relationship between an individual's experience and organisational context."],
  ["Performance Outcomes", "Examine relevant achievements and outcome-related evidence."],
  ["Join & Stay", "A distinct view of considerations associated with joining and sustained employment."],
  ["Decision Support", "Bring relevant insights into a clear, human-led decision process."],
] as const;

const SAMPLE_TEXT = {
  job: "Relevant understanding of the capabilities and experience associated with the opportunity.",
  function: "Relevant functional experience and the contribution an individual may bring to the work.",
  business: "Consideration of the individual's experience in the context of the organisation and its direction.",
  outcomes: "Relevant achievements, contributions and outcome-related evidence.",
};

/** The connected process, one stage at a time (V02). */
export function ProcessSection() {
  return (
    <Band tone="surface" labelledBy="process-title">
      <BandHeading id="process-title" title="A connected process. A more complete view of Human Intelligence">
        <p>
          Vivekium connects organisational context, relevant expectations, individual information and supporting
          evidence into a connected Human Intelligence process. The resulting insights are consolidated through V-HINT
          Analysis to support informed human decisions.
        </p>
      </BandHeading>
      <div className="mt-12">
        <StepExplorer caption="The Vivekium process" steps={PROCESS} />
      </div>
    </Band>
  );
}

/** People read in context rather than as profiles. */
export function StartingPoint() {
  return (
    <Band tone="canvas" labelledBy="starting-title">
      <div className="grid gap-12 min-[1024px]:grid-cols-[minmax(0,1.1fr)_minmax(0,.9fr)] min-[1024px]:items-center min-[1024px]:gap-16">
        <div>
          <BandHeading id="starting-title" title="People are more than profiles. Decisions need more than automation">
            <p>
              Organisations need to understand people in the context of what the business is becoming, not simply
              process applications faster. Vivekium brings a broader Human Intelligence perspective to decisions about
              people.
            </p>
          </BandHeading>
          <Button asChild size="xl" variant="outline" className="mt-8">
            <Link href="/why#how-it-works">How Vivekium Works</Link>
          </Button>
        </div>
        <ContextArt />
      </div>
    </Band>
  );
}

/** Automating activity beside applying intelligence (V03). */
export function DistinctionSection() {
  return (
    <Band tone="surface" labelledBy="distinction-title">
      <BandHeading id="distinction-title" title="From automating activities to applying intelligence">
        <p>
          Agentic AI describes how AI systems can act. Applied AI describes the purposeful application of AI to a
          real-world problem. Vivekium&apos;s proposition is centred on the latter.
        </p>
      </BandHeading>
      <div className="mt-12">
        <CompareTable
          caption="The distinction"
          columns={[
            { name: "Automation-led Agentic AI approach", art: <ActivityGlyph connected={false} /> },
            { name: "Vivekium's Applied AI approach", art: <ActivityGlyph connected /> },
          ]}
          rows={APPROACHES}
        />
      </div>
    </Band>
  );
}

/** What the V-HINT Analysis holds beside an illustrative one, with the way into /report. */
export function ReportTeaser() {
  return (
    <Band tone="dark" labelledBy="teaser-title">
      <BandHeading id="teaser-title" title="A structured view of Human Intelligence">
        <p>
          A decision-support report that brings together relevant dimensions of an individual in the context of an
          opportunity.
        </p>
      </BandHeading>
      <div className="mt-12 grid gap-12 min-[1024px]:grid-cols-[minmax(0,.8fr)_minmax(0,1.2fr)] min-[1024px]:gap-16">
        <div>
          <dl className="border-t border-border">
            {CONTENTS.map(([term, detail]) => (
              <div key={term} className="border-b border-border py-5">
                <dt className="font-display text-heading text-ink">{term}</dt>
                <dd className="mt-1 text-ink">{detail}</dd>
              </div>
            ))}
          </dl>
          <Link
            href="/report"
            className="band-cta mt-8 inline-flex min-h-11 items-center justify-center rounded-lg px-6 font-medium focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 focus-visible:ring-offset-transparent"
          >
            See the V-HINT Analysis
          </Link>
        </div>
        <ReportPreview
          className="self-start"
          parameters={SAMPLE_TEXT}
          heading={
            <div className="flex flex-wrap items-center justify-between gap-2">
              <p className="font-display text-title-sm">V-HINT Analysis</p>
              <span className="rounded-full border border-border px-3 py-0.5 text-body-sm">Illustrative report</span>
            </div>
          }
        />
      </div>
    </Band>
  );
}

/** Who Vivekium is for. */
export function OrganisationsSection() {
  return (
    <Band tone="canvas" labelledBy="organisations-title">
      <BandHeading id="organisations-title" title="Human Intelligence is an organisational consideration">
        <p>
          Vivekium is designed for organisations seeking a deeper understanding of people, not only for HR teams
          managing recruitment activity. Its ambition is to support more informed people-related decisions across the
          organisation.
        </p>
      </BandHeading>
      <Button asChild size="xl" variant="outline" className="mt-8">
        <Link href="/company">About Vivekium</Link>
      </Button>
      <p className="mt-14 border-t border-ink pt-8 font-display text-title text-ink sm:text-2xl">
        “Applied AI informs the decision. People make it.”
      </p>
    </Band>
  );
}

/** The closing action, shared by every marketing page. A page may name its own actions. */
export function CtaBand({ children }: { children?: React.ReactNode }) {
  return (
    <Band tone="surface" labelledBy="cta-title">
      <div className="grid gap-8 min-[1024px]:grid-cols-[minmax(0,1fr)_auto] min-[1024px]:items-end">
        <BandHeading id="cta-title" title="See Vivekium in context">
          <p>Explore the approach and the V-HINT Analysis with the Vivekium team.</p>
        </BandHeading>
        <div className="flex flex-wrap gap-3">
          {children ?? (
            <Button asChild size="xl">
              <Link href="/demo">Book a demo</Link>
            </Button>
          )}
        </div>
      </div>
    </Band>
  );
}
