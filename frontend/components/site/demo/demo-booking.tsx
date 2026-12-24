"use client";

import { forwardRef, useEffect, useRef, useState } from "react";

import { BookingSlotCalendar, BookingSlotCalendarSkeleton } from "@/components/calendar/booking-slot-calendar";
import { addDays, formatDay, istDay, istTime, weekStartOf } from "@/components/calendar/ist-days";
import { Button } from "@/components/ui/button";

import { DemoEmbed, type DemoDetails } from "./demo-embed";

/** The demo is a 30-minute call (owner brief 2026-12-24); Cal.com's event must match. */
export const DURATION_MINUTES = 30;

interface Week {
  weekStart: string;
  /** When the slots were read. */
  now: number;
  /** null while they load. */
  slots: string[] | null;
}

async function readSlots(weekStart: string, today: string, signal: AbortSignal): Promise<string[]> {
  const query = new URLSearchParams({
    start: weekStart < today ? today : weekStart,
    end: addDays(weekStart, 6),
  });
  const response = await fetch(`/demo/slots?${query}`, { signal });
  if (!response.ok) throw new Error(`The slots request answered ${response.status}`);
  return ((await response.json()) as { slots: string[] }).slots;
}

/**
 * Pick a free time, then confirm it on Cal.com's own form, prefilled with the
 * visitor's details. When the free times cannot be read, Cal.com's whole
 * calendar is shown instead. The ref lands on whatever is shown first.
 */
export const DemoBooking = forwardRef<HTMLDivElement, { details: DemoDetails | null }>(function DemoBooking(
  { details },
  ref,
) {
  const [week, setWeek] = useState<Week | null>(null);
  const [noSlots, setNoSlots] = useState(false);
  const [slot, setSlot] = useState<string | null>(null);
  const [confirming, setConfirming] = useState(false);
  const request = useRef<AbortController | null>(null);
  const calendar = useRef<HTMLDivElement>(null);
  const chosen = useRef<HTMLParagraphElement>(null);
  const moved = useRef(false);

  async function openWeek(weekStart: string, opening = false) {
    request.current?.abort();
    const controller = new AbortController();
    request.current = controller;
    const now = Date.now();
    const today = istDay(now);
    setWeek({ weekStart, now, slots: null });
    try {
      let shown = weekStart;
      let slots = await readSlots(shown, today, controller.signal);
      // Late in a week everything may be gone, so the page opens on the next one.
      if (opening && slots.length === 0) {
        shown = addDays(weekStart, 7);
        slots = await readSlots(shown, today, controller.signal);
        if (slots.length === 0) setNoSlots(true);
      }
      if (!controller.signal.aborted) setWeek({ weekStart: shown, now, slots });
    } catch (error) {
      if (controller.signal.aborted) return;
      console.error("demo-booking: could not read the free times", error);
      setNoSlots(true);
    }
  }

  useEffect(() => {
    void openWeek(weekStartOf(istDay(Date.now())), true);
    return () => request.current?.abort();
  }, []);

  // The control that was pressed is gone, so focus goes to what replaced it.
  useEffect(() => {
    if (moved.current) (confirming ? chosen : calendar).current?.focus();
  }, [confirming]);

  function show(next: boolean) {
    moved.current = true;
    setConfirming(next);
  }

  return (
    <div ref={ref} tabIndex={-1} className="space-y-5 focus:outline-none">
      {noSlots ? (
        <DemoEmbed slot={null} details={details} />
      ) : confirming && slot ? (
        <>
          <div className="flex flex-wrap items-center justify-between gap-3">
            <p ref={chosen} tabIndex={-1} className="text-base text-ink focus:outline-none">
              Your time:{" "}
              <strong className="font-medium">
                {formatDay(istDay(Date.parse(slot)), { weekday: "long", day: "numeric", month: "long" })},{" "}
                {istTime(slot)} IST
              </strong>
            </p>
            <Button type="button" variant="outline" size="lg" onClick={() => show(false)}>
              Choose another time
            </Button>
          </div>
          <DemoEmbed key={slot} slot={slot} details={details} />
        </>
      ) : week ? (
        <BookingSlotCalendar
          ref={calendar}
          slots={week.slots ?? []}
          loading={week.slots === null}
          weekStart={week.weekStart}
          now={week.now}
          durationMinutes={DURATION_MINUTES}
          selected={slot}
          onWeekChange={(next) => void openWeek(next)}
          onBook={(_, next) => {
            setSlot(next);
            show(true);
          }}
        />
      ) : (
        <BookingSlotCalendarSkeleton />
      )}
    </div>
  );
});
