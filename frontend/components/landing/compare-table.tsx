import type { ReactNode } from "react";

import { cn } from "@/lib/utils";

interface Column {
  name: string;
  art?: ReactNode;
}

/**
 * Two approaches side by side, the second drawn as the Vivekium side. Text
 * wraps inside cells, with no sideways scroll. Below 768 px each row stacks,
 * and every cell carries its column name.
 */
export function CompareTable({
  caption,
  columns,
  rows,
}: {
  caption: string;
  columns: readonly [Column, Column];
  rows: ReadonlyArray<readonly [string, string]>;
}) {
  return (
    <table className="w-full table-fixed border-collapse text-left text-ink">
      <caption className="sr-only">{caption}</caption>
      <thead className="max-md:sr-only">
        <tr className="border-b-2 border-ink">
          {columns.map(({ name, art }, i) => (
            <th
              key={name}
              scope="col"
              className={cn("px-6 pb-4 align-bottom font-display text-heading", i === 1 && "text-teal-700")}
            >
              {art}
              {name}
            </th>
          ))}
        </tr>
      </thead>
      <tbody>
        {rows.map((cells) => (
          <tr key={cells[0]} className="border-b border-border max-md:block max-md:py-5">
            {cells.map((cell, i) => (
              <td
                key={columns[i].name}
                className={cn(
                  "align-top text-prose-lg max-md:block md:px-6 md:py-6",
                  i === 1 && "max-md:mt-4 md:bg-teal-600/10",
                )}
              >
                <span className={cn("mb-1 block text-sm font-semibold md:hidden", i === 1 && "text-teal-700")}>
                  {columns[i].name}
                </span>
                {cell}
              </td>
            ))}
          </tr>
        ))}
      </tbody>
    </table>
  );
}
