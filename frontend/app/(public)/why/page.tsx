import type { Metadata } from "next";

import {
  ButtonLink,
  Card,
  CardTitle,
  Container,
  Lead,
  Lines,
  PageHeadline,
  Prose,
  Section,
  SectionHeading,
  Split,
  StepNumber,
} from "@/components/site/primitives";
import { RoleTabs } from "@/components/site/why/role-tabs";
import { publicPageMetadata } from "@/lib/site";
import { cn } from "@/lib/utils";

export const metadata: Metadata = publicPageMetadata({
  path: "/why",
  title: "Why and How Vivekium Works",
  description: "How Vivekium goes from your business need to a confident decision, in five steps.",
});

// Owner brief 2026-12-24, "Why and How page (/why)". Final text, word for word.
const STEPS = [
  [
    "Understand the business",
    "Leaders share where the business is going, what is changing and what this role must help it achieve. Everything after this is read against that need.",
  ],
  [
    "Agree the role",
    "The function head and hiring manager confirm the duties, the grade and five results the role is judged on. The role is locked, so every candidate is read against the same need.",
  ],
  [
    "Talk to each person",
    "Each candidate has one natural conversation, shaped to the role and to their own experience. Follow-up questions adapt to what they say.",
  ],
  [
    "Weigh the evidence",
    "Strengths, gaps and open points are kept apart. The report separates what the person said, what was confirmed and what the AI read into it.",
  ],
  ["Read the V-HINT Analysis", "Your leaders read one report, question it and decide."],
];

const COMPARISON = [
  ["Focuses on automating activities and workflows.", "Focuses on applying intelligence to organisational problems."],
  [
    "Emphasises speed, productivity and process execution.",
    "Emphasises understanding people in the context of organisational needs.",
  ],
  ["Connects tasks, tools and workflows.", "Connects relevant human evidence to meaningful organisational decisions."],
];

const GRADES = [
  ["Entry Level", "Learning the work and delivering tasks under guidance", "Foundations, ability to learn, reliability"],
  ["Junior", "Owning defined pieces of work and delivering on time", "Skills in practice, quality of delivery, growth so far"],
  ["Managerial", "Delivering through a team", "Execution, people leadership, results against targets"],
  [
    "Senior",
    "Owning a function’s results and decisions across teams",
    "Depth in the function, judgement across teams, lasting improvement",
  ],
  ["Leadership", "Setting direction and leading change across the organisation", "Strategy, change delivered, influence, culture built"],
  ["CXO", "Leading the whole business with the Board", "Judgement, growth, governance, fit with where the business is heading"],
];

const TH = "border-b-2 border-ink px-4 py-3 text-left align-bottom font-display text-lg font-semibold text-ink";
const TD = "border-b border-border px-4 py-[15px] align-top text-site-lg leading-relaxed text-muted-foreground";
// A wide table scrolls inside its own box on a phone, never the page.
const SCROLL_BOX =
  "overflow-x-auto focus-visible:outline-none focus-visible:ring-[3px] focus-visible:ring-violet-200 focus-visible:ring-offset-2 focus-visible:ring-offset-surface";
const TABLE = "w-full min-w-[640px] border-collapse md:min-w-0";

export default function WhyPage() {
  return (
    <main id="main">
      <Section tone="slant" aria-labelledby="why-title">
        <Container className="flex flex-col gap-5">
          <PageHeadline id="why-title" className="max-w-[860px]">
            Understand people in the context of your business
          </PageHeadline>
          <Lead className="max-w-[760px]">
            Vivekium looks at how a person, the role, the function and the direction of the business fit together. It
            does not stop at matching a CV to a job description.
          </Lead>
        </Container>
      </Section>

      <Section aria-labelledby="changes-title">
        <Container className="flex flex-col gap-7">
          <SectionHeading id="changes-title">What changes for you</SectionHeading>
          <RoleTabs />
        </Container>
      </Section>

      <Section tone="pale" id="how-it-works" aria-labelledby="how-title" className="scroll-mt-24">
        <Container className="flex flex-col gap-8">
          <SectionHeading id="how-title">How it works</SectionHeading>
          <ol className="flex flex-col gap-5 md:gap-8">
            {STEPS.map(([title, text], i) => (
              <li key={title}>
                <Card className="flex-row items-start gap-5 px-6 md:gap-7 md:px-[30px]">
                  <span aria-hidden="true" className="w-7 flex-none md:w-9">
                    <StepNumber>{i + 1}</StepNumber>
                  </span>
                  <div className="flex min-w-0 flex-col gap-1">
                    <CardTitle>{title}</CardTitle>
                    <Prose>{text}</Prose>
                  </div>
                </Card>
              </li>
            ))}
          </ol>
        </Container>
      </Section>

      <Section tone="ink" aria-labelledby="unique-title">
        <Container>
          <Split className="items-start">
            <SectionHeading id="unique-title"><Lines parts={["No two companies are the same", "No two reports are the same"]} /></SectionHeading>
            <Lead>
              A V-HINT Analysis is made for one person and one job in one company. The same person applying to another
              company, or to another job in your own company, gets a different analysis, because the business need is
              different.
            </Lead>
          </Split>
        </Container>
      </Section>

      <Section aria-labelledby="applied-title">
        <Container className="flex flex-col gap-[26px]">
          <SectionHeading id="applied-title">From automating activities to applying intelligence</SectionHeading>
          <Lead className="max-w-[820px]">
            Agentic AI describes how AI systems can act. Applied AI describes the purposeful application of AI to a
            real-world problem. Vivekium’s proposition is centred on the latter.
          </Lead>
          <div role="region" aria-labelledby="applied-title" tabIndex={0} className={SCROLL_BOX}>
            <table className={TABLE}>
              <thead>
                <tr>
                  <th scope="col" className={cn(TH, "w-1/2")}>
                    Automation-led Agentic AI approach
                  </th>
                  <th scope="col" className={TH}>
                    Vivekium’s Applied AI approach
                  </th>
                </tr>
              </thead>
              <tbody>
                {COMPARISON.map(([agentic, applied]) => (
                  <tr key={agentic}>
                    <td className={TD}>{agentic}</td>
                    <td className={cn(TD, "bg-violet-50 text-ink")}>{applied}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Container>
      </Section>

      <Section tone="pale" aria-labelledby="grades-title">
        <Container className="flex flex-col gap-[26px]">
          <SectionHeading id="grades-title"><Lines parts={["Built for every grade", "from Entry Level to CXO"]} /></SectionHeading>
          <Lead className="max-w-[820px]">
            The four parameters stay the same at every grade. What counts as strong evidence changes. A graduate is not
            read like a business head.
          </Lead>
          <Card role="region" aria-labelledby="grades-title" tabIndex={0} className={cn(SCROLL_BOX, "block px-3 py-3 md:px-5")}>
            <table className={TABLE}>
              <thead>
                <tr>
                  <th scope="col" className={cn(TH, "w-[17%]")}>
                    Grade
                  </th>
                  <th scope="col" className={cn(TH, "w-[41%]")}>
                    What the role carries
                  </th>
                  <th scope="col" className={TH}>
                    What the V-HINT Analysis looks for
                  </th>
                </tr>
              </thead>
              <tbody>
                {GRADES.map(([grade, carries, looksFor]) => (
                  <tr key={grade}>
                    <th scope="row" className={cn(TD, "text-left font-semibold text-ink")}>
                      {grade}
                    </th>
                    <td className={TD}>{carries}</td>
                    <td className={TD}>{looksFor}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </Card>
          <div>
            <ButtonLink href="/demo">Book Demo</ButtonLink>
          </div>
        </Container>
      </Section>
    </main>
  );
}
