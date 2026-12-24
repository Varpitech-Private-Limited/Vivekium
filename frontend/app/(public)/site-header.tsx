"use client";

import * as React from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { Menu, X } from "lucide-react";

import { Logo } from "@/components/brand";
import { BOOK_DEMO, LOGIN, NAV } from "@/components/site/chrome/nav";
import { ButtonLink } from "@/components/site/primitives";
import { cn } from "@/lib/utils";

const FOCUS =
  "rounded-lg focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 focus-visible:ring-offset-background";

const LINK =
  "whitespace-nowrap text-site-md font-medium text-ink transition-colors hover:text-violet-600 motion-reduce:transition-none max-[1140px]:block max-[1140px]:rounded-none max-[1140px]:border-t max-[1140px]:border-border max-[1140px]:px-1 max-[1140px]:py-3";

const isCurrent = (pathname: string, href: string) =>
  href === "/" ? pathname === "/" : pathname === href || pathname.startsWith(`${href}/`);

/**
 * Public site header (owner brief 2026-12-24): logo, six links, Login and
 * Book Demo, sticky at the top. Below 1141px the links fold into one list
 * behind a Menu button that Escape closes, returning focus to the button.
 */
export function SiteHeader() {
  const pathname = usePathname() ?? "/";
  const [open, setOpen] = React.useState(false);
  const [scrolled, setScrolled] = React.useState(false);
  const button = React.useRef<HTMLButtonElement>(null);
  const nav = React.useRef<HTMLElement>(null);

  React.useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 8);
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, []);

  React.useEffect(() => setOpen(false), [pathname]);

  const toggle = () => {
    const next = !open;
    setOpen(next);
    // The list sits before the button in the source; move into it on open.
    if (next) requestAnimationFrame(() => nav.current?.querySelector("a")?.focus());
  };

  const onKeyDown = (event: React.KeyboardEvent) => {
    if (event.key !== "Escape" || !open) return;
    setOpen(false);
    button.current?.focus();
  };

  const link = ({ href, label }: { href: string; label: string }) => {
    const current = isCurrent(pathname, href);
    return (
      <Link
        key={href}
        href={href}
        onClick={() => setOpen(false)}
        aria-current={current ? "page" : undefined}
        className={cn(LINK, FOCUS, current && "text-violet-600")}
      >
        {label}
      </Link>
    );
  };

  return (
    <header
      onKeyDown={onKeyDown}
      className={cn(
        "sticky top-0 z-50 w-full border-b border-border bg-surface/95 backdrop-blur supports-[backdrop-filter]:bg-surface/85 transition-shadow duration-200 motion-reduce:transition-none",
        scrolled && "shadow-[0_14px_40px_-24px_hsl(var(--violet-900)/0.35)]",
      )}
    >
      <div className="mx-auto flex w-full max-w-[1248px] flex-wrap items-center gap-x-3.5 gap-y-2 px-4 py-3 sm:px-6 min-[1141px]:h-[82px] min-[1141px]:flex-nowrap min-[1141px]:gap-[26px] min-[1141px]:py-0">
        <span className="mr-auto flex min-w-0 shrink items-center">
          <Logo variant="full" height={34} href="/" priority />
        </span>

        <nav
          ref={nav}
          id="site-menu"
          aria-label="Main"
          className={cn(
            open ? "flex" : "hidden",
            "min-[1141px]:flex min-[1141px]:items-center min-[1141px]:gap-[26px]",
            "max-[1140px]:order-last max-[1140px]:w-full max-[1140px]:flex-col max-[1140px]:pb-1",
          )}
        >
          {NAV.map(link)}
          {link(LOGIN)}
        </nav>

        <ButtonLink
          href={BOOK_DEMO.href}
          className="shrink-0 max-[860px]:min-h-[44px] max-[860px]:px-4 max-[860px]:py-2 max-[860px]:text-site-sm"
        >
          {BOOK_DEMO.label}
        </ButtonLink>

        <button
          ref={button}
          type="button"
          aria-controls="site-menu"
          aria-expanded={open}
          onClick={toggle}
          className={cn(
            "flex min-h-[44px] shrink-0 items-center gap-2 rounded-xl border border-violet-200 bg-surface px-3 font-semibold text-ink transition-colors hover:border-violet-600 motion-reduce:transition-none min-[1141px]:hidden",
            FOCUS,
            "rounded-xl",
          )}
        >
          {open ? <X className="h-5 w-5" aria-hidden="true" /> : <Menu className="h-5 w-5" aria-hidden="true" />}
          <span className="max-[419px]:sr-only">Menu</span>
        </button>
      </div>
    </header>
  );
}
