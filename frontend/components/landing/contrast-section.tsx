import { Band, BandHeading } from "./band";

const MOST_TOOLS = [
  "The job description.",
  "A keyword match.",
  "A ranking with no reasons.",
  "A meeting that starts from zero.",
];

const VIVEKIUM = [
  "What leadership is building toward.",
  "What the function still lacks.",
  "What the role will be judged on after joining.",
  "What each candidate has actually done.",
];

/** Why Vivekium (/why): what other tools read against what Vivekium reads. */
export function ContrastSection() {
  return (
    <Band id="why" tone="surface" labelledBy="why-title">
      <BandHeading
        as="h1" id="why-title" eyebrow="Why Vivekium" title="Most systems rank people. You still have to know them." />
      <div className="mt-10 grid gap-5 min-[920px]:grid-cols-2">
        <article className="rounded-xl border border-border bg-canvas p-6 sm:p-8">
          <h3 className="type-eyebrow text-muted-foreground">What most tools read</h3>
          <ul className="mt-5 space-y-3">
            {MOST_TOOLS.map((text) => (
              <li key={text} className="type-prose-lg flex gap-4 text-ink">
                <span aria-hidden="true" className="mt-[0.7em] h-1.5 w-1.5 shrink-0 bg-muted-foreground" />
                <span>{text}</span>
              </li>
            ))}
          </ul>
        </article>
        <article className="band-dark rounded-xl border border-border p-6 sm:p-8">
          <h3 className="type-eyebrow text-teal-700">What Vivekium reads</h3>
          <ul className="mt-5 space-y-3">
            {VIVEKIUM.map((text) => (
              <li key={text} className="type-prose-lg flex gap-4 text-ink">
                <span aria-hidden="true" className="mt-[0.7em] h-1.5 w-1.5 shrink-0 bg-teal-600" />
                <span>{text}</span>
              </li>
            ))}
          </ul>
        </article>
      </div>
    </Band>
  );
}
