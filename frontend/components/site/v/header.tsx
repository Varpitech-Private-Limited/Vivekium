"use client";

/* eslint-disable @next/next/no-img-element */
// Converted verbatim from the owner's Vivekium Website Preview (2026-12-24). Keep it in step with that file.
// Insights in the top bar is the owner's order of 2026-12-28.
import { usePathname } from "next/navigation";
import { useEffect, useRef, useState } from "react";

const LINKS = [
  ["/", "Home"],
  ["/why", "Why and How"],
  ["/report", "V-HINT Analysis"],
  ["/humalligence", "Humalligence Lab"],
  ["/pricing", "Pricing"],
  ["/insights", "Insights"],
  ["/company", "Company"],
] as const;

export function SiteHeader() {
  const pathname = usePathname();
  const [open, setOpen] = useState(false);
  const button = useRef<HTMLButtonElement>(null);

  useEffect(() => setOpen(false), [pathname]);
  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key !== "Escape") return;
      setOpen(false);
      button.current?.focus();
    };
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [open]);

  return (
    <div className="vs vs-head">
      <header className="nav">
        <div className="w">
          <img alt="Vivekium" src="/brand/vivekium-logo.png" />
          <nav aria-label="Main" className={open ? "lk open" : "lk"} id="lk">
            {LINKS.map(([href, label]) => {
              const on = pathname === href || pathname?.startsWith(`${href}/`);
              return (
                <a key={href} href={href} className={on ? "on" : undefined} aria-current={on ? "page" : undefined}>
                  {label}
                </a>
              );
            })}
            <a href="/login">Login</a>
          </nav>
          <a className="btn" href="/demo">
            Book Demo
          </a>
          <button
            ref={button}
            aria-controls="lk"
            aria-expanded={open}
            className="menu"
            type="button"
            onClick={() => setOpen((o) => !o)}
          >
            Menu
          </button>
        </div>
      </header>
    </div>
  );
}
