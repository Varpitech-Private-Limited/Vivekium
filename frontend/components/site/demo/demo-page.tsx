import { DemoCall } from "@/components/illustrations";
import { Container, Lead, PageHeadline, Section } from "@/components/site/primitives";

import { DemoRequest } from "./demo-request";

/** CardTitle's look on an h2 (demo-request.tsx matches). */
const CARD_HEADING = "font-display text-card-title font-semibold leading-tight text-ink";

const DISCUSS = ["A product demonstration", "Your own use case", "A small pilot"] as const;

/** Book Demo (/demo): what the call covers, then Request a demo and the calendar. */
export function DemoPage() {
  return (
    <Section tone="slant" aria-labelledby="demo-title">
      <Container className="grid items-start gap-10 md:grid-cols-2 md:gap-14">
        <div className="flex min-w-0 flex-col gap-5">
          <PageHeadline id="demo-title">See Vivekium with a role of your own</PageHeadline>
          <Lead>
            Bring one role you are filling now. In 30 minutes we will show how Vivekium reads it, and what your
            leaders would receive.
          </Lead>
          <h2 className={CARD_HEADING}>What you can discuss</h2>
          <ul className="list-disc space-y-1.5 pl-[22px] type-prose-lg text-muted-foreground marker:text-violet-600">
            {DISCUSS.map((item) => (
              <li key={item}>{item}</li>
            ))}
          </ul>
          <DemoCall title="A leader joins a 30-minute video demo of Vivekium" className="h-auto w-full rounded-2xl" />
        </div>
        <div className="min-w-0">
          <DemoRequest />
        </div>
      </Container>
    </Section>
  );
}
