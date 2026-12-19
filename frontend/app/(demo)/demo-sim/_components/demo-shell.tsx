"use client";

// The frame every demo portal sits in: the product's rail and header, without
// its session, its permissions or its API.
import * as React from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { Menu, type LucideIcon } from "lucide-react";

import { Logo } from "@/components/brand";
import { MAIN_CONTENT_ID, LoadingRows, SkipToContent } from "@/components/page-primitives";
import { Button } from "@/components/ui/button";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Sheet, SheetContent, SheetTitle, SheetTrigger } from "@/components/ui/sheet";
import { update, useDemo, useLoaded } from "@/lib/demo-sim/store";
import type { Portal } from "@/lib/demo-sim/types";
import { cn } from "@/lib/utils";

export interface DemoNavItem {
  href: string;
  label: string;
  icon: LucideIcon;
  exact?: boolean;
  /** Unread count; zero draws nothing. */
  badge?: number;
}

/** The path with the development prefix, whichever host served the page. */
function useDemoPath(): string {
  const path = usePathname();
  return path.startsWith("/demo-sim") ? path : `/demo-sim${path === "/" ? "" : path}`;
}

function DemoNav({ title, nav, onNavigate }: { title: string; nav: DemoNavItem[]; onNavigate?: () => void }) {
  const path = useDemoPath();
  return (
    <nav aria-label={title} className="flex-1 space-y-1 overflow-y-auto p-3">
      {nav.map(({ href, label, icon: Icon, exact, badge }) => {
        const active = path === href || (!exact && path.startsWith(`${href}/`));
        return (
          <Link
            key={href}
            href={href}
            onClick={onNavigate}
            aria-current={active ? "page" : undefined}
            className={cn(
              "flex h-11 items-center gap-3 rounded-lg px-3 text-sm transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring md:h-10",
              active ? "bg-brand-600 font-semibold text-white dark:text-black" : "font-medium hover:bg-secondary",
            )}
          >
            <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
            <span className="truncate">{label}</span>
            {badge ? (
              <span
                className={cn(
                  "ml-auto rounded-full px-1.5 py-0.5 text-chip font-semibold leading-none",
                  active ? "bg-white text-black dark:bg-black dark:text-white" : "bg-brand-600 text-white dark:text-black",
                )}
              >
                {badge}
                <span className="sr-only"> unread</span>
              </span>
            ) : null}
          </Link>
        );
      })}
    </nav>
  );
}

/** Change who you are inside one portal. Draws nothing when there is no choice. */
export function PersonaSwitcher({ portal }: { portal: Exclude<Portal, "candidate"> }) {
  const state = useDemo();
  const people = state.personas.filter((persona) => persona.portal === portal);
  if (people.length < 2) return null;
  return (
    <Select
      value={state.session[portal]}
      onValueChange={(id) =>
        update((draft) => {
          draft.session[portal] = id;
        })
      }
    >
      <SelectTrigger className="w-full sm:w-72" aria-label="Viewing as">
        <SelectValue />
      </SelectTrigger>
      <SelectContent>
        {people.map((persona) => (
          <SelectItem key={persona.id} value={persona.id}>
            {persona.role}: {persona.name}
          </SelectItem>
        ))}
      </SelectContent>
    </Select>
  );
}

export function DemoShell({
  portal,
  title,
  nav,
  person,
  signOut,
  children,
}: {
  portal: Portal;
  title: string;
  nav: DemoNavItem[];
  /** Defaults to the portal's current persona. */
  person?: { name: string; detail: string };
  /** Defaults to a link back to the hub. */
  signOut?: () => void;
  children: React.ReactNode;
}) {
  const state = useDemo();
  const [open, setOpen] = React.useState(false);
  const persona = state.personas.find((item) => item.id === state.session[portal]);
  const who = person ?? { name: persona?.name ?? "", detail: persona?.role ?? "" };

  const rail = (onNavigate?: () => void) => (
    <>
      <div className="space-y-3 px-5 py-5">
        <Logo height={32} href="/demo-sim" />
        <p className="type-eyebrow">{title}</p>
      </div>
      <DemoNav title={title} nav={nav} onNavigate={onNavigate} />
      <div className="space-y-3 border-t border-border p-4">
        <div className="min-w-0 text-sm">
          <p className="truncate font-semibold">{who.name}</p>
          <p className="truncate">{who.detail}</p>
        </div>
        {signOut ? (
          <Button variant="outline" size="sm" className="w-full" onClick={signOut}>
            Sign out
          </Button>
        ) : (
          <Button asChild variant="outline" size="sm" className="w-full">
            <Link href="/demo-sim">Change portal</Link>
          </Button>
        )}
      </div>
    </>
  );

  return (
    <div className="flex min-h-[calc(100vh-2.75rem)]">
      <SkipToContent />
      <aside className="fixed bottom-0 left-0 top-11 z-30 hidden w-[264px] flex-col border-r border-border bg-surface md:flex">
        {rail()}
      </aside>
      <div className="flex min-w-0 flex-1 flex-col md:pl-[264px]">
        <header className="flex min-h-16 flex-wrap items-center gap-3 border-b border-border bg-surface px-4 py-3 md:justify-end md:px-10">
          <Sheet open={open} onOpenChange={setOpen}>
            <SheetTrigger asChild>
              <Button variant="outline" size="icon" className="md:hidden" aria-label="Open menu">
                <Menu className="h-5 w-5" aria-hidden="true" />
              </Button>
            </SheetTrigger>
            <SheetContent side="left" className="flex w-[280px] flex-col p-0">
              <SheetTitle className="sr-only">{title}</SheetTitle>
              {rail(() => setOpen(false))}
            </SheetContent>
          </Sheet>
          <p className="min-w-0 flex-1 truncate text-sm font-semibold">{person ? title : persona?.organisation}</p>
          {portal === "candidate" ? null : <PersonaSwitcher portal={portal} />}
        </header>
        <main id={MAIN_CONTENT_ID} tabIndex={-1} className="mx-auto w-full max-w-[1400px] flex-1 px-4 py-6 outline-none sm:px-6 md:px-10 md:py-8">
          {children}
        </main>
      </div>
    </div>
  );
}

/** A titled page that shows its loading state first, like a page with a server. */
export function DemoPage({
  title,
  description,
  actions,
  children,
}: {
  title: string;
  description?: string;
  actions?: React.ReactNode;
  children: React.ReactNode;
}) {
  const loaded = useLoaded();
  return (
    <div>
      <div className="mb-8 flex flex-wrap items-start justify-between gap-4 border-b border-border pb-6">
        <div className="min-w-0">
          <h1 className="type-page-title text-balance">{title}</h1>
          {description ? <p className="mt-2.5 max-w-prose text-pretty text-body">{description}</p> : null}
        </div>
        {loaded && actions ? <div className="flex flex-wrap items-center gap-2">{actions}</div> : null}
      </div>
      {loaded ? children : <LoadingRows rows={4} label={`Loading ${title}`} />}
    </div>
  );
}
