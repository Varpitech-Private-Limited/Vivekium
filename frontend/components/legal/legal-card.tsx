/*
 * From Uiverse.io by Admin12121 - https://uiverse.io/Admin12121/quick-impala-38
 * MIT License, Copyright (c) Admin12121 (Admin12121)
 */

import * as React from "react";

import { cn } from "@/lib/utils";

/**
 * The card every portal shows legal content and consents in. Pass `footer` only
 * when there is something to answer, and `close` only when it opens over a page.
 * On a page, a phone gets the whole text at its natural height, not a small
 * scrolling window; `className` sets the limits when it is a dialog.
 */
export function LegalCard({
  title,
  heading: Heading = "h2",
  close,
  footer,
  children,
  className,
}: {
  title: string;
  /** The title element: `DialogTitle` when the card is a dialog. */
  heading?: React.ElementType;
  close?: React.ReactNode;
  footer?: React.ReactNode;
  children: React.ReactNode;
  className?: string;
}) {
  return (
    <article
      className={cn(
        "mx-auto flex w-full max-w-[500px] flex-col overflow-hidden rounded-3xl border border-border bg-surface text-ink shadow-[0_15px_30px_rgba(0,0,0,0.25)] min-[600px]:max-h-[400px]",
        className,
      )}
    >
      <header className="flex shrink-0 items-center justify-between gap-4 border-b border-border px-5 py-4 min-[600px]:px-8">
        <div className="flex min-w-0 items-center gap-2">
          <svg viewBox="0 0 24 24" className="size-8 shrink-0 text-violet-600" aria-hidden="true">
            <path
              fill="currentColor"
              d="M14 9V4H5v16h6.056c.328.417.724.785 1.18 1.085l1.39.915H3.993A.993.993 0 0 1 3 21.008V2.992C3 2.455 3.449 2 4.002 2h10.995L21 8v1h-7zm-2 2h9v5.949c0 .99-.501 1.916-1.336 2.465L16.5 21.498l-3.164-2.084A2.953 2.953 0 0 1 12 16.95V11zm2 5.949c0 .316.162.614.436.795l2.064 1.36 2.064-1.36a.954.954 0 0 0 .436-.795V13h-5v3.949z"
            />
          </svg>
          <Heading className="text-lg font-bold leading-snug">{title}</Heading>
        </div>
        {close}
      </header>
      {/* Focusable so the text can be scrolled with the keyboard alone. */}
      <div
        role="region"
        aria-label={title}
        tabIndex={0}
        className="min-h-0 flex-1 overflow-y-auto px-5 pb-[51px] pt-6 text-sm leading-6 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-ring min-[600px]:px-8 [&_:is(h3,h4)+*]:mt-[0.75em] [&_:is(h3,h4)]:font-bold [&_li+li]:mt-[0.5em] [&_section]:mt-[2em] [&_ul]:pl-5 [&>*+*:not(section)]:mt-[1em]"
      >
        {children}
      </div>
      {footer ? (
        <footer className="relative flex shrink-0 flex-wrap items-center justify-end gap-3 border-t border-border px-5 py-5 before:pointer-events-none before:absolute before:inset-x-0 before:bottom-[calc(100%+1px)] before:h-[50px] before:bg-gradient-to-t before:from-surface before:to-surface/0 min-[600px]:px-8">
          {footer}
        </footer>
      ) : null}
    </article>
  );
}
