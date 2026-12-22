// Lists every API path the company, candidate and public pages call, so a test
// can prove the demo backend answers each one. Template parts become ":p".
//
// The demo has no page for Vivekium's own staff, so a file only their pages
// import is left out. Which files those are is read from the imports: a file
// another page also reaches, or no page reaches, still counts.
import { readFileSync, readdirSync, statSync } from "node:fs";
import { dirname, join, relative, resolve } from "node:path";

const ROOTS = ["app", "components", "lib"];
const SKIP = /(\.test\.|demo-sim|demo-backend|[\\/]\(demo\)[\\/]|[\\/]\(public\)[\\/]|node_modules)/;
const CALL = /\b(?:api|apiGet|apiPost|apiPut|apiPatch|apiDelete|apiUpload|apiFetch|apiBaseFor|apiJson|request|get|post|put|patch|del)(?:<[^>()]*>)?\(\s*([`"'])(\/(?:api\/v\d\/)?[a-z][^`"'?#]*)/g;

function walk(dir, out, skip = SKIP) {
  for (const name of readdirSync(dir)) {
    const path = join(dir, name);
    if (skip.test(path)) continue;
    if (statSync(path).isDirectory()) walk(path, out, skip);
    else if (/\.(ts|tsx)$/.test(name)) out.push(path);
  }
  return out;
}

const STAFF_AREA = /^app[\\/](\((super-admin|bd)\)|\(auth\)[\\/]staff)[\\/]/;
const IMPORT = /(?:\bfrom|\bimport)\s*\(?\s*["']((?:@\/|\.)[^"']+)["']/g;

const texts = new Map();
const read = (file) => texts.get(file) ?? texts.set(file, readFileSync(file, "utf8")).get(file);

/** Every file `entries` import, directly or not. */
function reach(root, known, entries) {
  const seen = new Set(entries);
  for (const file of seen) {
    for (const [, target] of read(file).matchAll(IMPORT)) {
      const base = target.startsWith("@/") ? join(root, target.slice(2)) : resolve(dirname(file), target);
      const found = [base, `${base}.ts`, `${base}.tsx`, join(base, "index.ts"), join(base, "index.tsx")].find((path) => known.has(path));
      if (found) seen.add(found);
    }
  }
  return seen;
}

/** The files only the staff pages use. */
export function staffOnlyFiles(root = process.cwd()) {
  const known = new Set(ROOTS.flatMap((dir) => walk(join(root, dir), [], /\.test\.|[\\/]\(demo\)[\\/]/)));
  const pages = [...known].filter((file) => /^app[\\/]/.test(relative(root, file)));
  const isStaff = (file) => STAFF_AREA.test(relative(root, file));
  const others = reach(root, known, pages.filter((file) => !isStaff(file)));
  return new Set([...reach(root, known, pages.filter(isStaff))].filter((file) => !others.has(file)));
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
  const staff = staffOnlyFiles(root);
  for (const dir of ROOTS) {
    for (const file of walk(join(root, dir), [])) {
      if (staff.has(file)) continue;
      const text = read(file);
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
