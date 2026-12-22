// Lists every API path the product's own code calls, so a test can prove the
// demo backend answers each one. Template parts become ":p".
import { readFileSync, readdirSync, statSync } from "node:fs";
import { join, relative } from "node:path";

const ROOTS = ["app", "components", "lib"];
const SKIP = /(\.test\.|demo-sim|demo-backend|[\\/]\(demo\)[\\/]|[\\/]\(public\)[\\/]|node_modules)/;
const CALL = /\b(?:api|apiGet|apiPost|apiPut|apiPatch|apiDelete|apiUpload|apiFetch|apiBaseFor|apiJson|request|get|post|put|patch|del)(?:<[^>()]*>)?\(\s*([`"'])(\/(?:api\/v\d\/)?[a-z][^`"'?#]*)/g;

function walk(dir, out) {
  for (const name of readdirSync(dir)) {
    const path = join(dir, name);
    if (SKIP.test(path)) continue;
    if (statSync(path).isDirectory()) walk(path, out);
    else if (/\.(ts|tsx)$/.test(name)) out.push(path);
  }
  return out;
}

export function normalise(path) {
  return path
    .replace(/\$\{[^}]*\}/g, ":p")
    // A template part joined to a segment is a query string or suffix: drop it.
    .replace(/([^/]):p$/, "$1")
    .replace(/^\/api\/v1(?=\/)/, "")
    .replace(/\/+$/, "") || "/";
}

export function listEndpoints(root = process.cwd()) {
  const found = new Map();
  for (const dir of ROOTS) {
    for (const file of walk(join(root, dir), [])) {
      const text = readFileSync(file, "utf8");
      for (const match of text.matchAll(CALL)) {
        const path = normalise(match[2]);
        if (path.startsWith("/_next") || path.startsWith("/demo")) continue;
        if (!found.has(path)) found.set(path, relative(root, file).replace(/\\/g, "/"));
      }
    }
  }
  return [...found.entries()].sort(([a], [b]) => a.localeCompare(b)).map(([path, file]) => ({ path, file }));
}

if (process.argv[1] && process.argv[1].endsWith("endpoints.mjs")) {
  for (const { path, file } of listEndpoints()) console.log(`${path}\t${file}`);
}
