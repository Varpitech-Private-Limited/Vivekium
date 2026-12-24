import Link from "next/link";
import { Fragment, type ComponentPropsWithoutRef, type ReactNode } from "react";

import { cn } from "@/lib/utils";

/**
 * The public site's building blocks (owner brief 2026-12-24, DESIGN.md
 * section 7). Content width 1200px, 88px above and below a section, cards
 * with 20px corners, buttons with 12px corners. Every page of vivekium.com
 * is made from these so the rhythm cannot drift one page at a time.
 */

export type SectionTone = "white" | "pale" | "ink" | "violet" | "slant";

const TONES: Record<SectionTone, string> = {
  white: "bg-surface",
  pale: "bg-violet-50",
  // `band-dark` re-points the tokens, so text-ink and bg-surface work inside.
  ink: "band-dark",
  violet: "bg-violet-600 text-white [&_h1]:text-white [&_h2]:text-white [&_h3]:text-white",
  // The brief's slanted opening: white, then a pale and a light violet slab.
  slant: "site-slant",
};

export function Section({
  tone = "white",
  className,
  children,
  ...props
}: { tone?: SectionTone } & ComponentPropsWithoutRef<"section">) {
  return (
    <section className={cn("py-14 md:py-[88px]", TONES[tone], className)} {...props}>
      {children}
    </section>
  );
}

export function Container({ className, ...props }: ComponentPropsWithoutRef<"div">) {
  return <div className={cn("mx-auto w-full max-w-[1248px] px-6", className)} {...props} />;
}

/** Two columns from `md` up that fold to one; the brief's `g2`. */
export function Split({ className, ...props }: ComponentPropsWithoutRef<"div">) {
  return <div className={cn("grid items-center gap-8 md:grid-cols-2 md:gap-14", className)} {...props} />;
}

export function Eyebrow({ className, ...props }: ComponentPropsWithoutRef<"p">) {
  return <p data-eyebrow="" className={cn("text-lg font-bold text-violet-600", className)} {...props} />;
}

/**
 * A heading in parts, one per line. Headings carry no full stop and no comma
 * (owner, 2026-12-24): where a heading has two sentences or a clause break,
 * each part takes its own line instead. `accent` sets the later lines violet.
 */
export function Lines({ parts, accent = false }: { parts: readonly string[]; accent?: boolean }) {
  return (
    <>
      {parts.map((part, i) => (
        <Fragment key={part}>
          {i === 0 ? part : " "}
          {i > 0 ? <span className={cn("block", accent && "text-violet-600")}>{part}</span> : null}
        </Fragment>
      ))}
    </>
  );
}

/** The page headline: 64px on a laptop, 42px on a phone. One per page. */
export function PageHeadline({ className, ...props }: ComponentPropsWithoutRef<"h1">) {
  return <h1 className={cn("type-display text-ink", className)} {...props} />;
}

/** A section heading: 42px on a laptop, 31px on a phone. */
export function SectionHeading({ className, ...props }: ComponentPropsWithoutRef<"h2">) {
  return <h2 className={cn("type-section-title text-ink", className)} {...props} />;
}

/** The violet line under a headline, in Outfit (the brief's `sub`). */
export function Subline({ className, ...props }: ComponentPropsWithoutRef<"p">) {
  return (
    <p
      className={cn("font-display text-subline font-semibold leading-tight text-violet-600 md:text-3xl", className)}
      {...props}
    />
  );
}

export function Lead({ className, ...props }: ComponentPropsWithoutRef<"p">) {
  return <p className={cn("type-lead text-muted-foreground", className)} {...props} />;
}

export function Prose({ className, ...props }: ComponentPropsWithoutRef<"p">) {
  return <p className={cn("type-prose-lg text-muted-foreground", className)} {...props} />;
}

export function Note({ className, ...props }: ComponentPropsWithoutRef<"p">) {
  return <p className={cn("text-base leading-normal text-muted-foreground", className)} {...props} />;
}

export function Card({
  highlight = false,
  className,
  ...props
}: { highlight?: boolean } & ComponentPropsWithoutRef<"div">) {
  return (
    <div
      className={cn(
        "flex min-w-0 flex-col gap-2.5 rounded-2xl border p-[26px]",
        highlight
          ? "border-violet-600 bg-violet-600 text-[#F1EAFF] [&_h3]:text-white [&_b]:text-white"
          : "border-border bg-surface",
        className,
      )}
      {...props}
    />
  );
}

export function CardTitle({ className, ...props }: ComponentPropsWithoutRef<"h3">) {
  return <h3 className={cn("font-display text-card-title font-semibold leading-tight text-ink", className)} {...props} />;
}

/** A 52px tile holding a 26px line icon. */
export function IconTile({ children, className }: { children: ReactNode; className?: string }) {
  return (
    <span
      aria-hidden="true"
      className={cn(
        "flex h-[52px] w-[52px] flex-none items-center justify-center rounded-[15px] bg-violet-50 text-violet-600 [&_svg]:h-[26px] [&_svg]:w-[26px]",
        className,
      )}
    >
      {children}
    </span>
  );
}

export function StepNumber({ children, className }: { children: ReactNode; className?: string }) {
  return <span className={cn("font-display text-step-number font-bold leading-none text-violet-600", className)}>{children}</span>;
}

type ButtonVariant = "primary" | "outline";

const BUTTON: Record<ButtonVariant, string> = {
  primary: "border-violet-600 bg-violet-600 text-white hover:border-violet-700 hover:bg-violet-700 dark:hover:text-violet-900",
  outline:
    "border-violet-200 bg-surface text-violet-700 hover:border-violet-600 hover:bg-violet-50",
};

export const buttonClass = (variant: ButtonVariant = "primary", className?: string) =>
  cn(
    "inline-flex min-h-[48px] items-center justify-center rounded-xl border-2 px-6 py-3 text-center text-site-lg font-semibold leading-snug transition-colors focus-visible:outline-none focus-visible:ring-[3px] focus-visible:ring-violet-200 focus-visible:ring-offset-2 focus-visible:ring-offset-surface",
    BUTTON[variant],
    className,
  );

/**
 * A link that looks like a button. Internal paths go through next/link;
 * mailto, tel and external addresses are plain anchors.
 */
export function ButtonLink({
  href,
  variant = "primary",
  className,
  children,
  ...props
}: { href: string; variant?: ButtonVariant } & Omit<ComponentPropsWithoutRef<"a">, "href">) {
  const cls = buttonClass(variant, className);
  if (href.startsWith("/") && !href.startsWith("//")) {
    return (
      <Link href={href} className={cls} {...props}>
        {children}
      </Link>
    );
  }
  return (
    <a href={href} className={cls} {...props}>
      {children}
    </a>
  );
}

export function Buttons({ className, ...props }: ComponentPropsWithoutRef<"div">) {
  return <div className={cn("flex flex-wrap gap-3.5", className)} {...props} />;
}

export type GradeWord = "Very High" | "High" | "Medium" | "Low" | "Confirmed";

const GRADE: Record<GradeWord, string> = {
  "Very High": "bg-rating-1-bg text-rating-1",
  High: "bg-rating-2-bg text-rating-2",
  Medium: "bg-rating-3-bg text-rating-3",
  Low: "bg-rating-4-bg text-rating-4 shadow-[inset_0_0_0_1px_hsl(var(--ink))]",
  Confirmed: "bg-teal-50 text-teal-700",
};

/** The brief's grade label: a word, never a number. */
export function GradeLabel({ word, className }: { word: GradeWord; className?: string }) {
  return (
    <span
      className={cn(
        "inline-block whitespace-nowrap rounded-full px-[13px] py-2 text-sm font-bold leading-none",
        GRADE[word],
        className,
      )}
    >
      {word}
    </span>
  );
}
