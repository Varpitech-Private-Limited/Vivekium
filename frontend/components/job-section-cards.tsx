"use client";

import * as React from "react";
import { ChevronDown } from "lucide-react";

import { cn } from "@/lib/utils";

export type JobSection = "description" | "details" | "skills" | "posting";

/** Four flat cards in one row (two on a phone). One section opens at a time,
 *  under the row; a second click closes it. */
export function JobSectionCards({
  items,
  open,
  onToggle,
}: {
  items: { id: JobSection; title: string; status: string }[];
  open: JobSection | null;
  onToggle: (id: JobSection) => void;
}) {
  return (
    <div className="mb-6 grid grid-cols-2 gap-3 lg:grid-cols-4">
      {items.map((item) => {
        const active = open === item.id;
        return (
          <button
            key={item.id}
            type="button"
            aria-expanded={active}
            aria-controls={`job-section-${item.id}`}
            onClick={() => onToggle(item.id)}
            className={cn(
              "flex min-w-0 items-center justify-between gap-3 rounded-xl border p-4 text-left",
              "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
              active
                ? "border-violet-600 bg-violet-50"
                : "border-border bg-card hover:bg-secondary"
            )}
          >
            <span className="min-w-0">
              <span className="block text-sm font-semibold">{item.title}</span>
              <span className="block truncate text-xs">{item.status}</span>
            </span>
            <ChevronDown
              aria-hidden="true"
              className={cn("h-4 w-4 shrink-0", active && "rotate-180")}
            />
          </button>
        );
      })}
    </div>
  );
}

/** Hidden, never unmounted: unsaved edits and the skills draft poll survive. */
export function JobSectionPanel({
  id,
  open,
  children,
}: {
  id: JobSection;
  open: JobSection | null;
  children: React.ReactNode;
}) {
  return (
    <div id={`job-section-${id}`} hidden={open !== id}>
      {children}
    </div>
  );
}
