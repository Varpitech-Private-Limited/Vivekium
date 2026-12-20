import { cn } from "@/lib/utils";

import { GradeMeter, KiteChart } from "./grade-visuals";
import { PARAMETERS, SAMPLE_ANALYSIS } from "./sample-analysis";

const FACTS = [
  ["Work mode and location", "Within the role's range"],
  ["Notice period", "Within the joining window"],
  ["Expected pay", "Within the role's range"],
] as const;

/**
 * An illustrative render of the V-HINT Analysis screen: the window frame
 * marks it as a product view. It names a role, never a person, and every
 * grade is a word (rule 1).
 */
export function ReportPreview({ className }: { className?: string }) {
  const a = SAMPLE_ANALYSIS;
  return (
    <figure
      className={cn(
        "overflow-hidden rounded-2xl border border-border bg-surface text-ink shadow-[0_24px_60px_-30px_hsl(var(--navy-900)/0.45)]",
        className,
      )}
    >
      <div aria-hidden="true" className="flex items-center gap-1.5 border-b border-border px-4 py-3">
        <span className="h-2.5 w-2.5 rounded-full bg-border" />
        <span className="h-2.5 w-2.5 rounded-full bg-border" />
        <span className="h-2.5 w-2.5 rounded-full bg-border" />
      </div>
      <div className="grid gap-5 p-5 sm:p-6">
        <div className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1">
          <p className="font-display text-title-sm text-ink">V-HINT Analysis</p>
          <p className="text-sm text-ink">
            {a.role} · {a.level}
          </p>
        </div>

        <div className="grid gap-5 sm:grid-cols-[minmax(0,1fr)_minmax(0,1fr)] sm:items-center">
          <KiteChart grades={a.grades} />
          <dl className="grid gap-3 text-sm">
            <div>
              <dt className="text-ink">Overall analysis</dt>
              <dd className="font-display text-title-sm text-ink">{a.overall}</dd>
            </div>
            {PARAMETERS.map((p) => (
              <div key={p.key} className="flex flex-wrap items-center justify-between gap-x-3 gap-y-1">
                <dt className="text-ink">{p.name}</dt>
                <dd>
                  <GradeMeter grade={a.grades[p.key]} />
                </dd>
              </div>
            ))}
          </dl>
        </div>

        <dl className="grid gap-x-6 gap-y-3 border-t border-border pt-4 text-sm sm:grid-cols-2">
          {FACTS.map(([label, value]) => (
            <div key={label}>
              <dt className="text-ink">{label}</dt>
              <dd className="font-semibold text-ink">{value}</dd>
            </div>
          ))}
          <div>
            <dt className="text-ink">Join and Stay</dt>
            <dd className="font-semibold text-ink">{a.joinAndStay}</dd>
          </div>
          <div>
            <dt className="text-ink">Background verification</dt>
            <dd className="font-semibold text-ink">{a.bgv}</dd>
          </div>
          <div>
            <dt className="text-ink">Suggested next round</dt>
            <dd className="font-semibold text-ink">{a.nextRound}</dd>
          </div>
        </dl>
      </div>
      <figcaption className="sr-only">
        An illustrative view of a V-HINT Analysis for a {a.role} role.
      </figcaption>
    </figure>
  );
}
