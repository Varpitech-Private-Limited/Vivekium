"use client";

import * as React from "react";
import { History } from "lucide-react";

import { apiGet } from "@/lib/api";
import type { StaffAuditEntry } from "@/lib/types";
import { Button } from "@/components/ui/button";
import { EmptyState, ErrorState, LoadingRows } from "@/components/page-primitives";

type StaffAuditPage = { entries: StaffAuditEntry[]; has_more: boolean };

/** Every change to the team, newest first, in the server's own words. */
export function StaffAuditLog() {
  const [entries, setEntries] = React.useState<StaffAuditEntry[]>([]);
  const [hasMore, setHasMore] = React.useState(false);
  const [loading, setLoading] = React.useState(true);
  const [error, setError] = React.useState<string | null>(null);

  const load = React.useCallback(async (offset: number) => {
    setLoading(true);
    setError(null);
    try {
      const page = await apiGet<StaffAuditPage>(
        `/companies/me/staff/audit?offset=${offset}`
      );
      setEntries((current) =>
        offset === 0 ? page.entries : [...current, ...page.entries]
      );
      setHasMore(page.has_more);
    } catch (caught) {
      setError(
        caught instanceof Error ? caught.message : "Could not load the audit log."
      );
    } finally {
      setLoading(false);
    }
  }, []);

  React.useEffect(() => {
    void load(0);
  }, [load]);

  return (
    <div className="space-y-4">
      {entries.length > 0 ? (
        <ol aria-label="Team changes, newest first" className="space-y-2">
          {entries.map((entry) => (
            <li
              key={entry.id}
              className="rounded-md border border-border bg-surface px-3 py-2 text-sm"
            >
              <p className="break-words">
                {entry.target_name ? (
                  <>
                    <span className="font-semibold">{entry.target_name}</span>:{" "}
                  </>
                ) : null}
                {entry.summary}
              </p>
              <p className="break-words text-xs">
                By {entry.actor_name},{" "}
                <time dateTime={entry.at}>
                  {new Date(entry.at).toLocaleString(undefined, {
                    dateStyle: "medium",
                    timeStyle: "short",
                  })}
                </time>
              </p>
            </li>
          ))}
        </ol>
      ) : null}
      {error ? (
        <ErrorState
          title="Could not load the audit log"
          description={error}
          action={
            <Button variant="outline" onClick={() => void load(entries.length)}>
              Try again
            </Button>
          }
        />
      ) : loading ? (
        <LoadingRows rows={4} label="Loading audit log" />
      ) : entries.length === 0 ? (
        <EmptyState
          icon={History}
          title="No team changes yet"
          description="Invitations, role changes and account changes will be listed here."
        />
      ) : hasMore ? (
        <Button variant="outline" onClick={() => void load(entries.length)}>
          Show older changes
        </Button>
      ) : null}
    </div>
  );
}
