// The product's readers (backend/app/services/projects/parsers.py, formats.py)
// in the browser: one file in, what was found in it out. Nothing is run. The
// formats, patterns, names and limits come from the backend's own tables
// (project-tables.json), and project-files.test.ts holds every reader to what
// the backend's finds in the same files.
import { pdfPages } from "./document-text";
import tables from "./project-tables.json";
import { inflate, zipEntries, type ZipEntry } from "./unzip";

export const LIMITS = tables.limits;
export const SAYS = tables.says;

/** One finding, as the backend stores it (`evidence.EvidenceUnit`). */
export interface Finding {
  kind: string;
  /** The reader's own words. Never text from the file. */
  statement: string;
  location: string | null;
  /** Short names from the file. */
  names: string[];
  /** A short passage of the file's own prose. */
  excerpt: string;
}

export interface ReadFile {
  path: string;
  family: string;
  label: string;
  supported: boolean;
  limitation: string | null;
  findings: Finding[];
  technologies: string[];
  document?: { readme: boolean; hidden: boolean };
}

export type Pattern = string[];
export const pattern = ([source, flags]: Pattern, more = "") => new RegExp(source, flags + more);

/** The refusal of one file, in words for the person who sent it. */
class Unreadable extends Error {}

// ── Formats ─────────────────────────────────────────────────────────────────

interface Format { family: string; label: string; reader: string | null; reason: string | null }

const FORMATS = tables.formats as Record<string, (string | null)[]>;
const slashed = (path: string) => path.replace(/\\/g, "/").toLowerCase();
const basename = (path: string) => slashed(path).split("/").pop()!.trim();
const own = <T>(table: Record<string, T>, key: string): T | undefined => (Object.hasOwn(table, key) ? table[key] : undefined);

export function classify(path: string): Format {
  const base = basename(path);
  const extension = /[^.].*(\.[^.]*)$/.exec(base)?.[1] ?? "";
  const as = (family: string, label: string, reader: string | null, reason: string | null = null): Format => ({ family, label, reader, reason });
  if ((base.startsWith(".env") && !/\.(example|sample|template)$/.test(base)) || tables.secret_names.includes(base) || tables.secret_extensions.includes(extension)) {
    return as("config", "Credentials file", null, tables.secret_reason);
  }
  const skipped = own<string>(tables.skipped, base);
  if (skipped) return as("config", "Notice or lock file", null, skipped);
  if (base.startsWith("dockerfile")) return as("manifest", "dockerfile", "manifest");
  if (tables.manifests.includes(base)) return as("manifest", base, "manifest");
  if (tables.documents.includes(base)) return as("document", "Text", "text");
  const [family, label, reader, reason] = own(FORMATS, extension) ?? ["unsupported", "Unknown", null, tables.unknown_reason];
  return as(family!, label!, reader, reason);
}

export const isIgnored = (path: string) => slashed(path).split("/").slice(0, -1).some((part) => tables.ignored.includes(part));

const isWorkflow = (path: string) =>
  /\/\.github\/workflows\/|\/\.circleci\/|(\.gitlab-ci\.yml|\/azure-pipelines\.yml|\/jenkinsfile)$/.test(`/${slashed(path)}`);

/** What is read first when a project holds more than the limits allow. */
export function readingOrder(left: string, right: string): number {
  const place = (path: string): number => {
    const lowered = slashed(path);
    const { family } = classify(path);
    if (basename(path).split(".")[0] === "readme") return lowered.includes("/") ? 9 : 0;
    if (family === "manifest") return 1;
    if (isWorkflow(path)) return 2;
    const folders = lowered.split("/").slice(0, -1);
    const depth = Math.min(folders.length, 4) + (folders.some((part) => tables.around.includes(part)) ? 4 : 0);
    if (["source_code", "notebook", "cad"].includes(family)) return 3 + depth;
    return ["document", "presentation", "spreadsheet"].includes(family) ? 5 + depth : 13;
  };
  const [a, b] = [slashed(left), slashed(right)];
  return place(left) - place(right) || (a < b ? -1 : a > b ? 1 : 0);
}

// ── Text ────────────────────────────────────────────────────────────────────

const MAX_NAMES = 12;
const MAX_SECTIONS = 40;
const MAX_SHEET_ROWS = 200;

const words = (text: string) => text.split(/\s+/).filter(Boolean);
/** One line of text that can be stored and seen. */
const printable = (text: string) => words(text).join(" ").replace(/[\p{C}\p{Zl}\p{Zp}]|(?! )\p{Zs}/gu, "");
const lines = (text: string) => text.replace(/(\r\n|[\n\r\v\f\x1c-\x1e\x85\u2028\u2029])$/, "").split(/\r\n|[\n\r\v\f\x1c-\x1e\x85\u2028\u2029]/);
const lineOf = (text: string, position: number) => `line ${text.slice(0, position).split("\n").length}`;
const all = (source: RegExp, text: string) => [...text.matchAll(source)].map((match) => match[1] ?? match[2] ?? "");

function namesOf(values: Iterable<string>): string[] {
  const out = new Set<string>();
  for (const value of values) {
    const name = [...printable(value)].slice(0, 60).join("").trim();
    if (name) out.add(name);
    if (out.size >= MAX_NAMES) break;
  }
  return [...out];
}

function decode(data: Uint8Array, limit = LIMITS.max_text_chars_per_file): [text: string, note: string | null] {
  const head = data.subarray(0, limit * 4);
  let text: string;
  if ((data[0] === 0xff && data[1] === 0xfe) || (data[0] === 0xfe && data[1] === 0xff)) {
    text = new TextDecoder(data[0] === 0xff ? "utf-16le" : "utf-16be").decode(head);
  } else {
    if (data.subarray(0, 8192).includes(0)) throw new Unreadable("The file is not text, so it was not read.");
    try {
      // A cut inside the last character is not a different encoding.
      text = new TextDecoder("utf-8", { fatal: true }).decode(head, { stream: head.length < data.length });
    } catch {
      text = new TextDecoder("windows-1252").decode(head);
    }
  }
  return text.length > limit || data.length > limit * 4 ? [text.slice(0, limit), "This long file was read from the beginning, not to the end."] : [text, null];
}

const finding = (kind: string, statement: string, location: string | null = null, names: Iterable<string> = [], excerpt = ""): Finding => ({
  kind, statement, location, names: namesOf(names), excerpt,
});

// ── Technologies ────────────────────────────────────────────────────────────

function technologyOf(name: string): string | undefined {
  const lowered = name.trim().toLowerCase();
  if (/^(spring-boot|org\.springframework)/.test(lowered)) return "Spring Boot";
  const parts = lowered.split("/");
  return [lowered, parts[0], parts[parts.length - 1]].map((part) => own<string>(tables.technologies, part)).find(Boolean);
}
const sorted = (values: Iterable<string | undefined>) => [...new Set(values)].filter((value): value is string => Boolean(value)).sort();
const technologies = (names: string[]) => sorted(names.map(technologyOf));

// ── Programs ────────────────────────────────────────────────────────────────

const TEST_PATH = pattern(tables.test_path);
const IMPORTS = tables.imports.map((row) => pattern(row, "g"));
const DEFINITIONS = tables.definitions.map((row) => pattern(row, "g"));
const ROUTES = tables.routes.map((row) => pattern(row, "g"));
const SIGNS = tables.signs.map(([statement, kind, source, flags]) => ({ statement, kind, sign: pattern([source, flags]) }));

const importsIn = (text: string) =>
  sorted(IMPORTS.flatMap((source) => all(source, text)).map((name) => (/^org\.springframework/i.test(name) ? name : name.split(/[/.]/)[0]).toLowerCase()));

type Parts = Pick<ReadFile, "findings" | "technologies">;

function program(text: string, label: string, path: string, where: string | null = null): Parts {
  const at = (position: number) => where ?? lineOf(text, position);
  const isTest = label !== "CSS" && label !== "SQL" && TEST_PATH.test(path.replace(/\\/g, "/"));
  const matches = (sources: RegExp[]) => sources.flatMap((source) => [...text.matchAll(source)]).sort((a, b) => a.index - b.index);
  const defined = matches(DEFINITIONS);
  const names = defined.map((match) => match[1]).filter((name) => !name.startsWith("__"));
  const start = defined.length ? at(defined[0].index) : where;
  const findings = [isTest ? finding("testing", `Automated tests in ${label}`, start, names) : finding("implementation", `${label} source code`, start, names)];
  if (!isTest) {
    const routes = matches(ROUTES);
    if (routes.length) {
      const named = routes.map(([, verb, target]) => (/^(route|path|re_path|request)$/i.test(verb) ? target : `${verb.toUpperCase()} ${target}`));
      findings.push(finding("architecture", "REST API endpoints", at(routes[0].index), named));
    }
    for (const { statement, kind, sign } of SIGNS) {
      const match = sign.exec(text);
      if (match) findings.push(finding(kind, statement, at(match.index)));
    }
  }
  return { findings, technologies: technologies(importsIn(text)) };
}

// ── Settings files ──────────────────────────────────────────────────────────

/** The keys of a YAML file, or those under one of them, and the items when it is a list.
 *  shortcut: block style only, which is how these files are written; use a YAML library if one is ever installed. */
function yaml(text: string, parent?: string): { keys: string[]; items: string[] } {
  let rows = lines(text).filter((line) => line.trim() && !/^\s*(#|---|%)/.test(line));
  if (parent) {
    const start = rows.findIndex((line) => new RegExp(`^["']?${parent}["']?:\\s*(#.*)?$`).test(line));
    const rest = start < 0 ? [] : rows.slice(start + 1);
    const end = rest.findIndex((line) => /^[^\s-]/.test(line));
    rows = end < 0 ? rest : rest.slice(0, end);
  }
  const indent = /^ */.exec(rows[0] ?? "")![0].length;
  const top = rows.filter((line) => /^ */.exec(line)![0].length === indent).map((line) => line.trim());
  return {
    keys: top.flatMap((line) => /^(["']?)([^"'#:{}[\]-][^"'#:]*)\1:(\s|$)/.exec(line)?.[2] ?? []),
    items: top.flatMap((line) => /^-\s+["']?([^"'{:]+?)["']?(\s+#.*)?$/.exec(line)?.[1] ?? []),
  };
}

const REQUIREMENT = /[<>=!~[;#@ ]/;
const required = (values: string[]) => values.map((value) => value.split(REQUIREMENT)[0]);

/** The declared dependencies of a TOML manifest: lists of requirements, then tables whose keys are the names. */
function tomlDependencies(text: string): string[] {
  const listed: string[] = [];
  const keyed: string[] = [];
  const table = /^(dev-)?(dependencies|packages)$|^tool\.poetry\.((dev-)?dependencies|group\.[^.]+\.dependencies)$/;
  let section = "";
  for (const { 0: line, index } of text.matchAll(/^.*$/gm)) {
    const header = /^\s*\[\[?([^\]]+)\]/.exec(line);
    if (header) {
      section = header[1].trim();
      const parent = section.slice(0, section.lastIndexOf("."));
      if (table.test(parent) && !table.test(section)) keyed.push(section.slice(parent.length + 1));
      continue;
    }
    const key = /^\s*["']?([\w.-]+)["']?\s*=/.exec(line);
    if (!key) continue;
    if (table.test(section)) keyed.push(key[1]);
    else if ((section === "project" && key[1] === "dependencies") || section === "project.optional-dependencies" || section === "dependency-groups") {
      for (const [whole, double, single] of text.slice(index + line.indexOf("=")).matchAll(/"([^"\n]*)"|'([^'\n]*)'|\]/g)) {
        if (whole === "]") break;
        listed.push(double ?? single);
      }
    }
  }
  return [...required(listed), ...keyed.filter((name) => name.toLowerCase() !== "python")];
}

function dependencies(name: string, text: string): string[] {
  if (name === "package.json" || name === "composer.json") {
    const payload = JSON.parse(text) as Record<string, object>;
    return ["dependencies", "devDependencies", "require", "require-dev"].flatMap((key) => Object.keys(payload[key] ?? {}));
  }
  if (name === "requirements.txt") return required(lines(text).map((line) => line.trim()).filter((line) => line && !/^[-#]/.test(line)));
  if (["pyproject.toml", "cargo.toml", "pipfile"].includes(name)) return tomlDependencies(text);
  if (name === "pubspec.yaml" || name === "environment.yml") {
    const { keys, items } = yaml(text, "dependencies");
    return items.length ? required(items) : [...keys, ...yaml(text, "dev_dependencies").keys];
  }
  if (name === "go.mod") return all(/^[ \t]{0,20}(?:require[ \t]{1,20})?([\w./-]{3,200})[ \t]{1,20}v\d/gm, text).filter((module) => module.includes("."));
  if (name === "pom.xml") return all(/<artifactId>([\w.-]{1,100})<\/artifactId>/g, text);
  if (name.startsWith("build.gradle")) {
    return all(/\b(?:implementation|api|compileOnly|runtimeOnly|testImplementation)[ \t]{0,20}(?:\([ \t]{0,20})?['"]([\w.:-]{1,160})/g, text).map((item) => item.split(":")[1] ?? item);
  }
  if (name === "gemfile") return all(/^[ \t]{0,20}gem[ \t]{1,20}['"]([\w-]{1,80})/gm, text);
  if (["setup.py", "setup.cfg", "mix.exs", "description"].includes(name)) return all(/['"{:\n][ \t]{0,20}:?([A-Za-z][\w.-]{1,60})[ \t]{0,20}(?=[<>=~,'"])/g, text).slice(0, 80);
  return [];
}

function readManifest(label: string, text: string): Parts {
  let named: string[];
  try {
    named = dependencies(label, text);
  } catch {
    throw new Unreadable("This dependency file is malformed, so it could not be read.");
  }
  const findings = named.length ? [finding("technology", "Declared dependencies", null, named)] : [];
  const used = technologies(named);
  if (label === "dockerfile") {
    const bases = all(/^FROM[ \t]{1,20}([\w./:-]{1,80})/gim, text);
    findings.push(finding("infrastructure", "Container build", "line 1", bases));
    return { findings, technologies: sorted([...used, "Docker", ...technologies(bases.map((base) => base.split(":")[0]))]) };
  }
  if (label.includes("compose") && /\.ya?ml$/.test(label)) {
    const services = yaml(text, "services").keys;
    const images = all(/^[ \t]{1,40}image:[ \t]{0,20}['"]?([\w./-]{1,80})/gm, text);
    findings.push(services.length > 1 ? finding("architecture", "Several services run together", null, services) : finding("infrastructure", "Container setup", null, services));
    return { findings, technologies: sorted([...used, "Docker", ...technologies(images)]) };
  }
  if (label === "makefile" || label === "cmakelists.txt") {
    findings.push(finding("infrastructure", "Build steps", null, all(/^([A-Za-z][\w.-]{0,60})[ \t]{0,20}:(?!=)|add_(?:executable|library)\([ \t]{0,20}([\w-]{1,60})/gm, text)));
  }
  return { findings, technologies: used };
}

function readConfig(path: string, label: string, text: string): Parts {
  const only = (item: Finding, used: string[] = []): Parts => ({ findings: [item], technologies: used });
  if (isWorkflow(path)) return only(finding("infrastructure", "Continuous integration workflow", null, yaml(text, "jobs").keys));
  if (label === "Terraform" || label === "Bicep") {
    const resources = [
      ...all(/^[ \t]{0,20}resource[ \t]{1,20}"([\w-]{1,80})"/gm, text),
      ...all(/^[ \t]{0,20}resource[ \t]{1,20}\w{1,60}[ \t]{1,20}'([\w./@-]{1,100})'/gm, text),
    ];
    return only(finding("infrastructure", "Cloud infrastructure written as code", null, resources), sorted([label, ...technologies(resources.map((name) => name.split("_")[0]))]));
  }
  if (label === "YAML" && /^apiVersion:/m.test(text)) {
    return only(finding("infrastructure", "Kubernetes deployment", null, all(/^kind:[ \t]{0,20}(\w{1,60})/gm, text)), ["Kubernetes"]);
  }
  if (label === "Process model") return only(finding("engineering_domain", "Business process model", null, all(/<(?:\w{1,40}:)?\w{0,60}[tT]ask\b[^<>]{0,300}?\bname="([^"]{1,120})/g, text)));
  if (label === "Map data") return only(finding("engineering_domain", "Map data", null, all(/<name>([^<]{1,120})<\/name>/g, text)));
  let keys: string[] = [];
  let paths: string[] = [];
  if (label === "YAML") {
    keys = yaml(text).keys;
    paths = yaml(text, "paths").keys;
  } else if (label === "JSON") {
    try {
      const payload: unknown = JSON.parse(text);
      const row = Array.isArray(payload) ? payload[0] : payload;
      if (row && typeof row === "object") keys = Object.keys(row);
      paths = Object.keys((payload as { paths?: object } | null)?.paths ?? {});
    } catch {
      keys = []; // cut at the reading limit, or malformed: its keys still show below
    }
  }
  if (keys.includes("openapi") || keys.includes("swagger")) return only(finding("architecture", "REST API description", null, paths));
  if (!keys.length) keys = all(/^[ \t]{0,80}["']?([\w.-]{1,60})["']?[ \t]{0,20}[:=]/gm, text);
  return only(finding("data", `Structured data or settings in ${label}`, null, keys));
}

// ── Documents ───────────────────────────────────────────────────────────────

interface Section { location: string | null; heading: string; text: string }

const INVISIBLE = /[\u200b\u2060-\u2064\ufeff\u180e\u00ad\u034f\u115f\u1160\u17b4\u17b5\u3164\uffa0]/g;
const JOINER = /(?<=[A-Za-z0-9])[\u200c\u200d](?=[A-Za-z0-9])/g;
const BIDI = /[\u061c\u200e\u200f\u202a-\u202e\u2066-\u2069]/g;
const TAGS = /[\u{e0000}-\u{e007f}]/gu;
/** The text a reader of the page sees (`invisible_text.scan_text`). */
const seen = (text: string) => [INVISIBLE, JOINER, BIDI, TAGS].reduce((kept, hidden) => kept.replace(hidden, ""), text);

/** What a document hides from a person reading it, in the product's sentence. */
export function hiddenIn(text: string): string | null {
  const count = (source: RegExp) => text.match(source)?.length ?? 0;
  const ways = [
    count(INVISIBLE) + count(JOINER) >= 3 ? tables.hidden.zero_width : "",
    count(BIDI) ? tables.hidden.bidi : "",
    count(TAGS) ? tables.hidden.tags : "",
  ].filter(Boolean);
  if (!ways.length) return null;
  const listed = ways.length > 1 ? `${ways.slice(0, -1).join(", ")} and ${ways[ways.length - 1]}` : ways[0];
  return `This document contains content a person reading it would not see: ${listed}. The visible content was used for assessment and the hidden content was set aside. A human should review the file.`;
}

const RTF_SILENT = new Set(["fonttbl", "colortbl", "stylesheet", "info", "pict", "object", "generator", "themedata"]);
function rtfText(text: string): string {
  let out = "";
  const silent = [false];
  for (const [, word, , code, symbol, brace, plain] of text.matchAll(/\\([a-z]{1,32})(-?\d{1,10})? ?|\\'([0-9a-fA-F]{2})|\\([^a-z])|([{}])|([^\\{}]+)/g)) {
    if (brace === "{") silent.push(silent[silent.length - 1]);
    else if (brace) {
      if (silent.length > 1) silent.pop();
    } else if (symbol === "*" || RTF_SILENT.has(word)) silent[silent.length - 1] = true;
    else if (silent[silent.length - 1]) continue;
    else if (["par", "line", "sect", "page"].includes(word)) out += "\n";
    else if (word === "tab" || word === "cell") out += " ";
    else if (code) out += new TextDecoder("windows-1252").decode(Uint8Array.of(parseInt(code, 16)));
    else if (plain) out += plain.replace(/[\r\n]/g, "");
  }
  return out;
}

/** The text a person would read, with headings marked as Markdown. The parser runs nothing and loads nothing. */
function htmlText(text: string): string {
  const page = new DOMParser().parseFromString("", "text/html");
  let out = "";
  let silent = 0;
  for (const [whole, close, tag, plain] of withoutComments(text).matchAll(/<(\/?)([a-zA-Z][\w-]*)[^>]{0,2000}>|<![^>]{0,2000}>|([^<]+|<)/g)) {
    const name = tag?.toLowerCase();
    if (["script", "style", "template", "noscript"].includes(name)) silent = Math.max(0, silent + (close ? -1 : 1));
    else if (/^h[1-3]$/.test(name ?? "")) out += close ? "\n" : "\n# ";
    else if (!close && ["p", "div", "li", "br", "tr", "section"].includes(name)) out += "\n";
    else if (plain && !silent) out += whole;
  }
  return out.replace(/&#?\w{1,32};/g, (entity) => {
    page.body.innerHTML = entity;
    return page.body.textContent ?? entity;
  });
}

function withoutComments(text: string): string {
  // The line ends stay, so every place is still right; a comment nobody closed hides the rest.
  return text.replace(/<!--(?:(?!-->)[\s\S])*(?:-->|$)/g, (hidden) => ` ${hidden.replace(/[^\n]/g, "")}`);
}

const plainWords = (text: string) =>
  text
    .replace(/<\/?[a-zA-Z][^<>]{0,500}>/g, " ")
    .replace(/!\[[^\]\n]{0,200}\](?:\([^)\n]{0,500}\)|\[[^\]\n]{0,80}\])/g, " ")
    .replace(/\[([^\]\n]{1,200})\](?:\([^)\n]{0,500}\)|\[[^\]\n]{0,80}\])/g, "$1")
    .replace(/[*_`]{2,3}/g, "");

function headingOf(raw: string): string {
  const line = raw.replace(/[ \t#]+$/, "");
  const latex = /^\\(?:chapter|section|subsection)\*?\{([^}\n]{2,160})\}$/.exec(line);
  if (latex) return latex[1];
  const heading = /^#{1,4}[ \t]+(.*)$/.exec(line)?.[1].trim() ?? "";
  return heading.length >= 2 && heading.length <= 160 ? heading : "";
}

/** Split at headings; a text with none is split at its blank lines. */
function sectionsOf(text: string): Section[] {
  const sections: Section[] = [];
  const rows = lines(text);
  rows.forEach((line, index) => {
    const heading = headingOf(line);
    const length = line.trim().length;
    const underlined = length >= 2 && length <= 160 && /^([=\-~^])\1{2,}$/.test(rows[index + 1]?.trim() ?? "");
    if (heading || underlined) sections.push({ location: `line ${index + 1}`, heading: heading || line, text: "" });
    else if (sections.length) sections[sections.length - 1].text += `${line}\n`;
    else if (line.trim()) sections.push({ location: `line ${index + 1}`, heading: "", text: `${line}\n` });
  });
  if (sections.length !== 1) return sections;
  const [body] = sections;
  const pieces: Section[] = [];
  let position = 1;
  for (const block of body.text.split(/(\n[ \t]{0,80}\n)/)) {
    if (words(block).length >= 5) pieces.push({ location: `line ${position}`, heading: pieces.length ? "" : body.heading, text: block });
    position += block.split("\n").length - 1;
  }
  return pieces.length ? pieces : sections;
}

/** At most this much of a passage, ending at a word. */
const cut = (text: string) => (text.length <= 300 ? text : text.slice(0, 300).replace(/ [^ ]*$/, ""));

type Document = Parts & { note: string | null; document: { readme: boolean; hidden: boolean } };

function documentOf(path: string, format: Format, sections: Section[], note: string | null, statement: string): Document {
  const readme = basename(path).startsWith("readme");
  const findings: Finding[] = [];
  for (const section of sections) {
    const tidy = format.label === "Markdown" ? plainWords : (text: string) => text;
    const text = printable(tidy(seen(section.text)));
    const names = namesOf([tidy(section.heading)]);
    if (text || names.length) {
      findings.push({ ...finding(format.reader === "text" ? "documentation" : "engineering_domain", readme ? "Project README" : statement, section.location, names), excerpt: cut(text) });
    }
    if (findings.length >= MAX_SECTIONS) {
      note ??= "Only the first part of this long document was read.";
      break;
    }
  }
  if (!findings.length) throw new Unreadable("No text was found in this file. A scanned or picture-only document cannot be read.");
  const hidden = hiddenIn(sections.map((section) => `${section.heading}\n${section.text}`).join("\n"));
  return { findings, technologies: [], note: [note, hidden].filter(Boolean).join(" ") || null, document: { readme, hidden: Boolean(hidden) } };
}

// ── Office files: a ZIP of XML ──────────────────────────────────────────────

const named = (root: Element | Document_, name: string) => Array.from(root.getElementsByTagNameNS("*", name));
type Document_ = globalThis.Document;
const attribute = (element: Element, name: string) => [...element.attributes].find((item) => item.localName === name)?.value ?? "";
const textIn = (element: Element, name: string) => named(element, name).map((item) => item.textContent ?? "").join("");

interface Office { has: (name: string | RegExp) => boolean; names: string[]; xml: (name: string) => Promise<Document_> }

async function openOffice(data: Uint8Array): Promise<Office> {
  const bytes = data.slice().buffer as ArrayBuffer;
  const entries = zipEntries(bytes);
  if (!entries) throw new Unreadable(SAYS.not_a_zip);
  if (entries.some((entry) => entry.method !== 0 && entry.method !== 8)) throw new Unreadable(SAYS.other_method);
  const size = (rows: ZipEntry[]) => rows.reduce((sum, entry) => sum + entry.size, 0);
  if (entries.length > LIMITS.office_members || size(entries.filter(({ name }) => /\.(xml|rels)$/i.test(name))) > LIMITS.office_xml_bytes || size(entries) > LIMITS.office_total_bytes) {
    throw new Unreadable("This office file unpacks to more than the size limit, so it was not read.");
  }
  return {
    names: entries.map((entry) => entry.name),
    has: (name) => entries.some((entry) => (typeof name === "string" ? entry.name === name : name.test(entry.name))),
    xml: async (name) => {
      const entry = entries.find((item) => item.name === name);
      const part = entry && (await inflate(bytes, entry, LIMITS.office_xml_bytes));
      if (!part) throw new Error("a part of the file is missing or damaged");
      const text = new TextDecoder().decode(part);
      // An entity can only be declared in a document type, and office files have none.
      if (/<!DOCTYPE/i.test(text)) throw new Unreadable("This file declares its own XML entities, so it was not opened.");
      const parsed = new DOMParser().parseFromString(text, "application/xml");
      if (parsed.getElementsByTagName("parsererror").length) throw new Error("a part of the file is not XML");
      return parsed;
    },
  };
}

const LONG_DOCUMENT = "Only the first part of this long document was read.";

async function readDocx(path: string, format: Format, data: Uint8Array): Promise<Document> {
  const office = await openOffice(data);
  const styles = new Map<string, string>();
  if (office.has("word/styles.xml")) {
    for (const style of named(await office.xml("word/styles.xml"), "style")) {
      const name = [...style.children].find((child) => child.localName === "name");
      styles.set(attribute(style, "styleId"), name ? attribute(name, "val") : "");
    }
  }
  const body = named(await office.xml("word/document.xml"), "body")[0];
  const blocks = [...(body?.children ?? [])];
  /** The words of a paragraph, without its deleted and hidden runs. */
  const paragraph = (element: Element) =>
    named(element, "r")
      .filter((run) => !named(run, "vanish").length)
      .flatMap((run) => [...run.children])
      .map((part) => (part.localName === "t" ? part.textContent : part.localName === "tab" ? "\t" : part.localName === "br" ? "\n" : ""))
      .join("")
      .trim();
  const sections: Section[] = [{ location: null, heading: "", text: "" }];
  let used = 0;
  for (const block of blocks.filter((item) => item.localName === "p")) {
    const text = paragraph(block);
    if (!text) continue;
    used += text.length;
    if (used > LIMITS.max_text_chars_per_file) break;
    const style = named(block, "pStyle")[0];
    const id = style ? attribute(style, "val") : "";
    if (/^(heading|title)/i.test(styles.get(id) ?? id)) sections.push({ location: `section ${sections.length}`, heading: text, text: "" });
    else sections[sections.length - 1].text += `${text}\n`;
  }
  blocks.filter((item) => item.localName === "tbl").slice(0, 10).forEach((table, index) => {
    const row = [...table.children].find((child) => child.localName === "tr");
    if (!row) return;
    const cells = [...row.children].filter((child) => child.localName === "tc").map((cell) => named(cell, "p").map(paragraph).join("\n").trim());
    sections.push({ location: `table ${index + 1}`, heading: "", text: `Table with columns ${cells.join(" | ")}` });
  });
  const read = documentOf(path, format, sections, used > LIMITS.max_text_chars_per_file ? LONG_DOCUMENT : null, "Document section");
  if (!blocks.some((block) => named(block, "vanish").length)) return read;
  const hidden = "This document contains content a person reading it would not see: text that is stored in the file but never drawn. The visible content was used for assessment and the hidden content was set aside. A human should review the file.";
  return { ...read, note: [read.note, hidden].filter(Boolean).join(" "), document: { ...read.document, hidden: true } };
}

const MAX_PDF_PAGES = 40;

/** shortcut: text that is stored in a PDF and never drawn is read like any other, not set aside as the product does. */
async function readPdf(path: string, format: Format, data: Uint8Array): Promise<Document> {
  // One more than is read, to know whether there are more.
  const pages = await pdfPages(data, { pages: MAX_PDF_PAGES + 1, chars: 1_000_000 });
  if (!pages) throw new Error("not a readable PDF");
  const sections: Section[] = [];
  let used = 0;
  for (const [index, page] of pages.slice(0, MAX_PDF_PAGES).entries()) {
    used += page.length;
    const [first, ...rest] = page.trim().split("\n");
    sections.push(first.length <= 80 ? { location: `page ${index + 1}`, heading: first, text: rest.join("\n") } : { location: `page ${index + 1}`, heading: "", text: page });
    if (used > LIMITS.max_text_chars_per_file) break;
  }
  const notes = [
    pages.length > sections.length && `Only the first ${sections.length} pages were read.`,
    sections.some(({ heading, text }) => !heading && !text.trim()) && "Some pages gave no text that could be read.",
  ];
  return documentOf(path, format, sections, notes.filter(Boolean).join(" ") || null, "Document page");
}

async function readPptx(path: string, format: Format, data: Uint8Array): Promise<Document> {
  const office = await openOffice(data);
  const slides = office.names.flatMap((name) => /^ppt\/slides\/slide(\d{1,5})\.xml$/.exec(name)?.[1] ?? []).map(Number).sort((a, b) => a - b);
  const sections: Section[] = [];
  let used = 0;
  for (const number of slides.slice(0, MAX_SECTIONS)) {
    const text = named(await office.xml(`ppt/slides/slide${number}.xml`), "p").map((item) => textIn(item, "t").trim()).filter(Boolean);
    used += text.join("").length;
    if (text.length) sections.push({ location: `slide ${number}`, heading: text[0], text: text.slice(1).join("\n") });
    if (used > LIMITS.max_text_chars_per_file) break;
  }
  const whole = slides.length <= MAX_SECTIONS && used <= LIMITS.max_text_chars_per_file;
  return documentOf(path, format, sections, whole ? null : "Only the first slides of this long presentation were read.", "Presentation slide");
}

const functionsIn = (formula: string) => all(/\b([A-Z][A-Z0-9.]{1,30})\(/g, formula);
const sheet = (number: number, name: string, header: string[]) => finding("data", "Spreadsheet sheet", `sheet ${number}`, [name, ...header]);

function workbook(sheets: Finding[], functions: string[]): Finding[] {
  if (!sheets.length) throw new Unreadable("No sheet was found in this workbook.");
  const counted = new Map<string, number>();
  functions.forEach((name) => counted.set(name, (counted.get(name) ?? 0) + 1));
  const usual = [...counted].sort((a, b) => b[1] - a[1]).map(([name]) => name);
  return usual.length ? [finding("engineering_domain", "Spreadsheet formulas", null, usual), ...sheets] : sheets;
}

async function readOdf(path: string, format: Format, data: Uint8Array): Promise<Parts & { note?: string | null }> {
  const root = await (await openOffice(data)).xml("content.xml");
  if (format.label === "OpenDocument spreadsheet") {
    const functions: string[] = [];
    const sheets = named(root, "table").slice(0, 20).map((table, index) => {
      let header: string[] = [];
      for (const row of named(table, "table-row").slice(0, MAX_SHEET_ROWS)) {
        const cells = [...row.children].filter((cell) => cell.localName === "table-cell");
        const texts = cells.map((cell) => (cell.textContent ?? "").trim()).filter(Boolean);
        if (!header.length && texts.length > 1) header = texts;
        cells.forEach((cell) => functions.push(...functionsIn(attribute(cell, "formula"))));
      }
      return sheet(index + 1, attribute(table, "name"), header);
    });
    return { findings: workbook(sheets, functions), technologies: [] };
  }
  const sections: Section[] = [{ location: null, heading: "", text: "" }];
  let page = 0;
  let used = 0;
  for (const element of root.getElementsByTagName("*")) {
    const last = sections[sections.length - 1];
    if (element.localName === "page") {
      page += 1;
      sections.push({ location: `slide ${page}`, heading: "", text: "" });
    } else if (element.localName === "h" || element.localName === "p") {
      const text = (element.textContent ?? "").trim();
      used += text.length;
      if (used > LIMITS.max_text_chars_per_file) break;
      if (element.localName === "h") sections.push({ location: `section ${sections.length}`, heading: text, text: "" });
      else if (page && !last.heading) last.heading = text;
      else last.text += `${text}\n`;
    }
  }
  return documentOf(path, format, sections, used > LIMITS.max_text_chars_per_file ? LONG_DOCUMENT : null, page ? "Presentation slide" : "Document section");
}

async function readXlsx(data: Uint8Array): Promise<Parts & { note: string | null }> {
  const office = await openOffice(data);
  const strings = office.has("xl/sharedStrings.xml") ? named(await office.xml("xl/sharedStrings.xml"), "si").map((item) => textIn(item, "t")) : [];
  const targets = new Map(named(await office.xml("xl/_rels/workbook.xml.rels"), "Relationship").map((item) => [attribute(item, "Id"), attribute(item, "Target").replace(/^\/+/, "")]));
  const functions: string[] = [];
  const sheets: Finding[] = [];
  const notes = new Set<string>();
  for (const [index, element] of named(await office.xml("xl/workbook.xml"), "sheet").slice(0, 20).entries()) {
    const target = targets.get(attribute(element, "id")) ?? "";
    const member = target.startsWith("xl/") ? target : `xl/${target}`;
    const rows = office.has(member) ? named(await office.xml(member), "row") : [];
    let header: string[] = [];
    for (const row of rows.slice(0, MAX_SHEET_ROWS)) {
      named(row, "f").forEach((formula) => functions.push(...functionsIn(formula.textContent ?? "")));
      if (header.length) continue;
      const values = [...row.children].flatMap((cell) => {
        const raw = ["v", "t"].map((name) => textIn(cell, name)).join("");
        const type = cell.getAttribute("t");
        if (type === "s") return /^\d+$/.test(raw) && Number(raw) < strings.length ? [strings[Number(raw)]] : [];
        return type === "inlineStr" || type === "str" ? [raw] : [];
      });
      if (values.length > 1) header = values;
    }
    sheets.push(sheet(index + 1, element.getAttribute("name") ?? "", header));
    if (rows.length > MAX_SHEET_ROWS) notes.add(`Only the first ${MAX_SHEET_ROWS} rows of each sheet were read.`);
  }
  if (office.has(/^xl\/charts\//)) sheets.push(finding("engineering_domain", "Spreadsheet charts"));
  if (office.has(/^xl\/pivotTables\//)) sheets.push(finding("engineering_domain", "Pivot tables"));
  if (office.has("xl/vbaProject.bin")) notes.add("The macros in this workbook were not opened.");
  return { findings: workbook(sheets, functions), technologies: [], note: [...notes].join(" ") || null };
}

// ── Tables, notebooks, design files ─────────────────────────────────────────

function readDelimited(text: string, separator: string): Finding[] {
  const row = lines(text).find((line) => line.replaceAll(separator, "").trim());
  if (!row) throw new Unreadable("The file is empty.");
  const cells = [...row.matchAll(new RegExp(`(?:^|${separator})(?:"((?:[^"]|"")*)"|([^${separator}]*))`, "g"))];
  return [finding("data", "Data table", "line 1", cells.map(([, quoted, plain]) => quoted?.replaceAll('""', '"') ?? plain))];
}

const LANGUAGES = new Map(Object.values(FORMATS).filter(([family]) => family === "source_code").map(([, label]) => [label!.toLowerCase(), label!]));

function readNotebook(data: Uint8Array): Parts & { note: string | null } {
  const payload = JSON.parse(new TextDecoder().decode(data)) as { cells?: { cell_type?: string; source?: string | string[] }[]; metadata?: { kernelspec?: { language?: string } } };
  const language = LANGUAGES.get(String(payload.metadata?.kernelspec?.language ?? "python").toLowerCase()) ?? "Notebook";
  const findings: Finding[] = [];
  const used = new Set<string>();
  const most = LIMITS.max_text_chars_per_file * 4;
  let length = 0;
  for (const [index, cell] of (payload.cells ?? []).entries()) {
    const text = Array.isArray(cell.source) ? cell.source.join("") : String(cell.source ?? "");
    const where = `cell ${index + 1}`;
    length += text.length;
    if (length > most) break;
    if (cell.cell_type === "code") {
      const read = program(text, language, "notebook", where);
      read.technologies.forEach((name) => used.add(name));
      findings.push(...read.findings.filter((item) => !findings.some((other) => other.statement === item.statement)));
    } else if (cell.cell_type === "markdown") {
      for (const section of sectionsOf(withoutComments(text)).slice(0, 2)) {
        findings.push(finding("documentation", "Notebook explanation", where, [section.heading], cut(printable(section.text))));
      }
    }
  }
  if (!findings.length) throw new Unreadable("This notebook has no code and no text.");
  return { findings: findings.slice(0, MAX_SECTIONS), technologies: sorted(used), note: length > most ? "Only the first part of this long notebook was read." : null };
}

const CAD_NOTE = "Only the names and structure in this design file were read, not its geometry.";
const BUILT = /^(WALL|SLAB|BEAM|COLUMN|DOOR|WINDOW|STAIR|ROOF|FOOTING|PILE|SPACE|PIPE|DUCT|REINFORC|RAMP|RAILING|BRIDGE|ROAD)/;

function readCad(label: string, data: Uint8Array): Finding[] {
  const findings: Finding[] = [];
  const say = (statement: string) => findings.push(finding("engineering_domain", statement));
  const add = (statement: string, names: string[]) => {
    const item = finding("engineering_domain", statement, null, names);
    if (item.names.length) findings.push(item);
  };
  if (label === "STL" && !/^\s*solid/i.test(new TextDecoder().decode(data.subarray(0, 200)))) {
    const view = new DataView(data.buffer, data.byteOffset, data.byteLength);
    if (data.length < 84 || data.length < 84 + 50 * view.getUint32(80, true)) throw new Unreadable("This STL file is damaged or incomplete.");
    say("3D model mesh (STL)");
    return findings;
  }
  const [text] = decode(data, LIMITS.max_text_chars_per_file * 8);
  const mostUsed = (names: string[]) => {
    const counted = new Map<string, number>();
    names.forEach((name) => counted.set(name, (counted.get(name) ?? 0) + 1));
    return [...counted].sort((a, b) => b[1] - a[1]).map(([name]) => name.toLowerCase());
  };
  if (label === "STEP") {
    add("Parts in a 3D model (STEP)", all(/=\s{0,20}PRODUCT\s{0,20}\(\s{0,20}'[^']{0,200}'\s{0,20},\s{0,20}'([^']{1,200})'/g, text));
    if (text.includes("NEXT_ASSEMBLY_USAGE_OCCURRENCE")) say("Assembly of several parts (STEP)");
    add("3D model (STEP)", all(/FILE_SCHEMA\s{0,20}\(\s{0,20}\(\s{0,20}'([^']{1,80})/g, text));
  } else if (label === "IGES") {
    if (/^.{72}S[ \t]{0,20}\d{1,9}[ \t\r]{0,20}$/m.test(text)) say("3D model (IGES)");
  } else if (label === "STL") {
    if (text.includes("facet normal")) {
      say("3D model mesh (STL)");
      add("Solid named in the model (STL)", all(/^[ \t]{0,20}solid[ \t]{1,20}(\S.{0,80})$/gm, text));
    }
  } else if (label === "OBJ") {
    add("3D model objects (OBJ)", all(/^[og][ \t]{1,20}(\S.{0,80})$/gm, text));
    if (!findings.length && /^v[ \t]/m.test(text)) say("3D model mesh (OBJ)");
  } else if (label === "DXF") {
    const rows = lines(text).map((line) => line.trim());
    const pairs = rows.flatMap((code, index) => (index % 2 ? [] : [[code, rows[index + 1] ?? ""]]));
    const frames = ["SECTION", "ENDSEC", "TABLE", "ENDTAB", "EOF", "LAYER"];
    add("Drawing entities (DXF)", mostUsed(pairs.filter(([code, value]) => code === "0" && /^[a-z]+$/i.test(value) && !frames.includes(value)).map(([, value]) => value)));
    add("Drawing layers (DXF)", pairs.filter(([code]) => code === "8").map(([, value]) => value));
  } else if (label === "IFC") {
    add("Building model elements (IFC)", mostUsed(all(/=\s{0,20}IFC([A-Z]{3,60})\s{0,20}\(/g, text).filter((kind) => BUILT.test(kind))));
    add("Building storeys (IFC)", all(/IFCBUILDINGSTOREY\('[^']{0,60}',[^,]{0,40},'([^']{1,80})'/g, text));
    add("Building model (IFC)", all(/FILE_SCHEMA\s{0,20}\(\s{0,20}\(\s{0,20}'([^']{1,40})/g, text));
  } else if (label === "KiCad") {
    add("Circuit components (KiCad)", all(/\(property "Value" "([^"]{1,60})"/g, text));
    add("Circuit nets (KiCad)", all(/\(net \d{1,6} "([^"]{1,60})"\)/g, text));
  }
  if (!findings.length) throw new Unreadable("This design file has no names or structure that could be read.");
  return findings;
}

// ── One file ────────────────────────────────────────────────────────────────

/** A file that is on the record and was not read, with the reason. */
export function notRead(path: string, reason: string | null): ReadFile {
  const { family, label, reason: usual } = classify(path);
  return { path, family, label, supported: false, limitation: reason ?? usual ?? "This file was not read.", findings: [], technologies: [] };
}

async function read(path: string, format: Format, data: Uint8Array): Promise<Parts & { note?: string | null; document?: ReadFile["document"] }> {
  switch (format.reader) {
    case "pdf": return readPdf(path, format, data);
    case "docx": return readDocx(path, format, data);
    case "pptx": return readPptx(path, format, data);
    case "odf": return readOdf(path, format, data);
    case "xlsx": return readXlsx(data);
    case "notebook": return readNotebook(data);
    case "cad": return { findings: readCad(format.label, data), technologies: [], note: CAD_NOTE };
  }
  const [text, note] = decode(data);
  switch (format.reader) {
    case "source":
      if (!text.trim()) throw new Unreadable("The file is empty.");
      if (text.length > 5000 && text.length / text.split("\n").length > 1000) throw new Unreadable("This file is generated or compressed code, so it was not read.");
      return { ...program(text, format.label, path), note };
    case "manifest": return { ...readManifest(format.label, text), note };
    case "config": return { ...readConfig(path, format.label, text), note };
    case "delimited": return { findings: readDelimited(text, format.label === "TSV" ? "\t" : ","), technologies: [], note };
  }
  const asShown: Record<string, (text: string) => string> = { HTML: htmlText, "Rich text": rtfText, Markdown: withoutComments };
  const shown = asShown[format.label]?.(text) ?? text;
  return documentOf(path, format, sectionsOf(shown), note, "Written document");
}

/** Read one file. A file that cannot be read comes back recorded, never raised. */
export async function readFile(path: string, data: Uint8Array): Promise<ReadFile> {
  const format = classify(path);
  if (!format.reader) return notRead(path, format.reason);
  try {
    const { findings, technologies: used, note, document } = await read(path, format, data);
    return { path, family: format.family, label: format.label, supported: true, limitation: note ?? null, findings, technologies: used, document };
  } catch (error) {
    return notRead(path, error instanceof Unreadable ? error.message : "The file could not be read. It may be damaged or protected.");
  }
}
