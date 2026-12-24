import { CircleCheck, FileText, Repeat, Users } from "lucide-react";

import {
  ButtonLink,
  Card,
  CardTitle,
  Container,
  IconTile,
  Lead,
  PageHeadline,
  Section,
  SectionHeading,
} from "@/components/site/primitives";

import { PlanCards } from "./plan-cards";

const REPORT_USE = [
  { icon: FileText, title: "One report", text: "One candidate’s V-HINT Analysis for one job." },
  {
    icon: CircleCheck,
    title: "An unfinished assessment uses no report",
    text: "This includes one that is never opened, is left midway, or ends early because the camera or microphone stopped.",
  },
  {
    icon: Repeat,
    title: "When your reports are used",
    text: "Renew for another month or move to a larger plan at any time.",
  },
  { icon: Users, title: "No seats and no limits", text: "On jobs, recruiters or candidates." },
] as const;

/** Plans and Pricing (/pricing). */
export function PricingPage() {
  return (
    <>
      <Section aria-labelledby="pricing-title">
        <Container className="flex flex-col gap-5">
          <PageHeadline id="pricing-title">Plans and Pricing</PageHeadline>
          <Lead>Choose a plan by the number of candidates you expect to assess. Every plan has every feature.</Lead>
          <p className="font-semibold text-ink">Prices exclude GST.</p>
          <div className="mt-6">
            <PlanCards />
          </div>
        </Container>
      </Section>
      <Section tone="pale" aria-labelledby="report-use-title">
        <Container className="flex flex-col gap-5">
          <SectionHeading id="report-use-title">How reports are used</SectionHeading>
          <ul className="grid gap-[22px] md:grid-cols-2">
            {REPORT_USE.map(({ icon: Icon, title, text }) => (
              <li key={title} className="flex min-w-0">
                <Card className="w-full">
                  <IconTile>
                    <Icon />
                  </IconTile>
                  <CardTitle className="mt-1">{title}</CardTitle>
                  <p className="text-muted-foreground">{text}</p>
                </Card>
              </li>
            ))}
          </ul>
          <div>
            <ButtonLink href="/demo">Book Demo</ButtonLink>
          </div>
        </Container>
      </Section>
    </>
  );
}
