// Sample demo bookings for the Provider Portal, and the two things the Provider
// can do with them. Plain functions over the draft, so a test needs no page.
// Nothing here imports `store.ts`: `createSeed()` calls `bookingsSeed`.
// No booking carries a link: the demo may not name another origin, so the list shows "No link".
import { PAGE_SIZE, type Booking, type BookingOutcome, type BookingPage, type BookingView } from "@/components/bookings/booking";

const HOUR = 3_600_000;
const DAY = 24 * HOUR;

/** Invented visitors. A stored booking is never "ended": that status is worked out when it is read. */
export function bookingsSeed(now: Date = new Date()): Booking[] {
  // Whole-hour slots a number of days from now, so the list reads sensibly on any day.
  const slot = (days: number, hour = 11): [string, string] => {
    const day = new Date(now.getTime() + days * DAY);
    // `hour` is India time, 5 hours 30 minutes ahead of UTC.
    const start = new Date(Date.UTC(day.getUTCFullYear(), day.getUTCMonth(), day.getUTCDate(), hour, 0) - 5.5 * HOUR);
    return [start.toISOString(), new Date(start.getTime() + HOUR / 2).toISOString()];
  };
  const make = (
    id: string,
    days: number,
    hour: number,
    status: Booking["status"],
    who: Partial<Booking>,
  ): Booking => {
    const [start_time, end_time] = slot(days, hour);
    return {
      id,
      name: null,
      email: null,
      company: null,
      consent: null,
      start_time,
      end_time,
      status,
      meeting_url: null,
      ...who,
    };
  };
  return [
    make("bk-1", 1, 15, "booked", { name: "Asha Sample", email: "asha.sample@northwind.example", company: "Northwind Logistics (sample)", consent: true }),
    make("bk-2", 2, 11, "rescheduled", { name: "Dev Sample", email: "dev.sample@bluefinch.example", company: "Bluefinch Health (sample)", consent: true }),
    make("bk-3", 4, 17, "booked", { name: "Ira Sample", email: "ira.sample@example.com", company: "Saffron Foods (sample)", consent: null }),
    make("bk-4", 6, 10, "booked", { email: "anonymous.sample@example.com", consent: false }),
    make("bk-5", -1, 12, "booked", { name: "Kabir Sample", email: "kabir.sample@example.com", company: "Harbour Freight (sample)", consent: true }),
    make("bk-6", -3, 16, "held", { name: "Neha Sample", email: "neha.sample@example.com", company: "Lotus Textiles (sample)", consent: true }),
    make("bk-7", -5, 14, "no_show", { name: "Rohan Sample", email: "rohan.sample@example.com", company: "Granite Works (sample)", consent: true }),
    make("bk-8", -8, 11, "booked", { name: "Tara Sample", email: "tara.sample@example.com", company: "Orchid Pharma (sample)", consent: true }),
    make("bk-9", 3, 12, "cancelled", { name: "Vik Sample", email: "vik.sample@example.com", company: "Marigold Retail (sample)", consent: true }),
    make("bk-10", -6, 10, "cancelled", { name: "Zoya Sample", email: "zoya.sample@example.com", company: "Cedar Logistics (sample)", consent: false }),
  ];
}

/** The status a reader sees: a booking whose end has gone by, and that nobody marked, is "ended". */
const shown = (booking: Booking, now: number): Booking =>
  (booking.status === "booked" || booking.status === "rescheduled") && new Date(booking.end_time).getTime() <= now
    ? { ...booking, status: "ended" }
    : booking;

/** One page of a view, as GET /provider/bookings returns it. */
export function listBookings(all: Booking[], view: BookingView, page: number, now: number = Date.now()): BookingPage {
  const ended = (booking: Booking) => new Date(booking.end_time).getTime() <= now;
  const rows = all
    .filter((booking) => (view === "cancelled" ? booking.status === "cancelled" : booking.status !== "cancelled" && ended(booking) === (view === "past")))
    .sort((a, b) => (view === "upcoming" ? a.start_time.localeCompare(b.start_time) : b.start_time.localeCompare(a.start_time)));
  return { items: rows.slice(page * PAGE_SIZE, (page + 1) * PAGE_SIZE).map((booking) => shown(booking, now)), total: rows.length };
}

/** Held or No-show, and either can be changed to the other. A refusal throws the sentence to show. */
export function markOutcome(draft: { bookings: Booking[] }, id: string, outcome: BookingOutcome, now: number = Date.now()): void {
  const booking = draft.bookings.find((item) => item.id === id);
  if (!booking) throw new Error("This booking was not found.");
  if (booking.status === "cancelled") throw new Error("A cancelled booking cannot be marked.");
  if (new Date(booking.start_time).getTime() > now) throw new Error("This meeting has not started yet.");
  booking.status = outcome;
}
