// What the Provider Portal shows of a demo booking. Pure helpers, no network:
// the demo simulation imports this file too.

export type BookingView = "upcoming" | "past" | "cancelled";
export type BookingOutcome = "held" | "no_show";
export type BookingStatus = "booked" | "rescheduled" | "cancelled" | "ended" | "held" | "no_show";

/** One demo booking as GET /provider/bookings returns it. Only id, start_time, end_time and status are always present. */
export interface Booking {
  id: string;
  name: string | null;
  email: string | null;
  company: string | null;
  /** true, false, or null when the visitor never answered. */
  consent: boolean | null;
  /** The visitor's optional message from the demo form; untrusted text. */
  message?: string | null;
  start_time: string;
  end_time: string;
  status: BookingStatus;
  meeting_url: string | null;
}

export interface BookingPage {
  items: Booking[];
  total: number;
}

export const PAGE_SIZE = 20;

export const VIEWS: Array<{ value: BookingView; label: string }> = [
  { value: "upcoming", label: "Upcoming" },
  { value: "past", label: "Past" },
  { value: "cancelled", label: "Cancelled" },
];

// "Meeting time passed" only says the scheduled end went by. It is never
// "Held": only the Provider says a meeting happened.
export const STATUS_LABEL: Record<BookingStatus, string> = {
  booked: "Booked",
  rescheduled: "Rescheduled",
  cancelled: "Cancelled",
  ended: "Meeting time passed",
  held: "Held",
  no_show: "No-show",
};

const IST = "Asia/Kolkata";

function parts(date: Date, options: Intl.DateTimeFormatOptions) {
  const out: Record<string, string> = {};
  for (const part of new Intl.DateTimeFormat("en-IN", { timeZone: IST, ...options }).formatToParts(date)) {
    out[part.type] = part.value;
  }
  return out;
}

const clock = (date: Date) => {
  const p = parts(date, { hour: "numeric", minute: "2-digit", hour12: true });
  return `${p.hour}:${p.minute} ${(p.dayPeriod ?? "").toLowerCase()}`;
};
const calendarDay = (date: Date) => {
  const p = parts(date, { day: "numeric", month: "short", year: "numeric" });
  return `${p.day} ${p.month} ${p.year}`;
};

/** "21 Dec 2026, 3:30 pm to 4:00 pm IST", always in India time whatever the viewer's clock says. */
export function formatIstRange(startIso: string, endIso: string): string {
  const start = new Date(startIso);
  const end = new Date(endIso);
  if (Number.isNaN(start.getTime())) return startIso;
  const from = `${calendarDay(start)}, ${clock(start)}`;
  if (Number.isNaN(end.getTime())) return `${from} IST`;
  const to = calendarDay(end) === calendarDay(start) ? clock(end) : `${calendarDay(end)}, ${clock(end)}`;
  return `${from} to ${to} IST`;
}

/** The link only when it is an https address: a stored value is never trusted to be a safe URL. */
export function safeMeetingUrl(raw: string | null): string | null {
  if (!raw) return null;
  try {
    const url = new URL(raw);
    return url.protocol === "https:" ? url.href : null;
  } catch {
    return null;
  }
}

/** Held and No-show are offered once the meeting has started, unless it was cancelled. */
export function canMarkOutcome(booking: Booking, now: number): boolean {
  const start = new Date(booking.start_time).getTime();
  return booking.status !== "cancelled" && !Number.isNaN(start) && start <= now;
}

export const consentText = (consent: boolean | null) =>
  consent === true ? "Consent given" : consent === false ? "Consent not given" : "Consent not answered";
