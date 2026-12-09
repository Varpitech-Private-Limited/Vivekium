import { Band, BandHeading } from "./band";

/** The BGV timeline in words; no progress bar (V-36). */
const BGV_STEPS = [
  { when: "Day 0, 3 and 6", what: "Requests go to the candidate's previous employers." },
  { when: "Day 7", what: "The window closes." },
  { when: "Day 8", what: "The summary is ready inside the report." },
  { when: "Each reply", what: "You get a notice as it arrives." },
  { when: "Late replies", what: "Added later, with their date." },
  { when: "No reply yet", what: "The report says Awaiting response." },
];

const TRUST = [
  { title: "Consent, step by step", body: "The candidate agrees at each step and can see what is shared." },
  { title: "One job only", body: "An analysis belongs to the job it was made for." },
  { title: "Download with consent", body: "A copy can be downloaded once the candidate has agreed." },
  { title: "Gone when the job closes", body: "Thirty days after the job closes, everything for that job is removed." },
  { title: "Only your candidates", body: "You see the people who applied to your jobs, and nobody else." },
  { title: "People decide", body: "Vivekium informs. Your team makes every decision." },
];

/** BGV inside the report, and how candidate data is cared for. */
export function TrustSection() {
  return (
    <Band tone="dark" labelledBy="trust-title">
      <BandHeading
        id="trust-title"
        eyebrow="BGV inside the report"
        title="Confirmed by the people who were there."
      />
      <div className="mt-10 grid gap-5 min-[920px]:grid-cols-2">
        <div className="rounded-xl border border-border bg-surface p-6">
          <dl className="grid gap-4">
            {BGV_STEPS.map((step) => (
              <div key={step.when} className="grid gap-1 sm:grid-cols-[9rem_1fr] sm:gap-4">
                <dt className="font-semibold text-teal-700">{step.when}</dt>
                <dd className="text-ink">{step.what}</dd>
              </div>
            ))}
          </dl>
          <p className="mt-6 border-t border-border pt-4 text-sm text-muted-foreground">
            Employer-confirmed information. It does not replace statutory background checks where your policy requires them.
          </p>
        </div>
        <ul className="grid gap-4 min-[920px]:grid-cols-2">
          {TRUST.map((point) => (
            <li key={point.title} className="rounded-xl border border-border p-5">
              <h3 className="font-semibold text-ink">{point.title}</h3>
              <p className="mt-2 text-sm text-ink">{point.body}</p>
            </li>
          ))}
        </ul>
      </div>
    </Band>
  );
}
