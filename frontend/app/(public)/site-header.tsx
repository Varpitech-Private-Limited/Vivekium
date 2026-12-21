"use client";

import * as React from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { ChevronDown, Menu, X } from "lucide-react";

import { Logo } from "@/components/brand";
import { cn } from "@/lib/utils";

const MENUS = [
  {
    title: "Product",
    links: [
      { href: "/why", label: "Why Vivekium" },
      { href: "/why#how-it-works", label: "How Vivekium Works" },
      { href: "/report", label: "V-HINT Analysis" },
      { href: "/humalligence", label: "Humalligence" },
      { href: "/investment", label: "Plans & Pricing" },
    ],
  },
  {
    title: "Company",
    links: [
      { href: "/company", label: "Varpitech" },
      { href: "/insights", label: "Insights" },
      { href: "/clients", label: "Clients" },
    ],
  },
  {
    title: "Start",
    links: [
      { href: "/demo", label: "Book Demo" },
      { href: "/login", label: "Login" },
    ],
  },
];

const FOCUS = "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring";
const TOP =
  "flex h-10 cursor-pointer list-none items-center gap-1.5 rounded-lg px-4 font-medium text-ink hover:bg-secondary [&::-webkit-details-marker]:hidden";
const CURRENT = "underline decoration-teal-600 decoration-2 underline-offset-8";

/**
 * Public site header: Home and three menus, in a bar that spans the page and
 * gains its surface once the page has scrolled. The menus are native
 * disclosures, so they open from the keyboard and without JavaScript; the
 * script below only closes them.
 */
export function SiteHeader() {
  const [scrolled, setScrolled] = React.useState(false);
  const header = React.useRef<HTMLElement>(null);
  const pathname = usePathname();

  const closeMenus = React.useCallback((except?: Node | null) => {
    header.current?.querySelectorAll<HTMLDetailsElement>("details[open]").forEach((menu) => {
      if (!except || !menu.contains(except)) menu.open = false;
    });
  }, []);

  React.useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 8);
    const onPointer = (event: PointerEvent) => closeMenus(event.target as Node);
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
    document.addEventListener("pointerdown", onPointer);
    return () => {
      window.removeEventListener("scroll", onScroll);
      document.removeEventListener("pointerdown", onPointer);
    };
  }, [closeMenus]);

  const onKeyDown = (event: React.KeyboardEvent) => {
    if (event.key !== "Escape") return;
    const open = (event.target as HTMLElement).closest<HTMLDetailsElement>("details[open]");
    closeMenus();
    open?.querySelector("summary")?.focus();
  };

  const link = (href: string, label: string, className: string) => (
    <Link
      href={href}
      onClick={() => closeMenus()}
      aria-current={pathname === href ? "page" : undefined}
      className={cn(className, FOCUS, pathname === href && CURRENT)}
    >
      {label}
    </Link>
  );

  return (
    <header
      ref={header}
      onKeyDown={onKeyDown}
      className={cn(
        "fixed inset-x-0 top-0 z-50 w-full border-b transition-[background-color,border-color,box-shadow] duration-200 motion-reduce:transition-none has-[[data-mobile-menu][open]]:bg-surface",
        scrolled
          ? "border-border bg-surface shadow-[0_14px_40px_-22px_hsl(var(--navy-900)/0.35)]"
          : "border-transparent bg-canvas",
      )}
    >
      <div className="flex h-16 w-full items-center justify-between gap-4 px-5">
        <Logo variant="full" height={34} href="/" priority />

        <nav aria-label="Site sections" className="hidden items-center gap-1 md:flex">
          {link("/", "Home", TOP)}
          {MENUS.map((menu) => (
            <details
              key={menu.title}
              name="site-menu"
              className="group relative"
              onBlur={(event) => {
                if (event.relatedTarget && !event.currentTarget.contains(event.relatedTarget)) {
                  event.currentTarget.open = false;
                }
              }}
            >
              <summary
                className={cn(TOP, FOCUS, menu.links.some(({ href }) => href === pathname) && CURRENT)}
              >
                {menu.title}
                <ChevronDown
                  aria-hidden="true"
                  className="h-4 w-4 transition-transform duration-150 group-open:rotate-180 motion-reduce:transition-none"
                />
              </summary>
              <ul className="absolute right-0 top-full mt-2 grid w-60 gap-0.5 rounded-xl border border-border bg-surface p-2 shadow-[0_24px_60px_-30px_hsl(var(--navy-900)/0.45)]">
                {menu.links.map(({ href, label }) => (
                  <li key={href}>
                    {link(href, label, "flex min-h-11 items-center rounded-lg px-3 text-ink hover:bg-secondary")}
                  </li>
                ))}
              </ul>
            </details>
          ))}
        </nav>

        <details data-mobile-menu className="group md:hidden">
          <summary
            className={cn(
              "flex h-11 w-11 cursor-pointer list-none items-center justify-center rounded-xl border border-border bg-surface [&::-webkit-details-marker]:hidden",
              FOCUS,
            )}
          >
            <span className="sr-only">Menu</span>
            <Menu className="h-5 w-5 group-open:hidden" aria-hidden="true" />
            <X className="hidden h-5 w-5 group-open:block" aria-hidden="true" />
          </summary>
          <nav
            aria-label="Site sections"
            className="absolute inset-x-0 top-full max-h-[calc(100dvh-4rem)] overflow-y-auto border-y border-border bg-surface px-5 py-4 shadow-[0_24px_40px_-24px_hsl(var(--navy-900)/0.45)]"
          >
            {link("/", "Home", "flex min-h-11 items-center rounded-lg px-3 font-medium text-ink hover:bg-secondary")}
            {MENUS.map((menu) => (
              <div key={menu.title} className="mt-3 border-t border-border pt-3">
                <p className="px-3 text-sm font-semibold text-ink">{menu.title}</p>
                <ul>
                  {menu.links.map(({ href, label }) => (
                    <li key={href}>
                      {link(href, label, "flex min-h-11 items-center rounded-lg px-3 text-ink hover:bg-secondary")}
                    </li>
                  ))}
                </ul>
              </div>
            ))}
          </nav>
        </details>
      </div>
    </header>
  );
}
