// The text of a Word or PDF file, read in the browser. The frontend has no
// document library and the demo adds none: a Word file is a ZIP of XML, and a
// PDF's text is in its page streams.
// shortcut: a scanned page, a font without a character map and a compression
// other than Flate give no text; use a PDF library if real files need them.
import { expand, inflate, zipEntries } from "./unzip";

/** What one file may unpack to. For a PDF it is also the most drawing that is gone through, a stream shared by many pages counted for each. */
const MOST = 20 * 1024 * 1024;

/** The text, "" when the file holds none, or null when it cannot be opened (damaged, or locked by a password). */
export async function documentText(bytes: ArrayBuffer, filename: string): Promise<string | null> {
  if (!/\.docx$/i.test(filename)) return (await pdfPages(new Uint8Array(bytes)))?.join("\n") ?? null;
  const text = await wordText(bytes);
  return text === null ? null : clean(text);
}

/** One form for every letter, and no character a reader cannot see. */
const clean = (text: string) => text.normalize("NFKC").replace(/[\u00ad\u200b-\u200f\u202a-\u202e\u2060-\u2064\ufeff]/g, "").replace(/\u2014/g, "-");

// ── Word ────────────────────────────────────────────────────────────────────

const ENTITIES: Record<string, string> = { amp: "&", lt: "<", gt: ">", quot: '"', apos: "'" };

/** The text with every tag removed, again until none is left. */
function withoutTags(text: string): string {
  let before: string;
  do {
    before = text;
    text = text.replace(/<[^>]*>/g, "");
  } while (text !== before);
  return text;
}

async function wordText(bytes: ArrayBuffer): Promise<string | null> {
  const entry = zipEntries(bytes)?.find((item) => item.name === "word/document.xml");
  const data = entry && (await inflate(bytes, entry, MOST));
  if (!data) return null;
  const marked = new TextDecoder()
    .decode(data)
    .replace(/<w:(del|instrText)\b[^>]*>[\s\S]*?<\/w:\1>/g, "")
    .replace(/<w:tab\/>|<\/w:p>\s*<\/w:tc>/g, "\t")
    .replace(/<w:br\b[^>]*\/>|<\/w:p>|<\/w:tr>/g, "\n");
  return withoutTags(marked)
    .replace(/&(#x?)?(\w+);/g, (whole, number: string | undefined, name: string) =>
      number ? String.fromCodePoint(Number.parseInt(name, number === "#x" ? 16 : 10) || 32) : (ENTITIES[name] ?? whole))
    // Read as plain text only; a bracket decoded from an entity never becomes markup.
    .replace(/[<>]/g, " ");
}

// ── PDF ─────────────────────────────────────────────────────────────────────

/** One character for each byte, so a place in the string is a place in the file. */
function binary(bytes: Uint8Array): string {
  let out = "";
  for (let at = 0; at < bytes.length; at += 8192) out += String.fromCharCode(...bytes.subarray(at, at + 8192));
  return out;
}
const windows = new TextDecoder("windows-1252");
const plain = (text: string) => windows.decode(Uint8Array.from(text, (letter) => letter.charCodeAt(0)));

interface Pdf {
  objects: Map<number, string>;
  stream(id: number): Promise<string>;
  /** Take from what this file may still cost; false when nothing is left. A small file must not hold the tab. */
  spend(cost: number): boolean;
}

async function openPdf(bytes: Uint8Array): Promise<Pdf | null> {
  const raw = binary(bytes);
  if (!raw.slice(0, 1024).includes("%PDF-") || /\/Encrypt\s+\d+\s+\d+\s+R/.test(raw)) return null;
  const objects = new Map<number, string>();
  const data = new Map<number, number>();
  let left = MOST;
  const spend = (cost: number) => (left -= cost) > 0;
  const opening = /(\d+)\s+\d+\s+obj\b/g;
  for (let found = opening.exec(raw); found; found = opening.exec(raw)) {
    const start = opening.lastIndex;
    const end = raw.indexOf("endobj", start);
    const body = raw.slice(start, end < 0 ? undefined : end);
    const stream = /\bstream\r?\n/.exec(body);
    objects.set(Number(found[1]), stream ? body.slice(0, stream.index) : body);
    if (stream) data.set(Number(found[1]), start + stream.index + stream[0].length);
    if (end < 0) break;
    opening.lastIndex = end;
  }
  const streamBytes = async (id: number): Promise<string> => {
    const dict = objects.get(id) ?? "";
    const from = data.get(id);
    if (from === undefined || left <= 0) return "";
    const length = /\/Length\s+(\d+)(\s+\d+\s+R)?/.exec(dict);
    const stated = length && (length[2] ? Number.parseInt(objects.get(Number(length[1])) ?? "", 10) : Number(length[1]));
    const until = stated || raw.indexOf("endstream", from) - from;
    const packed = bytes.subarray(from, from + Math.max(0, until));
    if (!/\/Filter/.test(dict)) return spend(packed.length) ? binary(packed) : "";
    if (!/\/Filter\s*\[?\s*\/FlateDecode\s*\]?\s*(\/|>>)/.test(dict)) return "";
    const whole = await expand(packed, "deflate", left);
    // A stream that is damaged or too long may have cost as much as a whole one.
    spend(whole ? whole.length : MOST / 4);
    return whole ? binary(whole) : "";
  };
  // Newer files keep most objects packed together in streams of their own.
  for (const [id, dict] of [...objects]) {
    if (!/\/Type\s*\/ObjStm\b/.test(dict)) continue;
    const text = await streamBytes(id);
    const first = Number(/\/First\s+(\d+)/.exec(dict)?.[1] ?? 0);
    const places = text.slice(0, first).trim().split(/\s+/).map(Number);
    for (let at = 0; at + 1 < places.length; at += 2) {
      if (!objects.has(places[at])) objects.set(places[at], text.slice(first + places[at + 1], places[at + 3] === undefined ? undefined : first + places[at + 3]));
    }
  }
  return { objects, stream: streamBytes, spend };
}

/** A font's codes as text. Two bytes a letter when its map says so. */
interface Font {
  wide: boolean;
  letters: Map<string, string> | null;
  /** By code, in thousandths of the size. */
  widths: Map<number, number>;
  usual: number;
}

/** How wide each letter is, so that a gap between two pieces can be told from none. */
function widthsOf(pdf: Pdf, dict: string): Pick<Font, "widths" | "usual"> {
  const widths = new Map<number, number>();
  const array = (from: string, key: string) => {
    const found = new RegExp(`/${key}\\s*(?:(\\d+)\\s+\\d+\\s+R|(\\[(?:[^\\[\\]]|\\[[^\\]]*\\])*\\]))`).exec(from);
    return found ? (found[2] ?? pdf.objects.get(Number(found[1])) ?? "") : "";
  };
  const first = Number(/\/FirstChar\s+(\d+)/.exec(dict)?.[1] ?? 0);
  (array(dict, "Widths").match(/[\d.]+/g) ?? []).forEach((width, at) => widths.set(first + at, Number(width)));
  const inner = /\/DescendantFonts\s*\[?\s*(\d+)\s+\d+\s+R/.exec(dict);
  if (!inner) return { widths, usual: 500 };
  let below = pdf.objects.get(Number(inner[1])) ?? "";
  const list = /^\s*\[\s*(\d+)\s+\d+\s+R/.exec(below);
  if (list) below = pdf.objects.get(Number(list[1])) ?? "";
  for (const [, from, each, to, one] of array(below, "W").replace(/^\s*\[/, "").matchAll(/(\d+)\s*(?:\[([^\]]*)\]|(\d+)\s+([\d.]+))/g)) {
    if (each !== undefined) (each.match(/[\d.]+/g) ?? []).forEach((width, at) => widths.set(Number(from) + at, Number(width)));
    else for (let code = Number(from); code <= Math.min(Number(to), Number(from) + 0xffff) && pdf.spend(8); code += 1) widths.set(code, Number(one));
  }
  return { widths, usual: Number(/\/DW\s+(\d+)/.exec(below)?.[1] ?? 1000) };
}
const utf16 = (hex: string) => (hex.match(/.{4}/g) ?? []).map((unit) => String.fromCharCode(Number.parseInt(unit, 16))).join("");

async function fontOf(pdf: Pdf, id: number): Promise<Font> {
  const dict = pdf.objects.get(id) ?? "";
  const composite = /\/Subtype\s*\/Type0\b/.test(dict);
  const map = /\/ToUnicode\s+(\d+)\s+\d+\s+R/.exec(dict);
  const measure = widthsOf(pdf, dict);
  if (!map) return { wide: composite, letters: null, ...measure };
  const text = await pdf.stream(Number(map[1]));
  const letters = new Map<string, string>();
  for (const [, block] of text.matchAll(/beginbfchar([\s\S]*?)endbfchar/g)) {
    for (const [, code, to] of block.matchAll(/<([\da-f]+)>\s*<([\da-f\s]+)>/gi)) letters.set(code.toLowerCase(), utf16(to.replace(/\s/g, "")));
  }
  for (const [, block] of text.matchAll(/beginbfrange([\s\S]*?)endbfrange/g)) {
    for (const [, from, to, start, list] of block.matchAll(/<([\da-f]+)>\s*<([\da-f]+)>\s*(?:<([\da-f]+)>|\[([^\]]*)\])/gi)) {
      const first = Number.parseInt(from, 16);
      const last = Math.min(Number.parseInt(to, 16), first + 0xffff);
      const each = list?.match(/[\da-f]+/gi);
      for (let code = first; code <= last && pdf.spend(8); code += 1) {
        const target = each ? each[code - first] : start.slice(0, -4) + (Number.parseInt(start.slice(-4), 16) + code - first).toString(16).padStart(4, "0");
        if (target) letters.set(code.toString(16).padStart(from.length, "0"), utf16(target));
      }
    }
  }
  return { wide: composite, letters, ...measure };
}

const hexOf = (text: string) => Array.from(text, (letter) => letter.charCodeAt(0).toString(16).padStart(2, "0")).join("");
function widthOf(font: Font | undefined, codes: string): number {
  const step = font?.wide ? 2 : 1;
  let width = 0;
  for (let at = 0; at < codes.length; at += step) width += font?.widths.get(Number.parseInt(hexOf(codes.slice(at, at + step)), 16)) ?? font?.usual ?? 500;
  return width / 1000;
}
function shown(font: Font | undefined, codes: string): string {
  if (!font?.letters) return font?.wide ? "" : plain(codes);
  const step = font.wide ? 2 : 1;
  let out = "";
  for (let at = 0; at < codes.length; at += step) {
    const code = codes.slice(at, at + step);
    out += font.letters.get(hexOf(code)) ?? (font.wide ? "" : plain(code));
  }
  return out;
}

const ESCAPES: Record<string, string> = { n: "\n", r: "\r", t: "\t", b: "\b", f: "\f" };
const literal = (token: string) =>
  token.startsWith("<")
    ? (token.replace(/[^\da-f]/gi, "").match(/..?/g) ?? []).map((pair) => String.fromCharCode(Number.parseInt(pair.padEnd(2, "0"), 16))).join("")
    : token.slice(1, -1).replace(/\\([0-7]{1,3}|\r?\n|[\s\S])/g, (_, code: string) => (/^[0-7]/.test(code) ? String.fromCharCode(Number.parseInt(code, 8) & 255) : /^\r?\n/.test(code) ? "" : (ESCAPES[code] ?? code)));

type Matrix = [number, number, number, number, number, number];
const times = (a: Matrix, b: Matrix): Matrix => [
  a[0] * b[0] + a[1] * b[2], a[0] * b[1] + a[1] * b[3],
  a[2] * b[0] + a[3] * b[2], a[2] * b[1] + a[3] * b[3],
  a[4] * b[0] + a[5] * b[2] + b[4], a[4] * b[1] + a[5] * b[3] + b[5],
];
const SAME: Matrix = [1, 0, 0, 1, 0, 0];
// The longest text piece is bounded, so that one that never closes ends the search.
const TOKENS = /\((?:\\[\s\S]|[^\\()]|\((?:\\[\s\S]|[^\\()]){0,9999}\)){0,9999}\)|<<|>>|<[\da-fA-F\s]*>|[[\]]|\/[^\s()<>[\]{}/%]*|[-+]?(?:\d+\.?\d*|\.\d+)|[A-Za-z'"][\w*]*/g;

/** The words of one page in the order they are drawn, a line of them for each line. */
function pageText(content: string, fonts: Map<string, Font>): string {
  const out: string[] = [];
  let ctm = SAME;
  const saved: Matrix[] = [];
  let line = SAME;
  let text = SAME;
  let font: Font | undefined;
  let size = 1;
  let leading = 0;
  let last: { x: number; y: number } | null = null;
  let given: string[] = [];
  const number = (back: number) => Number(given[given.length - back]) || 0;
  const move = (x: number, y: number) => {
    line = times([1, 0, 0, 1, x, y], line);
    text = line;
  };
  const show = (words: string, width: number) => {
    const place = times(text, ctm);
    const height = Math.abs(size * Math.hypot(place[2], place[3])) || 1;
    if (last) {
      const gap = place[4] - last.x;
      if (Math.abs(place[5] - last.y) > height * 0.4) out.push("\n");
      // Another column on the same line, or the next word of it.
      else if (gap > height * 2.5 || gap < -height * 2.5) out.push("\t");
      else if (gap > height * 0.15 && !/\s$/.test(out.at(-1) ?? "") && !/^\s/.test(words)) out.push(" ");
    }
    if (words) out.push(words);
    text = times([1, 0, 0, 1, width * size, 0], text);
    const end = times(text, ctm);
    last = { x: end[4], y: end[5] };
  };
  for (const [token] of content.matchAll(TOKENS)) {
    if (!/^[A-Za-z'"]/.test(token)) {
      given.push(token);
      continue;
    }
    if (token === "q") saved.push(ctm);
    else if (token === "Q") ctm = saved.pop() ?? SAME;
    else if (token === "cm") ctm = times([number(6), number(5), number(4), number(3), number(2), number(1)], ctm);
    else if (token === "BT") line = text = SAME;
    else if (token === "Tm") line = text = [number(6), number(5), number(4), number(3), number(2), number(1)];
    else if (token === "Td") move(number(2), number(1));
    else if (token === "TD") {
      leading = -number(1);
      move(number(2), number(1));
    } else if (token === "TL") leading = number(1);
    else if (token === "T*") move(0, -leading);
    else if (token === "Tf") {
      font = fonts.get(given[given.length - 2]?.slice(1) ?? "");
      size = number(1);
    } else if (token === "Tj" || token === "'" || token === '"') {
      if (token !== "Tj") move(0, -leading);
      const codes = literal(given[given.length - 1] ?? "()");
      show(shown(font, codes), widthOf(font, codes));
    } else if (token === "TJ") {
      let words = "";
      let width = 0;
      for (const part of given.slice(given.lastIndexOf("[") + 1)) {
        if (/^[(<]/.test(part)) {
          const codes = literal(part);
          words += shown(font, codes);
          width += widthOf(font, codes);
        } else {
          if (Number(part) < -200 && !words.endsWith(" ")) words += " ";
          width -= (Number(part) || 0) / 1000;
        }
      }
      show(words, width);
    }
    given = [];
  }
  return out.join("");
}

/**
 * The text of each page, "" for a page without any (a scan), or null when the
 * file cannot be opened (damaged, or locked by a password). It ends after
 * `most.pages` pages, or with the page that reaches `most.chars` characters.
 */
export async function pdfPages(bytes: Uint8Array, most = { pages: Infinity, chars: Infinity }): Promise<string[] | null> {
  const pdf = await openPdf(bytes);
  if (!pdf) return null;
  const { objects } = pdf;
  const refs = (text: string) => [...text.matchAll(/(\d+)\s+\d+\s+R/g)].map((found) => Number(found[1]));
  const pages: number[] = [];
  const seen = new Set<number>();
  const next = [...objects].filter(([, dict]) => /\/Type\s*\/Pages\b/.test(dict) && !/\/Parent\b/.test(dict)).map(([id]) => id).reverse();
  while (next.length && pages.length < most.pages) {
    const id = next.pop()!;
    if (seen.has(id)) continue;
    seen.add(id);
    const kids = /\/Kids\s*\[([^\]]*)\]/.exec(objects.get(id) ?? "");
    if (kids) for (const kid of refs(kids[1]).reverse()) next.push(kid);
    else if (/\/Type\s*\/Page\b/.test(objects.get(id) ?? "")) pages.push(id);
  }
  if (!pages.length) return null;

  const known = new Map<number, Font>();
  const out: string[] = [];
  let chars = 0;
  for (const page of pages) {
    if (chars >= most.chars) break;
    // A page takes its fonts from the group it is in when it names none.
    let holder = objects.get(page) ?? "";
    for (let up = 0; up < 8 && !/\/Resources\b/.test(holder); up += 1) holder = objects.get(refs(/\/Parent\s+\d+\s+\d+\s+R/.exec(holder)?.[0] ?? "")[0]) ?? "";
    const shared = /\/Resources\s+(\d+)\s+\d+\s+R/.exec(holder);
    const resources = shared ? (objects.get(Number(shared[1])) ?? "") : holder;
    const named = /\/Font\s*(?:<<([\s\S]*?)>>|(\d+)\s+\d+\s+R)/.exec(resources);
    const list = named ? (named[1] ?? objects.get(Number(named[2])) ?? "") : "";
    const fonts = new Map<string, Font>();
    for (const [, name, id] of list.matchAll(/\/([^\s/<>[\]()]+)\s+(\d+)\s+\d+\s+R/g)) {
      const key = Number(id);
      if (!known.has(key)) known.set(key, await fontOf(pdf, key));
      fonts.set(name, known.get(key)!);
    }
    const contents = /\/Contents\s*(\[[^\]]*\]|\d+\s+\d+\s+R)/.exec(objects.get(page) ?? "");
    let content = "";
    for (const id of refs(contents?.[1] ?? "")) {
      const direct = objects.get(id) ?? "";
      const parts = /^\s*\[/.test(direct) ? refs(direct) : [id];
      for (const part of parts) content += `${await pdf.stream(part)}\n`;
    }
    out.push(clean(pageText(content, fonts)));
    chars += out.at(-1)!.length;
  }
  return out;
}
