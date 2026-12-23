import { cn } from "@/lib/utils";

import { GRADE_WORDS, PARAMETERS, type GradeWord, type ParameterKey } from "./sample-analysis";

/** How many of four blocks a grade fills, or how far a kite axis reaches. Geometry only, never shown. */
function steps(grade: GradeWord): number {
  return GRADE_WORDS.length - GRADE_WORDS.indexOf(grade);
}

/** The four-block stepped meter with its word beside it (V-HINT spec section 8). */
export function GradeMeter({ grade, className }: { grade: GradeWord; className?: string }) {
  const filled = steps(grade);
  return (
    <span className={cn("inline-flex items-center gap-2", className)}>
      <span aria-hidden="true" className="flex gap-0.5">
        {GRADE_WORDS.map((word, i) => (
          <span
            key={word}
            className={cn(
              "h-2.5 w-4 rounded-[2px] border border-teal-600",
              i < filled ? "bg-teal-600" : "bg-transparent",
            )}
          />
        ))}
      </span>
      <span className="text-sm font-semibold text-ink">{grade}</span>
    </span>
  );
}

const SIZE = 320;
const CENTRE = SIZE / 2;
const REACH = 78;
/** Axis directions in parameter order: up, right, down, left. */
const DIRECTIONS = [
  [0, -1],
  [1, 0],
  [0, 1],
  [-1, 0],
] as const;

/**
 * The Overall analysis kite: four axes, one per parameter, each labelled with
 * its grade word. Drawn in its final state; nothing moves on load (V-37).
 */
export function KiteChart({
  grades,
  active,
}: {
  grades: Record<ParameterKey, GradeWord>;
  /** The parameter being explained: its axis is marked. */
  active?: ParameterKey;
}) {
  const point = (i: number, fraction: number) =>
    `${CENTRE + DIRECTIONS[i][0] * REACH * fraction},${CENTRE + DIRECTIONS[i][1] * REACH * fraction}`;
  const shape = PARAMETERS.map((p, i) => point(i, steps(grades[p.key]) / GRADE_WORDS.length)).join(" ");
  const description = PARAMETERS.map((p) => `${p.name}: ${grades[p.key]}`).join(", ");

  return (
    <svg
      viewBox={`0 0 ${SIZE} ${SIZE}`}
      role="img"
      aria-label={`Kite chart. ${description}.`}
      className="mx-auto block h-auto w-full max-w-[20rem]"
    >
      {GRADE_WORDS.map((word, ring) => (
        <polygon
          key={word}
          points={PARAMETERS.map((_, i) => point(i, (GRADE_WORDS.length - ring) / GRADE_WORDS.length)).join(" ")}
          fill="none"
          className="stroke-border"
          strokeWidth="1"
        />
      ))}
      {PARAMETERS.map((p, i) => (
        <line
          key={p.key}
          x1={CENTRE}
          y1={CENTRE}
          x2={CENTRE + DIRECTIONS[i][0] * REACH}
          y2={CENTRE + DIRECTIONS[i][1] * REACH}
          className={p.key === active ? "stroke-ink" : "stroke-border"}
          strokeWidth={p.key === active ? 3 : 1}
        />
      ))}
      <polygon points={shape} className="fill-teal-600/25 stroke-teal-600" strokeWidth="2" strokeLinejoin="round" />
      {PARAMETERS.map((p, i) => {
        const [dx, dy] = DIRECTIONS[i];
        const lx = CENTRE + dx * (REACH + 8);
        const y = CENTRE + dy * (REACH + (dy < 0 ? 30 : 22));
        // Beside the kite there is room for one word a line.
        const words = dy === 0 ? grades[p.key].split(" ") : [grades[p.key]];
        const anchor = dx > 0 ? "start" : dx < 0 ? "end" : "middle";
        return (
          <text key={p.key} x={lx} y={dy === 0 ? y - 6 : y} textAnchor={anchor} fontSize="14" className="fill-ink">
            <tspan x={lx} fontWeight={p.key === active ? 600 : 400}>{p.short}</tspan>
            {words.map((word) => (
              <tspan key={word} x={lx} dy="16" fontWeight="600">
                {word}
              </tspan>
            ))}
          </text>
        );
      })}
    </svg>
  );
}
