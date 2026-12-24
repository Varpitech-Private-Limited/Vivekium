import Image from "next/image";

import {
  ButtonLink,
  Card,
  CardTitle,
  Container,
  Lead,
  PageHeadline,
  Prose,
  Section,
  SectionHeading,
  Split,
  Subline,
} from "@/components/site/primitives";

// The current profile links, kept as the brief asks.
const LINKEDIN_MANJUNATH = "https://www.linkedin.com/in/manjuchro";
const LINKEDIN_SARAVAN = "https://www.linkedin.com/in/saravankumarmk";

const BELIEFS = [
  "A role is not a job description. It is what this business, this function and this role need, now and in the next few years.",
  "A CV tells you what a person has done. A V-HINT Analysis tells you how they think, how they work and what they have delivered.",
  "Good judgement needs good evidence that a leader can read and question.",
  "Applied AI informs the decision. People make it.",
] as const;

const FOCUS =
  "rounded-sm focus-visible:outline-none focus-visible:ring-[3px] focus-visible:ring-violet-200 focus-visible:ring-offset-2 focus-visible:ring-offset-surface";

const PLAIN_LINK = `underline decoration-violet-200 underline-offset-4 transition-colors hover:text-violet-700 hover:decoration-violet-600 ${FOCUS}`;

function LinkedInLink({ href, name }: { href: string; name: string }) {
  return (
    <p>
      <a
        href={href}
        target="_blank"
        rel="noopener noreferrer"
        aria-label={`${name} on LinkedIn (opens in a new tab)`}
        className={`inline-flex min-h-11 items-center font-semibold text-violet-600 underline underline-offset-4 hover:text-violet-700 hover:decoration-2 ${FOCUS}`}
      >
        LinkedIn
      </a>
    </p>
  );
}

const LEADER_NAME = "font-display text-leader-name font-semibold leading-tight text-ink";
/** A leader's role: the eyebrow's look, but a label, not a page eyebrow. */
const ROLE = "text-lg font-bold text-violet-600";

/** Varpitech (/company): owner brief 2026-12-24, text word for word. */
export function CompanyPage() {
  return (
    <>
      <Section tone="slant">
        <Container>
          <Split>
            <div className="flex flex-col gap-5">
              <PageHeadline>Varpitech Private Limited</PageHeadline>
              <Subline>Build Human Intelligence</Subline>
              <Lead>
                Varpitech builds products that help organisations understand people and make better decisions about
                them, using Applied AI. Every product begins in Humalligence Lab with a real challenge raised by
                leaders. Vivekium is the first.
              </Lead>
              <div>
                <ButtonLink href="/humalligence">Visit Humalligence Lab</ButtonLink>
              </div>
            </div>
            <Image
              src="/brand/varpitech-family-diagram.webp"
              alt="Varpitech is the company, Humalligence Lab is its product lab, Vivekium is the first product"
              width={1200}
              height={624}
              priority
              sizes="(min-width: 768px) 50vw, 100vw"
              className="h-auto w-full"
            />
          </Split>
        </Container>
      </Section>

      <Section aria-labelledby="company-leadership">
        <Container className="flex flex-col gap-9">
          <SectionHeading id="company-leadership">Leadership</SectionHeading>

          <article
            aria-labelledby="leader-manjunath"
            className="grid gap-6 md:grid-cols-[260px_minmax(0,1fr)] md:gap-10"
          >
            <Image
              src="/brand/manjunath-photo.webp"
              alt="Manjunath Sastry Madugula, Founder and CEO"
              width={260}
              height={300}
              sizes="260px"
              className="h-[300px] w-[260px] max-w-full rounded-[24px] object-cover"
            />
            <div className="flex flex-col gap-2.5">
              <h3 id="leader-manjunath" className={LEADER_NAME}>
                Manjunath Sastry Madugula
              </h3>
              <p className={ROLE}>Founder and CEO</p>
              <Prose>
                Manju has spent more than 25 years in HR and HR technology. He has led HR at CHRO level in
                organisations of 1,000 to 3,000 people, across life sciences, US healthcare, FMCG, manufacturing, IT
                and engineering, and HR technology. He has reviewed 600+ HR products worldwide and advised around 15
                companies.
              </Prose>
              <Prose>
                He earlier built Recruitrix.ai, a first-of-its-kind AI-driven iPaaS (integrated platform as a service)
                for hiring, which was successfully acquired.
              </Prose>
              <LinkedInLink href={LINKEDIN_MANJUNATH} name="Manjunath Sastry Madugula" />
            </div>
          </article>

          {/* No photo yet: the name sits in the photo column, so the text column still lines up. */}
          <article
            aria-labelledby="leader-saravan"
            className="grid gap-4 border-t border-border pt-9 md:grid-cols-[260px_minmax(0,1fr)] md:gap-10"
          >
            <div className="flex flex-col gap-1">
              <h3 id="leader-saravan" className={LEADER_NAME}>
                Saravan Kumar M K
              </h3>
              <p className={ROLE}>Founding Engineer</p>
            </div>
            <div className="flex flex-col gap-2.5">
              <Prose>
                Saravan Kumar M K is an AI and software engineer who has worked on multiple AI-driven products, taking
                ideas from design to working applications. At Varpitech, he builds Vivekium across its AI workflows,
                backend systems and user-facing platform. He brings experience in agentic AI, LLM applications, backend
                development, full-stack engineering and cloud deployment, with a focus on turning complex ideas into
                useful products.
              </Prose>
              <LinkedInLink href={LINKEDIN_SARAVAN} name="Saravan Kumar M K" />
            </div>
          </article>

          <div className="flex flex-col gap-2 border-t border-border pt-9">
            <CardTitle>Our team</CardTitle>
            <Prose>
              Vivekium is developed by an engineering team working across product development and technology under the
              direction of its founding leadership.
            </Prose>
          </div>
        </Container>
      </Section>

      <Section tone="pale" aria-labelledby="company-beliefs">
        <Container className="flex flex-col gap-[26px]">
          <SectionHeading id="company-beliefs">What we believe</SectionHeading>
          <ul className="grid gap-[22px] md:grid-cols-2">
            {BELIEFS.map((belief) => (
              <li key={belief} className="flex">
                <Card className="w-full">
                  <p className="type-lead text-ink">{belief}</p>
                </Card>
              </li>
            ))}
          </ul>
        </Container>
      </Section>

      <Section id="contact" aria-labelledby="company-contact" className="scroll-mt-16">
        <Container>
          <Split>
            <SectionHeading id="company-contact">Talk to us</SectionHeading>
            <div className="flex flex-col gap-2.5">
              <address className="flex flex-col gap-2.5 not-italic">
                <Lead>
                  Varpitech Private Limited, 13th Floor, Building No. 9, Raheja Mindspace, Madhapur, Hyderabad,
                  Telangana 500081
                </Lead>
                <Lead>
                  <a href="mailto:contact@vivekium.com" className={PLAIN_LINK}>
                    contact@vivekium.com
                  </a>
                </Lead>
                <Lead>
                  <a href="tel:+918121999603" className={PLAIN_LINK}>
                    +91 81219 99603
                  </a>
                </Lead>
              </address>
              <div className="pt-2.5">
                <ButtonLink href="/demo">Book Demo</ButtonLink>
              </div>
            </div>
          </Split>
        </Container>
      </Section>
    </>
  );
}
