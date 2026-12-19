import { Band, BandHeading } from "./band";
import { OverallCard } from "./landing-hero";
import { SAMPLE_CANDIDATE } from "./sample-analysis";

/** The owner's three blocks, word for word (LANDING_PAGE.md section 5). */
const BLOCKS = [
  {
    title: "Inside the report.",
    body: "The report also shows how deep the candidate's answers went, the facts that matter for your decision, and a suggested next step. Your people make the decision.",
  },
  {
    title: "Join and Stay.",
    body: "Every report shows how likely the person is to join, and to stay for the years you choose. It is based on what the candidate told us.",
  },
  {
    title: "Background verification.",
    body: "A report on experience and pay, confirmed by previous employers, comes inside the same report. We are working on adding qualification and other checks.",
  },
] as const;

/** V-HINT Analysis (/report): the four-parameter diagram, then what else the report holds. */
export function AnalysisSection() {
  return (
    <>
      <Band id="report" tone="dark" labelledBy="report-title">
        <div className="grid items-center gap-10 min-[920px]:grid-cols-[1.15fr_.85fr] min-[920px]:gap-16">
          <div>
            <BandHeading
              as="h1"
              id="report-title"
              eyebrow="V-HINT Analysis"
              title="One analysis per candidate, in words your leaders can use."
            />
            <p className="mt-6 text-sm text-muted-foreground">
              Fictional candidate and sample wording. V-HINT gives an indication. People make the decision.
            </p>
          </div>
          <OverallCard candidate={SAMPLE_CANDIDATE} label="Overall analysis · Sample" />
        </div>
      </Band>
      <Band tone="surface" labelledBy="report-contents-title">
        <h2 id="report-contents-title" className="sr-only">What the report includes</h2>
        <div className="grid gap-5 min-[920px]:grid-cols-3">
          {BLOCKS.map((block) => (
            <article key={block.title} className="rounded-xl border border-border bg-canvas p-6">
              <h3 className="text-subheading text-ink">{block.title}</h3>
              <p className="mt-3 type-prose text-ink">{block.body}</p>
            </article>
          ))}
        </div>
      </Band>
    </>
  );
}
