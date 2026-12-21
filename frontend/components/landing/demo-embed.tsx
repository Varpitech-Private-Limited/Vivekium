"use client";

import { useEffect, useState } from "react";

import { istDay } from "@/components/calendar/ist-days";
import { Skeleton } from "@/components/ui/skeleton";
import { useTheme } from "@/lib/theme-provider";
import { cn } from "@/lib/utils";

export const CAL_URL = "https://cal.com/manjunath-madugula-vivekium/product-demo";
/** Cal.com can take 9 seconds on a cold load. A late page still clears the message. */
const FRAME_TIMEOUT_MS = 25_000;

function frameUrl(slot: string | null, theme: "light" | "dark") {
  const query = new URLSearchParams({ layout: "month_view", theme, "cal.tz": "Asia/Kolkata" });
  if (slot) {
    const day = istDay(Date.parse(slot));
    query.set("month", day.slice(0, 7));
    query.set("date", day);
    query.set("slot", slot);
  }
  return `${CAL_URL}?${query}`;
}

/**
 * Cal.com's own booking page in a plain iframe, so none of Cal.com's licensed
 * code is in our bundle (W-72). With a slot it opens on the details form for
 * that time; without one it opens on Cal.com's calendar. Give it a new `key`
 * for a new slot.
 */
export function DemoEmbed({ slot }: { slot: string | null }) {
  const { theme } = useTheme();
  // Fixed on mount: a new address would reload the page and lose a half-filled form.
  const [src] = useState(() => frameUrl(slot, theme));
  const [state, setState] = useState<"loading" | "ready" | "late">("loading");

  useEffect(() => {
    const timer = setTimeout(() => setState((s) => (s === "loading" ? "late" : s)), FRAME_TIMEOUT_MS);
    return () => clearTimeout(timer);
  }, []);

  return (
    <div className="relative" aria-busy={state === "loading"}>
      {state === "loading" ? (
        <div role="status" className="absolute inset-0">
          <span className="sr-only">Loading the booking page</span>
          <Skeleton className="h-full w-full rounded-xl" />
        </div>
      ) : null}
      {state === "late" ? (
        <p role="alert" className="rounded-xl border border-border bg-surface p-5 text-base text-ink">
          The booking page did not load here. Book your demo on{" "}
          <a
            href={CAL_URL}
            className="font-medium underline underline-offset-4 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
          >
            Cal.com
          </a>{" "}
          instead.
        </p>
      ) : null}
      <iframe
        src={src}
        title="Book a product demo on Cal.com"
        onLoad={() => setState("ready")}
        className={cn(
          "block w-full rounded-xl border-0",
          state === "late" ? "invisible h-0" : "h-[46rem]",
          state === "loading" && "opacity-0",
        )}
      />
    </div>
  );
}
