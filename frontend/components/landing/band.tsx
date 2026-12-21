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
