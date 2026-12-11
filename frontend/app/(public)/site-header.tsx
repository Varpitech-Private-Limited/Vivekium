"use client";

import * as React from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { Menu, X } from "lucide-react";

import { Logo } from "@/components/brand";
import { Button } from "@/components/ui/button";
import {
  MotionNavigationMenu,
  MotionNavigationMenuItem,
  MotionNavigationMenuLink,
  MotionNavigationMenuList,
} from "@/components/ui/motion-navigation-menu";
import { cn } from "@/lib/utils";

const NAV = [
  { href: "/why", label: "Why" },
  { href: "/report", label: "V-HINT Analysis" },
  { href: "/company", label: "Company" },
  { href: "/investment", label: "Investment" },
];

/**
 * Public site header: the four section links, Log in and Book Demo, in a bar
 * that spans the page from edge to edge and gains its surface once the page has
 * scrolled.
 */
export function SiteHeader() {
  const [scrolled, setScrolled] = React.useState(false);
  const [open, setOpen] = React.useState(false);
  const pathname = usePathname();
  const router = useRouter();

  React.useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 8);
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, []);

  React.useEffect(() => setOpen(false), [pathname]);

  /** The menu renders a plain anchor; a plain click stays a client navigation. */
  const follow = (href: string) => (event: React.MouseEvent) => {
    if (event.metaKey || event.ctrlKey || event.shiftKey || event.button !== 0) return;
    event.preventDefault();
    router.push(href);
  };

  return (
    <header
      className={cn(
        "fixed inset-x-0 top-0 z-50 w-full border-b transition-[background-color,border-color,box-shadow] duration-200",
        scrolled || open
          ? "border-border bg-surface/90 shadow-[0_14px_40px_-22px_hsl(var(--navy-900)/0.35)] backdrop-blur-xl"
          : "border-transparent bg-canvas/60 backdrop-blur-sm"
      )}
    >
      <div className="flex h-16 w-full items-center justify-between gap-4 pl-5 pr-3">
        <Logo variant="full" height={34} href="/" priority />

        <MotionNavigationMenu
          className="hidden md:flex"
          aria-label="Site sections"
          viewport={false}
        >
          <MotionNavigationMenuList highlightClassName="rounded-lg bg-secondary">
            {NAV.map((item) => (
              <MotionNavigationMenuItem key={item.href}>
                <MotionNavigationMenuLink
                  href={item.href}
                  onClick={follow(item.href)}
                  aria-current={pathname === item.href ? "page" : undefined}
                  className="flex h-9 flex-row items-center rounded-lg px-4 font-medium text-ink aria-[current=page]:underline aria-[current=page]:decoration-teal-600 aria-[current=page]:decoration-2 aria-[current=page]:underline-offset-8"
                >
                  {item.label}
                </MotionNavigationMenuLink>
              </MotionNavigationMenuItem>
            ))}
          </MotionNavigationMenuList>
        </MotionNavigationMenu>

        <div className="hidden items-center gap-2 md:flex">
          <Button asChild variant="ghost" size="sm">
            <Link href="/login">Log in</Link>
          </Button>
          <Button asChild size="sm" className="rounded-lg">
            <Link href="/demo">Book Demo</Link>
          </Button>
        </div>

        <button
          type="button"
          onClick={() => setOpen((value) => !value)}
          aria-expanded={open}
          aria-controls="site-nav-mobile"
          aria-label={open ? "Close menu" : "Open menu"}
          className="inline-flex h-11 w-11 items-center justify-center rounded-xl border border-border bg-surface focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 md:hidden"
        >
          {open ? (
            <X className="h-5 w-5" aria-hidden="true" />
          ) : (
            <Menu className="h-5 w-5" aria-hidden="true" />
          )}
        </button>
      </div>

      {open ? (
        <div id="site-nav-mobile" className="border-t border-border bg-surface p-4 md:hidden">
          <nav className="flex flex-col" aria-label="Site sections">
            {NAV.map((item) => (
              <Link
                key={item.href}
                href={item.href}
                onClick={() => setOpen(false)}
                aria-current={pathname === item.href ? "page" : undefined}
                className="rounded-xl px-3 py-3 text-base font-medium hover:bg-secondary aria-[current=page]:bg-secondary"
              >
                {item.label}
              </Link>
            ))}
          </nav>
          <div className="mt-3 grid grid-cols-2 gap-2">
            <Button asChild variant="outline">
              <Link href="/login">Log in</Link>
            </Button>
            <Button asChild>
              <Link href="/demo">Book Demo</Link>
            </Button>
          </div>
        </div>
      ) : null}
    </header>
  );
}
