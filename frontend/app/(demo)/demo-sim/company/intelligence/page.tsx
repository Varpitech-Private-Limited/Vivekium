"use client";

import Link from "next/link";
import { AlertTriangle, ArrowRight } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { ALERTS, HEALTH_LABEL, TIERS, type Dashboard } from "@/lib/demo-sim/intelligence";
import { CompanyPage } from "../../_components/workspace";

const ROOT = "/demo-sim/company/intelligence";

function measured({ metrics }: Dashboard): string {
  const ready = metrics.filter((metric) => metric.status !== "no_data").length;
  if (ready === metrics.length) return "All metrics measurable";
  return ready === 0 ? "Awaiting data sources" : `${ready} of ${metrics.length} metrics measurable`;
}

export default function IntelligencePage() {
  return (
    <CompanyPage
      title="Talent Intelligence"
      needs={["view_intelligence_dashboards"]}
      description="Eighteen operational dashboards across four tiers. Every reading is sample data. A metric without a data source says so plainly."
    >
      <section aria-label="Alerts" className="mb-10">
        <h2 className="mb-3 type-eyebrow">Alerts, sample data</h2>
        <ul className="space-y-2">
          {ALERTS.map((alert) => (
            <li key={alert.id}>
              <Link
                href={`${ROOT}/${alert.dashboard.key}`}
                className="flex items-start gap-3 rounded-lg border border-border bg-surface p-3 text-sm hover:bg-secondary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
              >
                <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
                <span className="min-w-0">
                  <span className="block font-semibold">{alert.title}: {HEALTH_LABEL[alert.status]}</span>
                  {alert.value ? `The sample reading is ${alert.value}. ` : ""}{alert.thresholds}.
                </span>
              </Link>
            </li>
          ))}
        </ul>
      </section>
      {TIERS.map((tier) => (
        <section key={tier.tier} className="mb-10" aria-label={tier.title}>
          <h2 className="mb-3 type-eyebrow">Tier {tier.tier}: {tier.title}</h2>
          <ul className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
            {tier.dashboards.map((item) => (
              <li key={item.key}>
                <Link
                  href={`${ROOT}/${item.key}`}
                  className="flex h-full flex-col rounded-xl border border-border bg-surface p-4 text-sm hover:border-field-hover hover:bg-secondary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                >
                  <span className="flex items-start justify-between gap-2 font-semibold">
                    {item.title}
                    <ArrowRight className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
                  </span>
                  <span className="mt-2 flex-1">{item.description}</span>
                  <span className="mt-3 flex flex-wrap items-center gap-2 text-xs">
                    <Badge variant="outline">{measured(item)}</Badge>
                    {item.audience}
                  </span>
                </Link>
              </li>
            ))}
          </ul>
        </section>
      ))}
    </CompanyPage>
  );
}
