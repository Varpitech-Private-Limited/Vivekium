"use client";

import * as React from "react";

import { BookingsView } from "@/components/bookings/bookings-view";
import type { Booking, BookingOutcome, BookingView } from "@/components/bookings/booking";
import { listBookings, markOutcome } from "@/lib/demo-sim/bookings";
import { act, useDemo } from "@/lib/demo-sim/store";
import { DemoPage } from "../../_components/demo-shell";

export default function ProviderBookingsPage() {
  const { bookings } = useDemo();
  const [view, setView] = React.useState<BookingView>("upcoming");
  const [page, setPage] = React.useState(0);
  const [markingId, setMarkingId] = React.useState<string | null>(null);
  const [actionError, setActionError] = React.useState<string | null>(null);

  const mark = async (booking: Booking, outcome: BookingOutcome) => {
    setMarkingId(booking.id);
    setActionError(null);
    try {
      await act((draft) => markOutcome(draft, booking.id, outcome));
    } catch (error) {
      setActionError(error instanceof Error ? error.message : "That was not done.");
    } finally {
      setMarkingId(null);
    }
  };

  return (
    <DemoPage title="Bookings" description="Sample demo meetings booked on the website, and whether they happened. Every name is invented.">
      <BookingsView
        view={view}
        onView={(next) => {
          setView(next);
          setPage(0);
          setActionError(null);
        }}
        page={page}
        onPage={setPage}
        data={listBookings(bookings, view, page)}
        loading={false}
        error={null}
        onRetry={() => undefined}
        actionError={actionError}
        markingId={markingId}
        onMark={(booking, outcome) => void mark(booking, outcome)}
      />
    </DemoPage>
  );
}
