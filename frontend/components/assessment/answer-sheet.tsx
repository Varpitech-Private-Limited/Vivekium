"use client";

// The answer sheet: every question of the paper as one numbered mark, grouped
// by section, filled in as answers are handed in. The parts of a linked case
// are joined by a bar. Only the current question and the marked ones open;
// the rest say what they are and do nothing.

import * as React from "react";
import { Flag } from "lucide-react";

import { isOpenable, type PaperItem, type PaperItemStatus, type PaperView } from "@/lib/assessment/paper";
import { cn } from "@/lib/utils";

const STATUS_WORDS: Record<PaperItemStatus, string> = {
  current: "current question",
  unseen: "not seen yet",
  marked: "marked for later",
  submitted: "submitted",
  locked: "locked until the part before it is submitted",
};

const LOOK: Record<PaperItemStatus, string> = {
  submitted: "border-primary bg-primary text-primary-foreground",
  marked: "border-warning bg-warning/20",
  current: "border-2 border-primary",
  unseen: "border-input",
  locked: "border-dashed border-input bg-muted",
};

function Mark({
  item,
  shown,
  disabled,
  onOpen,
}: {
  item: PaperItem;
  shown: boolean;
  disabled: boolean;
  onOpen: (id: string) => void;
}) {
  const label = `Question ${item.number}, ${shown ? `on screen, ${STATUS_WORDS[item.status]}` : STATUS_WORDS[item.status]}`;
  const look = cn(
    "relative grid size-8 place-items-center rounded-full border text-xs font-medium tabular-nums min-[1400px]:size-7",
    LOOK[item.status],
    shown && "ring-2 ring-primary ring-offset-2 ring-offset-background"
  );
  const face = (
    <>
      {item.number}
      {item.status === "marked" ? (
        <Flag aria-hidden="true" className="absolute -right-1 -top-1 size-3 fill-warning text-ink" />
      ) : null}
    </>
  );
  if (isOpenable(item) && !shown) {
    return (
      <button
        type="button"
        disabled={disabled}
        aria-label={`Open ${label.toLowerCase()}`}
        onClick={() => onOpen(item.id)}
        className={cn(
          look,
          "transition-colors hover:bg-primary hover:text-primary-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 disabled:pointer-events-none disabled:opacity-60"
        )}
      >
        {face}
      </button>
    );
  }
  return (
    <span role="img" aria-label={label} aria-current={shown ? "step" : undefined} className={look}>
      {face}
    </span>
  );
}

export function AnswerSheet({
  paper,
  shownId,
  disabled,
  onOpen,
  className,
}: {
  paper: PaperView;
  shownId: string | null;
  disabled: boolean;
  onOpen: (id: string) => void;
  className?: string;
}) {
  return (
    <div className={cn("flex flex-wrap gap-x-7 gap-y-3", className)}>
      {paper.sections.map((section) => {
        const items = paper.items.filter((item) => item.section === section.key);
        const done = items.filter((item) => item.status === "submitted").length;
        return (
          <section key={section.key} aria-label={section.label}>
            <h3 className="font-sans text-xs font-medium">
              {section.label}
              <span className="ml-2 font-normal tabular-nums">
                {done} of {items.length}<span className="min-[1400px]:sr-only"> submitted</span>
              </span>
            </h3>
            <ol className="mt-1.5 flex flex-wrap gap-y-2">
              {items.map((item, index) => {
                const joined = item.case_id !== null && items[index + 1]?.case_id === item.case_id;
                return (
                  <li key={item.id} className="flex items-center">
                    <Mark item={item} shown={item.id === shownId} disabled={disabled} onOpen={onOpen} />
                    {index < items.length - 1 ? (
                      <span aria-hidden="true" className={cn("w-2 min-[1400px]:w-1.5", joined && "h-0.5 bg-primary")} />
                    ) : null}
                  </li>
                );
              })}
            </ol>
          </section>
        );
      })}
    </div>
  );
}

/** What each mark means, in the marks' own shapes. */
export function AnswerSheetKey() {
  const rows: [PaperItemStatus, string][] = [
    ["submitted", "Submitted"],
    ["marked", "Marked for later"],
    ["current", "Current"],
    ["unseen", "Not seen yet"],
    ["locked", "Locked: submit the part before it first"],
  ];
  return (
    <ul className="space-y-2 text-sm">
      {rows.map(([status, words]) => (
        <li key={status} className="flex items-center gap-3">
          <span aria-hidden="true" className={cn("size-5 shrink-0 rounded-full border", LOOK[status])} />
          {words}
        </li>
      ))}
      <li className="flex items-center gap-3">
        <span aria-hidden="true" className="flex w-5 shrink-0 items-center justify-center">
          <span className="h-0.5 w-5 bg-primary" />
        </span>
        Joined marks are parts of one case
      </li>
    </ul>
  );
}
