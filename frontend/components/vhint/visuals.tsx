// The V-HINT visuals (docs/spec/V_HINT_ANALYSIS.md section 8). Every one
// carries its word as text, so colour and shape are never the only signal, and
// none prints a number. Colours are theme tokens, so light and dark both work.
import { cn } from "@/lib/utils";
import { SHORT_NOTE } from "./types";

export const GRADE_ORDER = ["Low", "Medium", "High", "Very High"] as const;

/** 0 for "Not assessed" or an unknown word. */
export function gradeLevel(grade: string): number {
  return GRADE_ORDER.indexOf(grade as (typeof GRADE_ORDER)[number]) + 1;
}

export function Meter({ grade }: { grade: string }) {
  const level = gradeLevel(grade);
  return (
    <span className="inline-flex items-end gap-2">
      <span aria-hidden className="inline-flex items-end gap-0.5">
        {GRADE_ORDER.map((word, index) => (
          <span
            key={word}
            className={cn(
              "w-3 rounded-sm border border-foreground/50",
              ["h-2", "h-3", "h-4", "h-5"][index],
              index < level && "bg-foreground"
            )}
          />
        ))}
      </span>
      <span className="text-sm font-semibold">{grade}</span>
    </span>
  );
}

const AXES = [
  { x: 0, y: -1 },
  { x: 1, y: 0 },
  { x: 0, y: 1 },
  { x: -1, y: 0 },
];

/** Four axes, one per parameter, final state with no animation (V-37). */
export function KiteChart({ axes }: { axes: { label: string; grade: string }[] }) {
  const point = (index: number, level: number) =>
    `${50 + AXES[index].x * level * 11},${50 + AXES[index].y * level * 11}`;
  return (
    <figure className="mx-auto w-full max-w-xs">
      <svg viewBox="0 0 100 100" aria-hidden className="mx-auto h-44 w-44 text-foreground">
        {[1, 2, 3, 4].map((level) => (
          <polygon
            key={level}
            points={AXES.map((_, index) => point(index, level)).join(" ")}
            fill="none"
            stroke="currentColor"
            strokeOpacity={0.2}
          />
        ))}
        <polygon
          points={axes.map((axis, index) => point(index, gradeLevel(axis.grade))).join(" ")}
          fill="currentColor"
          fillOpacity={0.18}
          stroke="currentColor"
          strokeWidth={1.5}
        />
      </svg>
      <figcaption>
        <ul className="grid grid-cols-2 gap-2 text-sm">
          {axes.map((axis) => (
            <li key={axis.label}>
              <span className="block text-muted-foreground">{axis.label}</span>
              <span className="font-semibold">{axis.grade}</span>
            </li>
          ))}
        </ul>
      </figcaption>
    </figure>
  );
}

const SLICES = [
  { status: "Demonstrated", shade: 100 },
  { status: "Partly shown", shade: 50 },
  { status: "Not shown", shade: 15 },
];

/** Skills evidence: the pie is drawn from the named rows listed beside it. */
export function EvidencePie({ rows }: { rows: { name: string; status: string }[] }) {
  if (rows.length === 0) return null;
  let from = 0;
  const stops = SLICES.map(({ status, shade }) => {
    const to = from + (rows.filter((row) => row.status === status).length / rows.length) * 100;
    const stop = `color-mix(in srgb, currentColor ${shade}%, transparent) ${from}% ${to}%`;
    from = to;
    return stop;
  });
  return (
    <div className="mt-3 flex flex-wrap items-center gap-4 text-foreground">
      <span
        aria-hidden
        className="h-16 w-16 shrink-0 rounded-full border border-border"
        style={{ background: `conic-gradient(${stops.join(", ")})` }}
      />
      <ul className="text-sm">
        {rows.map((row) => (
          <li key={row.name}>
            {row.name}: <span className="font-semibold">{row.status}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}

/** Says that the text above it was written short of its minimum. */
export function ShortNote() {
  return <p className="text-sm text-muted-foreground">{SHORT_NOTE}</p>;
}

export function OutcomeTiles({
  outcomes,
  isShort,
}: {
  isShort: (id: string) => boolean;
  outcomes: { id: string; text: string; status: string; description: string }[];
}) {
  return (
    <ul className="grid gap-3 sm:grid-cols-2">
      {outcomes.map((outcome) => (
        <li
          key={outcome.id}
          className={cn(
            "rounded-md border p-3",
            outcome.status === "Reached" && "border-2 border-foreground",
            outcome.status === "Not clear" && "border-dashed border-foreground/60"
          )}
        >
          <p className="text-sm font-bold">{outcome.status}</p>
          <p className="text-sm font-medium">{outcome.text}</p>
          {/* The whole description, one paragraph for each block between blank lines. */}
          {outcome.description
            .split(/\n\s*\n/)
            .filter((part) => part.trim())
            .map((part, index) => (
              <p key={index} className="mt-1 text-sm text-muted-foreground">
                {part.trim()}
              </p>
            ))}
          {isShort(outcome.id) ? <ShortNote /> : null}
        </li>
      ))}
    </ul>
  );
}
