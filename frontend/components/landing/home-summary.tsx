import Link from "next/link";

import { Band } from "./band";
import { OverallCard } from "./landing-hero";
import { SAMPLE_CANDIDATES } from "./sample-analysis";

/** Each page with the line that opens it. */
const PAGES = [
  { href: "/why", label: "Why Vivekium", line: "Most systems rank people. You still have to know them." },
  { href: "/report", label: "V-HINT Analysis", line: "One analysis per candidate, in words your leaders can use." },
  { href: "/company", label: "Company", line: "Built by a leader who has sat in the chair." },
  { href: "/investment", label: "Investment", line: "Capacity for the reports you actually need." },
  { href: "/demo", label: "Book Demo", line: "Thirty minutes. One role." },
];

/** The short end of `/`: the fictional sample card beside the way into each page. */
export function HomeSummary() {
  return (
    <Band tone="canvas" labelledBy="summary-title">
      <h2 id="summary-title" className="sr-only">
        Explore Vivekium
      </h2>
      <div className="grid items-start gap-5 min-[920px]:grid-cols-[1.15fr_.85fr] min-[920px]:gap-16">
        <ul className="grid gap-3">
          {PAGES.map((page) => (
            <li key={page.href}>
              <Link
                href={page.href}
                className="block rounded-xl border border-border bg-surface p-5 hover:bg-secondary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
              >
                <span className="type-eyebrow block text-teal-700">{page.label}</span>
                <span className="mt-2 block text-subheading text-ink">{page.line}</span>
              </Link>
            </li>
          ))}
        </ul>
        <OverallCard candidate={SAMPLE_CANDIDATES[0]} label="V-HINT Analysis · Sample · fictional candidate" />
      </div>
    </Band>
  );
}
