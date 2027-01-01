"use client";

/**
 * The job picker shared by the Candidates page and the Dashboard.
 *
 * The chosen job lives in the URL as `?job=<id>`, so a view is linkable and
 * survives a reload. `router.replace`, not `push`: switching jobs is a change
 * of filter, not a new page in the history.
 */

import * as React from "react";
import { usePathname, useRouter, useSearchParams } from "next/navigation";

import { fetchAllJobs } from "@/lib/all-jobs";
import type { Job } from "@/lib/types";
import { cn } from "@/lib/utils";

/** The house look for a native select, matching `Input`. */
export const SELECT_CLASS =
  "h-10 w-full rounded-lg border border-input bg-surface px-3 text-sm transition-[border-color,box-shadow] duration-150 hover:border-field-hover focus:border-brand-600 focus:outline-none focus:ring-2 focus:ring-ring/30";

/**
 * `[job id or "", setter, searched name or "", clear]`, read from and written
 * to `?job=` and `&search=` (the header search's link). Choosing another job
 * drops the name, which belonged to the job it was found in.
 */
export function useJobParam(): [string, (id: string) => void, string, () => void] {
  const router = useRouter();
  const pathname = usePathname();
  const params = useSearchParams();
  const current = params.get("job") ?? "";
  const setJob = React.useCallback(
    (id: string) => {
      const next = new URLSearchParams(params.toString());
      next.delete("search");
      if (id) next.set("job", id);
      else next.delete("job");
      const query = next.toString();
      router.replace(query ? `${pathname}?${query}` : pathname, { scroll: false });
    },
    [params, pathname, router]
  );
  // 100 characters is the most the server takes, and it matches part of a name.
  const search = (params.get("search") ?? "").trim().slice(0, 100);
  return [current, setJob, search, () => setJob(current)];
}

/** The jobs the caller may see, the archived ones last: their candidates can
 *  still be read. The server scopes the list (tenant, then department), so the
 *  picker never offers a job that would answer 404. */
export function useVisibleJobs(): {
  jobs: Job[];
  loading: boolean;
  error: string | null;
  reload: () => void;
} {
  const [jobs, setJobs] = React.useState<Job[]>([]);
  const [loading, setLoading] = React.useState(true);
  const [error, setError] = React.useState<string | null>(null);
  const [attempt, setAttempt] = React.useState(0);
  React.useEffect(() => {
    let active = true;
    const leaving = new AbortController();
    setLoading(true);
    setError(null);
    fetchAllJobs(leaving.signal)
      .then(
        (list) =>
          active &&
          setJobs([...list.filter((job) => !job.archived_at), ...list.filter((job) => job.archived_at)])
      )
      .catch(
        (cause) =>
          active &&
          setError(cause instanceof Error ? cause.message : "Your jobs could not be loaded.")
      )
      .finally(() => active && setLoading(false));
    return () => {
      active = false;
      leaving.abort();
    };
  }, [attempt]);
  return { jobs, loading, error, reload: () => setAttempt((n) => n + 1) };
}

export function JobSelector({
  jobs,
  value,
  onChange,
  allLabel,
  className,
  quietLabel = false,
}: {
  jobs: Job[];
  value: string;
  onChange: (id: string) => void;
  /** When given, an option with this label and an empty value comes first. */
  allLabel?: string;
  className?: string;
  /** The label for screen readers only, where the page title says it. */
  quietLabel?: boolean;
}) {
  const id = React.useId();
  return (
    <div className={cn("flex flex-col gap-1.5", className)}>
      <label htmlFor={id} className={quietLabel ? "sr-only" : "text-sm font-semibold"}>
        Job
      </label>
      <select
        id={id}
        className={SELECT_CLASS}
        value={value}
        onChange={(event) => onChange(event.target.value)}
      >
        {allLabel ? <option value="">{allLabel}</option> : null}
        {jobs.map((job) => (
          <option key={job.id} value={job.id}>
            {[job.title, job.department, job.archived_at && "archived"].filter(Boolean).join(", ")}
          </option>
        ))}
      </select>
    </div>
  );
}
