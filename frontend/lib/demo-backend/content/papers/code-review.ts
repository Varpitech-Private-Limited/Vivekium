// The demo's reviewer of a coding answer. It reads the text and never runs it.
// What it returns has the shape of the server's record
// (backend/app/services/assessment_paper/coding_review.py): a band, or none
// when nothing can be said, and the reasoning the report prints.
//
// shortcut: a point counts as met when its signs stand in the code, which a
// model would judge by reading; replace it if the demo ever gets a reviewer.
import type { CodingQuestion } from "./types";

/** What the server offers for every coding question, in its order (syntax_child.PARSERS). */
export const LANGUAGES = ["python", "javascript", "typescript", "java", "csharp", "cpp", "go"];

export type CodeBand = "strong" | "workable" | "weak";
export interface CodeReview {
  /** Null when nothing can be said of the code: it then counts for nothing, for or against. */
  band: CodeBand | null;
  reasoning: string;
  /** What the candidate did, after a name, and what that means. Empty without a band. */
  did: string;
  so: string;
}

/** The server's sentence for a solution without a result (vhint/sections.py). */
export const NOT_REVIEWED = "This solution could not be reviewed, so it carries no result.";

// ── Syntax ─────────────────────────────────────────────────────────────────

const LINES = [
  "zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve", "thirteen", "fourteen", "fifteen", "sixteen", "seventeen", "eighteen", "nineteen", "twenty",
  "twenty-one", "twenty-two", "twenty-three", "twenty-four", "twenty-five", "twenty-six", "twenty-seven", "twenty-eight", "twenty-nine", "thirty",
];
const near = (line: number) => (line < LINES.length ? `near line ${LINES[line]}` : `after line ${LINES[LINES.length - 1]}`);
const missing = (sign: string, line: number) => `a '${sign}' is missing ${near(line)}`;
const unreadable = (line: number) => `the part that begins ${near(line)} cannot be read`;
const CLOSES: Record<string, string> = { "(": ")", "[": "]", "{": "}" };

interface Read {
  /** The code without its comments, and without strings that hold sentences. */
  text: string;
  /** The code without its comments and with every string empty. */
  bare: string;
  /** The first fault, in the server's words, or null when none was found. */
  fault: string | null;
}

/** Check brackets, quotes and blocks. No fault found is not a proof that the
 *  code parses, and a form this cannot follow gives no fault. */
export function readCode(language: string, code: string): Read {
  const python = language === "python";
  const script = language === "javascript" || language === "typescript";
  let [text, bare, fault, line] = ["", "", null as string | null, 1];
  const open: string[] = [];
  const note = (found: string) => (fault ??= found);
  const add = (part: string, empty = part) => {
    text += part;
    bare += empty;
  };
  for (let at = 0; at < code.length; ) {
    const char = code[at];
    const rest = code.slice(at);
    const lineStart = /(^|\n)[ \t]*$/.test(bare.slice(-200));
    const comment = python ? /^#[^\n]*/.exec(rest) : (/^(\/\/[^\n]*|\/\*[\s\S]*?(\*\/|$))/.exec(rest) ?? (lineStart ? /^#[^\n]*/.exec(rest) : null));
    // A slash begins a pattern only where no value stands before it.
    const pattern = script && char === "/" && !comment && /(^|[=(,:!&|?{};\n]|\breturn)\s*$/.test(bare.slice(-40)) ? /^\/(\\.|\[(\\.|[^\]\n\\])*\]|[^/\n\\[])+\/\w*/.exec(rest) : null;
    const long = /^("""|''')/.exec(rest);
    const skipped = comment ?? pattern;
    if (skipped) {
      if (comment && comment[0].startsWith("/*") && !comment[0].endsWith("*/")) note(missing("*/", line));
      add("\n".repeat(skipped[0].split("\n").length - 1));
      line += skipped[0].split("\n").length - 1;
      at += skipped[0].length;
    } else if (/["'`]/.test(char) && !(char === "'" && /\d$/.test(bare) && language === "cpp")) {
      const verbatim = language === "csharp" && /[@]\$?$/.test(bare);
      const quote = long && (python || char === '"') ? long[0] : char;
      const many = quote.length === 3 || char === "`" || verbatim;
      let end = at + quote.length;
      while (end < code.length && !code.startsWith(quote, end) && (many || code[end] !== "\n")) end += code[end] === "\\" && !verbatim ? 2 : 1;
      const closed = code.startsWith(quote, end);
      const inside = code.slice(at + quote.length, end);
      if (!closed) note(missing(quote, line));
      add(/\s/.test(inside) ? quote + quote : quote + inside + quote, quote + quote);
      line += inside.split("\n").length - 1;
      at = Math.min(end, code.length) + (closed ? quote.length : 0);
    } else {
      if (CLOSES[char]) open.push(CLOSES[char]);
      if (/[)\]}]/.test(char)) {
        const wanted = open.pop();
        if (!wanted) note(unreadable(line));
        else if (wanted !== char) note(missing(wanted, line));
      }
      if (char === "\n") line += 1;
      add(char);
      at += 1;
    }
  }
  if (open.length) note(missing(open[open.length - 1], bare.trimEnd().split("\n").length));
  if (python && !fault) fault = blocks(bare);
  // Markup, nested templates and raw strings are beyond this reading.
  if ((script && /<\/|\/>|\$\{/.test(code)) || (language === "cpp" && /R"/.test(code))) fault = null;
  return { text, bare, fault };
}

/** Python's blocks: a colon after each heading, and something further in below it. */
function blocks(bare: string): string | null {
  const lines = bare.split("\n");
  let depth = 0;
  for (const [index, line] of lines.entries()) {
    const heading = depth === 0 && /^\s*(async\s+)?(def|class|if|elif|else|for|while|try|except|finally|with)\b/.test(line);
    let colon = false;
    for (const char of line) {
      if (/[([{]/.test(char)) depth += 1;
      if (/[)\]}]/.test(char)) depth -= 1;
      if (char === ":" && depth === 0) colon = true;
    }
    if (heading && depth === 0 && !colon && !line.trimEnd().endsWith("\\")) return missing(":", index + 1);
    if (depth || !/:\s*$/.test(line)) continue;
    const next = lines.slice(index + 1).find((item) => item.trim());
    const inset = (item: string) => item.length - item.trimStart().length;
    const own = heading ? line : (lines.slice(0, index).reverse().find((item) => /^\s*(async\s+)?(def|class|if|elif|for|while|with)\b/.test(item)) ?? line);
    if (!next || inset(next) <= inset(own)) return unreadable(index + 1);
  }
  return null;
}

// ── The review ─────────────────────────────────────────────────────────────

/** Lines that do nothing towards a result: declarations, and an empty value given back. */
const HEADING = /^\s*(return\s+(new\s+)?[\w.<>[\]{}"']*(\(\s*\))?\s*;?\s*$|@\w+|import\b|from\b|using\b|package\b|export\b|def\b|async def\b|function\b|func\b|class\b|record\b|struct\b|interface\b|type\b|public\b|private\b|static\b|namespace\b)/;
const STEP = /\b(for|foreach|while|if|switch|match)\b[^\n]*[:({]|[^=!<>]=[^=>]|\.\w+\s*\(|\b(sorted|sort|len|max|min|sum|append|map|filter)\s*\(/;
const together = (items: string[], word: string) => (items.length > 1 ? `${items.slice(0, -1).join(", ")} ${word} ${items[items.length - 1]}` : (items[0] ?? ""));

/** Read one answer against the points its question asks for. */
export function reviewCode(question: CodingQuestion, answer: { language: string; code: string }): CodeReview {
  const { text, bare, fault } = readCode(answer.language, answer.code);
  // A fault in the syntax is a slip: it is said, and it lowers nothing.
  const syntax = fault ? `The code does not parse: ${fault}.` : "Whether the code parses was not established.";
  const wanted = question.looksFor.map(({ does }) => does);
  if (!bare.split("\n").some((line) => !HEADING.test(line) && STEP.test(line)) && !/=>\s*\S*\w\.\w+\(/.test(bare)) {
    const [did, so] = question.started;
    return { band: "weak", did, so, reasoning: `There is no step in this code that works towards the result. The task asks for a solution that ${together(wanted, "and")}. ${syntax}` };
  }
  const met = question.looksFor.filter(({ signs }) => signs.every((sign) => new RegExp(sign, "i").test(text))).map(({ does }) => does);
  if (!met.length) return { band: null, reasoning: NOT_REVIEWED, did: "", so: "" };
  const absent = wanted.filter((does) => !met.includes(does));
  const reasoning = [`The solution ${together(met, "and")}.`, absent.length ? `No part of it ${together(absent, "or")}.` : "", syntax].filter(Boolean).join(" ");
  if (!absent.length) return { band: "strong", did: question.full[0], so: question.full[1], reasoning };
  const band = met.length * 2 >= wanted.length ? "workable" : "weak";
  return { band, did: `wrote a solution that ${met[0]}`, so: `No part of it ${absent[0]}.`, reasoning };
}
