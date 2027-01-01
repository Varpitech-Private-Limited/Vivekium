import * as React from "react";

import { Logo } from "@/components/brand";
import { Button } from "@/components/ui/button";
import { SITE_URL } from "@/lib/site";

/** The card's heading, which a step that replaces the form moves focus to. */
export const AUTH_TITLE_ID = "auth-title";

/**
 * The shell every authentication screen sits in: sign in, create account, and
 * accepting a team invitation.
 *
 * On a wide display the promise over Vivekium's city, drawn in violet tints,
 * takes 30% on the left and the form, on a white card, 70% on the right. A
 * narrow display shows the card only. The lockup already contains its own
 * wordmark, so no second text name is rendered beside it.
 *
 * The text size of everything in the card is set once, by `.auth-card` in
 * globals.css.
 *
 * A Server Component, so a page can render the frame without the sign-in form's
 * client boundary reaching the whole route.
 */
export function AuthShell({
  title,
  description,
  children,
  footer,
  backToHome = false,
}: {
  title: string;
  description?: React.ReactNode;
  children: React.ReactNode;
  footer?: React.ReactNode;
  /** Login, Register your company and Create your account offer the way back. */
  backToHome?: boolean;
}) {
  return (
    <div className="relative grid min-h-screen bg-canvas lg:h-dvh lg:min-h-0 lg:grid-cols-[30%_70%] lg:overflow-hidden">
      {backToHome ? (
        <header className="absolute left-5 top-3 z-20 lg:left-8 lg:top-5">
          {/* The whole address: these pages are also served by the product
              host, whose own "/" is not the website's Home. */}
          <a
            href={`${SITE_URL}/`}
            className="inline-flex min-h-11 items-center gap-2 rounded text-lead-sm font-semibold text-violet-700 underline-offset-4 hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
          >
            <span aria-hidden="true">←</span> Back to Home
          </a>
        </header>
      ) : null}
      <aside className="relative hidden overflow-hidden border-r border-border bg-secondary lg:block">
        <div className="relative z-10 px-8 pt-24">
          <p className="max-w-[16ch] font-display text-section-md text-ink">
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
              src={`/hero-city/${layer}-1680.webp`}
              srcSet={[1024, 1680, 2400].map((width) => `/hero-city/${layer}-${width}.webp ${width}w`).join(", ")}
              // The 3:2 drawing covers a box 30vw wide and 62vh high.
              sizes="max(30vw, 93vh)"
              alt=""
              // Lazy, so a phone, where the drawing is hidden, never fetches it.
              loading="lazy"
              decoding="async"
              width={1680}
              height={1120}
              className="absolute inset-0 h-full w-full object-cover object-[62%_bottom]"
            />
          ))}
        </div>
      </aside>

      {/* my-auto, not justify-center: a centred box taller than the column is
          cut off at the top. A screen too short for the card scrolls this
          column (owner 2026-12-31). */}
      <div
        className={`flex min-w-0 flex-col items-center px-5 pb-10 lg:overflow-y-auto lg:py-3 ${backToHome ? "pt-16" : "pt-10"}`}
      >
        {/* A LANDMARK, BECAUSE THIS PAGE IS ALL CONTENT AND HAD NONE. Sign in,
            register and join rendered the `h1` and the whole form inside plain
            divs, so a screen reader's landmark list was empty and "jump to
            main" had nowhere to go. There is no navigation to skip past here,
            so the landmark is the whole fix; no skip link is added. */}
        <main className="auth-card my-auto w-full max-w-[780px] rounded-2xl border border-border bg-surface p-6 shadow-sm md:px-12 md:py-8 lg:py-5">
          {/* Master directive §0 removed the Three.js logomark from every
              surface. The flat lockup is the brand mark, full stop. */}
          <div className="mb-8 flex justify-center lg:mb-3">
            <Logo variant="full" height={40} href="/" />
          </div>

          <div className="space-y-6 lg:space-y-4">
            <div className="space-y-2 text-center">
              <h1 id={AUTH_TITLE_ID} tabIndex={-1} className="text-auth-title-sm outline-none md:text-auth-title">{title}</h1>
              {description ? (
                <p className="text-pretty text-muted-foreground">{description}</p>
              ) : null}
            </div>
            {children}
          </div>

          {footer ? (
            <div className="mt-8 border-t border-border pt-6 text-center lg:mt-4 lg:pt-4">{footer}</div>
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
      <span className="type-eyebrow [--auth-text:0.9375rem]">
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

/** "New to Vivekium?" and its button, below a sign-in form. A plain anchor, as AuthLink. */
export function NewToVivekium({ href, children }: { href: string; children: React.ReactNode }) {
  return (
    <div className="space-y-2">
      <p>New to Vivekium?</p>
      <Button
        asChild
        variant="outline"
        size="lg"
        className="w-full border-2 border-violet-600 font-semibold text-violet-700 hover:border-violet-700 hover:text-violet-700"
      >
        <a href={href}>{children}</a>
      </Button>
    </div>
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
  return <p className="text-muted-foreground">Fields marked * are required.</p>;
}
