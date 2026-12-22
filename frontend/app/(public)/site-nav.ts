/**
 * The site's navigation, once: the header opens these groups as menus, the
 * footer shows them open. Labels and destinations therefore cannot differ
 * (website specification section 4, register W-88).
 */
export const HOME = { href: "/", label: "Home" };

export const GROUPS = [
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

/** In the footer only. */
export const LEGAL = {
  title: "Legal",
  links: [
    { href: "/privacy", label: "Privacy & Refund Policy" },
    { href: "/terms", label: "Terms" },
  ],
};
