"use client";

// The step before handing in: what is submitted, what is marked and what was
// never answered, each marked question one press away.

import * as React from "react";
import { ArrowRight, Flag } from "lucide-react";

import { InlineError } from "@/components/page-primitives";
import { Button } from "@/components/ui/button";
import type { PaperItem, PaperView } from "@/lib/assessment/paper";

const plural = (count: number, one: string, many: string) => `${count} ${count === 1 ? one : many}`;

/** "4, 7 to 12 and 15" */
export function numberRanges(numbers: number[]): string {
  const runs: [number, number][] = [];
  for (const number of numbers) {
    const last = runs.at(-1);
    if (last && last[1] === number - 1) last[1] = number;
    else runs.push([number, number]);
  }
  const words = runs.map(([from, to]) => (from === to ? `${from}` : to === from + 1 ? `${from}, ${to}` : `${from} to ${to}`));
  return words.length < 2 ? (words[0] ?? "") : `${words.slice(0, -1).join(", ")} and ${words.at(-1)}`;
}

export function PaperReview({
  paper,
  notice,
  disabled,
  busy,
  headingRef,
  onOpen,
  onBack,
  onSubmit,
}: {
  paper: PaperView;
  notice: string | null;
  disabled: boolean;
  busy: boolean;
  headingRef: React.Ref<HTMLHeadingElement>;
  onOpen: (id: string) => void;
  /** Null when only marked questions are left and there is none to go back to. */
  onBack: (() => void) | null;
  onSubmit: () => void;
}) {
  const label = (key: string) => paper.sections.find((section) => section.key === key)?.label ?? "";
  const marked = paper.items.filter((item) => item.status === "marked");
  // The later parts of a marked case are locked, and wait behind its first part.
  const waiting = (item: PaperItem) =>
    item.case_id === null
      ? 0
      : paper.items.filter((other) => other.case_id === item.case_id && other.status === "locked").length;
  const behindMarked = new Set(marked.map((item) => item.case_id).filter(Boolean));
  const unanswered = paper.items.filter(
    (item) =>
      item.status === "current" ||
      item.status === "unseen" ||
      (item.status === "locked" && !behindMarked.has(item.case_id))
  );
  const allDone = marked.length === 0 && unanswered.length === 0;

  return (
    <div className="max-w-3xl">
      <h2 ref={headingRef} tabIndex={-1} className="scroll-mt-40 text-heading outline-none">
        Review before you hand in
      </h2>
      <p className="mt-2 text-body">
        {allDone
          ? `You have submitted all ${paper.items.length} questions.`
          : `You have submitted ${paper.submitted_count} of ${paper.items.length} questions. You can still answer the rest while there is time.`}
      </p>

      {marked.length > 0 ? (
        <section className="mt-7" aria-labelledby="review-marked">
          <h3 id="review-marked" className="text-subheading">
            Marked for later
          </h3>
          <ul className="mt-2 divide-y divide-border border-y border-border">
            {marked.map((item) => {
              const more = waiting(item);
              return (
                <li key={item.id} className="flex items-center justify-between gap-x-4 py-2.5">
                  <span className="flex min-w-0 items-center gap-3 text-sm">
                    <Flag className="h-4 w-4 shrink-0 fill-warning" aria-hidden="true" />
                    <span>
                      <span className="font-medium">Question {item.number}</span>, {label(item.section).toLowerCase()}
                      {more > 0 ? `, with ${plural(more, "part", "parts")} after it` : ""}
                    </span>
                  </span>
                  <Button
                    type="button"
                    variant="ghost"
                    size="sm"
                    disabled={disabled}
                    aria-label={`Open question ${item.number}`}
                    onClick={() => onOpen(item.id)}
                  >
                    Open
                    <ArrowRight aria-hidden="true" />
                  </Button>
                </li>
              );
            })}
          </ul>
        </section>
      ) : null}

      {unanswered.length > 0 ? (
        <section className="mt-7" aria-labelledby="review-unanswered">
          <h3 id="review-unanswered" className="text-subheading">
            Not answered yet
          </h3>
          <p className="mt-2 text-sm">
            {unanswered.length === 1 ? "Question" : "Questions"}{" "}
            <span className="tabular-nums">{numberRanges(unanswered.map((item) => item.number))}</span>
          </p>
        </section>
      ) : null}

      <div className="mt-8 border-t border-border pt-5">
        <p className="text-sm">
          {allDone
            ? "Hand in your paper to finish."
            : "Handing in ends the assessment, even with time left. A question left blank earns nothing, and an answer you chose on a marked question still counts."}
        </p>
        <InlineError className="mt-4">{notice}</InlineError>
        <div className="mt-4 flex flex-wrap gap-3">
          <Button type="button" size="lg" disabled={disabled} onClick={onSubmit}>
            {busy ? "Handing in" : "Submit the paper"}
          </Button>
          {onBack ? (
            <Button type="button" size="lg" variant="outline" disabled={disabled} onClick={onBack}>
              Back to question {paper.question?.number}
            </Button>
          ) : null}
        </div>
      </div>
    </div>
  );
}
