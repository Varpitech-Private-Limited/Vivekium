import Link from "next/link";
import { Mail, MapPin } from "lucide-react";

import { Logo } from "@/components/brand";
import { ThemeSwitch } from "@/components/landing/theme-switch";
import { REQUEST_ACCESS_HREF } from "@/lib/site";

const COLUMNS = [
  {
    title: "Product",
    links: [
      { href: "/why", label: "Why" },
      { href: "/report", label: "V-HINT Analysis" },
      { href: "/investment", label: "Investment" },
    ],
  },
  {
    title: "Company",
    links: [
      { href: "/company", label: "Company" },
      { href: "/insights", label: "Insights" },
      { href: "/employers", label: "Employers" },
    ],
  },
  {
    title: "Get started",
    links: [
      { href: "/demo", label: "Book Demo" },
      { href: "/company/register", label: "Register company" },
      { href: "/company/login", label: "Company log in" },
      { href: "/login", label: "Candidate log in" },
    ],
  },
];

/** The legal pages stay one click from every public page. */
const LEGAL = [
  { href: "/privacy", label: "Privacy" },
  { href: "/terms", label: "Terms" },
];

const LINK =
  "rounded-sm underline-offset-4 hover:text-ink hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring";

/** The public footer: the brand and address beside every public page. */
export function SiteFooter() {
  return (
    <footer className="footer-ink">
      <div className="mx-auto max-w-[90rem] px-6 pt-16 text-sm text-muted-foreground lg:px-10">
        <div className="grid gap-12 lg:grid-cols-2 lg:gap-16">
          <div>
            <Logo variant="full" height={42} href="/" />
            <p className="mt-6 font-display text-3xl leading-tight text-ink">
              Acquire Human Intelligence. Autonomously.
            </p>
            <p className="mt-2 text-base font-medium text-teal-700">
              Evidence-based. Business-matched. Applied agentic AI.
            </p>

            <address className="mt-8 space-y-3 not-italic">
              <p className="flex max-w-md gap-3">
                <MapPin className="mt-0.5 h-4 w-4 shrink-0 text-teal-600" aria-hidden="true" />
                <span>
                  <span className="block font-semibold text-ink">Varpitech Private Limited</span>
                  WeWork, Raheja Mindspace, Hitec City, Hyderabad
                </span>
              </p>
              <p className="flex items-center gap-3">
                <Mail className="h-4 w-4 shrink-0 text-teal-600" aria-hidden="true" />
                <a href={REQUEST_ACCESS_HREF} className={LINK}>
                  contact@vivekium.com
                </a>
              </p>
            </address>
          </div>

          <div className="grid grid-cols-2 gap-8 sm:grid-cols-3 lg:pt-2">
            {COLUMNS.map((column) => (
              <nav key={column.title} aria-label={column.title}>
                <h2 className="text-base font-medium text-ink">{column.title}</h2>
                <ul className="mt-4 space-y-3">
                  {column.links.map((item) => (
                    <li key={item.href}>
                      {item.href === "/company/register" ? (
                        // On the product host (V-51), so a full page load.
                        <a href={item.href} className={LINK}>{item.label}</a>
                      ) : (
                        <Link href={item.href} className={LINK}>
                          {item.label}
                        </Link>
                      )}
                    </li>
                  ))}
                </ul>
              </nav>
            ))}
          </div>
        </div>

        <div className="mt-12 flex flex-col gap-4 border-t border-border py-8 sm:flex-row sm:items-center sm:justify-between">
          <p>&copy; 2026 Vivekium. A Varpitech Private Limited product.</p>
          <div className="flex flex-wrap items-center gap-6">
            <nav aria-label="Legal" className="flex gap-6">
              {LEGAL.map((item) => (
                <Link key={item.href} href={item.href} className={LINK}>
                  {item.label}
                </Link>
              ))}
            </nav>
            <ThemeSwitch />
          </div>
        </div>
      </div>
    </footer>
  );
}
