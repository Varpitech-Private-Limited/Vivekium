"use client";

// What the platform read in one project: the findings with the file and place
// each came from, and what was not read. The candidate and the hiring team see
// this same component, so neither is shown something the other could not check.
// The shape is `services/projects/context.py::_understood`.

import { Badge } from "@/components/ui/badge";

export type ProjectFinding = {
  kind: string;
  statement: string;
  names: string[];
  path: string;
  location: string | null;
};

type FileNote = { path: string; reason: string | null };

export type ProjectUnderstood = {
  summary: string | null;
  own_words: string | null;
  domains: string[];
  technologies: string[];
  findings: ProjectFinding[];
  read_from: string | null;
  coverage: string | null;
  files_not_read: FileNote[];
  files_read_in_part: FileNote[];
  limits: string[];
  contribution: string | null;
};

/** Findings shown before the rest are folded away. */
const FIRST = 6;

function Part({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <div>
      <p className="text-sm font-medium">{title}</p>
      <div className="mt-1">{children}</div>
    </div>
  );
}

function Findings({ items }: { items: ProjectFinding[] }) {
  return (
    <ul className="divide-y divide-border">
      {items.map((item, index) => (
        <li key={`${item.path}-${item.location}-${index}`} className="py-2 first:pt-0 last:pb-0">
          <p className="break-words">
            {item.statement}
            {item.names.length > 0 ? `: ${item.names.join(", ")}` : ""}
          </p>
          <p className="text-xs [overflow-wrap:anywhere]">
            <span className="font-mono">{item.path}</span>
            {item.location ? `, ${item.location}` : ""}
          </p>
        </li>
      ))}
    </ul>
  );
}

function Notes({ title, items }: { title: string; items: FileNote[] }) {
  if (items.length === 0) return null;
  return (
    <details className="text-sm">
      <summary className="cursor-pointer font-medium">{title}</summary>
      <ul className="mt-1 space-y-1">
        {items.map((item) => (
          <li key={item.path} className="text-xs [overflow-wrap:anywhere]">
            <span className="font-mono">{item.path}</span>
            {item.reason ? `: ${item.reason}` : ""}
          </li>
        ))}
      </ul>
    </details>
  );
}

export function ProjectUnderstoodView({ value }: { value: ProjectUnderstood }) {
  const { findings } = value;
  return (
    <div className="space-y-3 text-sm">
      {value.summary ? <Part title="What it does">{value.summary}</Part> : null}
      {value.own_words ? (
        <Part title="In the project's own words">
          <p className="break-words">{value.own_words}</p>
        </Part>
      ) : null}
      {value.technologies.length > 0 ? (
        <Part title="Languages and technologies seen">
          <div className="flex flex-wrap gap-1.5">
            {value.technologies.map((name) => (
              <Badge key={name} variant="secondary">
                {name}
              </Badge>
            ))}
          </div>
        </Part>
      ) : null}
      {findings.length > 0 ? (
        <Part title="Found in the files">
          <Findings items={findings.slice(0, FIRST)} />
          {findings.length > FIRST ? (
            <details className="mt-2">
              <summary className="cursor-pointer font-medium">Show the rest</summary>
              <div className="mt-2">
                <Findings items={findings.slice(FIRST)} />
              </div>
            </details>
          ) : null}
        </Part>
      ) : null}
      {value.contribution ? <Part title="Who did the work">{value.contribution}</Part> : null}
      {value.read_from || value.coverage || value.limits.length > 0 ? (
        <Part title="What was read">
          <p>{[value.read_from, value.coverage].filter(Boolean).join(" ")}</p>
          {value.limits.length > 0 ? (
            <ul className="mt-1 list-disc space-y-0.5 pl-5">
              {value.limits.map((limit) => (
                <li key={limit}>{limit}</li>
              ))}
            </ul>
          ) : null}
        </Part>
      ) : null}
      <Notes title="Files that were not read" items={value.files_not_read} />
      <Notes title="Files read in part" items={value.files_read_in_part} />
    </div>
  );
}
