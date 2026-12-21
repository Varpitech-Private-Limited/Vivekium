import type { LucideIcon } from "lucide-react";

import { cn } from "@/lib/utils";

const TONES = {
  canvas: "bg-canvas",
  surface: "border-y border-border bg-surface",
  dark: "band-dark",
} as const;

/**
 * One section of a public page (LANDING_PAGE.md section 4): content at most
 * 1180 px wide, a 16 px gutter on phones, 56 px of spacing on phones up to
 * 112 px on large screens. `scroll-mt-16` clears the fixed header when an
 * anchor is followed.
 */
export function Band({
  id,
  tone,
  labelledBy,
  className,
  children,
}: {
  id?: string;
  tone: keyof typeof TONES;
  labelledBy: string;
  className?: string;
  children: React.ReactNode;
}) {
  return (
    <section
      id={id}
      aria-labelledby={labelledBy}
      className={cn("scroll-mt-16 px-4 py-14 sm:px-6 md:py-20 lg:py-28", TONES[tone], className)}
    >
      <div className="mx-auto max-w-[1180px]">{children}</div>
    </section>
  );
}

/**
 * The heading and explanatory paragraphs that open a section. No kicker above
 * the heading, no full stop at its end, and the paragraphs run the full width
 * of the container (owner, 2026-12-21).
 */
export function BandHeading({
  id,
  title,
  children,
  as: Heading = "h2",
}: {
  /** "h1" for the section that opens its page. */
  as?: "h1" | "h2";
  id: string;
  title: string;
  /** One or more paragraphs explaining the section. */
  children?: React.ReactNode;
}) {
  return (
    <div>
      <Heading
        id={id}
        className={cn("text-ink", Heading === "h1" ? "type-display max-w-none" : "type-section-title")}
      >
        {title}
      </Heading>
      {children ? <div className="mt-6 grid gap-4 text-prose-lg text-ink [text-wrap:pretty]">{children}</div> : null}
    </div>
  );
}

/** A sticky section heading beside a ruled list, one line icon to a point. */
export function IconList({
  id,
  title,
  items,
}: {
  id: string;
  title: string;
  items: ReadonlyArray<{ icon: LucideIcon; title: string; body: string }>;
}) {
  return (
    <div className="grid gap-10 min-[1024px]:grid-cols-[minmax(0,22rem)_minmax(0,1fr)] min-[1024px]:gap-16">
      <h2
        id={id}
        className="type-section-title text-ink min-[1024px]:sticky min-[1024px]:top-24 min-[1024px]:self-start"
      >
        {title}
      </h2>
      <ul className="border-t border-border">
        {items.map(({ icon: Icon, title: point, body }) => (
          <li key={point} className="grid grid-cols-[2rem_minmax(0,1fr)] gap-x-5 border-b border-border py-8">
            <Icon aria-hidden="true" className="mt-1 h-7 w-7 text-teal-700" strokeWidth={1.5} />
            <div>
              <h3 className="font-display text-title text-ink">{point}</h3>
              <p className="mt-3 text-prose-lg text-ink">{body}</p>
            </div>
          </li>
        ))}
      </ul>
    </div>
  );
}

/**
 * Steps and explanations that open on a click are all in the HTML. Without
 * JavaScript nothing can open them, so they are shown.
 */
export function RevealWithoutScript() {
  return (
    <noscript>
      <style>{"[data-reveal]{display:block!important;visibility:visible!important;position:static!important;grid-row:auto!important}"}</style>
    </noscript>
  );
}
