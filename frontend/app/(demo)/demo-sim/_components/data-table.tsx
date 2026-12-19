import * as React from "react";

import { RowCard } from "@/components/page-primitives";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";

/** Rows as a table on wide screens and as one card each on narrow ones. The first cell names the row. */
export function DataTable({ label, columns, rows }: { label: string; columns: React.ReactNode[]; rows: { key: string; cells: React.ReactNode[] }[] }) {
  return (
    <>
      <div className="hidden md:block">
        <Table label={label}>
          <TableHeader>
            <TableRow>{columns.map((column, index) => <TableHead key={index}>{column}</TableHead>)}</TableRow>
          </TableHeader>
          <TableBody>
            {rows.map((row) => (
              <TableRow key={row.key}>
                {row.cells.map((cell, index) => <TableCell key={index} className={index === 0 ? "font-semibold" : undefined}>{cell}</TableCell>)}
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </div>
      <ul className="space-y-3 md:hidden" aria-label={label}>
        {rows.map((row) => (
          <li key={row.key}>
            <RowCard title={<span className="block whitespace-normal break-words">{row.cells[0]}</span>}>
              <dl className="space-y-2 text-sm">
                {row.cells.slice(1).map((cell, index) => (
                  <div key={index} className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1">
                    <dt>{columns[index + 1]}</dt>
                    <dd className="min-w-0 break-words font-medium">{cell}</dd>
                  </div>
                ))}
              </dl>
            </RowCard>
          </li>
        ))}
      </ul>
    </>
  );
}
