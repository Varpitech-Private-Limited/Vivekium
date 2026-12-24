/**
 * The public site's navigation, once (owner brief 2026-12-24, "Navigation,
 * footer and pages to hide"). Six items replace the old Product, Company and
 * Start menus; /insights and /clients are hidden and appear nowhere here.
 */
export const NAV = [
  { href: "/", label: "Home" },
  { href: "/why", label: "Why and How" },
  { href: "/report", label: "V-HINT Analysis" },
  { href: "/humalligence", label: "Humalligence Lab" },
  { href: "/pricing", label: "Pricing" },
  { href: "/company", label: "Company" },
] as const;

/** Unchanged from the live site: a plain link to the sign-in page. */
export const LOGIN = { href: "/login", label: "Login" } as const;

export const BOOK_DEMO = { href: "/demo", label: "Book Demo" } as const;

export const FOOTER_COLUMNS = [
  {
    title: "Product",
    links: [
      { href: "/why", label: "Why and How" },
      { href: "/report", label: "V-HINT Analysis" },
      { href: "/pricing", label: "Pricing" },
      { href: "/#faq", label: "FAQ" },
    ],
  },
  {
    title: "Company",
    links: [
      { href: "/company", label: "Varpitech" },
      { href: "/humalligence", label: "Humalligence Lab" },
      { href: "/company#contact", label: "Contact" },
      { href: "/demo", label: "Book Demo" },
    ],
  },
  {
    title: "Legal",
    links: [
      { href: "/privacy", label: "Privacy and Refund Policy" },
      { href: "/terms", label: "Terms" },
    ],
  },
] as const;
