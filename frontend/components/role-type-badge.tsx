import { cn } from "@/lib/utils";

/** What one finished report costs the pool, e.g. "1.5 reports per V-HINT Analysis". */
export function reportCostLabel(cost?: number | null): string {
  const reports = Number((cost ?? 1).toFixed(2));
  return `${reports} ${reports === 1 ? "report" : "reports"} per V-HINT Analysis`;
}

/**
 * The STEM / Non-STEM role type badge (Master Directive Part 3 §7.1).
 *
 * READ-ONLY, always. The classification is system-determined from the raw
 * AI-generated JD and the client can see it but never edit it (Rule 2, Rule
 * 5), so this component deliberately renders no control, takes no onChange,
 * and offers nothing to click. Deep violet ground for STEM, slate for
 * Non-STEM, white text on both.
 *
 * Sharp rectangle, no pill, Part 1 §7.
 */
export function RoleTypeBadge({
  classification,
  creditCost,
  className,
}: {
  classification?: string | null;
  creditCost?: number | null;
  className?: string;
}) {
  const stem = classification === "STEM";
  const costLine = reportCostLabel(creditCost);
  return (
    <div className={cn("flex flex-col items-end gap-1", className)}>
      <span
        title={
          stem
            ? `This role requires technical AI assessment. It uses ${costLine}.`
            : `Standard assessment. It uses ${costLine}.`
        }
        // Pinned hexes, not theme tokens: violet-700 lifts in dark mode and
        // white text would fail AA on it there. Both pins clear AA with white.
        className={cn(
          "inline-flex items-center rounded-none px-2.5 py-0.5 text-xs font-semibold text-white",
          stem ? "bg-[#5A25C4]" : "bg-[#434A68]",
        )}
      >
        {stem ? "STEM Role" : "Non-STEM Role"}
      </span>
      <span className="text-2xs">{costLine}</span>
    </div>
  );
}
