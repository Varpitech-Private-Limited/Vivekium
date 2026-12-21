import Link from "next/link";
import {
  Building2,
  ClipboardList,
  Compass,
  FileSearch,
  FileText,
  Fingerprint,
  MessagesSquare,
  Network,
  Scale,
  ScanSearch,
  Target,
  UserCheck,
} from "lucide-react";

import { Button } from "@/components/ui/button";

import { Band, BandHeading, IconList } from "./band";
import { CompareTable } from "./compare-table";
import { StepExplorer } from "./step-explorer";
import { TeamTabs } from "./team-tabs";

const DIFFERENTIATORS = [
  {
    icon: ScanSearch,
    title: "Beyond the profile",
    body: "Understand more than career history and stated skills. Consider the wider evidence relevant to an individual's potential contribution.",
  },
  {
    icon: Compass,
    title: "Contextual Human Intelligence",
    body: "Interpret people in relation to organisational needs, direction and the opportunity, not as isolated profiles.",
  },
  {
    icon: Fingerprint,
    title: "Individualised analysis",
    body: "V-HINT presents an analysis relevant to the individual and the opportunity, rather than relying solely on a generic profile summary.",
  },
  {
    icon: FileSearch,
    title: "Evidence-led understanding",
    body: "Give decision-makers a structured view of relevant strengths, outcomes and areas that may need further examination.",
  },
  {
    icon: Network,
    title: "A wider view of people-related decisions",
    body: "Bring relevant intelligence together to support better-informed decisions across the organisation.",
  },
  {
    icon: UserCheck,
    title: "Human judgement remains central",
    body: "AI provides structured intelligence. Authorised people retain responsibility for decisions.",
  },
] as const;

const STAGES = [
  {
    icon: <Building2 />,
    label: "Context",
    title: "Understand the organisational context",
    body: "Begin with the organisation's context, direction and the outcomes it needs to achieve.",
  },
  {
    icon: <Target />,
    label: "Opportunity",
    title: "Establish the opportunity",
    body: "Translate the organisational need into an understanding of the opportunity, its responsibilities and the expectations relevant to success.",
  },
  {
    icon: <ClipboardList />,
    label: "Evaluation",
    title: "Prepare a relevant evaluation framework",
    body: "Align the evaluation to the opportunity so the information gathered is meaningful to the context, rather than a generic checklist.",
  },
  {
    icon: <MessagesSquare />,
    label: "Individual",
    title: "Engage and understand the individual",
    body: "Consider the individual's relevant experience, capabilities and examples in relation to the opportunity.",
  },
  {
    icon: <Scale />,
    label: "Analysis",
    title: "Analyse Human Intelligence",
    body: "Examine the available information across the V-HINT dimensions, identifying relevant alignment, strengths and areas for further consideration.",
  },
  {
    icon: <FileSearch />,
    label: "Evidence",
    title: "Bring supporting evidence into context",
    body: "Consider relevant evidence and validation information as part of the broader picture.",
  },
  {
    icon: <FileText />,
    label: "V-HINT",
    title: "Synthesise and present V-HINT",
    body: "Bring the overall view, the four core parameters and additional decision insights together in a structured report for human decision-makers.",
  },
] as const;

const INSIGHTS = [
  [
    "Joining Prediction",
    "An insight intended to support understanding and planning around the likelihood of a person joining.",
  ],
  ["Stay Prediction", "A separate insight into considerations associated with sustained employment."],
  [
    "Background Verification",
    "Relevant verification information and evidence considered as part of the broader decision picture.",
  ],
] as const;

const LEVELS = [
  [
    "Entry Level",
    "Learning the work and delivering tasks well under guidance.",
    "Foundations, the ability to learn, reliability and readiness for the role.",
  ],
  [
    "Junior",
    "Owning defined pieces of work and delivering them on time.",
    "Skills in practice, quality of delivery and growth so far.",
  ],
  [
    "Managerial",
    "Delivering through a team and running a part of the function.",
    "Execution, people leadership and results against targets.",
  ],
  [
    "Leadership",
    "Shaping a function and leading change across teams.",
    "Strategy, transformation, influence and the culture the person builds.",
  ],
  [
    "CXO",
    "Stewarding the business with the Board and the leadership team.",
    "Judgement, growth, governance and fit with where the business is heading.",
  ],
] as const;

const LEVEL_COLUMNS = [
  { name: "Level" },
  { name: "What the role carries" },
  { name: "What the V-HINT Analysis brings forward" },
];

/** The two ways on from /why. */
export function WhyActions() {
  return (
    <>
      <Button asChild size="xl">
        <Link href="/demo">Book a demo</Link>
      </Button>
      <Button asChild size="xl" variant="outline">
        <Link href="/report">Explore V-HINT Analysis</Link>
      </Button>
    </>
  );
}

/**
 * The three additional insights, apart from the four core parameters: a dashed
 * frame of their own wherever they appear.
 */
export function AdditionalInsights({ id, items }: { id: string; items: ReadonlyArray<readonly [string, string]> }) {
  return (
    <section aria-labelledby={id} className="rounded-2xl border border-dashed border-ink/50 p-6 sm:p-8">
      <h2 id={id} className="font-display text-title text-ink">
        Additional decision insights
      </h2>
      <ul className="mt-6 grid gap-8 md:grid-cols-3">
        {items.map(([name, detail]) => (
          <li key={name}>
            <h3 className="font-display text-heading text-ink">{name}</h3>
            <p className="mt-2 text-ink">{detail}</p>
          </li>
        ))}
      </ul>
    </section>
  );
}

/** /why opens with the case for Vivekium. */
export function WhyIntro() {
  return (
    <Band tone="canvas" labelledBy="why-title">
      <BandHeading as="h1" id="why-title" title="Understand people in the context of your organisation">
        <p>
          Vivekium brings a broader Human Intelligence perspective to decisions about people, beyond profiles, keywords
          and isolated assessments.
        </p>
      </BandHeading>
    </Band>
  );
}

export function Differentiators() {
  return (
    <Band tone="surface" labelledBy="apart-title">
      <IconList id="apart-title" title="What sets Vivekium apart" items={DIFFERENTIATORS} />
    </Band>
  );
}

/** Why it matters to an organisation, and what stands behind the information. */
export function RelevanceSection() {
  return (
    <Band tone="dark" labelledBy="relevance-title">
      <div className="grid gap-12 min-[1024px]:grid-cols-2 min-[1024px]:gap-16">
        <BandHeading id="relevance-title" title="Built for organisational relevance">
          <p>
            Vivekium&apos;s ambition extends beyond the administrative activity of filling vacancies. It is designed to
            help organisations acquire and understand Human Intelligence in relation to what they need to achieve.
          </p>
        </BandHeading>
        <BandHeading id="assurance-title" title="Evidence and information assurance">
          <p>
            Human Intelligence is meaningful when supported by relevant information and evidence. Vivekium brings
            relevant validation information into the broader decision-support experience, helping organisations
            understand the information available and identify matters that may require attention.
          </p>
        </BandHeading>
      </div>
    </Band>
  );
}

/** How Vivekium Works: the anchor the navigation points at. */
export function HowItWorks() {
  return (
    <Band id="how-it-works" tone="canvas" labelledBy="works-title">
      <BandHeading id="works-title" title="One connected Human Intelligence process">
        <p>
          Vivekium connects the organisation&apos;s context, the opportunity, the individual&apos;s information and
          relevant supporting evidence. Each stage contributes to a more complete understanding, rather than presenting
          disconnected scores or isolated assessments.
        </p>
      </BandHeading>
      <div className="mt-12">
        <StepExplorer caption="How Vivekium Works" steps={STAGES} />
      </div>
      <div className="mt-16">
        <AdditionalInsights id="why-insights-title" items={INSIGHTS} />
      </div>
    </Band>
  );
}

export function WhyJudgement() {
  return (
    <Band tone="dark" labelledBy="judgement-title">
      <BandHeading id="judgement-title" title="Human judgement remains central">
        <p>
          Vivekium provides structured intelligence to support decisions. It does not remove organisational
          accountability or replace the judgement of authorised people.
        </p>
      </BandHeading>
    </Band>
  );
}

/** The five job levels as a ladder. */
export function LevelsSection() {
  return (
    <Band tone="surface" labelledBy="levels-title">
      <BandHeading id="levels-title" title="Built for every level, from Entry Level to CXO">
        <p>
          The same four parameters and the Overall Analysis apply at every level, so your company has one
          consistent way of reading candidates across the organisation. What changes from level to level is what
          the role is accountable for and what counts as strong evidence. A graduate is not assessed like a
          business head, and a business head is not assessed like a graduate.
        </p>
      </BandHeading>
      <div className="mt-12">
        <CompareTable
          caption="The five job levels"
          columns={LEVEL_COLUMNS}
          rows={LEVELS}
        />
      </div>
    </Band>
  );
}

/** The team's week with Vivekium, one tab per role. */
export function TeamSection() {
  return (
    <Band tone="canvas" labelledBy="team-week-title">
      <BandHeading id="team-week-title" title="What your team's week looks like with Vivekium">
        <p>
          Vivekium changes the work of everyone involved in filling a role. Choose a role to see what changes for
          them.
        </p>
      </BandHeading>
      <TeamTabs />
    </Band>
  );
}
