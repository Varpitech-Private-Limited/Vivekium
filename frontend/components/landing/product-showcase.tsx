"use client";

import * as React from "react";
import { Pause, Play } from "lucide-react";

import { cn } from "@/lib/utils";

import { SCREENS, SIDES, type SideKey } from "./showcase-screens";

/** How long each screen holds before the next one takes its place. */
export const HOLD_MS = 5000;
/** The screens are drawn on a canvas at least this wide and this tall, then
 *  scaled as one picture. The canvas widens to the display's own shape, so the
 *  window fills the whole width with nothing cut off. */
const MIN_WIDTH = 1100;
const HEIGHT = 700;

const FOCUS = "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-ring";

/**
 * The product, edge to edge: one whole screen at a time, as wide as the display
 * and as tall as what is left under the site header. It advances through the
 * chosen interface on its own (the company workspace first), holds while the
 * pointer is on the tabs, can be paused, and stays still for a visitor who
 * prefers reduced motion.
 */
export function ProductShowcase() {
  const [index, setIndex] = React.useState(0);
  const [playing, setPlaying] = React.useState(true);
  const [held, setHeld] = React.useState(false);
  const [box, setBox] = React.useState({ width: 1280, height: 640 });
  const frame = React.useRef<HTMLDivElement>(null);
  const screen = SCREENS[index];

  React.useEffect(() => {
    if (window.matchMedia?.("(prefers-reduced-motion: reduce)").matches) setPlaying(false);
    const el = frame.current;
    if (!el || typeof ResizeObserver === "undefined") return;
    const observer = new ResizeObserver(([entry]) => {
      const { width, height } = entry.contentRect;
      if (width > 0 && height > 0) setBox({ width, height });
    });
    observer.observe(el);
    return () => observer.disconnect();
  }, []);

  const running = playing && !held;
  React.useEffect(() => {
    if (!running) return;
    // The walkthrough stays inside the interface the visitor is looking at.
    const timer = window.setTimeout(
      () =>
        setIndex((i) => {
          const next = (i + 1) % SCREENS.length;
          return SCREENS[next].side === SCREENS[i].side
            ? next
            : SCREENS.findIndex((s) => s.side === SCREENS[i].side);
        }),
      HOLD_MS,
    );
    return () => window.clearTimeout(timer);
  }, [running, index]);

  const open = (side: SideKey) => setIndex(SCREENS.findIndex((s) => s.side === side));
  const scale = Math.min(box.height / HEIGHT, box.width / MIN_WIDTH);

  return (
    <section
      id="product"
      aria-labelledby="product-title"
      className="flex w-full scroll-mt-16 flex-col border-y border-border bg-surface lg:h-[calc(100svh-4rem)] lg:min-h-[34rem]"
    >
      <div className="flex flex-wrap items-center justify-between gap-3 px-4 py-3 sm:px-5">
        <h2 id="product-title" className="text-xl font-medium sm:text-2xl">
          {SIDES[screen.side].title}
        </h2>
        <div className="flex items-center gap-2">
          <div className="flex rounded-full border border-border bg-canvas p-1" role="group" aria-label="Choose an interface">
            {(Object.keys(SIDES) as SideKey[]).map((side) => (
              <button
                key={side}
                type="button"
                aria-pressed={screen.side === side}
                onClick={() => open(side)}
                className={cn(
                  "whitespace-nowrap rounded-full px-4 py-1.5 text-sm font-semibold focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
                  screen.side === side ? "bg-brand-600 text-white" : "hover:bg-secondary",
                )}
              >
                {SIDES[side].label}
              </button>
            ))}
          </div>
          <button
            type="button"
            onClick={() => setPlaying((value) => !value)}
            aria-label={playing ? "Pause the walkthrough" : "Play the walkthrough"}
            className="grid h-10 w-10 shrink-0 place-items-center rounded-full border border-border bg-canvas hover:bg-secondary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
          >
            {playing ? <Pause className="h-4 w-4" aria-hidden="true" /> : <Play className="h-4 w-4" aria-hidden="true" />}
          </button>
        </div>
      </div>

      <div
        className="flex gap-1 overflow-x-auto px-3 pb-3 [scrollbar-width:none] sm:px-4"
        role="group"
        aria-label="Choose a screen"
        onPointerEnter={() => setHeld(true)}
        onPointerLeave={() => setHeld(false)}
        onFocus={(event) => setHeld(event.target.matches(":focus-visible"))}
        onBlur={() => setHeld(false)}
      >
        {SCREENS.map((item, i) =>
          item.side !== screen.side ? null : (
            <button
              key={item.id}
              type="button"
              aria-current={i === index ? "true" : undefined}
              onClick={() => setIndex(i)}
              className={cn(
                "flex-1 whitespace-nowrap rounded-lg px-4 py-2 text-sm font-medium text-muted-foreground hover:bg-secondary hover:text-ink aria-[current]:bg-secondary aria-[current]:font-semibold aria-[current]:text-ink",
                FOCUS,
              )}
            >
              {item.tab}
            </button>
          ),
        )}
      </div>

      <div
        ref={frame}
        role="img"
        aria-label={`${SIDES[screen.side].label}, ${screen.tab}: ${screen.summary}`}
        className="relative aspect-[1100/700] w-full overflow-hidden bg-canvas lg:aspect-auto lg:min-h-0 lg:flex-1"
      >
        <div
          aria-hidden="true"
          className="absolute left-0 top-0 origin-top-left"
          style={{ width: box.width / scale, height: box.height / scale, transform: `scale(${scale})` }}
        >
          {screen.render()}
        </div>
      </div>
    </section>
  );
}
