"use client";

/**
 * The search field in the signed-in header (owner 2026-12-21, W-71).
 *
 * Pages come from the navigation this person was given, matched here, so a
 * page they cannot open is never offered. In the company workspace, jobs and
 * candidates come from `GET /search` (Postgres trigram matching, scoped by the
 * server exactly as the Jobs list and the Candidate Dashboard are). Arrow keys
 * move, Enter opens, Escape closes.
 */
import * as React from "react";
import { useRouter } from "next/navigation";
import { Briefcase, FileText, Search, UserRound, type LucideIcon } from "lucide-react";

import type { NavItem } from "@/components/app-shell";
import { apiGet } from "@/lib/api";
import { cn } from "@/lib/utils";

interface SearchOut {
  jobs: { id: string; title: string; archived: boolean }[];
  candidates: { candidate_id: string; name: string; job_id: string; job_title: string }[];
}

interface Hit {
  key: string;
  group: "Pages" | "Jobs" | "Candidates";
  label: string;
  detail?: string;
  href: string;
  icon: LucideIcon;
}

/** Letters in order, gaps allowed, so "cmpro" finds "Company Profile". Lower is better; null is no match. */
export function fuzzyScore(query: string, text: string): number | null {
  const q = query.toLowerCase().replace(/\s+/g, "");
  const t = text.toLowerCase();
  if (!q) return null;
  const at = t.indexOf(q);
  if (at >= 0) return at;
  let position = -1;
  let gaps = 0;
  for (const letter of q) {
    const next = t.indexOf(letter, position + 1);
    if (next < 0) return null;
    gaps += next - position - 1;
    position = next;
  }
  return 100 + gaps;
}

export function matchPages(query: string, nav: NavItem[]): NavItem[] {
  return nav
    .map((item) => ({ item, score: fuzzyScore(query, item.label) }))
    .filter((entry): entry is { item: NavItem; score: number } => entry.score !== null)
    .sort((a, b) => a.score - b.score)
    .map((entry) => entry.item);
}

export function WorkspaceSearch({
  nav,
  searchRecords = false,
  className,
}: {
  nav: NavItem[];
  /** Whether jobs and candidates are searched too (the company workspace). */
  searchRecords?: boolean;
  className?: string;
}) {
  const router = useRouter();
  const listId = React.useId();
  const [query, setQuery] = React.useState("");
  const [open, setOpen] = React.useState(false);
  const [active, setActive] = React.useState(0);
  const [records, setRecords] = React.useState<SearchOut | null>(null);
  const [failed, setFailed] = React.useState(false);
  const trimmed = query.trim();

  React.useEffect(() => {
    setRecords(null);
    setFailed(false);
    if (!searchRecords || trimmed.length < 2) return;
    let live = true;
    const timer = window.setTimeout(() => {
      apiGet<SearchOut>(`/search?q=${encodeURIComponent(trimmed)}`)
        .then((found) => live && setRecords(found))
        .catch(() => live && setFailed(true));
    }, 200);
    return () => {
      live = false;
      window.clearTimeout(timer);
    };
  }, [trimmed, searchRecords]);

  const hits: Hit[] = React.useMemo(() => {
    if (!trimmed) return [];
    const pages: Hit[] = matchPages(trimmed, nav).map((item) => ({
      key: `page:${item.href}`,
      group: "Pages",
      label: item.label,
      href: item.href,
      icon: item.icon ?? FileText,
    }));
    const jobs: Hit[] = (records?.jobs ?? []).map((job) => ({
      key: `job:${job.id}`,
      group: "Jobs",
      label: job.title,
      detail: job.archived ? "Archived" : undefined,
      href: `/org/jobs/${job.id}`,
      icon: Briefcase,
    }));
    const candidates: Hit[] = (records?.candidates ?? []).map((person) => ({
      key: `candidate:${person.candidate_id}`,
      group: "Candidates",
      label: person.name,
      detail: person.job_title,
      href: `/org/candidates?job=${person.job_id}&search=${encodeURIComponent(person.name)}`,
      icon: UserRound,
    }));
    return [...pages, ...jobs, ...candidates];
  }, [trimmed, nav, records]);

  React.useEffect(() => setActive(0), [hits.length]);

  const go = (hit: Hit) => {
    setOpen(false);
    setQuery("");
    router.push(hit.href);
  };

  const onKeyDown = (event: React.KeyboardEvent<HTMLInputElement>) => {
    if (event.key === "Escape") {
      setOpen(false);
      return;
    }
    if (!hits.length) return;
    if (event.key === "ArrowDown") {
      event.preventDefault();
      setOpen(true);
      setActive((index) => (index + 1) % hits.length);
    } else if (event.key === "ArrowUp") {
      event.preventDefault();
      setActive((index) => (index - 1 + hits.length) % hits.length);
    } else if (event.key === "Enter") {
      event.preventDefault();
      go(hits[active]);
    }
  };

  const showList = open && trimmed.length > 0;
  const optionId = (index: number) => `${listId}-option-${index}`;

  return (
    <div className={cn("relative w-full max-w-xl", className)}>
      <Search
        className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2"
        aria-hidden="true"
      />
      <input
        type="search"
        role="combobox"
        aria-expanded={showList}
        aria-controls={listId}
        aria-autocomplete="list"
        aria-activedescendant={showList && hits.length ? optionId(active) : undefined}
        aria-label={searchRecords ? "Search pages, jobs and candidates" : "Search pages"}
        placeholder={searchRecords ? "Search pages, jobs and candidates" : "Search pages"}
        value={query}
        onChange={(event) => {
          setQuery(event.target.value);
          setOpen(true);
        }}
        onFocus={() => setOpen(true)}
        onBlur={() => setOpen(false)}
        onKeyDown={onKeyDown}
        className="h-10 w-full rounded-lg border border-input bg-surface pl-9 pr-3 text-sm placeholder:text-muted-foreground hover:border-field-hover focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
      />
      {showList ? (
        <div className="absolute inset-x-0 top-full z-50 mt-1 overflow-hidden rounded-xl border border-border bg-surface shadow-card">
          <ul id={listId} role="listbox" aria-label="Results" className="max-h-96 overflow-y-auto p-1">
            {hits.map((hit, index) => (
              <React.Fragment key={hit.key}>
                {index === 0 || hits[index - 1].group !== hit.group ? (
                  <li role="presentation" className="px-3 pb-1 pt-2 text-meta font-semibold">
                    {hit.group}
                  </li>
                ) : null}
                <li
                  id={optionId(index)}
                  role="option"
                  aria-selected={index === active}
                  // mousedown, so the input's blur does not close the list first.
                  onMouseDown={(event) => {
                    event.preventDefault();
                    go(hit);
                  }}
                  onMouseEnter={() => setActive(index)}
                  className={cn(
                    "flex cursor-pointer items-center gap-3 rounded-lg px-3 py-2 text-sm",
                    index === active && "bg-secondary"
                  )}
                >
                  <hit.icon className="h-4 w-4 shrink-0" aria-hidden="true" />
                  <span className="min-w-0 truncate font-medium">{hit.label}</span>
                  {hit.detail ? <span className="ml-auto truncate text-meta">{hit.detail}</span> : null}
                </li>
              </React.Fragment>
            ))}
          </ul>
          {hits.length === 0 ? (
            <p className="px-4 py-3 text-sm">
              {failed ? "Jobs and candidates could not be searched. Pages still can." : "No matches"}
            </p>
          ) : null}
        </div>
      ) : null}
    </div>
  );
}
