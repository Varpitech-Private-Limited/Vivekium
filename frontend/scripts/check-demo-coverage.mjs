#!/usr/bin/env node
// Every real page must have a row in docs/DEMO_COVERAGE.md, and a row marked
// `built` must point at a demo page that exists. A `pending` row fails too.
//   node frontend/scripts/check-demo-coverage.mjs
import { existsSync, readFileSync, readdirSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

const repo = resolve(dirname(fileURLToPath(import.meta.url)), "..", "..");
const app = join(repo, "frontend", "app");
const STATUSES = ["built", "pending", "public"];

/** Routes of every page.tsx under `dir`, with route groups left out of the address. */
export function realRoutes(dir = app, route = "") {
  return readdirSync(dir, { withFileTypes: true }).flatMap((entry) => {
    if (entry.name === "page.tsx") return [route || "/"];
    if (!entry.isDirectory() || entry.name === "(demo)") return [];
    const part = /^\(.*\)$/.test(entry.name) ? "" : `/${entry.name}`;
    return realRoutes(join(dir, entry.name), route + part);
  });
}

/** Table rows as { real, status, demo }. Only rows whose first cell is a `route` count. */
export function parseRows(markdown) {
  return markdown.split(/\r?\n/).flatMap((line) => {
    const cells = line.split("|").map((cell) => cell.trim().replaceAll("`", ""));
    return cells.length >= 6 && cells[1].startsWith("/") ? [{ real: cells[1], status: cells[2], demo: cells[3], note: cells[4] }] : [];
  });
}

const demoPage = (route) => join(app, "(demo)", ...route.split("/").filter(Boolean), "page.tsx");

export function check(routes, rows, exists = (route) => existsSync(demoPage(route))) {
  const problems = [];
  const counts = new Map();
  for (const row of rows) counts.set(row.real, (counts.get(row.real) ?? 0) + 1);
  for (const route of routes) {
    if (!counts.has(route)) problems.push(`${route} has no row`);
    else if (counts.get(route) > 1) problems.push(`${route} has more than one row`);
  }
  for (const { real, status, demo, note } of rows) {
    if (!STATUSES.includes(status)) problems.push(`${real} has the status "${status}", not one of ${STATUSES.join(", ")}`);
    else if (status === "public" ? !note : !demo.startsWith("/demo-sim")) problems.push(`${real} does not say ${status === "public" ? "why it is left out" : "which demo page covers it"}`);
    else if (status === "built" && !exists(demo)) problems.push(`${real} points to ${demo}, which does not exist`);
  }
  return {
    problems,
    pending: rows.filter((row) => row.status === "pending"),
    stale: rows.filter((row) => !routes.includes(row.real)).map((row) => row.real),
  };
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const routes = realRoutes();
  const rows = parseRows(readFileSync(join(repo, "docs", "DEMO_COVERAGE.md"), "utf8"));
  const { problems, pending, stale } = check(routes, rows);
  console.log(`${routes.length} real pages, ${rows.length} rows, ${rows.filter((row) => row.status === "built").length} built, ${pending.length} pending`);
  for (const row of pending) console.log(`  pending: ${row.real} -> ${row.demo}`);
  for (const route of stale) console.log(`  note: ${route} has a row but is not a page in this tree`);
  for (const problem of problems) console.error(`  FAIL: ${problem}`);
  if (routes.length < 40) {
    console.error(`  FAIL: only ${routes.length} real pages were found, so the scan is broken`);
    process.exit(1);
  }
  // The demo covers every page since 2026-12-20; a new page ships with its twin.
  process.exit(problems.length || pending.length ? 1 : 0);
}
