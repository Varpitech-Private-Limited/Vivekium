import type { Metadata } from "next";
import Link from "next/link";

import { Button } from "@/components/ui/button";
import { publicPageMetadata } from "@/lib/site";

export const metadata: Metadata = publicPageMetadata({
  path: "/investment",
  title: "Investment",
  description:
    "An end-to-end talent acquisition tool with Portable BGV included. You buy reports, and unused reports roll over for three months.",
});

// Hard-coded by the owner's brief; /pricing (live plans) is a separate page.
const PLANS = [
  { name: "Trial", reports: "20", total: "₹9,999 (one-time)", cta: "Start Trial", popular: false },
  { name: "Starter", reports: "48", total: "₹24,000", cta: "Buy Now", popular: false },
  { name: "Growth", reports: "110", total: "₹52,800", cta: "Buy Now", popular: true },
  { name: "Scale", reports: "260", total: "₹1,19,600", cta: "Buy Now", popular: false },
  { name: "Pro", reports: "550", total: "₹2,42,000", cta: "Buy Now", popular: false },
] as const;

const EVERY_PLAN = [
  "Every feature on every plan.",
  "All seven agents included.",
  "No limits on jobs, recruiters or candidates.",
  "Unused reports roll over for three months.",
  "End-to-end talent acquisition tool.",
  "Portable BGV: experience and compensation from the previous two employers.",
] as const;

const CTA_CLASS = "bg-navy-900 text-white hover:bg-navy-900/90 active:bg-navy-900/90";

function PopularBadge() {
  return (
    <span className="rounded-full bg-teal-700 px-2.5 py-0.5 text-xs font-semibold text-white">
      Popular
    </span>
  );
}

export default function InvestmentPage() {
  return (
    <main id="main">
      <div className="mx-auto max-w-6xl px-6 py-16 lg:px-10">
        <p className="type-eyebrow text-teal-700">Investment</p>
        <h1 className="mt-4 type-display">Capacity for the reports you actually need.</h1>
        <p className="mt-6 max-w-3xl type-lead">
          An end-to-end talent acquisition tool with Portable BGV included. No seats. No limits on jobs, recruiters, employees or candidates. You buy reports, and unused reports roll over for three months.
        </p>

        <div className="mt-12 hidden min-[900px]:block">
          <table className="w-full table-fixed border-collapse rounded-2xl border border-border bg-surface text-left">
            <caption className="sr-only">Plans, reports included and total price excluding GST</caption>
            <thead>
              <tr>
                <td className="w-40 border-b border-border p-4" />
                {PLANS.map((plan) => (
                  <th key={plan.name} scope="col" className="border-b border-border p-4 align-bottom text-lg font-semibold text-ink">
                    <span className="flex flex-wrap items-center gap-2">
                      {plan.name}
                      {plan.popular ? <PopularBadge /> : null}
                    </span>
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              <tr>
                <th scope="row" className="border-b border-border p-4 font-medium text-muted-foreground">Reports</th>
                {PLANS.map((plan) => (
                  <td key={plan.name} className="border-b border-border p-4 text-2xl font-semibold text-ink">{plan.reports}</td>
                ))}
              </tr>
              <tr>
                <th scope="row" className="border-b border-border p-4 font-medium text-muted-foreground">Total, excl. GST</th>
                {PLANS.map((plan) => (
                  <td key={plan.name} className="border-b border-border p-4 font-semibold text-ink">{plan.total}</td>
                ))}
              </tr>
              <tr>
                <td className="p-4" />
                {PLANS.map((plan) => (
                  <td key={plan.name} className="p-4">
                    <Button asChild className={CTA_CLASS}>
                      <Link href="/company/register">{plan.cta}</Link>
                    </Button>
                  </td>
                ))}
              </tr>
            </tbody>
          </table>
        </div>

        <ul className="mt-12 grid gap-4 min-[900px]:hidden">
          {PLANS.map((plan) => (
            <li key={plan.name} className="rounded-2xl border border-border bg-surface p-6">
              <div className="flex items-center justify-between gap-3">
                <h2 className="text-lg font-semibold text-ink">{plan.name}</h2>
                {plan.popular ? <PopularBadge /> : null}
              </div>
              <dl className="mt-4 space-y-2">
                <div className="flex justify-between gap-4">
                  <dt className="text-muted-foreground">Reports</dt>
                  <dd className="text-xl font-semibold text-ink">{plan.reports}</dd>
                </div>
                <div className="flex justify-between gap-4">
                  <dt className="text-muted-foreground">Total, excl. GST</dt>
                  <dd className="font-semibold text-ink">{plan.total}</dd>
                </div>
              </dl>
              <Button asChild className={`mt-5 w-full ${CTA_CLASS}`}>
                <Link href="/company/register">{plan.cta}</Link>
              </Button>
            </li>
          ))}
        </ul>

        <section className="mt-12 rounded-2xl border border-border bg-surface p-8">
          <h2 className="text-xl font-semibold text-ink">On every plan</h2>
          <ul className="mt-5 grid gap-3 min-[900px]:grid-cols-2">
            {EVERY_PLAN.map((line) => (
              <li key={line} className="text-ink">{line}</li>
            ))}
          </ul>
          <p className="mt-6 text-muted-foreground">All prices are exclusive of prevailing GST.</p>
        </section>
      </div>
    </main>
  );
}
