"use client";

import { AlertTriangle } from "lucide-react";

import { Section } from "@/components/page-primitives";
import { COST_FLAG, costSummary, type CostRow } from "@/lib/demo-sim/provider";
import { useDemo } from "@/lib/demo-sim/store";
import { inr } from "@/lib/demo-sim/workspace";
import { DataTable } from "../../_components/data-table";
import { DemoPage } from "../../_components/demo-shell";

/** With nothing finished there is no cost to state, which is not the same as costing nothing. */
const average = (row: CostRow) => (row.assessments ? inr(row.total / row.assessments) : "Not measured");
const total = (row: CostRow) => (row.assessments ? inr(row.total) : "Not measured");

function CostTable({ title, first, rows }: { title: string; first: string; rows: CostRow[] }) {
  return (
    <section className="space-y-3">
      <h2 className="text-subheading font-semibold">{title}</h2>
      <DataTable
        label={title}
        columns={[first, "Assessments", "Average each", "Total"]}
        rows={rows.map((row) => ({ key: row.name, cells: [row.name, row.assessments, average(row), total(row)] }))}
      />
    </section>
  );
}

export default function ProviderCostPage() {
  const cost = costSummary(useDemo());
  const over = cost.total.total > COST_FLAG * cost.total.assessments;
  const figures: [string, string][] = [
    ["Finished assessments", String(cost.total.assessments)],
    ["Average each", average(cost.total)],
    ["Total", total(cost.total)],
  ];
  return (
    <DemoPage title="Assessment cost" description="What finished assessments cost the platform to run. Every figure is sample data, made from invented unit costs.">
      <div className="space-y-8">
        {over ? (
          <div role="status" className="flex items-start gap-3 rounded-xl border border-border bg-surface p-4 text-sm">
            <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0" aria-hidden="true" />
            <p>
              <span className="block font-semibold">The average assessment is above {inr(COST_FLAG)}</span>
              This is a flag, not a limit. Nothing in the product refuses work because of it.
            </p>
          </div>
        ) : null}
        <Section title="All sample assessments">
          <dl className="grid gap-6 sm:grid-cols-3">
            {figures.map(([label, value]) => (
              <div key={label}>
                <dt className="text-sm">{label}</dt>
                <dd className="text-2xl font-semibold tabular-nums">{value}</dd>
              </div>
            ))}
          </dl>
          <p className="mt-5 text-sm">Finish an assessment in the candidate portal and these figures change.</p>
        </Section>
        <CostTable title="By role type" first="Role type" rows={cost.byKind} />
        <CostTable title="By customer" first="Customer" rows={cost.byCustomer} />
      </div>
    </DemoPage>
  );
}
