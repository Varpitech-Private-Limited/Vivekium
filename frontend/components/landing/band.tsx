import { cn } from "@/lib/utils";

const TONES = {
  canvas: "bg-canvas",
  surface: "border-y border-border bg-surface",
  dark: "band-dark",
} as const;

/**
 * One colour band of the landing page (LANDING_PAGE.md section 4): content at
 * most 1180 px wide, a 16 px gutter on phones, 56 px of spacing on phones up
 * to 112 px on large screens. `scroll-mt-16` clears the fixed header when an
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

/** The kicker, title and lead that open a band. */
export function BandHeading({
  id,
  eyebrow,
  title,
  lead,
  as: Heading = "h2",
}: {
  /** "h1" for the band that opens its page. */
  as?: "h1" | "h2";
  id: string;
  eyebrow?: string;
  title: string;
  lead?: string;
}) {
  return (
    <div className="max-w-3xl">
      {eyebrow ? <p className="type-eyebrow text-teal-700">{eyebrow}</p> : null}
      <Heading id={id} className={cn("type-section-title text-ink", eyebrow && "mt-3")}>
        {title}
      </Heading>
      {lead ? <p className="mt-5 type-lead text-ink">{lead}</p> : null}
    </div>
  );
}
