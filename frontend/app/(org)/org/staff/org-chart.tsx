"use client";

import { Users } from "lucide-react";

import type { OrgChartNode } from "@/lib/types";
import { Button } from "@/components/ui/button";
import { EmptyState, ErrorState, LoadingRows } from "@/components/page-primitives";

function Person({ node }: { node: OrgChartNode }) {
  return (
    <span className="inline-flex min-w-0 flex-col align-middle">
      <span className="break-words font-semibold">{node.name}</span>
      <span className="text-xs">{node.title}</span>
    </span>
  );
}

/** Nested lists, with the platform's own disclosure for each manager: a screen
 * reader hears the levels, and Tab, Enter and Space open and close a branch. */
function Branch({ nodes, label }: { nodes: OrgChartNode[]; label: string }) {
  return (
    <ul aria-label={label} className="space-y-2">
      {nodes.map((node) => (
        <li key={node.id}>
          {node.reports.length > 0 ? (
            <details open>
              <summary className="cursor-pointer rounded-md border border-border bg-surface px-3 py-2 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring">
                <Person node={node} />
              </summary>
              <div className="ml-2 mt-2 border-l border-border pl-3 sm:ml-4 sm:pl-5">
                <Branch nodes={node.reports} label={`Reports to ${node.name}`} />
              </div>
            </details>
          ) : (
            <div className="rounded-md border border-border bg-surface px-3 py-2">
              <Person node={node} />
            </div>
          )}
        </li>
      ))}
    </ul>
  );
}

export function OrgChart({
  chart,
  error,
  onRetry,
}: {
  /** Null while it loads. The Company Owner comes first. */
  chart: OrgChartNode[] | null;
  error: string | null;
  onRetry: () => void;
}) {
  if (error) {
    return (
      <ErrorState
        title="Could not load the org chart"
        description={error}
        action={
          <Button variant="outline" onClick={onRetry}>
            Try again
          </Button>
        }
      />
    );
  }
  if (chart === null) return <LoadingRows rows={4} label="Loading org chart" />;
  if (chart.length === 0) {
    return (
      <EmptyState
        icon={Users}
        title="No one to show yet"
        description="People appear here once they are added to the team."
      />
    );
  }
  const owners = chart.filter((node) => node.role === "client");
  const unplaced = chart.filter((node) => node.role !== "client");
  return (
    <div className="space-y-6">
      {owners.length > 0 ? <Branch nodes={owners} label="Org chart" /> : null}
      {unplaced.length > 0 ? (
        <section className="space-y-2">
          <h2 className="text-subheading font-semibold">No manager set</h2>
          <p className="text-sm">
            Edit a team member and choose who they report to.
          </p>
          <Branch nodes={unplaced} label="No manager set" />
        </section>
      ) : null}
    </div>
  );
}
