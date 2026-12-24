import { type NextRequest, NextResponse } from "next/server";

import { addDays, istDay, MAX_DAYS_AHEAD } from "@/components/calendar/ist-days";
import { isPublicHoliday } from "@/components/site/demo/public-holidays";

/**
 * Free demo slots, read from Cal.com's public API. It runs on the server so
 * that the page's connect-src does not have to name Cal.com. Cal.com does not
 * know Indian public holidays, so their slots are dropped here.
 */
const EVENT = {
  eventTypeSlug: "30min",
  username: "manjunath-madugula-vivekium",
  timeZone: "Asia/Kolkata",
};
const TIMEOUT_MS = 8_000;
const CACHE_SECONDS = 60;

/** A real calendar day, so 2026-02-31 is refused. */
function isDay(value: string | null): value is string {
  if (!value || !/^\d{4}-\d{2}-\d{2}$/.test(value)) return false;
  const at = Date.parse(value);
  return !Number.isNaN(at) && new Date(at).toISOString().slice(0, 10) === value;
}

const refuse = (detail: string, status: number) =>
  NextResponse.json({ detail }, { status, headers: { "Cache-Control": "no-store" } });

export async function GET(request: NextRequest) {
  const start = request.nextUrl.searchParams.get("start");
  const end = request.nextUrl.searchParams.get("end");
  const today = istDay(Date.now());
  if (
    !isDay(start) ||
    !isDay(end) ||
    end < start ||
    end > addDays(start, 6) ||
    // One day of grace for a page left open over midnight.
    start < addDays(today, -1) ||
    start > addDays(today, MAX_DAYS_AHEAD)
  ) {
    return refuse("Ask for up to seven days, starting from today.", 400);
  }

  try {
    const response = await fetch(
      `https://api.cal.com/v2/slots?${new URLSearchParams({ ...EVENT, start, end })}`,
      {
        headers: { "cal-api-version": "2024-09-04" },
        signal: AbortSignal.timeout(TIMEOUT_MS),
        next: { revalidate: CACHE_SECONDS },
      },
    );
    if (!response.ok) throw new Error(`Cal.com answered ${response.status}`);
    const { data } = (await response.json()) as { data: Record<string, { start: string }[]> };
    const slots = Object.values(data)
      .flat()
      .map((slot) => slot.start);
    if (slots.some((slot) => Number.isNaN(Date.parse(slot)))) throw new Error("Cal.com sent an unreadable slot");
    const open = slots.filter((slot) => !isPublicHoliday(istDay(Date.parse(slot))));
    return NextResponse.json({ slots: open }, { headers: { "Cache-Control": `public, max-age=${CACHE_SECONDS}` } });
  } catch (error) {
    console.error("demo-slots: could not read Cal.com", error);
    return refuse("We could not load the free times.", 502);
  }
}
