import * as React from "react";

import { cn } from "@/lib/utils";
import { Logo } from "@/components/brand";

/**
 * The shell every authentication screen sits in: sign in, create account, and
 * accepting a team invitation.
 *
 * Two halves on a wide display: the promise over Vivekium's city, drawn in
 * violet tints, on the left; the form on a white card on the right. A narrow
 * display shows the card only. The
 * lockup already contains its own wordmark, so no second text name is rendered
 * beside it.
 *
 * A Server Component, so a page can render the frame without the sign-in form's
 * client boundary reaching the whole route.
 */
export function AuthShell({
  title,
  description,
  children,
  footer,
  className,
}: {
  title: string;
  description?: React.ReactNode;
  children: React.ReactNode;
  footer?: React.ReactNode;
  className?: string;
}) {
  return (
    // On a wide display the page fits one screen with no scrolling (owner 2026-12-24).
    <div className="grid min-h-screen bg-canvas lg:h-dvh lg:min-h-0 lg:grid-cols-[1.15fr_1fr] lg:overflow-hidden">
      <aside className="relative hidden overflow-hidden border-r border-border bg-secondary lg:block">
        <div className="relative z-10 p-12 xl:p-16">
          <p className="max-w-[16ch] font-display text-display-sm text-ink xl:text-display-md">
            Know them before you meet them
          </p>
          <p className="mt-4 text-lead-sm font-medium text-violet-700">By Applied AI</p>
        </div>
        {/* The city drawing, both layers, standing on the floor (violet tints, brief 2026-12-24). */}
        <div aria-hidden="true" className="absolute inset-x-0 bottom-0 h-[62%]">
          {["skyline", "streets"].map((layer) => (
            // eslint-disable-next-line @next/next/no-img-element
            <img
              key={layer}
              src={`/hero-city/${layer}.webp`}
              alt=""
              // Lazy, so a phone, where the drawing is hidden, never fetches it.
              loading="lazy"
              decoding="async"
              width={3072}
              height={2048}
              className="absolute inset-0 h-full w-full object-cover object-[62%_bottom]"
            />
          ))}
        </div>
      </aside>

      {/* my-auto, not justify-center: a centred box taller than the column is
          cut off at the top. Short screens scale the whole card down so it
          fits one screen (owner 2026-12-24). */}
      <div className="flex flex-col items-center px-5 py-10 lg:overflow-y-auto lg:py-5">
        {/* A LANDMARK, BECAUSE THIS PAGE IS ALL CONTENT AND HAD NONE. Sign in,
            register and join rendered the `h1` and the whole form inside plain
            divs, so a screen reader's landmark list was empty and "jump to
            main" had nowhere to go. There is no navigation to skip past here,
            so the landmark is the whole fix; no skip link is added. */}
        <main
          className={cn(
            "my-auto w-full max-w-md rounded-2xl border border-border bg-surface p-6 shadow-sm sm:p-8 lg:px-8 lg:py-6 lg:[@media(min-height:761px)_and_(max-height:900px)]:[zoom:0.85] lg:[@media(min-height:661px)_and_(max-height:760px)]:[zoom:0.75] lg:[@media(max-height:660px)]:[zoom:0.65]",
            className
          )}
        >
          {/* Master directive §0 removed the Three.js logomark from every
              surface. The flat lockup is the brand mark, full stop. */}
          <div className="mb-8 flex justify-center lg:mb-5">
            <Logo variant="full" height={40} href="/" priority />
          </div>

          <div className="space-y-6 lg:space-y-4">
            <div className="space-y-2 text-center">
              <h1 className="text-title-sm">{title}</h1>
              {description ? (
                <p className="text-pretty text-body text-muted-foreground">{description}</p>
              ) : null}
            </div>
            {children}
          </div>

          {footer ? (
            <div className="mt-8 border-t border-border pt-6 text-center text-sm lg:mt-5 lg:pt-4">{footer}</div>
          ) : null}
        </main>
      </div>
    </div>
  );
}

/** The "or" rule between a social button and an email form. */
export function AuthDivider({ label = "or" }: { label?: string }) {
  return (
    <div className="flex items-center gap-3">
      <span className="h-px flex-1 bg-border" />
      <span className="type-eyebrow">
        {label}
      </span>
      <span className="h-px flex-1 bg-border" />
    </div>
  );
}

/**
 * A text link inside auth copy, styled once so all three screens match. A plain
 * anchor: sign-in and registration are on different hosts (V-51), and a
 * client-side fetch across them is refused by the browser.
 */
export function AuthLink({
  href,
  children,
}: {
  href: string;
  children: React.ReactNode;
}) {
  return (
    <a
      href={href}
      className="font-semibold text-violet-600 underline-offset-4 hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 focus-visible:ring-offset-background"
    >
      {children}
    </a>
  );
}

/**
 * Marks a required field's label with a violet asterisk. Generated content, so
 * the label's own text (and every `getByLabelText`) stays the field's name;
 * the field itself says `aria-required`.
 */
export const REQUIRED_LABEL = "after:ml-0.5 after:text-violet-700 after:content-['*']";

/** The one-line key to the asterisk, above a form that marks its fields. */
export function RequiredLegend() {
  return <p className="text-sm text-muted-foreground">Fields marked * are required.</p>;
}
