import { Band, BandHeading } from "./band";

const TRUST = [
  { title: "Consent, step by step", body: "The candidate agrees at each step and can see what is shared." },
  { title: "One job only", body: "An analysis belongs to the job it was made for." },
  { title: "Download with consent", body: "A copy can be downloaded once the candidate has agreed." },
  { title: "Gone when the job closes", body: "Thirty days after the job closes, everything for that job is removed." },
  { title: "Only your candidates", body: "You see the people who applied to your jobs, and nobody else." },
  { title: "People decide", body: "Vivekium informs. Your team makes every decision." },
];

/** How candidate data is cared for. */
export function TrustSection() {
  return (
    <Band tone="dark" labelledBy="trust-title">
      <BandHeading id="trust-title" title="Trust and Data Protection" />
      <ul className="mt-10 grid gap-4 min-[920px]:grid-cols-3">
        {TRUST.map((point) => (
          <li key={point.title} className="rounded-xl border border-border p-5">
            <h3 className="font-semibold text-ink">{point.title}</h3>
            <p className="mt-2 text-sm text-ink">{point.body}</p>
          </li>
        ))}
      </ul>
    </Band>
  );
}
