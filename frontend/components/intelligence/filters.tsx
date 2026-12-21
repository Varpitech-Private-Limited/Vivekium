"use client";

// The one filter row. Every value lives in the address, so a filtered view can
// be shared and Back undoes a change.

import * as React from "react";
import { SlidersHorizontal } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { FILTERS, type FilterChoices } from "@/lib/intelligence";
import { cn } from "@/lib/utils";
import { SelectField } from "./schema-fields";

const ALL = "all";
const CUSTOM = "custom";
const PRESETS = [30, 90, 180, 365];

const iso = (date: Date) =>
  [date.getFullYear(), date.getMonth() + 1, date.getDate()].map((part) => String(part).padStart(2, "0")).join("-");

/** The first day of a period of `days` days that ends today. */
export function sinceDay(days: number, today = new Date()): string {
  return iso(new Date(today.getFullYear(), today.getMonth(), today.getDate() - days + 1));
}

/** A date the server can be asked for. While a year is typed the browser reports
 *  0002, 0020 and 0202 as whole dates; none of them is meant. */
const PLAUSIBLE_DATE = /^(19|20)\d\d-\d\d-\d\d$/;

/** A date box that holds what is typed until it is a date somebody means.
 *  Emptying it counts when the person leaves it. */
function DateField({ id, applied, onCommit }: { id: string; applied: string; onCommit: (value: string) => void }) {
  const [draft, setDraft] = React.useState(applied);
  React.useEffect(() => setDraft(applied), [applied]);
  return (
    <Input
      id={id}
      type="date"
      value={draft}
      onChange={(event) => {
        const value = event.target.value;
        setDraft(value);
        if (PLAUSIBLE_DATE.test(value) && value !== applied) onCommit(value);
      }}
      onBlur={() => {
        if (draft === "" && applied) onCommit("");
        else if (draft !== applied && !PLAUSIBLE_DATE.test(draft)) setDraft(applied);
      }}
    />
  );
}

export function IntelligenceFilters({
  params,
  choices,
  choicesFailed,
  onChange,
}: {
  params: URLSearchParams;
  choices: FilterChoices | null;
  choicesFailed: boolean;
  onChange: (changes: Record<string, string | null>) => void;
}) {
  const [open, setOpen] = React.useState(false);
  const since = params.get("since") ?? "";
  const until = params.get("until") ?? "";
  const preset = !until && PRESETS.find((days) => sinceDay(days) === since);
  const [custom, setCustom] = React.useState(false);
  const period = custom || (since || until ? !preset : false) ? CUSTOM : preset ? String(preset) : ALL;
  const applied = FILTERS.filter((filter) => params.get(filter.key)).length + (since || until ? 1 : 0);
  // From must not pass To: the later choice wins and the other end moves with it.
  const setDate = (key: "since" | "until", value: string) => {
    const other = key === "since" ? until : since;
    const crossed = Boolean(value && other) && (key === "since" ? value > other : value < other);
    onChange({ [key]: value || null, ...(crossed ? { [key === "since" ? "until" : "since"]: value } : {}) });
  };

  return (
    <section aria-label="Filters" className="mb-6 border-b border-border pb-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <Button
          type="button"
          variant="outline"
          className="gap-2 md:hidden"
          aria-expanded={open}
          aria-controls="intelligence-filters"
          onClick={() => setOpen((value) => !value)}
        >
          <SlidersHorizontal className="h-4 w-4" aria-hidden="true" />
          {applied ? `Filters, ${applied} applied` : "Filters"}
        </Button>
      </div>
      <div id="intelligence-filters" className={cn("grid gap-3 sm:grid-cols-2 md:grid md:grid-cols-4", open ? "mt-4 grid md:mt-0" : "hidden")}>
        <div className="space-y-1.5">
          <Label htmlFor="filter-period">Reporting period</Label>
          <SelectField
            id="filter-period"
            label="Reporting period"
            value={period}
            options={[
              { value: ALL, label: "All dates" },
              ...PRESETS.map((days) => ({ value: String(days), label: days === 365 ? "Last 12 months" : `Last ${days} days` })),
              { value: CUSTOM, label: "Custom dates" },
            ]}
            onChange={(value) => {
              setCustom(value === CUSTOM);
              if (value !== CUSTOM) onChange({ since: value === ALL ? null : sinceDay(Number(value)), until: null });
            }}
          />
        </div>
        {period === CUSTOM ? (
          <>
            <div className="space-y-1.5">
              <Label htmlFor="filter-since">From</Label>
              <DateField id="filter-since" applied={since} onCommit={(value) => setDate("since", value)} />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="filter-until">To</Label>
              <DateField id="filter-until" applied={until} onCommit={(value) => setDate("until", value)} />
            </div>
          </>
        ) : null}
        {FILTERS.map((filter) => {
          const value = params.get(filter.key);
          const options = choices?.[filter.choices] ?? [];
          // A shared link may name a choice this list lacks; it is still applied, so it is still shown.
          const known = !value || options.some((option) => option.value === value);
          return (
            <div key={filter.key} className="space-y-1.5">
              <Label htmlFor={`filter-${filter.key}`}>{filter.label}</Label>
              <SelectField
                id={`filter-${filter.key}`}
                label={filter.label}
                value={value ?? ALL}
                options={[
                  { value: ALL, label: "All" },
                  ...options,
                  ...(known || !value ? [] : [{ value, label: choices ? "Not in your list" : "Loading" }]),
                ]}
                onChange={(next) => onChange({ [filter.key]: next === ALL ? null : next })}
              />
            </div>
          );
        })}
        {applied ? (
          <div className="flex items-end">
            <Button
              type="button"
              variant="outline"
              onClick={() => {
                setCustom(false);
                onChange(Object.fromEntries(["since", "until", ...FILTERS.map((filter) => filter.key)].map((key) => [key, null])));
              }}
            >
              Clear filters
            </Button>
          </div>
        ) : null}
      </div>
      {choicesFailed ? <p role="alert" className="mt-3 text-sm">The filter choices could not be loaded. The period still works; reload the page for the rest.</p> : null}
    </section>
  );
}
