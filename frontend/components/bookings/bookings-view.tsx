"use client";

// The Provider Portal's demo bookings list. Pure display: the real page feeds it
// from the API and the demo simulation feeds it from the browser, so it imports
// no network module. Under `md` the table becomes stacked records, and every
// field stays on them.

import * as React from "react";

import {
  EmptyState,
  ErrorState,
  InlineError,
  LoadingRows,
  RowCard,
  Section,
} from "@/components/page-primitives";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import {
  PAGE_SIZE,
  STATUS_LABEL,
  VIEWS,
  canMarkOutcome,
  consentText,
  formatIstRange,
  safeMeetingUrl,
  type Booking,
  type BookingOutcome,
  type BookingPage,
  type BookingStatus,
  type BookingView,
} from "./booking";

const NOT_GIVEN = "Not provided";

const STATUS_BADGE: Record<BookingStatus, React.ComponentProps<typeof Badge>["variant"]> = {
  booked: "brand",
  rescheduled: "brand",
  cancelled: "outline",
  ended: "muted",
  held: "default",
  no_show: "destructive",
};

const EMPTY: Record<BookingView, string> = {
  upcoming: "No upcoming bookings.",
  past: "No past bookings.",
  cancelled: "No cancelled bookings.",
};

const who = (booking: Booking) => booking.company ?? booking.name ?? "this booking";

function Contact({ booking }: { booking: Booking }) {
  return (
    <div className="min-w-0 space-y-0.5 break-words">
      <p className="font-medium">{booking.name ?? NOT_GIVEN}</p>
      <p className="break-all">{booking.email ?? NOT_GIVEN}</p>
      <p>{consentText(booking.consent)}</p>
      {booking.message ? <p className="whitespace-pre-wrap">Message: {booking.message}</p> : null}
    </div>
  );
}

function MeetingLink({ booking }: { booking: Booking }) {
  const href = safeMeetingUrl(booking.meeting_url);
  if (!href) return <span>No link</span>;
  return (
    <a
      href={href}
      target="_blank"
      rel="noopener noreferrer"
      className="font-medium text-violet-700 underline underline-offset-2"
    >
      Open meeting<span className="sr-only"> for {who(booking)} (opens in a new tab)</span>
    </a>
  );
}

function Actions({
  booking,
  now,
  busy,
  onMark,
}: {
  booking: Booking;
  now: number;
  busy: boolean;
  onMark: (booking: Booking, outcome: BookingOutcome) => void;
}) {
  if (!canMarkOutcome(booking, now)) return <span>None yet</span>;
  const button = (outcome: BookingOutcome, label: string) => (
    <Button
      type="button"
      size="sm"
      variant="outline"
      // Either answer can be corrected to the other, so only the current one is spent.
      disabled={busy || booking.status === outcome}
      aria-label={`${label} for ${who(booking)}`}
      onClick={() => onMark(booking, outcome)}
    >
      {label}
    </Button>
  );
  return (
    <div className="flex flex-wrap gap-2">
      {button("held", "Mark held")}
      {button("no_show", "Mark no-show")}
    </div>
  );
}

export interface BookingsViewProps {
  view: BookingView;
  onView: (view: BookingView) => void;
  page: number;
  onPage: (page: number) => void;
  data: BookingPage | null;
  loading: boolean;
  /** Why the list could not be read. */
  error: string | null;
  onRetry: () => void;
  /** The server's sentence when an outcome was refused. */
  actionError: string | null;
  markingId: string | null;
  onMark: (booking: Booking, outcome: BookingOutcome) => void;
  /** Epoch ms; the clock the buttons are judged by. Tests set it. */
  now?: number;
}

export function BookingsView({
  view,
  onView,
  page,
  onPage,
  data,
  loading,
  error,
  onRetry,
  actionError,
  markingId,
  onMark,
  now = Date.now(),
}: BookingsViewProps) {
  const items = data?.items ?? [];
  const total = data?.total ?? 0;
  const first = page * PAGE_SIZE;
  const last = Math.min(first + items.length, total);

  const actions = (booking: Booking) => (
    <Actions booking={booking} now={now} busy={markingId === booking.id} onMark={onMark} />
  );

  return (
    <div className="space-y-6">
      <div role="group" aria-label="Show bookings" className="flex flex-wrap gap-2">
        {VIEWS.map((item) => (
          <Button
            key={item.value}
            type="button"
            size="sm"
            variant={item.value === view ? "default" : "outline"}
            aria-pressed={item.value === view}
            onClick={() => onView(item.value)}
          >
            {item.label}
          </Button>
        ))}
      </div>

      <InlineError>{actionError}</InlineError>

      {loading ? (
        <LoadingRows rows={6} label="Loading bookings" />
      ) : error ? (
        <ErrorState
          title="Could not load bookings"
          description={error}
          action={
            <Button variant="outline" onClick={onRetry}>
              Retry
            </Button>
          }
        />
      ) : items.length === 0 ? (
        <EmptyState
          title={EMPTY[view]}
          description="Demo bookings made on the website appear here."
        />
      ) : (
        <Section
          title={VIEWS.find((item) => item.value === view)?.label}
          description="Times are shown in India Standard Time (IST)."
        >
          <div className="hidden md:block">
            <Table label="Bookings">
              <TableHeader>
                <TableRow>
                  <TableHead>Company</TableHead>
                  <TableHead>Contact</TableHead>
                  <TableHead>Date and time</TableHead>
                  <TableHead>Status</TableHead>
                  <TableHead>Meeting link</TableHead>
                  <TableHead>Actions</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {items.map((booking) => (
                  <TableRow key={booking.id}>
                    <TableCell className="font-medium">{booking.company ?? NOT_GIVEN}</TableCell>
                    <TableCell><Contact booking={booking} /></TableCell>
                    <TableCell>{formatIstRange(booking.start_time, booking.end_time)}</TableCell>
                    <TableCell><Badge variant={STATUS_BADGE[booking.status]}>{STATUS_LABEL[booking.status]}</Badge></TableCell>
                    <TableCell><MeetingLink booking={booking} /></TableCell>
                    <TableCell>{actions(booking)}</TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </div>

          <ul className="space-y-3 md:hidden" aria-label="Bookings">
            {items.map((booking) => (
              <li key={booking.id}>
                <RowCard
                  title={<span className="block whitespace-normal break-words">{booking.company ?? NOT_GIVEN}</span>}
                  meta={<Badge variant={STATUS_BADGE[booking.status]}>{STATUS_LABEL[booking.status]}</Badge>}
                >
                  <dl className="space-y-2 text-sm">
                    {[
                      ["Contact", <Contact key="c" booking={booking} />],
                      ["Date and time", formatIstRange(booking.start_time, booking.end_time)],
                      ["Meeting link", <MeetingLink key="l" booking={booking} />],
                      ["Actions", actions(booking)],
                    ].map(([label, value]) => (
                      <div key={String(label)} className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1">
                        <dt>{label}</dt>
                        <dd className="min-w-0 break-words font-medium">{value}</dd>
                      </div>
                    ))}
                  </dl>
                </RowCard>
              </li>
            ))}
          </ul>

          <nav aria-label="Pages" className="mt-4 flex flex-wrap items-center justify-between gap-3 text-sm">
            <p>
              Showing {first + 1} to {last} of {total}
            </p>
            <div className="flex gap-2">
              <Button type="button" size="sm" variant="outline" disabled={page === 0} onClick={() => onPage(page - 1)}>
                Previous
              </Button>
              <Button type="button" size="sm" variant="outline" disabled={last >= total} onClick={() => onPage(page + 1)}>
                Next
              </Button>
            </div>
          </nav>
        </Section>
      )}
    </div>
  );
}
