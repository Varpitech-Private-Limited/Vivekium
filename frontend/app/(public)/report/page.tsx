import { Briefcase, Calendar, Compass, Handshake, Layers, ShieldCheck, Target, Users } from "lucide-react";
import type { Metadata } from "next";

import {
  ButtonLink,
  Card,
  CardTitle,
  Container,
  IconTile,
  Lead,
  Lines,
  Note,
  PageHeadline,
  Prose,
  Section,
  SectionHeading,
  Split,
  Subline,
} from "@/components/site/primitives";
import { SampleReport } from "@/components/site/sample-report";
import { publicPageMetadata } from "@/lib/site";

export const metadata: Metadata = publicPageMetadata({
  path: "/report",
  title: "V-HINT Analysis: Sample Report",
  description: "See how one report shows the evidence, the reasons and the open questions for one job.",
});

// Owner brief 2026-12-24, "V-HINT Analysis page (/report)". Final text, word for word.
const READS = [
  { Icon: Briefcase, title: "Job-based requirements", text: "Can this person do the work this role needs?" },
  { Icon: Users, title: "Functional alignment", text: "Does their experience fit how this function really works?" },
  { Icon: Compass, title: "Business match", text: "Do they fit where the business is going?" },
  { Icon: Target, title: "Performance outcomes", text: "Have they delivered the kind of results this role is judged on?" },
  { Icon: Layers, title: "Overall analysis", text: "What do the four say together, and what is the suggested next step?" },
  { Icon: Handshake, title: "Likely to join", text: "What did the person tell us that helps or slows a yes?" },
  {
    Icon: Calendar,
    title: "Likely to stay",
    text: "What could keep the person for the 2, 3 or 5 years you choose, and what could move them?",
  },
  { Icon: ShieldCheck, title: "Background verification", text: "Which previous employers replied, and what did they confirm?" },
];

const CONTROLS = [
  ["Consent first", "Each candidate is told what the conversation is for and agrees before it begins."],
  ["Background verification", "Previous employers are contacted only with the candidate’s consent."],
  [
    "Keeping the report and photo",
    "The same employer may keep a candidate’s V-HINT Analysis and photo only if the candidate has agreed.",
  ],
  ["One company and one job", "A V-HINT Analysis is never shown to another company or used for another job."],
  [
    "Removed after the job closes",
    "The session recording is deleted when the job closes. The other assessment data for that job is deleted 30 days later. A report downloaded with the candidate’s consent stays with that employer.",
  ],
  ["Access by role", "Each person in your team sees only what their work needs."],
  ["People decide", "Vivekium does not select or reject anyone. Your team decides."],
];

const GRID = "grid gap-5 md:grid-cols-2 lg:grid-cols-4";

export default function ReportPage() {
  return (
    <main id="main">
      <Section tone="slant" aria-labelledby="report-title">
        <Container>
          <Split className="md:grid-cols-1 lg:grid-cols-2">
            <div className="flex flex-col gap-5">
              <PageHeadline id="report-title">V-HINT Analysis</PageHeadline>
              <Subline>Vivekium’s Human Intelligence Analysis</Subline>
              <Lead>
                One report for one person and one job. It gives your leaders the evidence, the reasons and the questions
                still open.
              </Lead>
              <Note>Illustrative presentation only. No real candidate information or actual assessment result.</Note>
            </div>
            <SampleReport variant="full" />
          </Split>
        </Container>
      </Section>

      <Section aria-labelledby="reads-title">
        <Container className="flex flex-col gap-8">
          <SectionHeading id="reads-title">What the report reads</SectionHeading>
          <ul className={GRID}>
            {READS.map(({ Icon, title, text }) => (
              <li key={title} className="flex">
                <Card className="w-full">
                  <IconTile className="mb-1.5">
                    <Icon strokeWidth={2} />
                  </IconTile>
                  <CardTitle>{title}</CardTitle>
                  <Prose>{text}</Prose>
                </Card>
              </li>
            ))}
          </ul>
        </Container>
      </Section>

      <Section tone="pale" aria-labelledby="control-title">
        <Container className="flex flex-col gap-8">
          <SectionHeading id="control-title"><Lines parts={["The candidate agrees", "Your company keeps control"]} /></SectionHeading>
          <ul className={GRID}>
            {CONTROLS.map(([title, text]) => (
              <li key={title} className="flex">
                <Card className="w-full">
                  <CardTitle>{title}</CardTitle>
                  <Prose>{text}</Prose>
                </Card>
              </li>
            ))}
          </ul>
          <div className="flex max-w-[1200px] flex-col gap-5">
            <Prose>
              A candidate who agreed, in their profile declaration, to be matched with other companies’ jobs can have
              their profile and resume considered for those jobs.
            </Prose>
            <Prose className="font-semibold text-ink">
              Designed around India’s Digital Personal Data Protection Act, 2023.
            </Prose>
          </div>
          <div>
            <ButtonLink href="/demo">Book Demo</ButtonLink>
          </div>
        </Container>
      </Section>
    </main>
  );
}
