import { existsSync, readdirSync, readFileSync } from "node:fs";
import { dirname } from "node:path/posix";
import { describe, expect, it } from "vitest";

const GROUPS = ["app/(org)", "app/(candidate)", "app/(super-admin)", "app/(bd)"];
const TITLE = /export const metadata[^]*?\btitle:|export (async )?function generateMetadata/;

const pages = GROUPS.flatMap((group) =>
  readdirSync(group, { recursive: true }).map((file) => `${group}/${String(file).replaceAll("\\", "/")}`),
)
  .filter((file) => file.endsWith("/page.tsx"))
  // A page that only sends the visitor on is never on screen.
  .filter((file) => !/^export default function \w+\(\) \{\s*redirect\(/m.test(readFileSync(file, "utf-8")));

/** The file a page's browser title comes from: itself, or the nearest layout above it. */
function titleSource(page: string): string | null {
  if (TITLE.test(readFileSync(page, "utf-8"))) return page;
  for (let folder = dirname(page); folder !== "app"; folder = dirname(folder)) {
    const layout = `${folder}/layout.tsx`;
    if (existsSync(layout) && TITLE.test(readFileSync(layout, "utf-8"))) return layout;
  }
  return null;
}

describe("browser titles", () => {
  it("every signed-in page has one of its own", () => {
    expect(pages.length).toBeGreaterThan(35);
    const sources = pages.map((page) => [page, titleSource(page)] as const);
    const without = sources.filter(
      ([, source]) => source === null || sources.filter(([, other]) => other === source).length > 1,
    );
    expect(without.map(([page]) => page)).toEqual([]);
  });

  it("a titled layout hands the site name on to the titled pages below it", () => {
    const titled = GROUPS.flatMap((group) =>
      readdirSync(group, { recursive: true }).map((file) => `${group}/${String(file).replaceAll("\\", "/")}`),
    ).filter((file) => /\/(layout|page)\.tsx$/.test(file) && TITLE.test(readFileSync(file, "utf-8")));
    const dropping = titled.filter(
      (file) =>
        file.endsWith("/layout.tsx") &&
        !readFileSync(file, "utf-8").includes("template:") &&
        titled.some((other) => dirname(other) !== dirname(file) && other.startsWith(`${dirname(file)}/`)),
    );
    expect(dropping).toEqual([]);
  });
});
