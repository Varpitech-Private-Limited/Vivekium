"use client";

// Provider Portal demo bookings. The visitors who booked a demo on the website,
// and whether the meeting happened. GET /provider/bookings lists them by view;
// PATCH /provider/bookings/{id}/outcome records Held or No-show. The server
// decides what may be marked, and its refusal is shown here word for word.

import * as React from "react";

import { apiGet, apiPatch } from "@/lib/api";
import { apiErrorMessage } from "@/lib/validation-errors";
import { PageHeader } from "@/components/app-shell";
import { BookingsView } from "@/components/bookings/bookings-view";
import {
  PAGE_SIZE,
  type Booking,
  type BookingOutcome,
  type BookingPage,
  type BookingView,
} from "@/components/bookings/booking";

export default function ProviderBookingsPage() {
  const [view, setView] = React.useState<BookingView>("upcoming");
  const [page, setPage] = React.useState(0);
  const [data, setData] = React.useState<BookingPage | null>(null);
  const [loading, setLoading] = React.useState(true);
  const [loadError, setLoadError] = React.useState<string | null>(null);
  const [actionError, setActionError] = React.useState<string | null>(null);
  const [markingId, setMarkingId] = React.useState<string | null>(null);
  // A slow answer for a view the user has already left must not overwrite the current one.
  const latest = React.useRef(0);

  const load = React.useCallback(async () => {
    const ticket = ++latest.current;
    setLoading(true);
    setLoadError(null);
    try {
      const result = await apiGet<BookingPage>(
        `/provider/bookings?view=${view}&limit=${PAGE_SIZE}&offset=${page * PAGE_SIZE}`
      );
      if (ticket === latest.current) setData(result);
    } catch (error) {
      if (ticket === latest.current) setLoadError(apiErrorMessage(error));
    } finally {
      if (ticket === latest.current) setLoading(false);
    }
  }, [view, page]);

  React.useEffect(() => {
    void load();
  }, [load]);

  const mark = async (booking: Booking, outcome: BookingOutcome) => {
    setMarkingId(booking.id);
    setActionError(null);
    try {
      const updated = await apiPatch<Booking>(
        `/provider/bookings/${encodeURIComponent(booking.id)}/outcome`,
        { outcome }
      );
      setData((current) =>
        current
          ? { ...current, items: current.items.map((item) => (item.id === updated.id ? updated : item)) }
          : current
      );
    } catch (error) {
      setActionError(apiErrorMessage(error));
    } finally {
      setMarkingId(null);
    }
  };

  return (
    <>
      <PageHeader
        title="Bookings"
        description="Demo meetings booked on the website, and whether they happened."
      />
      <BookingsView
        view={view}
        onView={(next) => {
          setView(next);
          setPage(0);
          setActionError(null);
        }}
        page={page}
        onPage={setPage}
        data={data}
        loading={loading}
        error={loadError}
        onRetry={() => void load()}
        actionError={actionError}
        markingId={markingId}
        onMark={(booking, outcome) => void mark(booking, outcome)}
      />
    </>
  );
}
