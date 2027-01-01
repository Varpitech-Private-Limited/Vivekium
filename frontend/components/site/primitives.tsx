import Link from "next/link";
import type { ComponentPropsWithoutRef, ReactNode } from "react";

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

/** A section heading: 42px on a laptop, 31px on a phone. */
export function SectionHeading({ className, ...props }: ComponentPropsWithoutRef<"h2">) {
  return <h2 className={cn("type-section-title text-ink", className)} {...props} />;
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
