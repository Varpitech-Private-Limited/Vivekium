"use client";

import * as React from "react";
import { Search } from "lucide-react";

import { EmptyState } from "@/components/page-primitives";
import { Input } from "@/components/ui/input";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { day } from "@/lib/demo-sim/format";

export interface CustomerRow {
  id: string;
  name: string;
  industry: string;
  location: string;
  contact: string;
  email: string;
  signedAt: string | null;
}

/** Searchable customers: a table on wide screens, stacked records on narrow ones. */
export function CustomerList({
  rows,
  action,
  empty = { title: "No customers yet", description: "A lead becomes a customer when its agreement is marked as signed." },
}: {
  rows: CustomerRow[];
  /** Buttons for one row. */
  action?: (row: CustomerRow) => React.ReactNode;
  empty?: { title: string; description: string };
}) {
  const [query, setQuery] = React.useState("");
  const words = query.toLowerCase().split(/\s+/).filter(Boolean);
  const shown = rows.filter((row) => words.every((word) => `${row.name} ${row.industry} ${row.location} ${row.contact}`.toLowerCase().includes(word)));
  const signed = (row: CustomerRow) => (row.signedAt ? day(row.signedAt) : "Before this demo");
  return (
    <div>
      <div className="mb-5 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div className="relative sm:w-80">
          <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2" aria-hidden="true" />
          <Input type="search" className="pl-9" value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Company, industry, location or contact" aria-label="Search customers" />
        </div>
        <p className="text-sm tabular-nums" role="status">{shown.length} customer{shown.length === 1 ? "" : "s"}</p>
      </div>
      {shown.length === 0 ? (
        <EmptyState title={rows.length ? "No customers match this search" : empty.title} description={rows.length ? "Try fewer words." : empty.description} />
      ) : (
        <>
          <div className="hidden overflow-x-auto rounded-md border border-border md:block">
            <Table>
              <TableHeader>
                <TableRow>{["Company", "Industry", "Location", "Primary contact", "Agreement signed", ...(action ? ["Actions"] : [])].map((name) => <TableHead key={name}>{name}</TableHead>)}</TableRow>
              </TableHeader>
              <TableBody>
                {shown.map((row) => (
                  <TableRow key={row.id}>
                    <TableCell className="font-medium">{row.name}</TableCell>
                    <TableCell>{row.industry}</TableCell>
                    <TableCell>{row.location}</TableCell>
                    <TableCell>{row.contact}<span className="block text-xs">{row.email}</span></TableCell>
                    <TableCell>{signed(row)}</TableCell>
                    {action ? <TableCell>{action(row)}</TableCell> : null}
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </div>
          <ul className="space-y-3 md:hidden">
            {shown.map((row) => (
              <li key={row.id} className="space-y-1 rounded-xl border border-border bg-surface p-4 text-sm">
                <p className="font-semibold">{row.name}</p>
                <p>{row.industry}, {row.location}</p>
                <p>{row.contact}<span className="block break-all text-xs">{row.email}</span></p>
                <p>Agreement signed: {signed(row)}</p>
                {action ? <div className="pt-2">{action(row)}</div> : null}
              </li>
            ))}
          </ul>
        </>
      )}
    </div>
  );
}
