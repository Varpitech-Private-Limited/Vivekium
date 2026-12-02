const AUDIENCE = [
  {
    title: "The first critical hires",
    body: "When the people you choose will shape the company.",
  },
  {
    title: "The growth rooms",
    body: "When the calendar is full and the brief is still thin.",
  },
  {
    title: "The enterprise decision",
    body: "When the file has to stand with a hiring manager and with legal.",
  },
];

export function AudienceSection() {
  return (
    <section
      id="audience"
      aria-labelledby="audience-heading"
      className="bg-canvas py-20 lg:py-28"
    >
      <div className="mx-auto max-w-6xl px-6 lg:px-10">
        <p className="type-eyebrow text-teal-700">Built for</p>
        <h2 id="audience-heading" className="type-section-title mt-4 max-w-3xl">
          The MD, the CEO, the CHRO, the CXO who has to own the hire.
        </h2>

        <div className="mt-14 grid gap-6 md:grid-cols-3">
          {AUDIENCE.map(({ title, body }) => (
            <article
              key={title}
              className="rounded-2xl border border-border bg-surface p-8 transition-[border-color,box-shadow] duration-200 hover:border-teal-600 hover:shadow-hero"
            >
              <h3 className="text-heading">{title}</h3>
              <p className="type-prose-lg mt-3">{body}</p>
            </article>
          ))}
        </div>
      </div>
    </section>
  );
}
