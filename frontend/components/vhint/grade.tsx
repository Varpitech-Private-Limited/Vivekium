// How a grade is drawn in the V-HINT Analysis: a word, a shape and a colour
// together, so none of them carries it alone. No number anywhere.
import * as React from "react";

import { cn } from "@/lib/utils";
import type { Grade, Proof } from "@/lib/vhint-report-v14";

type Axis = { label: string; grade: Grade };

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
 * The radar. Rings are the four words, the outer one Very High. An axis
 * with Not enough information has a hollow point at the centre. The same words are
 * its text alternative, and the grade rows beside it list them in view.
 */
export function RadarChart({ axes, name, className }: { axes: Axis[]; name: string; className?: string }) {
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
      {GRADE_WORDS.map((word, ring) => (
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
        points={path(axes.map((axis) => gradeReach(axis.grade) / 4))}
        className="fill-violet-600/20 stroke-violet-600"
        strokeWidth="2"
        strokeLinejoin="round"
      />
      {axes.map((axis, index) => {
        const [x, y] = point(index, gradeReach(axis.grade) / 4);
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
              className={gradeReach(axis.grade) ? "fill-violet-600 stroke-surface" : "fill-surface stroke-ink"}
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

/** The four graded words, best first. Not enough information has no place on the scale. */
export const GRADE_WORDS = ["Very High", "High", "Medium", "Low"] as const;

/** How far a bar or a chart reaches for a grade, out of four. Geometry only, never shown. */
export function gradeReach(grade: string): number {
  const index = (GRADE_WORDS as readonly string[]).indexOf(grade);
  return index < 0 ? 0 : GRADE_WORDS.length - index;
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
