import { cn } from "@/lib/utils";
import type { RatingWordLabel } from "@/lib/types";

/**
 * The four-grade rating colour ramp (spec §10.2).
 *
 * ONE scale across the whole product since 2026-07-30: the AI Score's four
 * matching parameters, Primary Skills, Secondary Skills, Behavioural
 * Competencies and the Overall grade all resolve to the same four words, so
 * "Matching" reads as the same strength wherever it appears.
 *
 * The ramp is violet, deepest for the strongest word, never green and never
 * red. Colour is never the sole signal: the grade's word is always rendered
 * beside it, which is also what keeps the table usable for a colour-blind
 * reviewer.
 *
 * Contrast: every pairing reads the rating tokens, which clear WCAG 2.1 AA
 * (4.5:1) in both themes (`candidate-dashboard/contrast.test.ts`).
 */
const BAND_STYLES: Record<RatingWordLabel, string> = {
  "Highly Matching": "border-rating-1-bg bg-rating-1-bg text-rating-1",
  Matching: "border-rating-2-bg bg-rating-2-bg text-rating-2",
  "Partly Matching": "border-rating-3-bg bg-rating-3-bg text-rating-3",
  "Not Matching": "border-ink bg-rating-4-bg text-rating-4",
};

/** Ordered best-to-worst, for legends. */
export const MATCHING_BAND_ORDER: RatingWordLabel[] = [
  "Highly Matching",
  "Matching",
  "Partly Matching",
  "Not Matching",
];

export function bandClassName(label: string | null | undefined): string {
  if (!label) return "border-border bg-muted text-foreground";
  return BAND_STYLES[label as RatingWordLabel] ?? "border-border bg-muted text-foreground";
}

/**
 * The word label itself. Inline-block rather than a Badge so it sits naturally
 * at the start of a comment line ("**Highly Matching**, Strong Python…").
 */
export function RatingLabel({
  label,
  className,
}: {
  label: string | null | undefined;
  className?: string;
}) {
  if (!label) return null;
  return (
    <span
      className={cn(
        "inline-block rounded-full border px-2 py-0.5 text-chip font-bold leading-tight",
        bandClassName(label),
        className
      )}
    >
      {label}
    </span>
  );
}
