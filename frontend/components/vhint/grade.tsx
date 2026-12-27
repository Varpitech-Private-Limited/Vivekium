// How a grade is drawn in the V-HINT Analysis: a word, a shape and a colour
// together, so none of them carries it alone. No number anywhere.
import * as React from "react";

import { bandClassName } from "@/components/rating-label";
import { cn } from "@/lib/utils";
import { GRADE_WORDS, gradeReach, type Grade, type Proof } from "@/lib/vhint-v14";
import { MATCH_WORDS, reach, type Match } from "@/lib/vhint-report";

/** A circle filled by quarters: full, three, two, one; a broken ring when not assessed. */
export function GradeMark({ grade, className }: { grade: Match; className?: string }) {
  const filled = reach(grade);
  return (
    <svg viewBox="0 0 16 16" aria-hidden="true" className={cn("h-3.5 w-3.5 shrink-0", className)}>
      <circle
        cx="8"
        cy="8"
        r="6.75"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.5"
        strokeDasharray={filled ? undefined : "2.6 2.6"}
      />
      {filled === 4 ? <circle cx="8" cy="8" r="4.75" fill="currentColor" /> : null}
      {filled > 0 && filled < 4 ? (
        <path
          fill="currentColor"
          d={
            {
              1: "M8 8V3.25A4.75 4.75 0 0 1 12.75 8Z",
              2: "M8 3.25a4.75 4.75 0 0 1 0 9.5Z",
              3: "M8 8V3.25A4.75 4.75 0 1 1 3.25 8Z",
            }[filled]
          }
        />
      ) : null}
    </svg>
  );
}

export function GradeChip({ grade, className }: { grade: Match; className?: string }) {
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1.5 whitespace-nowrap rounded-full border px-2.5 py-0.5 text-body-sm font-semibold",
        grade === "Not assessed" ? "border-dashed border-ink/50 bg-transparent text-ink" : bandClassName(grade),
        className
      )}
    >
      <GradeMark grade={grade} />
      {grade}
    </span>
  );
}

type Axis = { label: string; grade: Match };
type Measured = { label: string; grade: string };

/** The most that fits beside the chart. */
const LINE = 15;
const LINES = 4;

/** Broken between words. A very long name ends in an ellipsis; the list beside the chart has it in full. */
function wrap(label: string): string[] {
  const lines: string[] = [];
  for (const word of label.split(" ")) {
    const last = lines.at(-1);
    if (last !== undefined && last.length + word.length < LINE) lines[lines.length - 1] = `${last} ${word}`;
    else lines.push(word);
  }
  return lines.length > LINES ? [...lines.slice(0, LINES - 1), `${lines[LINES - 1]}…`] : lines;
}

const WIDTH = 420;
const HEIGHT = 340;
const RADIUS = 92;

/**
 * The radar. Rings are the four words, the outer one Highly Matching. An axis
 * that was not assessed has a hollow point at the centre. The same words are
 * its text alternative, and `GradeBars` beside it lists them in view.
 */
export function RadarChart({
  axes,
  name,
  measure = (grade) => reach(grade as Match),
  className,
}: {
  axes: Measured[];
  name: string;
  /** How far an axis reaches for its grade, out of four. */
  measure?: (grade: string) => number;
  className?: string;
}) {
  if (axes.length < 3) return null;
  const point = (index: number, fraction: number): [number, number] => {
    const angle = (index / axes.length) * 2 * Math.PI - Math.PI / 2;
    return [WIDTH / 2 + Math.cos(angle) * RADIUS * fraction, HEIGHT / 2 + Math.sin(angle) * RADIUS * fraction];
  };
  const path = (fractions: number[]) => fractions.map((fraction, index) => point(index, fraction).join(",")).join(" ");
  return (
    <svg
      viewBox={`0 0 ${WIDTH} ${HEIGHT}`}
      role="img"
      aria-label={`${name}. ${axes.map((axis) => `${axis.label}: ${axis.grade}`).join(". ")}.`}
      className={cn("mx-auto block h-auto w-full max-w-[28rem]", className)}
    >
      {MATCH_WORDS.map((word, ring) => (
        <polygon
          key={word}
          points={path(axes.map(() => (4 - ring) / 4))}
          fill="none"
          className={ring === 0 ? "stroke-ink/40" : "stroke-border"}
          strokeWidth="1"
        />
      ))}
      {axes.map((axis, index) => {
        const [x, y] = point(index, 1);
        return <line key={axis.label} x1={WIDTH / 2} y1={HEIGHT / 2} x2={x} y2={y} className="stroke-border" strokeWidth="1" />;
      })}
      <polygon
        points={path(axes.map((axis) => measure(axis.grade) / 4))}
        className="fill-violet-600/20 stroke-violet-600"
        strokeWidth="2"
        strokeLinejoin="round"
      />
      {axes.map((axis, index) => {
        const [x, y] = point(index, measure(axis.grade) / 4);
        const [lx, ly] = point(index, 1.16);
        const lines = wrap(axis.label);
        const side = Math.abs(lx - WIDTH / 2) < 12 ? "middle" : lx > WIDTH / 2 ? "start" : "end";
        const top = ly < HEIGHT / 2 - 12 ? ly - (lines.length - 1) * 15 : ly > HEIGHT / 2 + 12 ? ly + 8 : ly - (lines.length - 1) * 7;
        return (
          <g key={axis.label}>
            <title>{`${axis.label}: ${axis.grade}`}</title>
            <circle cx={x} cy={y} r="14" fill="transparent" />
            <circle
              cx={x}
              cy={y}
              r="4.5"
              className={measure(axis.grade) ? "fill-violet-600 stroke-surface" : "fill-surface stroke-ink"}
              strokeWidth="2"
            />
            <text textAnchor={side} fontSize="13" className="fill-ink">
              {lines.map((line, row) => (
                <tspan key={line} x={lx} y={top + 4 + row * 15}>
                  {line}
                </tspan>
              ))}
            </text>
          </g>
        );
      })}
    </svg>
  );
}

/** One row for each axis: the label, a bar of four blocks and the word. */
export function GradeBars({ rows, label }: { rows: Axis[]; label: string }) {
  return (
    <ul aria-label={label} className="divide-y divide-border">
      {rows.map((row) => (
        <li key={row.label} className="grid gap-x-4 gap-y-1.5 py-2.5 roomy:grid-cols-[minmax(0,1fr)_9.5rem] roomy:items-center">
          <span className="text-body font-medium">{row.label}</span>
          <span className="flex items-center gap-3 roomy:block">
            <span aria-hidden="true" className="flex w-24 shrink-0 gap-0.5 roomy:w-full">
              {MATCH_WORDS.map((word, index) => (
                <span
                  key={word}
                  className={cn(
                    "h-1.5 flex-1 rounded-sm",
                    index < reach(row.grade) ? "bg-violet-600" : "bg-ink/15"
                  )}
                />
              ))}
            </span>
            <span className="block text-body-sm font-semibold roomy:mt-1">{row.grade}</span>
          </span>
        </li>
      ))}
    </ul>
  );
}

const GRADE_TONE: Record<Grade, string> = {
  "Very High": "border-rating-1-bg bg-rating-1-bg text-rating-1",
  High: "border-rating-2-bg bg-rating-2-bg text-rating-2",
  Medium: "border-rating-3-bg bg-rating-3-bg text-rating-3",
  Low: "border-rating-5-bg bg-rating-5-bg text-rating-5",
  "Not enough information": "border-dashed border-ink/50 bg-transparent text-ink",
};

/** A grade word in its chip. Very High is the deepest violet; Not enough information is a dashed outline. */
export function GradeWord({ grade, className }: { grade: Grade; className?: string }) {
  return (
    <span
      className={cn(
        "inline-block whitespace-nowrap rounded-full border px-3 py-0.5 text-body-sm font-semibold",
        GRADE_TONE[grade] ?? GRADE_TONE["Not enough information"],
        className
      )}
    >
      {grade}
    </span>
  );
}

/** The proof level beside a grade: Shown, Only stated or Not shown. */
export function ProofTag({ proof }: { proof: Proof }) {
  return (
    <span className="whitespace-nowrap rounded-full border border-border px-2.5 py-0.5 text-body-sm font-semibold text-muted-foreground">
      <span className="sr-only">Proof: </span>
      {proof}
    </span>
  );
}

/** Four blocks, filled from the left as far as the grade reaches. Drawing only; the word is beside it. */
export function GradeScale({ grade }: { grade: Grade }) {
  const filled = gradeReach(grade);
  return (
    <span aria-hidden="true" className="grid w-20 grid-cols-4 gap-1">
      {GRADE_WORDS.map((word, index) => (
        <span key={word} className={cn("h-2 rounded-full", index < filled ? "bg-violet-600" : "bg-ink/10")} />
      ))}
    </span>
  );
}
