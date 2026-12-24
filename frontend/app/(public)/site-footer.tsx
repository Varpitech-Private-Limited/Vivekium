import Image from "next/image";
import Link from "next/link";

import { ThemeSwitch } from "@/components/site/chrome/theme-switch";
import { FOOTER_COLUMNS } from "@/components/site/chrome/nav";

const LINK =
  "inline-block rounded-sm py-1 text-white underline-offset-4 hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring";

/**
 * The public footer (owner brief 2026-12-24): the logo on a white panel,
 * the tagline, Product, Company and Legal, on the ink band. The theme switch
 * keeps light and dark one click away on every public page.
 */
export function SiteFooter() {
  return (
    <footer className="footer-ink text-base text-muted-foreground">
      <div className="mx-auto grid w-full max-w-[1248px] gap-9 px-6 pb-8 pt-14 sm:grid-cols-3 md:grid-cols-[1.7fr_1fr_1fr_1fr]">
        <div className="sm:col-span-3 md:col-span-1">
          <Link
            href="/"
            className="mb-3.5 inline-block rounded-[14px] bg-white px-4 py-3 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 focus-visible:ring-offset-[hsl(var(--band))]"
          >
            <Image src="/brand/vivekium-logo.png" alt="Vivekium" width={138} height={40} className="block h-10 w-auto" />
          </Link>
          <p>Acquire Human Intelligence. Autonomously.</p>
          <p>A Varpitech Private Limited product.</p>
        </div>

        {FOOTER_COLUMNS.map((column) => (
          <nav key={column.title} aria-label={column.title}>
            <h2 className="mb-2 font-display text-base font-semibold text-white">{column.title}</h2>
            <ul>
              {column.links.map((item) => (
                <li key={item.href}>
                  <Link href={item.href} className={LINK}>
                    {item.label}
                  </Link>
                </li>
              ))}
            </ul>
            {column.title === "Legal" ? <p className="pt-2.5">&copy; 2026 Varpitech Private Limited</p> : null}
          </nav>
        ))}
      </div>

      <div className="mx-auto w-full max-w-[1248px] px-6 pb-10">
        <div className="border-t border-border pt-6">
          <ThemeSwitch />
        </div>
      </div>
    </footer>
  );
}
