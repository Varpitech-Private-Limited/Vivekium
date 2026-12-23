// A small PDF 1.4 writer: pages of vector drawing and text in three
// standard faces (no embedding needed), WinAnsi text, an Info dictionary and
// a correct cross-reference table. Enough for the V-HINT download on the
// demo host, where nothing may leave the browser. Coordinates are points
// from the bottom-left corner, as in PDF.
import { WIDTHS } from "./metrics";

export type Font = "Helvetica" | "Helvetica-Bold" | "Courier";
export type Rgb = readonly [number, number, number];

const FONTS: Font[] = ["Helvetica", "Helvetica-Bold", "Courier"];

// cp1252 codes 0x80 to 0x9F that differ from Latin-1. The em dash (0x97) is
// left out on purpose: no em dash reaches a page.
const WIN_ANSI: Record<string, number> = {
  "\u20ac": 0x80, "\u201a": 0x82, "\u0192": 0x83, "\u201e": 0x84, "\u2026": 0x85, "\u2020": 0x86,
  "\u2021": 0x87, "\u02c6": 0x88, "\u2030": 0x89, "\u0160": 0x8a, "\u2039": 0x8b, "\u0152": 0x8c,
  "\u017d": 0x8e, "\u2018": 0x91, "\u2019": 0x92, "\u201c": 0x93, "\u201d": 0x94, "\u2022": 0x95,
  "\u2013": 0x96, "\u02dc": 0x98, "\u2122": 0x99, "\u0161": 0x9a, "\u203a": 0x9b, "\u0153": 0x9c,
  "\u017e": 0x9e, "\u0178": 0x9f,
};

/** Text the standard faces can show: the rupee sign becomes "Rs", others a question mark. */
export function printable(text: string): string {
  return text.replace(/\u20b9\s*/g, "Rs ").replace(/\s+/g, " ");
}

function code(char: string): number {
  const point = char.codePointAt(0) ?? 63;
  if (point >= 32 && point <= 126) return point;
  if (point >= 160 && point <= 255) return point;
  return WIN_ANSI[char] ?? 63;
}

/** Width of `text` in points. */
export function measure(text: string, font: Font, size: number): number {
  // Every Courier character is as wide as the next.
  if (font === "Courier") return [...text].length * size * 0.6;
  let total = 0;
  for (const char of text) total += WIDTHS[font][code(char) - 32] ?? 0;
  return (total * size) / 1000;
}

/** A PDF string literal, WinAnsi bytes as Latin-1 characters. */
function literal(text: string): string {
  let out = "(";
  for (const char of text) {
    const byte = code(char);
    if (byte === 40 || byte === 41 || byte === 92) out += "\\" + String.fromCharCode(byte);
    else out += String.fromCharCode(byte);
  }
  return out + ")";
}

const num = (value: number) => (Math.round(value * 100) / 100).toString();
const rgb = ([r, g, b]: Rgb) => `${num(r / 255)} ${num(g / 255)} ${num(b / 255)}`;

/** One page's drawing operators. */
export class Page {
  readonly ops: string[] = [];

  text(x: number, y: number, text: string, font: Font, size: number, color: Rgb): void {
    this.ops.push(`BT /F${FONTS.indexOf(font) + 1} ${num(size)} Tf ${rgb(color)} rg ${num(x)} ${num(y)} Td ${literal(text)} Tj ET`);
  }

  textRight(right: number, y: number, text: string, font: Font, size: number, color: Rgb): void {
    this.text(right - measure(text, font, size), y, text, font, size, color);
  }

  rect(x: number, y: number, w: number, h: number, paint: { fill?: Rgb; stroke?: Rgb; width?: number }): void {
    this.paint(`${num(x)} ${num(y)} ${num(w)} ${num(h)} re`, paint);
  }

  line(x1: number, y1: number, x2: number, y2: number, stroke: Rgb, width: number): void {
    this.paint(`${num(x1)} ${num(y1)} m ${num(x2)} ${num(y2)} l`, { stroke, width });
  }

  /** An open (polyline) or closed path through the points. */
  path(points: [number, number][], paint: { fill?: Rgb; stroke?: Rgb; width?: number; close?: boolean }): void {
    const [first, ...rest] = points;
    const body = `${num(first[0])} ${num(first[1])} m ${rest.map(([x, y]) => `${num(x)} ${num(y)} l`).join(" ")}${paint.close === false ? "" : " h"}`;
    this.paint(body, paint);
  }

  /** A rounded box whose ends are half circles: the ground of a chip. */
  pill(x: number, y: number, w: number, h: number, fill: Rgb): void {
    const r = h / 2;
    this.circle(x + r, y + r, r, { fill });
    this.circle(x + w - r, y + r, r, { fill });
    this.rect(x + r, y, w - h, h, { fill });
  }

  circle(cx: number, cy: number, r: number, paint: { fill?: Rgb; stroke?: Rgb; width?: number }): void {
    const k = 0.5523 * r; // four Bezier quarters
    this.paint(
      `${num(cx + r)} ${num(cy)} m ` +
        `${num(cx + r)} ${num(cy + k)} ${num(cx + k)} ${num(cy + r)} ${num(cx)} ${num(cy + r)} c ` +
        `${num(cx - k)} ${num(cy + r)} ${num(cx - r)} ${num(cy + k)} ${num(cx - r)} ${num(cy)} c ` +
        `${num(cx - r)} ${num(cy - k)} ${num(cx - k)} ${num(cy - r)} ${num(cx)} ${num(cy - r)} c ` +
        `${num(cx + k)} ${num(cy - r)} ${num(cx + r)} ${num(cy - k)} ${num(cx + r)} ${num(cy)} c h`,
      paint,
    );
  }

  private paint(path: string, { fill, stroke, width }: { fill?: Rgb; stroke?: Rgb; width?: number }): void {
    const set = [fill ? `${rgb(fill)} rg` : "", stroke ? `${rgb(stroke)} RG ${num(width ?? 1)} w 0 J 0 j` : ""].filter(Boolean);
    const op = fill && stroke ? "B" : fill ? "f" : "S";
    this.ops.push(`q ${set.join(" ")} ${path} ${op} Q`);
  }
}

export interface Info {
  title: string;
  author: string;
  subject: string;
}

/** The finished file: header, objects, cross-reference table, trailer. */
export function writePdf(pages: Page[], size: { width: number; height: number }, info: Info): Uint8Array {
  const objects: string[] = [];
  const add = (body: string) => objects.push(body); // object n is objects[n - 1]
  add("<< /Type /Catalog /Pages 2 0 R >>");
  const firstPage = 4 + FONTS.length;
  const kids = pages.map((_, index) => `${firstPage + index * 2} 0 R`).join(" ");
  add(`<< /Type /Pages /Count ${pages.length} /Kids [${kids}] >>`);
  add(
    `<< /Title ${literal(info.title)} /Author ${literal(info.author)} /Subject ${literal(info.subject)} ` +
      `/Creator (Vivekium) /Producer (Vivekium demo) >>`,
  );
  FONTS.forEach((font) => add(`<< /Type /Font /Subtype /Type1 /BaseFont /${font} /Encoding /WinAnsiEncoding >>`));
  const fonts = FONTS.map((_, index) => `/F${index + 1} ${4 + index} 0 R`).join(" ");
  pages.forEach((page, index) => {
    const content = page.ops.join("\n");
    add(
      `<< /Type /Page /Parent 2 0 R /MediaBox [0 0 ${num(size.width)} ${num(size.height)}] ` +
        `/Resources << /Font << ${fonts} >> >> /Contents ${firstPage + index * 2 + 1} 0 R >>`,
    );
    add(`<< /Length ${content.length} >>\nstream\n${content}\nendstream`);
  });

  // Every character is one byte (Latin-1), so string offsets are byte offsets.
  let out = "%PDF-1.4\n%\u00e2\u00e3\u00cf\u00d3\n";
  const offsets: number[] = [];
  objects.forEach((body, index) => {
    offsets.push(out.length);
    out += `${index + 1} 0 obj\n${body}\nendobj\n`;
  });
  const xref = out.length;
  out += `xref\n0 ${objects.length + 1}\n0000000000 65535 f \n`;
  out += offsets.map((offset) => `${offset.toString().padStart(10, "0")} 00000 n \n`).join("");
  out += `trailer\n<< /Size ${objects.length + 1} /Root 1 0 R /Info 3 0 R >>\nstartxref\n${xref}\n%%EOF\n`;
  return Uint8Array.from(out, (char) => char.charCodeAt(0));
}
