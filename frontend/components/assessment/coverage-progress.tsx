// The candidate's progress, one line per part, as "Must-have needs: 3 of 5
// covered" (Final Build Document section 5). The server sends the label and
// the two counts; no topic is ever named, and nothing here says how answers
// are graded.

import * as React from "react";

import type { CoverageProgress } from "@/lib/assessment/contracts";

export function progressLine({ label, covered, total }: CoverageProgress): string {
  return `${label}: ${covered} of ${total} covered`;
}

export function CoverageProgressList({ parts }: { parts: CoverageProgress[] }) {
  if (parts.length === 0) return null;
  return (
    <ul className="flex flex-wrap gap-x-5 gap-y-1 text-sm" aria-label="Your progress" data-testid="coverage-progress">
      {parts.map((part) => (
        <li key={part.label}>{progressLine(part)}</li>
      ))}
    </ul>
  );
}
