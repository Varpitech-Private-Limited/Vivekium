const MOST_TOOLS = [
  "A job description.",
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

export function ContrastSection() {
  return (
    <section
      id="contrast"
      aria-labelledby="contrast-title"
      className="border-y border-border bg-surface/45 px-6 py-20 lg:px-10 lg:py-28"
    >
      <div className="mx-auto max-w-6xl">
        <h2 id="contrast-title" className="type-section-title">
          Most systems rank people. You still have to know them.
        </h2>
        <div className="mt-10 grid gap-5 lg:grid-cols-2">
          <article className="rounded-2xl border border-border bg-surface p-8">
            <p className="type-eyebrow text-muted-foreground">
              What most hiring tools read
            </p>
            <ul className="mt-5 space-y-3">
              {MOST_TOOLS.map((text) => (
                <li
                  key={text}
                  className="type-prose-lg flex gap-4 text-muted-foreground"
                >
                  <span
                    aria-hidden="true"
                    className="mt-[0.7em] h-1.5 w-1.5 shrink-0 bg-muted-foreground"
                  />
                  <span>{text}</span>
                </li>
              ))}
            </ul>
          </article>

          <article className="rounded-2xl border border-navy-900 bg-navy-900 p-8 text-white shadow-hero">
            <p className="type-eyebrow text-white/70">What Vivekium reads</p>
            <ul className="mt-5 space-y-3">
              {VIVEKIUM.map((text) => (
                <li key={text} className="type-prose-lg flex gap-4 text-white">
                  <span
                    aria-hidden="true"
                    className="mt-[0.7em] h-1.5 w-1.5 shrink-0 bg-teal-400"
                  />
                  <span>{text}</span>
                </li>
              ))}
            </ul>
          </article>
        </div>
      </div>
    </section>
  );
}
