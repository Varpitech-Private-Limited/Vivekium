import Link from "next/link";
import { Mail, MapPin } from "lucide-react";

import { Logo } from "@/components/brand";
import { AsciiSkyline } from "@/components/landing/ascii-skyline";
import { ThemeSwitch } from "@/components/landing/theme-switch";
import { REQUEST_ACCESS_HREF } from "@/lib/site";

const COLUMNS = [
  {
    title: "Product",
    links: [
      { href: "/why", label: "Why" },
      { href: "/report", label: "The Report" },
      { href: "/pricing", label: "Pricing" },
      { href: "/docs", label: "Documentation" },
    ],
  },
  {
    title: "Company",
    links: [
      { href: "/company", label: "Company" },
      { href: "/investment", label: "Investment" },
      { href: "/about", label: "About" },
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

/**
 * The public footer: everything to read sits on the left; a gradient ASCII
 * city fills the right and fades into the ink field behind the words.
 */
export function SiteFooter() {
  return (
    <footer className="footer-ink relative isolate overflow-hidden">
      <div className="footer-city pointer-events-none absolute bottom-0 right-0 -z-10">
        <AsciiSkyline />
      </div>

      <div className="mx-auto flex min-h-[max(36rem,40vw)] max-w-[90rem] flex-col px-6 pt-16 text-sm text-muted-foreground lg:px-10">
        <div className="max-w-2xl">
          <Logo variant="full" height={42} href="/" />
          <p className="mt-6 font-display text-3xl leading-tight text-ink">
            Know them before you meet them.
          </p>
          <p className="mt-2 text-base font-medium text-teal-700">Powered by agentic AI</p>
          <p className="mt-4 max-w-md leading-7">
            Vivekium reads what your business needs, assesses every candidate against it, and
            puts a report in your hands that you can defend in the room.
          </p>

          <address className="mt-8 space-y-3 not-italic">
            <p className="flex max-w-md gap-3">
              <MapPin className="mt-0.5 h-4 w-4 shrink-0 text-teal-600" aria-hidden="true" />
              <span>
                <span className="block font-semibold text-ink">Varpitech Private Limited</span>
                WeWork, Tower #9, Floor #13, Raheja Mindspace, Hitec City,
                Hyderabad, 500081
              </span>
            </p>
            <p className="flex items-center gap-3">
              <Mail className="h-4 w-4 shrink-0 text-teal-600" aria-hidden="true" />
              <a href={REQUEST_ACCESS_HREF} className={LINK}>
                contact@vivekium.com
              </a>
            </p>
          </address>

          <div className="mt-10 grid grid-cols-2 gap-8 sm:grid-cols-3">
            {COLUMNS.map((column) => (
              <nav key={column.title} aria-label={column.title}>
                <h2 className="text-base font-medium text-ink">{column.title}</h2>
                <ul className="mt-4 space-y-3">
                  {column.links.map((item) => (
                    <li key={item.href}>
                      <Link href={item.href} className={LINK}>
                        {item.label}
                      </Link>
                    </li>
                  ))}
                </ul>
              </nav>
            ))}
          </div>
        </div>

        <div className="mt-10">
          <ThemeSwitch />
        </div>

        <div className="mt-auto flex max-w-2xl flex-col gap-3 pb-8 pt-12 sm:flex-row sm:items-center sm:justify-between">
          <p>&copy; 2026 Vivekium. A Varpitech Private Limited product.</p>
          <nav aria-label="Legal" className="flex gap-6">
            {LEGAL.map((item) => (
              <Link key={item.href} href={item.href} className={LINK}>
                {item.label}
              </Link>
            ))}
          </nav>
        </div>
      </div>
    </footer>
  );
}
