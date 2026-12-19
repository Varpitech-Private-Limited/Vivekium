"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { ArrowLeft } from "lucide-react";

import { EmptyState } from "@/components/page-primitives";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { DASHBOARDS, HEALTH_LABEL, type Metric } from "@/lib/demo-sim/intelligence";
import { CompanyPage } from "../../../_components/workspace";

const ROOT = "/demo-sim/company/intelligence";
const TONE = { green: "rating1", amber: "rating3", red: "rating5", no_data: "outline" } as const;

function MetricCard({ metric }: { metric: Metric }) {
  return (
    <article className="flex flex-col rounded-xl border border-border bg-surface p-5 text-sm" aria-label={metric.title}>
      <div className="flex items-start justify-between gap-3">
        <h2 className="font-semibold">{metric.title}</h2>
        <Badge variant={TONE[metric.status]} className="shrink-0">{HEALTH_LABEL[metric.status]}</Badge>
      </div>
      {metric.reason ? (
        <p className="mt-3">No data yet: {metric.reason}</p>
      ) : (
        <p className="mt-3">
          <span className="block text-2xl font-semibold tabular-nums">{metric.value ?? HEALTH_LABEL[metric.status]}</span>
          Sample data
        </p>
      )}
      <dl className="mt-4 space-y-2">
        <div>
          <dt className="font-semibold">Formula</dt>
          <dd className="break-words font-mono text-xs">{metric.formula}</dd>
        </div>
        <div>
          <dt className="font-semibold">Health bands</dt>
          <dd>{metric.thresholds}</dd>
        </div>
        {metric.note ? (
          <div>
            <dt className="font-semibold">How it is measured here</dt>
            <dd>{metric.note}</dd>
          </div>
        ) : null}
      </dl>
    </article>
  );
}

export default function IntelligenceDashboardPage() {
  const { key } = useParams<{ key: string }>();
  const dashboard = DASHBOARDS.find((item) => item.key === key);
  const back = (
    <Button asChild variant="outline">
      <Link href={ROOT}><ArrowLeft aria-hidden="true" /> All dashboards</Link>
    </Button>
  );
  return (
    <CompanyPage
      title={dashboard?.title ?? "Dashboard not found"}
      needs={["view_intelligence_dashboards"]}
      description={dashboard ? `Tier ${dashboard.tier}, ${dashboard.tierTitle}. ${dashboard.description} For ${dashboard.audience}.` : undefined}
      actions={dashboard ? back : null}
    >
      {dashboard ? (
        <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
          {dashboard.metrics.map((metric) => <MetricCard key={metric.id} metric={metric} />)}
        </div>
      ) : (
        <EmptyState title="There is no dashboard at this address" description="It may have been renamed." action={back} />
      )}
    </CompanyPage>
  );
}
