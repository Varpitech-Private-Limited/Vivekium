"use client";

import * as React from "react";
import { ChevronLeft, ChevronRight } from "lucide-react";

import { Skeleton } from "@/components/ui/skeleton";
import { cn } from "@/lib/utils";

import { addDays, formatDay, istDay, istTime, MAX_DAYS_AHEAD, weekStartOf } from "./ist-days";

const FOCUS =
  "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 focus-visible:ring-offset-surface";
const NAV = cn(
  "flex h-9 w-9 items-center justify-center rounded-full border border-border text-ink hover:bg-secondary disabled:pointer-events-none disabled:opacity-40",
  FOCUS,
);
const SOLID = "bg-primary text-primary-foreground";
const ENTER = "animate-in fade-in slide-in-from-bottom-1 duration-200 motion-reduce:animate-none";

export interface BookingSlotCalendarProps {
  /** Free starts in the shown week, as ISO instants. */
  slots: string[];
  /** Monday of the shown week, YYYY-MM-DD in India. */
  weekStart: string;
  /** The current instant. A slot that has already started cannot be picked. */
  now: number;
  durationMinutes: number;
  loading?: boolean;
  /** The slot picked last, shown selected. */
  selected?: string | null;
  onWeekChange: (weekStart: string) => void;
  onBook: (date: string, slot: string) => void;
}

/** One week of free slots. Days and times are India's, not the browser's. */
export const BookingSlotCalendar = React.forwardRef<HTMLDivElement, BookingSlotCalendarProps>(
  function BookingSlotCalendar(
    { slots, weekStart, now, durationMinutes, loading = false, selected = null, onWeekChange, onBook },
    ref,
  ) {
    const [picked, setPicked] = React.useState(() => (selected ? istDay(Date.parse(selected)) : null));
    const titleId = React.useId();

    const isFree = (slot: string) => Date.parse(slot) > now;
    const slotsOn = (day: string) => (loading ? [] : slots.filter((slot) => istDay(Date.parse(slot)) === day));
    const today = istDay(now);
    const days = Array.from({ length: 7 }, (_, i) => addDays(weekStart, i));
    const openDays = days.filter((day) => slotsOn(day).some(isFree));
    const day = picked && openDays.includes(picked) ? picked : openDays[0];

    return (
      <div
        ref={ref}
        tabIndex={-1}
        role="group"
        aria-labelledby={titleId}
        aria-busy={loading}
        className="w-full max-w-80 rounded-xl border border-border bg-surface p-4 text-ink shadow-card focus:outline-none"
      >
        <div className="flex items-center gap-3">
          <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg border border-border bg-canvas">
            <GoogleCalendarIcon />
          </span>
          <div>
            <h2 id={titleId} className="font-sans text-subheading">
              Book a slot
            </h2>
            <p className="text-body-sm">{durationMinutes} min · Google Meet video call</p>
          </div>
        </div>

        <div className="mt-4 flex items-center justify-between border-t border-border pt-4">
          <p aria-live="polite" className="text-label">
            {formatDay(day ?? weekStart, { month: "long", year: "numeric" })}
          </p>
          <div className="flex gap-2">
            <button
              type="button"
              aria-label="Previous week"
              disabled={weekStart <= weekStartOf(today)}
              onClick={() => onWeekChange(addDays(weekStart, -7))}
              className={NAV}
            >
              <ChevronLeft className="h-4 w-4" aria-hidden />
            </button>
            <button
              type="button"
              aria-label="Next week"
              disabled={addDays(weekStart, 7) > addDays(today, MAX_DAYS_AHEAD)}
              onClick={() => onWeekChange(addDays(weekStart, 7))}
              className={NAV}
            >
              <ChevronRight className="h-4 w-4" aria-hidden />
            </button>
          </div>
        </div>

        <div key={`week-${weekStart}`} className={cn("mt-3 grid grid-cols-7", ENTER)}>
          {days.map((d) => (
            <div key={d} className="flex flex-col items-center gap-1">
              <span aria-hidden className="text-meta">
                {formatDay(d, { weekday: "narrow" })}
              </span>
              <button
                type="button"
                disabled={!openDays.includes(d)}
                aria-pressed={d === day}
                aria-current={d === today ? "date" : undefined}
                aria-label={`${formatDay(d, { weekday: "long", day: "numeric", month: "long" })}${
                  loading || openDays.includes(d) ? "" : ", no free times"
                }`}
                onClick={() => setPicked(d)}
                className={cn(
                  "flex h-9 w-9 items-center justify-center rounded-full text-label tabular-nums transition-colors disabled:opacity-40",
                  FOCUS,
                  d === day ? SOLID : d === today ? "bg-secondary" : "enabled:hover:bg-secondary",
                )}
              >
                {Number(d.slice(8))}
              </button>
            </div>
          ))}
        </div>

        {loading ? (
          <div className="mt-4" role="status">
            <span className="sr-only">Loading free times</span>
            <SlotSkeletons />
          </div>
        ) : day ? (
          <div key={`day-${day}`} className={cn("mt-4", ENTER)}>
            <p className="text-label">
              {formatDay(day, { weekday: "long", day: "numeric", month: "short" })}, times in IST
            </p>
            <div className="mt-3 grid grid-cols-2 gap-2">
              {slotsOn(day).map((slot) => (
                <button
                  key={slot}
                  type="button"
                  disabled={!isFree(slot)}
                  aria-pressed={slot === selected}
                  aria-label={`${istTime(slot)} IST`}
                  onClick={() => onBook(day, slot)}
                  className={cn(
                    "h-9 rounded-lg border border-field text-label tabular-nums transition-colors disabled:line-through disabled:opacity-40",
                    FOCUS,
                    slot === selected ? SOLID : "enabled:hover:border-field-hover enabled:hover:bg-secondary",
                  )}
                >
                  {istTime(slot)}
                </button>
              ))}
            </div>
          </div>
        ) : (
          <p role="status" className="mt-4 text-body-sm">
            No free times this week. Try another week.
          </p>
        )}
      </div>
    );
  },
);

function SlotSkeletons() {
  return (
    <>
      <Skeleton className="h-5 w-40" />
      <div className="mt-3 grid grid-cols-2 gap-2">
        {Array.from({ length: 8 }, (_, i) => (
          <Skeleton key={i} className="h-9 rounded-lg" />
        ))}
      </div>
    </>
  );
}

/** The card's shape before the browser has told us what today is. */
export function BookingSlotCalendarSkeleton() {
  return (
    <div
      role="status"
      className="w-full max-w-80 rounded-xl border border-border bg-surface p-4 shadow-card"
    >
      <span className="sr-only">Loading free times</span>
      <Skeleton className="h-10 w-full" />
      <Skeleton className="mb-4 mt-8 h-9 w-full" />
      <Skeleton className="mb-4 h-14 w-full" />
      <SlotSkeletons />
    </div>
  );
}

/** Google Calendar's product icon, in Google's own colours. */
function GoogleCalendarIcon() {
  return (
    <svg viewBox="0 0 24 24" className="h-6 w-6" aria-hidden>
      <path fill="#fff" d="M6 6h12v12H6z" />
      <path fill="#1a73e8" d="M6 2h12v4H6v12H2V6a4 4 0 0 1 4-4z" />
      <path fill="#1967d2" d="M18 2a4 4 0 0 1 4 4h-4z" />
      <path fill="#fbbc04" d="M18 6h4v12h-4z" />
      <path fill="#34a853" d="M6 18h12v4H6z" />
      <path fill="#188038" d="M2 18h4v4a4 4 0 0 1-4-4z" />
      <path fill="#ea4335" d="M18 18h4l-4 4z" />
      <path
        fill="none"
        stroke="#1a73e8"
        strokeWidth="1.4"
        d="M8.4 10c.3-.9 1-1.3 1.8-1.3 1 0 1.8.6 1.8 1.6S11.2 12 10.2 12c1.1 0 2 .6 2 1.7s-.9 1.7-2 1.7c-.9 0-1.7-.5-2-1.4M13.8 10l1.7-1.2v6.7"
      />
    </svg>
  );
}
