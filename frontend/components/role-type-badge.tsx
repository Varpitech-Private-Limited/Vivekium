import { cn } from "@/lib/utils";

/** The credits one V-HINT report of a job uses, fixed from its level at
 *  publish, e.g. "2 credits per V-HINT report". */
export function reportCostLabel(cost?: number | null): string {
  const credits = Number((cost ?? 1).toFixed(2));
  return `${credits} ${credits === 1 ? "credit" : "credits"} per V-HINT report`;
}

/**
 * The STEM / Non-STEM role type badge (Master Directive Part 3 §7.1).
 *
 * The label only: what a report uses is the job level's credits, fixed at
 * publish (`reportCostLabel`), never the classification.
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
  className,
}: {
  classification?: string | null;
  className?: string;
}) {
  const stem = classification === "STEM";
  return (
    <div className={cn("flex flex-col items-end gap-1", className)}>
      <span
        title={stem ? "This role requires technical AI assessment." : "Standard assessment."}
        // Pinned hexes, not theme tokens: violet-700 lifts in dark mode and
        // white text would fail AA on it there. Both pins clear AA with white.
        className={cn(
          "inline-flex items-center rounded-none px-2.5 py-0.5 text-xs font-semibold text-white",
          stem ? "bg-[#5A25C4]" : "bg-[#434A68]",
        )}
      >
        {stem ? "STEM Role" : "Non-STEM Role"}
      </span>
    </div>
  );
}
