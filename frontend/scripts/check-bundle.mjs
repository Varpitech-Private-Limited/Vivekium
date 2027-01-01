#!/usr/bin/env node
/**
 * The JavaScript budget: how much a first visit to each kind of page may
 * download, in KB after gzip. Run it after `npm run build`; it reads the list
 * of first-load files Next writes for every route, and exits non-zero when a
 * page is over its budget or belongs to no group.
 *
 * Each budget is the largest page of its group on 2027-01-02 and about a tenth
 * more. Raise one only for something a visitor needs at once; the usual cure
 * is an `import()` where the code is used, as in lib/firebase-lazy.ts.
 */
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { gzipSync } from "node:zlib";

/** The first prefix that matches decides. */
const BUDGETS = [
  ["the company workspace", 300, ["/org"]],
  ["the candidate portal", 298, ["/portal"]],
  ["the staff consoles", 273, ["/admin", "/bd"]],
  ["the demo's hub", 323, ["/demo-sim"]],
  ["sign-in and sign-up", 200, ["/login", "/staff/login", "/register", "/company/login", "/company/register", "/join"]],
  ["the public application page", 218, ["/apply"]],
  ["pages opened from an email", 190, ["/assessments/invite", "/verify-employment", "/keep-profile"]],
  [
    "the public site",
    186,
    ["/", "/pricing", "/why", "/report", "/demo", "/clients", "/company", "/employers", "/humalligence", "/insights", "/privacy", "/terms", "/_not-found"],
  ],
];

const root = join(dirname(fileURLToPath(import.meta.url)), "..");
const routes = JSON.parse(readFileSync(join(root, ".next/diagnostics/route-bundle-stats.json"), "utf8"));
const sizes = new Map();
const size = (file) => {
  if (!sizes.has(file)) sizes.set(file, gzipSync(readFileSync(join(root, file))).length);
  return sizes.get(file);
};
const under = (route, prefix) => route === prefix || route.startsWith(`${prefix}/`);

const largest = new Map();
const problems = [];
for (const { route, firstLoadChunkPaths } of routes) {
  const kb = firstLoadChunkPaths.reduce((sum, file) => sum + size(file), 0) / 1024;
  const group = BUDGETS.find(([, , prefixes]) => prefixes.some((prefix) => under(route, prefix)));
  if (!group) {
    problems.push(`${route} is in no group: add it to BUDGETS in scripts/check-bundle.mjs`);
    continue;
  }
  const [name, budget] = group;
  if (kb > (largest.get(name)?.kb ?? 0)) largest.set(name, { route, kb, budget });
  if (kb > budget) problems.push(`${route} loads ${kb.toFixed(1)} KB, over the ${budget} KB for ${name}`);
}
if (!routes.length) problems.push("the build listed no route");

for (const [name, { route, kb, budget }] of largest) {
  console.log(`${kb.toFixed(1).padStart(6)} of ${budget} KB  ${name} (largest: ${route})`);
}
if (problems.length) {
  console.error(`\n${problems.join("\n")}`);
  process.exit(1);
}
