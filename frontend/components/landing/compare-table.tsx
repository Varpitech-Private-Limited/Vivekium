import { cn } from "@/lib/utils";

/**
 * A comparison table for the public site: a row header and two described
 * columns. Fixed column widths, text wraps inside cells, no sideways scroll.
 * Below 768 px each row stacks, and every cell carries its column name.
 */
export function CompareTable({
  caption,
  columns,
  rows,
  emphasis = 2,
}: {
  caption: string;
  /** Three headers: the row header column, then the two content columns. */
  columns: readonly [string, string, string];
  rows: ReadonlyArray<readonly [string, string, string]>;
  /** The column (1 or 2) drawn as the Vivekium side. */
  emphasis?: 1 | 2;
}) {
  return (
    <table className="w-full table-fixed border-collapse text-left text-ink">
      <caption className="sr-only">{caption}</caption>
      <colgroup>
        <col className="md:w-[22%]" />
        <col className="md:w-[39%]" />
        <col className="md:w-[39%]" />
      </colgroup>
      <thead className="max-md:sr-only">
        <tr className="border-b-2 border-ink">
          {columns.map((column, i) => (
            <th
              key={column}
              scope="col"
              className={cn(
                "px-4 pb-4 align-bottom text-base font-semibold",
                i === emphasis && "text-teal-700",
              )}
            >
              {column}
            </th>
          ))}
        </tr>
      </thead>
      <tbody>
        {rows.map(([head, ...cells]) => (
          <tr key={head} className="border-b border-border max-md:block max-md:py-5">
            <th scope="row" className="px-4 py-5 align-top font-display text-subheading font-normal max-md:block max-md:py-0">
              {head}
            </th>
            {cells.map((cell, i) => (
              <td
                key={columns[i + 1]}
                className={cn(
                  "px-4 py-5 align-top text-prose-lg max-md:block max-md:pb-0 max-md:pt-3",
                  i + 1 === emphasis && "md:bg-teal-50/60",
                )}
              >
                <span className="mb-1 block text-sm font-semibold md:hidden">{columns[i + 1]}</span>
                {cell}
              </td>
            ))}
          </tr>
        ))}
      </tbody>
    </table>
  );
}
