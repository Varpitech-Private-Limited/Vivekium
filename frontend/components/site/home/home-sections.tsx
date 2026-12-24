import Image from "next/image";
import { ChevronRight } from "lucide-react";

import { JsonLd } from "@/components/json-ld";
import * as Scenes from "@/components/illustrations";
import { SampleReport } from "@/components/site/sample-report";
import {
  ButtonLink,
  Buttons,
  Card,
  CardTitle,
  Container,
  Eyebrow,
  Lines,
  Lead,
  Note,
  PageHeadline,
  Prose,
  Section,
  SectionHeading,
  Split,
  StepNumber,
  Subline,
} from "@/components/site/primitives";

import {
  CLOSING,
  FAQ_HEADING,
  FAQS,
  HERO,
  ORIGIN,
  PROBLEM,
  REPORT,
  SAVINGS,
  STEPS,
  STEPS_HEADING,
  faqJsonLd,
} from "./content";

/** The home page, sections 1 to 8 of the owner brief (2026-12-24). */
export function HomeSections() {
  return (
    <>
      <Section tone="slant">
        <Container>
          <Split className="gap-12 md:gap-14">
            <div className="flex min-w-0 flex-col gap-5">
              <Eyebrow>{HERO.eyebrow}</Eyebrow>
              <PageHeadline><Lines parts={HERO.headline} accent /></PageHeadline>
              <Subline>{HERO.subline}</Subline>
              <Lead>{HERO.lead}</Lead>
              <Buttons className="max-[479px]:flex-col max-[479px]:items-start">
                <ButtonLink href="/demo">Book Demo</ButtonLink>
                <ButtonLink href="/report" variant="outline">
                  See a sample V-HINT Analysis
                </ButtonLink>
              </Buttons>
              <p className="font-semibold text-ink">{HERO.principle}</p>
            </div>
            <SampleReport variant="short" />
          </Split>
        </Container>
      </Section>

      <Section>
        <Container>
          <Split>
            <SectionHeading>{PROBLEM.heading}</SectionHeading>
            <Lead>{PROBLEM.lead}</Lead>
          </Split>
        </Container>
      </Section>

      <Section tone="pale">
        <Container className="flex flex-col gap-9">
          <SectionHeading>{STEPS_HEADING}</SectionHeading>
          <ol className="grid gap-[18px] sm:grid-cols-2 min-[861px]:grid-cols-3 min-[1141px]:grid-cols-5">
            {STEPS.map((step, index) => {
              const Scene = Scenes[step.scene];
              return (
                <li key={step.title} className="flex">
                  <Card className="w-full px-3.5 pb-[22px] pt-3.5">
                    <Scene title={step.alt} className="block h-auto w-full rounded-2xl" />
                    <StepNumber className="mt-2">{index + 1}</StepNumber>
                    <CardTitle>{step.title}</CardTitle>
                    <Prose>{step.text}</Prose>
                  </Card>
                </li>
              );
            })}
          </ol>
          <div>
            <ButtonLink href="/why" variant="outline">
              See Why and How
            </ButtonLink>
          </div>
        </Container>
      </Section>

      <Section>
        <Container>
          <Split>
            <Image
              src="/brand/six-views-diagram.webp"
              alt={REPORT.alt}
              width={1200}
              height={1013}
              sizes="(min-width: 768px) 600px, 100vw"
              className="h-auto w-full rounded-2xl"
            />
            <div className="flex min-w-0 flex-col gap-5">
              <SectionHeading><Lines parts={REPORT.heading} /></SectionHeading>
              <Lead>{REPORT.lead}</Lead>
              <div>
                <ButtonLink href="/report" variant="outline">
                  See a sample V-HINT Analysis
                </ButtonLink>
              </div>
            </div>
          </Split>
        </Container>
      </Section>

      <Section tone="pale">
        <Container className="flex flex-col gap-[30px]">
          <SectionHeading>{SAVINGS.heading}</SectionHeading>
          <div className="grid gap-[22px] md:grid-cols-2 md:gap-14">
            {SAVINGS.stats.map((stat) => (
              <Card key={stat.figure} className="gap-3 p-7 sm:p-9">
                <p className="font-display text-stat font-bold leading-none tracking-[-0.03em] text-violet-600 md:text-stat-lg">
                  {stat.figure}
                </p>
                <Lead>{stat.label}</Lead>
              </Card>
            ))}
          </div>
          <Note>{SAVINGS.note}</Note>
        </Container>
      </Section>

      <Section tone="ink">
        <Container>
          <Split>
            <SectionHeading><Lines parts={ORIGIN.heading} /></SectionHeading>
            <div className="flex min-w-0 flex-col gap-5">
              <Lead>{ORIGIN.lead}</Lead>
              <div>
                <ButtonLink href="/humalligence">Visit Humalligence Lab</ButtonLink>
              </div>
            </div>
          </Split>
        </Container>
      </Section>

      <Section id="faq" className="scroll-mt-24">
        <JsonLd data={faqJsonLd()} />
        <Container className="flex flex-col gap-6">
          <SectionHeading>{FAQ_HEADING}</SectionHeading>
          <div>
            {FAQS.map(({ q, a }, index) => (
              <details key={q} open={index === 0} className="group border-b border-border py-[18px]">
                <summary className="flex cursor-pointer list-none items-start gap-3 rounded-lg font-display text-lead font-semibold leading-snug text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-4 focus-visible:ring-offset-background [&::-webkit-details-marker]:hidden">
                  <ChevronRight
                    aria-hidden="true"
                    className="mt-[0.2em] h-5 w-5 shrink-0 text-violet-600 transition-transform duration-200 group-open:rotate-90 motion-reduce:transition-none"
                  />
                  {q}
                </summary>
                <Prose className="max-w-[880px] pl-8 pt-2.5">{a}</Prose>
              </details>
            ))}
          </div>
        </Container>
      </Section>

      <Section tone="pale">
        <Container className="flex flex-wrap items-center justify-between gap-6">
          <div className="flex min-w-0 flex-col gap-2">
            <SectionHeading>{CLOSING.heading}</SectionHeading>
            <Lead>{CLOSING.lead}</Lead>
          </div>
          <ButtonLink href="/demo">Book Demo</ButtonLink>
        </Container>
      </Section>
    </>
  );
}
