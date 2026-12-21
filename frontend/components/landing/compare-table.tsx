import type { ReactNode } from "react";

import { cn } from "@/lib/utils";

interface Column {
  name: string;
  art?: ReactNode;
}

/**
 * Two columns side by side, the last drawn as the Vivekium side; a third
 * column in front of them is the row's header. Text wraps inside cells, with
 * no sideways scroll. Below 768 px each row stacks,
 * and every cell carries its column name.
 */
export function CompareTable({
  caption,
  columns,
  rows,
}: {
  caption: string;
  columns: readonly Column[];
  /** One text per column. */
  rows: ReadonlyArray<readonly string[]>;
}) {
  const last = columns.length - 1;
  const headed = columns.length === 3;
  return (
    <table className="w-full table-fixed border-collapse text-left text-ink max-md:block">
      <caption className="sr-only">{caption}</caption>
      {headed ? (
        <colgroup className="max-md:hidden">
          <col className="md:w-[20%]" />
          <col className="md:w-[40%]" />
          <col className="md:w-[40%]" />
        </colgroup>
      ) : null}
      <thead className="max-md:sr-only">
        <tr className="border-b-2 border-ink">
          {columns.map(({ name, art }, i) => (
            <th
              key={name}
              scope="col"
              className={cn("px-6 pb-4 align-bottom font-display text-heading", i === last && "text-teal-700")}
            >
              {art}
              {name}
            </th>
          ))}
        </tr>
      </thead>
      <tbody className="max-md:block">
        {rows.map((cells) => (
          <tr key={cells[0]} className="border-b border-border max-md:block max-md:py-5">
            {cells.map((cell, i) =>
              headed && i === 0 ? (
                <th key={cell} scope="row" className="align-top font-display text-heading max-md:block md:px-6 md:py-6">
                  {cell}
                </th>
              ) : (
                <td
                  key={columns[i].name}
                  className={cn(
                    "align-top text-prose-lg max-md:block md:px-6 md:py-6",
                    i > 0 && "max-md:mt-4",
                    i === last && "md:bg-teal-600/10",
                  )}
                >
                  <span className={cn("mb-1 block text-sm font-semibold md:hidden", i === last && "text-teal-700")}>
                    {columns[i].name}
                  </span>
                  {cell}
                </td>
              ),
            )}
          </tr>
        ))}
      </tbody>
    </table>
  );
}
