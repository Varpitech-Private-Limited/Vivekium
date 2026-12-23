// Lists every API call the company, candidate and public pages can make, as
// { method, path, file }, so a test can prove the demo backend answers each
// one. Template parts become ":p".
//
// The calls are read from the syntax tree, not by pattern: a path held in a
// constant, chosen by a condition, built by a helper or passed down as an
// argument or a prop is followed to where it is written. A call whose path
// cannot be read is returned in `unread`, and the test fails on it, so a call
// can never be missed quietly.
//
// Only files a company, candidate or public page imports are read. The demo has
// no page for Vivekium's own staff, so what only their pages import is left out.
import { readFileSync, readdirSync, statSync } from "node:fs";
import { dirname, join, relative, resolve } from "node:path";
import ts from "typescript";

const ROOTS = ["app", "components", "lib"];
const SKIP = /\.test\.|[\\/]\(demo\)[\\/]|[\\/]demo-(sim|backend)[\\/]|[\\/]app[\\/]api[\\/]|[\\/]demo[\\/]slots[\\/]|node_modules/;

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

/** The file an import names, or undefined for a package. */
function target(root, known, from, name) {
  if (!name.startsWith("@/") && !name.startsWith(".")) return undefined;
  const base = name.startsWith("@/") ? join(root, name.slice(2)) : resolve(dirname(from), name);
  return [base, `${base}.ts`, `${base}.tsx`, join(base, "index.ts"), join(base, "index.tsx")].find((path) => known.has(path));
}

/** Every file `entries` import, directly or not. */
function reach(root, known, entries) {
  const seen = new Set(entries);
  for (const file of seen) {
    for (const [, name] of read(file).matchAll(IMPORT)) {
      const found = target(root, known, file, name);
      if (found) seen.add(found);
    }
  }
  return seen;
}

/** The files the staff pages use, and the files every other page uses. */
function areas(root) {
  const known = new Set(ROOTS.flatMap((dir) => walk(join(root, dir), [], /\.test\.|[\\/]\(demo\)[\\/]/)));
  const pages = [...known].filter((file) => /^app[\\/]/.test(relative(root, file)));
  const isStaff = (file) => STAFF_AREA.test(relative(root, file));
  return { staff: reach(root, known, pages.filter(isStaff)), others: reach(root, known, pages.filter((file) => !isStaff(file))) };
}

/** The files only the staff pages use. */
export function staffOnlyFiles(root = process.cwd()) {
  const { staff, others } = areas(root);
  return new Set([...staff].filter((file) => !others.has(file)));
}

/** The functions that send a request, and the method each one sends. */
const SENDERS = {
  apiGet: "GET", apiPost: "POST", apiPut: "PUT", apiPatch: "PATCH", apiDelete: "DELETE", apiUpload: "POST",
  api: null, apiFetch: null, rawFetch: null, fetch: null,
};
const SENDER_FILE = /[\\/]lib[\\/]api\.ts$/;
const DEPTH = 8;

/** A readable path without its query, or null. */
export function normalise(path) {
  const clean = path
    .replace(/[?#].*$/, "")
    // A template part joined to a segment is a query string or suffix: drop it.
    .replace(/([^/]):p$/, "$1")
    .replace(/^\/api\/v1(?=\/)/, "")
    .replace(/\/+$/, "");
  return /^\/[a-z_]/.test(clean) ? clean : null;
}

function scan(root) {
  const { others } = areas(root);
  const files = ROOTS.flatMap((dir) => walk(join(root, dir), [])).filter((file) => others.has(file));
  const slashed = (file) => file.replace(/\\/g, "/");
  const real = new Map(files.map((file) => [slashed(file), file]));
  const known = new Set(files);
  const options = { noLib: true, types: [], jsx: ts.JsxEmit.Preserve, target: ts.ScriptTarget.ESNext, module: ts.ModuleKind.ESNext };
  const program = ts.createProgram([...real.keys()], options, {
    getSourceFile: (name, language) => (real.has(name) ? ts.createSourceFile(name, read(real.get(name)), language, true) : undefined),
    getDefaultLibFileName: () => "lib.d.ts",
    getCurrentDirectory: () => slashed(root),
    getCanonicalFileName: (name) => name,
    useCaseSensitiveFileNames: () => true,
    getNewLine: () => "\n",
    writeFile: () => undefined,
    fileExists: (name) => real.has(name),
    readFile: (name) => (real.has(name) ? read(real.get(name)) : undefined),
    // Only the project's own files; a package holds no call of ours.
    resolveModuleNames: (names, from) =>
      names.map((name) => {
        const found = target(root, known, real.get(from), name);
        return found && { resolvedFileName: slashed(found), extension: found.endsWith("x") ? ".tsx" : ".ts" };
      }),
  });
  const checker = program.getTypeChecker();

  const symbolOf = (node) => {
    const symbol = checker.getSymbolAtLocation(node);
    return symbol && symbol.flags & ts.SymbolFlags.Alias ? checker.getAliasedSymbol(symbol) : symbol;
  };
  const declarationOf = (node) => {
    const symbol = ts.isShorthandPropertyAssignment(node.parent) ? checker.getShorthandAssignmentValueSymbol(node.parent) : symbolOf(node);
    return symbol?.valueDeclaration ?? symbol?.declarations?.[0];
  };
  const functionOf = (declaration) => {
    if (!declaration) return undefined;
    if (ts.isFunctionLike(declaration)) return declaration;
    const value = declaration.initializer;
    if (value && (ts.isArrowFunction(value) || ts.isFunctionExpression(value))) return value;
    // useCallback(fn, deps) and the like.
    const inner = value && ts.isCallExpression(value) && value.arguments[0];
    return inner && (ts.isArrowFunction(inner) || ts.isFunctionExpression(inner)) ? inner : undefined;
  };

  // Every call and every JSX element, by the function or component it names.
  const uses = new Map();
  const sent = [];
  const visit = (node) => {
    const called = ts.isCallExpression(node) ? node.expression : ts.isJsxOpeningLikeElement(node) ? node.tagName : undefined;
    if (called) {
      const name = ts.isPropertyAccessExpression(called) ? called.name : called;
      const made = functionOf(declarationOf(name));
      if (made) uses.set(made, [...(uses.get(made) ?? []), node]);
      if (ts.isCallExpression(node) && ts.isIdentifier(called) && called.text in SENDERS) sent.push(node);
    }
    // A plain link or image address: `${API_BASE}/...`.
    if (ts.isTemplateExpression(node) && !node.head.text && /^(API_BASE$|apiBaseFor\()/.test(node.templateSpans[0].expression.getText())) {
      if (!(ts.isCallExpression(node.parent) && node.parent.expression.getText() === "fetch")) sent.push(node);
    }
    ts.forEachChild(node, visit);
  };
  for (const file of program.getSourceFiles()) visit(file);

  const join2 = (left, right) => left.flatMap((a) => right.map((b) => a + b));
  const all = (nodes, depth) => [...new Set(nodes.flatMap((node) => values(node, depth)))];

  /** What each parameter was given, for the one use of its function being read. */
  const bound = new Map();
  const withArguments = (made, use, then) => {
    const given = made.parameters.map((parameter, index) => [parameter, values(use.arguments[index] ?? parameter.initializer, 1, "")]);
    const before = new Map(bound);
    for (const [parameter, held] of given) bound.set(parameter, held);
    const result = then();
    bound.clear();
    for (const [parameter, held] of before) bound.set(parameter, held);
    return result;
  };

  /** What a parameter, or a prop taken from one, is given at each use. */
  function given(declaration, depth) {
    if (bound.has(declaration)) return bound.get(declaration);
    let parameter = declaration;
    let prop;
    if (ts.isBindingElement(declaration)) {
      prop = (declaration.propertyName ?? declaration.name).getText();
      parameter = declaration.parent.parent;
      if (!ts.isParameter(parameter)) return [":p"];
    }
    const index = parameter.parent.parameters.indexOf(parameter);
    const found = (uses.get(parameter.parent) ?? []).flatMap((use) => {
      if (ts.isCallExpression(use)) {
        const argument = use.arguments[index];
        if (!argument) return parameter.initializer ? values(parameter.initializer, depth + 1) : [""];
        return prop ? [":p"] : values(argument, depth + 1);
      }
      const attribute = use.attributes.properties.find((item) => ts.isJsxAttribute(item) && item.name.getText() === prop);
      return attribute?.initializer ? values(attribute.initializer.expression ?? attribute.initializer, depth + 1) : [];
    });
    return found.length ? [...new Set(found)] : [":p"];
  }

  /** Every string an expression can hold, with ":p" for a part not known here. */
  function values(node, depth = 0, absent = ":p") {
    if (!node) return [absent];
    if (depth > DEPTH) return [":p"];
    if (ts.isStringLiteralLike(node)) return [node.text];
    if (ts.isParenthesizedExpression(node) || ts.isAsExpression(node) || ts.isNonNullExpression(node) || ts.isAwaitExpression(node)) {
      return values(node.expression, depth);
    }
    if (ts.isTemplateExpression(node)) {
      return node.templateSpans.reduce(
        (sofar, span) => join2(join2(sofar, values(span.expression, depth + 1)), [span.literal.text]),
        [node.head.text],
      );
    }
    if (ts.isConditionalExpression(node)) return all([node.whenTrue, node.whenFalse], depth);
    if (ts.isBinaryExpression(node)) {
      if (node.operatorToken.kind === ts.SyntaxKind.PlusToken) return join2(values(node.left, depth), values(node.right, depth));
      if (node.operatorToken.kind === ts.SyntaxKind.QuestionQuestionToken || node.operatorToken.kind === ts.SyntaxKind.BarBarToken) {
        return all([node.left, node.right], depth);
      }
      return [":p"];
    }
    if (ts.isIdentifier(node)) {
      if (node.text === "API_BASE") return [""];
      const declaration = declarationOf(node);
      if (!declaration) return [":p"];
      if (ts.isParameter(declaration) || ts.isBindingElement(declaration)) return given(declaration, depth);
      if (ts.isVariableDeclaration(declaration) && declaration.initializer) return values(declaration.initializer, depth + 1);
      // for (const path of [first, second])
      const loop = declaration.parent?.parent;
      if (loop && ts.isForOfStatement(loop) && ts.isIdentifier(loop.expression)) {
        const list = declarationOf(loop.expression)?.initializer;
        if (list && ts.isArrayLiteralExpression(list)) return all([...list.elements], depth + 1);
      }
      return [":p"];
    }
    if (ts.isPropertyAccessExpression(node) || ts.isElementAccessExpression(node)) {
      const held = ts.isIdentifier(node.expression) ? declarationOf(node.expression)?.initializer : undefined;
      const object = held && (ts.isAsExpression(held) || ts.isSatisfiesExpression(held) ? held.expression : held);
      if (!object || !ts.isObjectLiteralExpression(object)) return [":p"];
      const named = ts.isPropertyAccessExpression(node) ? node.name.text : undefined;
      const members = object.properties.filter((item) => ts.isPropertyAssignment(item) && (!named || item.name.getText() === named));
      return members.length ? all(members.map((item) => item.initializer), depth + 1) : [":p"];
    }
    if (ts.isCallExpression(node)) {
      if (node.expression.getText() === "apiBaseFor") return [""];
      const made = ts.isIdentifier(node.expression) ? functionOf(declarationOf(node.expression)) : undefined;
      if (!made?.body) return [":p"];
      const results = made.body && !ts.isBlock(made.body) ? [made.body] : [];
      const collect = (item) => {
        if (ts.isReturnStatement(item) && item.expression) results.push(item.expression);
        if (!ts.isFunctionLike(item)) ts.forEachChild(item, collect);
      };
      if (ts.isBlock(made.body)) ts.forEachChild(made.body, collect);
      return results.length ? withArguments(made, node, () => all(results, depth + 1)) : [":p"];
    }
    return [":p"];
  }

  function methods(call) {
    const fixed = SENDERS[call.expression.text];
    if (fixed) return [fixed];
    const settings = call.arguments[1];
    if (!settings) return ["GET"];
    if (!ts.isObjectLiteralExpression(settings)) return [":p"];
    const property = (name) => settings.properties.find((item) => item.name?.getText() === name);
    const method = property("method");
    if (method) return ts.isPropertyAssignment(method) ? values(method.initializer) : values(method.name);
    return property("body") || property("formData") ? ["POST"] : ["GET"];
  }

  const calls = new Map();
  const unread = [];
  const record = (node) => {
    const source = real.get(node.getSourceFile().fileName);
    // The client itself: its callers are what is listed.
    if (SENDER_FILE.test(source) && !(ts.isCallExpression(node) && ts.isStringLiteralLike(node.arguments[0]))) return;
    const file = slashed(relative(root, source));
    const link = !ts.isCallExpression(node);
    const paths = values(link ? node : node.arguments[0]);
    for (const method of link ? ["GET"] : methods(node)) {
      for (const raw of paths) {
        // An empty part comes from `id ? ... : ""` and is never sent.
        if (/^[^?]*\/\//.test(raw)) continue;
        const path = normalise(raw);
        if (!path || method === ":p") unread.push(`${file}: ${(link ? node : node.arguments[0]).getText()}`);
        else if (!calls.has(`${method} ${path}`)) calls.set(`${method} ${path}`, { method, path, file });
      }
    }
  };
  for (const node of sent) {
    const maker = ts.findAncestor(node, (item) => ts.isFunctionLike(item) && item.parameters.some((parameter) => parameter.name.getText() === "method"));
    const callers = (maker && uses.get(maker)?.filter(ts.isCallExpression)) || [];
    if (!callers.length) record(node);
    // A helper such as `send(path, method)`: one use at a time, or every path would be paired with every method.
    for (const use of callers) withArguments(maker, use, () => record(node));
  }
  return {
    calls: [...calls.values()].sort((a, b) => a.path.localeCompare(b.path) || a.method.localeCompare(b.method)),
    unread: [...new Set(unread)].sort(),
  };
}

const scanned = new Map();
const scanOnce = (root) => scanned.get(root) ?? scanned.set(root, scan(root)).get(root);

export const listEndpoints = (root = process.cwd()) => scanOnce(root).calls;
export const unreadCalls = (root = process.cwd()) => scanOnce(root).unread;

if (process.argv[1]?.endsWith("endpoints.mjs")) {
  for (const { method, path, file } of listEndpoints()) console.log(`${method}\t${path}\t${file}`);
  for (const line of unreadCalls()) console.log(`UNREAD\t${line}`);
}
