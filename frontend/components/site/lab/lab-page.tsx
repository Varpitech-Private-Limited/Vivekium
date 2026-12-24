import { BarChart3, CircleCheck, Lightbulb, MessageCircle, PencilRuler, Search } from "lucide-react";

import { LabScene } from "@/components/illustrations";
import {
  ButtonLink,
  Card,
  CardTitle,
  Container,
  Eyebrow,
  IconTile,
  Lead,
  Lines,
  Note,
  PageHeadline,
  Prose,
  Section,
  SectionHeading,
  Split,
  StepNumber,
  Subline,
} from "@/components/site/primitives";

// BarChart3 is lucide's chart-column glyph under its older name.
const STEPS = [
  {
    icon: MessageCircle,
    title: "Interact",
    text: "We meet industry, business and HR leaders and listen before we suggest anything.",
  },
  {
    icon: Search,
    title: "Understand",
    text: "We find the real problem behind what we heard, and who it affects.",
  },
  {
    icon: BarChart3,
    title: "Study the market",
    text: "We look at the solutions already available, what they do well and what they leave unsolved.",
  },
  {
    icon: PencilRuler,
    title: "Design the product",
    text: "We build only where there is a genuine need, and test it against the challenge leaders gave us.",
  },
] as const;

const FIRST_PRODUCT = [
  {
    icon: Lightbulb,
    title: "The challenge",
    text: "Leaders told us that people are chosen on a CV and a short meeting, without enough evidence of what the business needs.",
  },
  {
    icon: Search,
    title: "What we did",
    text: "Our founder held 100+ interactions with industry, business and HR leaders, and has reviewed 600+ HR products worldwide.",
  },
  {
    icon: CircleCheck,
    title: "What came out",
    text: "Vivekium, which gives leaders one written analysis for each person, read against their own business need.",
  },
] as const;

/** Humalligence Lab (/humalligence): owner brief 2026-12-24, text word for word. */
export function LabPage() {
  return (
    <>
      <Section tone="violet">
        <Container className="flex flex-col gap-5">
          <Eyebrow className="text-white">Varpitech’s product lab</Eyebrow>
          <PageHeadline className="text-white">Humalligence Lab</PageHeadline>
          <Subline className="text-white">Every product begins with a real challenge</Subline>
          <Lead className="max-w-[800px] text-white/90">
            Industry, business and HR leaders bring us the problems they live with. We take each one as a challenge,
            and design a right and genuine solution where the ones available today leave a gap.
          </Lead>
        </Container>
      </Section>

      <Section className="pb-0 pt-12 md:pb-0 md:pt-[72px]">
        <Container>
          <div className="overflow-hidden rounded-[28px] border border-border bg-surface">
            <LabScene
              title="Leaders share real challenges, the Lab studies them, and a product takes shape"
              className="block h-auto w-full"
            />
          </div>
        </Container>
      </Section>

      <Section aria-labelledby="lab-how">
        <Container className="flex flex-col gap-8">
          <SectionHeading id="lab-how">How the Lab works</SectionHeading>
          <ol className="grid gap-5 sm:grid-cols-2 lg:grid-cols-4">
            {STEPS.map(({ icon: Icon, title, text }, i) => (
              <li key={title} className="flex">
                <Card className="w-full">
                  <div className="mb-1.5 flex items-center justify-between">
                    <IconTile>
                      <Icon />
                    </IconTile>
                    {/* The list already announces the order. */}
                    <span aria-hidden="true">
                      <StepNumber>{i + 1}</StepNumber>
                    </span>
                  </div>
                  <CardTitle>{title}</CardTitle>
                  <Prose>{text}</Prose>
                </Card>
              </li>
            ))}
          </ol>
        </Container>
      </Section>

      <Section tone="pale" aria-labelledby="lab-first">
        <Container className="flex flex-col gap-7">
          <SectionHeading id="lab-first"><Lines parts={["Vivekium", "the first product from the Lab"]} /></SectionHeading>
          <div className="grid gap-[22px] md:grid-cols-3">
            {FIRST_PRODUCT.map(({ icon: Icon, title, text }) => (
              <Card key={title}>
                <IconTile className="mb-1.5">
                  <Icon />
                </IconTile>
                <CardTitle>{title}</CardTitle>
                <Prose>{text}</Prose>
              </Card>
            ))}
          </div>
          <Note>These conversations shaped our thinking. They do not mean that any leader endorses the product.</Note>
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
            <SectionHeading><Lines parts={["Led by experience", "open to more minds"]} /></SectionHeading>
            <Lead>
              Manjunath Sastry Madugula, Founder and CEO of Varpitech, heads Vivekium. As the Lab grows, we plan to
              bring in thinkers and experts from industry, business, HR and research.
            </Lead>
          </Split>
        </Container>
      </Section>

      <Section tone="ink">
        <Container>
          <Split>
            <SectionHeading>Have a challenge we should study?</SectionHeading>
            <div className="flex flex-col gap-5">
              <Lead>Tell us about a people or business problem that today’s solutions have not solved for you.</Lead>
              <div>
                {/* Inside band-dark violet-700 is re-pointed light, so the hover text turns ink. */}
                <ButtonLink href="mailto:contact@vivekium.com" className="hover:text-violet-900">
                  Share a challenge
                </ButtonLink>
              </div>
            </div>
          </Split>
        </Container>
      </Section>
    </>
  );
}
