// The V-HINT Analysis (5.0) as one PDF, drawn in the browser. It follows the
// server's file (backend/app/services/vhint/pdf.py), which follows the owner's
// Version 14 sample: the same sections in the same order under the same
// headings, an ink opening panel, violet only on chips, steps and charts, grey
// pale boxes, ink table heads, and the candidate, the position, the report
// title, the company with its legal name and the page number on every
// page. A row, an item or an answer moves to the next page whole; only one
// longer than a page is cut. Nothing is reworded here.
import type { Grade, Likely, Part, VHintReport } from "@/lib/vhint-report-v14";
import { measure, Page, printable, writePdf, type Font, type Rgb } from "./writer";

const hex = (value: string): Rgb => [1, 3, 5].map((at) => parseInt(value.slice(at, at + 2), 16)) as unknown as Rgb;
// The brand palette, as the server's file: violet is the accent (W-105).
const [INK, TEXT, VIOLET, VIOLET_DEEP, VIOLET_MID] = ["#060E36", "#434A68", "#7F43EC", "#5A25C4", "#BFA0F7"].map(hex);
const [VIOLET_LIGHT, PALE, LOW, LINE, WHITE] = ["#E6DAFF", "#F4F4F6", "#ECEDF4", "#E3E4EE", "#FFFFFF"].map(hex);
const [TEAL_PALE, TEAL_INK] = ["#D8F3EC", "#075E4C"].map(hex);

type Tint = [ink: Rgb, ground: Rgb, edge?: Rgb];
const STRONG: Tint = [WHITE, VIOLET_DEEP];
const GOOD: Tint = [INK, VIOLET_MID];
const FAIR: Tint = [INK, VIOLET_LIGHT];
const WEAK: Tint = [INK, LOW];
const NONE: Tint = [INK, WHITE, LINE];
const CONFIRMED: Tint = [TEAL_INK, TEAL_PALE];
const SETTLED: Tint = [INK, WHITE, INK];
const PROOF: Tint = [TEXT, WHITE, VIOLET_MID];
const TINTS: Record<string, Tint> = {
  "Very High": STRONG, High: GOOD, Medium: FAIR, Low: WEAK, "Not enough information": NONE,
  Replied: CONFIRMED, Confirmed: CONFIRMED, Checked: CONFIRMED,
  Supported: SETTLED, "Meets the need": SETTLED, Reached: SETTLED,
  Shown: PROOF, "Only stated": PROOF, "Not shown": PROOF,
};
const GRADE_WORDS = ["Very High", "High", "Medium", "Low"];
/** How many of the four steps a grade fills. None for Not enough information. */
const reach = (grade: string) => (GRADE_WORDS.includes(grade) ? 4 - GRADE_WORDS.indexOf(grade) : 0);

const MM = 72 / 25.4;
const SIZE = { width: 595.28, height: 841.89 };
const MARGIN = 15 * MM;
const TOP = 27 * MM;
const BOTTOM = 17 * MM;
const WIDTH = SIZE.width - 2 * MARGIN;
const FRAME = SIZE.height - TOP - BOTTOM;
const PAD = 4 * MM;
/** The text column inside a card. */
const INNER = WIDTH - 2 * PAD;

interface Style { size: number; leading: number; font: Font; color: Rgb }
const style = (size: number, leading: number, color: Rgb = TEXT, font: Font = "Helvetica"): Style => ({ size, leading, color, font });
const bold = (size: number, leading: number, color: Rgb = INK) => style(size, leading, color, "Helvetica-Bold");
const S = {
  kicker: bold(8.4, 12, LOW), title: bold(21, 26, WHITE), lead: style(9.6, 13.5, WHITE), tileLabel: style(7.4, 10, LOW), tileValue: bold(9.2, 12.5, WHITE), eyebrow: bold(8.2, 11, VIOLET_DEEP), tag: bold(8, 11, TEXT),
  h1: bold(15.5, 20), h2: bold(11, 15), h3: bold(9.2, 13), body: style(9.2, 13.8), small: style(8.2, 11.8), muted: style(8.2, 11.8, TEXT),
  label: bold(7.4, 10.4, TEXT), value: bold(9.2, 12.8), th: bold(8, 11, WHITE), td: style(8.4, 12), tdBold: bold(8.4, 12), tiny: style(7.3, 10.2),
  tinyTh: bold(7, 9.5, WHITE), big: bold(15, 19), axis: style(7.4, 9.4), code: style(7.6, 10.6, INK, "Courier"),
};

/** Something of a known height that draws itself from its top left corner. */
interface Box { h: number; draw(page: Page, x: number, top: number): void }

const gap = (h: number): Box => ({ h, draw: () => {} });
const heightOf = (boxes: Box[]) => boxes.reduce((sum, box) => sum + box.h, 0);
function drawAll(boxes: Box[], page: Page, x: number, top: number): void {
  for (const box of boxes) {
    box.draw(page, x, top);
    top -= box.h;
  }
}

/** Break one paragraph into lines. A word is cut only when it is wider than the column. */
function lines(text: string, { font, size }: Style, width: number): string[] {
  const out: string[] = [];
  let line = "";
  for (let word of printable(text).trim().split(" ")) {
    const next = line ? `${line} ${word}` : word;
    if (measure(next, font, size) <= width) {
      line = next;
      continue;
    }
    if (line) out.push(line);
    while (measure(word, font, size) > width) {
      let cut = word.length - 1;
      while (cut > 1 && measure(word.slice(0, cut), font, size) > width) cut -= 1;
      out.push(word.slice(0, cut));
      word = word.slice(cut);
    }
    line = word;
  }
  return line ? [...out, line] : out;
}

type Align = "left" | "centre" | "right";

/** Text as one box for each line, so a card longer than a page can go on. */
const text = (value: string, kind: Style, width: number, align: Align = "left"): Box[] =>
  lines(value, kind, width).map((line) => ({
    h: kind.leading,
    draw: (page, x, top) => {
      const spare = width - measure(line, kind.font, kind.size);
      page.text(x + (align === "left" ? 0 : align === "right" ? spare : spare / 2), top - kind.leading + (kind.leading - kind.size) / 2 + kind.size * 0.22, line, kind.font, kind.size, kind.color);
    },
  }));

/** Long text: one paragraph for each block between blank lines. */
const paras = (value: string, kind: Style, width: number): Box[] =>
  value.split(/\n\s*\n/).map((part) => part.trim()).filter(Boolean).flatMap((part, index) => [...(index ? [gap(1.6 * MM)] : []), ...text(part, kind, width)]);

/** Lines kept together as one box. */
const whole = (boxes: Box[]): Box => ({ h: heightOf(boxes), draw: (page, x, top) => drawAll(boxes, page, x, top) });

const CHIP = 5.2 * MM;
function chip(word: string, width: number, align: Align = "left"): Box {
  const [ink, ground, edge] = TINTS[word] ?? NONE;
  const size = 7.8;
  const wide = measure(word, "Helvetica-Bold", size) + 4 * MM;
  return {
    h: CHIP,
    draw: (page, x, top) => {
      const at = x + (align === "left" ? 0 : align === "right" ? width - wide : (width - wide) / 2);
      // A border is the pill drawn twice: the edge, then the ground inside it.
      if (edge) page.pill(at, top - CHIP, wide, CHIP, edge);
      const inset = edge ? 0.7 : 0;
      page.pill(at + inset, top - CHIP + inset, wide - 2 * inset, CHIP - 2 * inset, ground);
      page.text(at + 2 * MM, top - CHIP / 2 - size * 0.34, word, "Helvetica-Bold", size, ink);
    },
  };
}

/** Four steps, filled up to the grade. Beside its word, never instead of it. */
const steps = (filled: number, width: number): Box => ({
  h: 1.7 * MM,
  draw: (page, x, top) => {
    const space = 1.2 * MM;
    const each = (width - 3 * space) / 4;
    for (let index = 0; index < 4; index += 1) page.rect(x + index * (each + space), top - 1.7 * MM, each, 1.7 * MM, { fill: index < filled ? VIOLET : LINE });
  },
});

interface Point { label: string; grade: Grade }

/** The grades of one chart on their axes, best at the rim. A line that was not assessed sits at the centre with an open marker. */
function radar(points: Point[], width: number, radius: number): Box {
  const height = 2 * radius + 21 * MM;
  const angle = (index: number) => Math.PI / 2 - (2 * Math.PI * index) / points.length;
  return {
    h: height,
    draw: (page, x, top) => {
      const [cx, cy] = [x + width / 2, top - height / 2];
      const at = (index: number, share: number): [number, number] => [cx + Math.cos(angle(index)) * radius * share, cy + Math.sin(angle(index)) * radius * share];
      const reached = points.map(({ grade }, index) => at(index, reach(grade) / 4));
      const any = points.some(({ grade }) => reach(grade));
      if (any) page.path(reached, { fill: VIOLET_LIGHT });
      for (const ring of [4, 3, 2, 1]) page.path(points.map((_, index) => at(index, ring / 4)), { stroke: LINE, width: 0.6 });
      points.forEach((_, index) => page.line(cx, cy, ...at(index, 1), LINE, 0.6));
      if (any) page.path(reached, { stroke: VIOLET, width: 1.5 });
      reached.forEach(([px, py], index) => page.circle(px, py, MM, reach(points[index].grade) ? { fill: VIOLET } : { fill: WHITE, stroke: TEXT, width: 0.8 }));
      points.forEach(({ label }, index) => {
        const [across, up] = [Math.cos(angle(index)), Math.sin(angle(index))];
        const beside = Math.abs(across) > 0.3;
        const room = Math.min(34 * MM, beside ? width / 2 - radius * Math.abs(across) - 2.5 * MM : width / 2);
        // At most three lines on an axis; the table beneath has the whole name.
        const all = lines(label, S.axis, room);
        const shown = all.length > 3 ? [...all.slice(0, 2), `${all[2].replace(/.{3}$/, "")}...`] : all;
        const tall = shown.length * S.axis.leading;
        const [px, py] = at(index, 1);
        const left = Math.min(Math.max(px - room / 2 + (beside ? Math.sign(across) * (room / 2 + 2.5 * MM) : 0), x), x + width - room);
        drawAll(shown.flatMap((line) => text(line, S.axis, room, "centre")), page, left, py + tall / 2 + up * (tall / 2 + 2 * MM));
      });
    },
  };
}

/** Each name with its grade and its four steps. */
const ladder = (points: Point[], width: number): Box[] =>
  points.map(({ label, grade }) => whole([columns([text(label, S.small, width - 33 * MM), [chip(grade, 32 * MM, "right")]], [width - 32 * MM, 32 * MM]), gap(1.5), steps(reach(grade), width), gap(6)]));

/** Blocks side by side, top aligned; with `edges`, as the parts of one card. */
function columns(cells: Box[][], widths: number[], edges = false): Box {
  const pad = edges ? 3 * MM : 0;
  const h = Math.max(...cells.map(heightOf)) + 2 * pad;
  return {
    h,
    draw: (page, x, top) => {
      if (edges) page.rect(x, top - h, widths.reduce((sum, item) => sum + item, 0), h, { fill: WHITE, stroke: LINE, width: 0.7 });
      let at = x;
      cells.forEach((cell, index) => {
        if (edges && index) page.line(at, top, at, top - h, LINE, 0.7);
        drawAll(cell, page, at + pad, top - pad);
        at += widths[index];
      });
    },
  };
}

function listed(items: string[], kind: Style, width: number, numbered = false): Box[] {
  const indent = 4.6 * MM;
  return items.map((item, index) => {
    const body = text(item, kind, width - indent);
    return whole([{ h: 0, draw: (page, x, top) => drawAll(text(numbered ? `${index + 1}.` : "\u2022", kind, indent), page, x + 0.6 * MM, top) }, { h: heightOf(body), draw: (page, x, top) => drawAll(body, page, x + indent, top) }, gap(1.5)]);
  });
}

/** Label and value pairs in columns, the empty ones left out. */
function labelled(rows: [string, string | null][], across: number, width: number): Box[] {
  const each = width / across;
  const cells = rows.filter(([, value]) => value).map(([label, value]) => [...text(label, S.label, each - 3 * MM), ...text(value!, S.value, each - 3 * MM), gap(2.4 * MM)]);
  return Array.from({ length: Math.ceil(cells.length / across) }, (_, row) => columns(cells.slice(row * across, (row + 1) * across), Array(across).fill(each)));
}

interface Ground { fill?: Rgb; edge?: Rgb | null; bar?: Rgb; top?: Rgb }

// ── The flow of pages ───────────────────────────────────────────────────────

class Flow {
  readonly pages: Page[] = [];
  private y = 0;

  constructor(private readonly furniture: (page: Page) => void) {
    this.turn();
  }

  private get page(): Page {
    return this.pages[this.pages.length - 1];
  }
  private get left(): number {
    return this.y - BOTTOM;
  }
  private turn(): void {
    const page = new Page();
    this.pages.push(page);
    this.furniture(page);
    this.y = SIZE.height - TOP;
  }

  /** Start a new page, unless this one is still empty. */
  turnPage(): void {
    if (this.y < SIZE.height - TOP) this.turn();
  }

  /** Go on at the top of a page unless this much fits here. */
  need(h: number): void {
    if (h > this.left && this.y < SIZE.height - TOP) this.turn();
  }

  space(h: number): void {
    this.y -= Math.min(h, Math.max(this.left, 0));
  }

  put(boxes: Box[]): void {
    for (const box of boxes) {
      this.need(box.h);
      box.draw(this.page, MARGIN, this.y);
      this.y -= box.h;
    }
  }

  /** A card. One that fits a page is never cut; a longer one runs on, with its ground and its edge on every page. */
  card(content: Box[], { fill = WHITE, edge = LINE, bar, top }: Ground = {}): void {
    let rest = [...content];
    const pad = 3 * MM;
    if (heightOf(rest) + 2 * pad <= FRAME) this.need(heightOf(rest) + 2 * pad);
    else this.need(40 * MM);
    while (rest.length) {
      let fits = 0;
      let h = 2 * pad;
      while (fits < rest.length && h + rest[fits].h <= this.left) h += rest[fits++].h;
      if (!fits) {
        if (this.y === SIZE.height - TOP) throw new Error("A line of the report is taller than a page.");
        this.turn();
        continue;
      }
      this.page.rect(MARGIN, this.y - h, WIDTH, h, { fill, ...(edge ? { stroke: edge, width: 0.7 } : {}) });
      if (bar) this.page.rect(MARGIN, this.y - h, 2.4, h, { fill: bar });
      if (top) this.page.rect(MARGIN, this.y - 2.2, WIDTH, 2.2, { fill: top });
      drawAll(rest.slice(0, fits), this.page, MARGIN + PAD, this.y - pad);
      this.y -= h;
      rest = rest.slice(fits);
      if (rest.length) this.turn();
    }
  }

  /** A table under an ink head that repeats on every page it reaches. A row is cut only when it is longer than a page. `title` stays on the page of the first row. */
  table(head: string[], rows: Box[][][], widths: number[], title: Box = gap(0)): void {
    const h = 1.7 * MM;
    const heads = head.map((word, index) => text(word, S.th, widths[index] - 4 * MM));
    const headH = Math.max(...heads.map(heightOf)) + 2 * h;
    const drawHead = () => {
      this.page.rect(MARGIN, this.y - headH, WIDTH, headH, { fill: INK });
      this.cells(heads, widths, h);
      this.y -= headH;
    };
    const tall = (row: Box[][]) => Math.max(...row.map(heightOf)) + 2 * h;
    this.need(title.h + headH + Math.min(tall(rows[0]), FRAME / 2));
    this.put([title]);
    drawHead();
    rows.forEach((row, number) => {
      let rest = row;
      while (rest.some((cell) => cell.length)) {
        if (tall(rest) > this.left && (tall(rest) <= FRAME - headH || this.left < 30 * MM)) {
          this.turn();
          drawHead();
        }
        const taken = rest.map((cell) => {
          let [count, used] = [0, 2 * h];
          while (count < cell.length && used + cell[count].h <= this.left) used += cell[count++].h;
          return cell.slice(0, count);
        });
        const rowH = tall(taken);
        this.page.rect(MARGIN, this.y - rowH, WIDTH, rowH, { fill: number % 2 ? PALE : WHITE, stroke: LINE, width: 0.5 });
        let at = MARGIN;
        for (const width of widths.slice(0, -1)) this.page.line((at += width), this.y, at, this.y - rowH, LINE, 0.5);
        this.cells(taken, widths, h);
        this.y -= rowH;
        rest = rest.map((cell, index) => cell.slice(taken[index].length));
      }
    });
  }

  private cells(cells: Box[][], widths: number[], pad: number): void {
    let at = MARGIN;
    cells.forEach((cell, index) => {
      drawAll(cell, this.page, at + 2 * MM, this.y - pad);
      at += widths[index];
    });
  }
}

/** A section: its small label, its name, what it covers and its word. */
const heading = (eyebrow: string, title: string, purpose: string, word?: string, proof?: string | null): Box => {
  const wide = word ? WIDTH - 62 * MM : WIDTH;
  return whole([
    columns([[...text(eyebrow, S.eyebrow, wide), ...text(title, S.h1, wide), ...text(purpose, S.muted, wide)], word ? [gap(8 * MM), chips([proof ?? null, word], 62 * MM)] : []], [wide, WIDTH - wide]),
    gap(3 * MM),
  ]);
};

// ── Pieces of the 5.0 report ────────────────────────────────────────────────

/** Chips on one line, right aligned: a proof level, then its grade. */
function chips(words: (string | null)[], width: number): Box {
  const shown = words.filter((word): word is string => Boolean(word));
  const wide = (word: string) => measure(word, "Helvetica-Bold", 7.8) + 4 * MM;
  return {
    h: CHIP,
    draw: (page, x, top) => {
      // Drawn from the left, so the proof level is read before its grade.
      let at = x + width - shown.reduce((sum, word) => sum + wide(word), 0) - 1.5 * MM * Math.max(shown.length - 1, 0);
      for (const word of shown) {
        chip(word, wide(word)).draw(page, at, top);
        at += wide(word) + 1.5 * MM;
      }
    },
  };
}

/** "Remarks." in bold, then the server's remark. The first line carries both. */
function remark(value: string, width: number): Box[] {
  const parts = value.split(/\n\s*\n/).map((part) => part.trim()).filter(Boolean);
  if (!parts.length) return [];
  const lead = "Remarks. ";
  const room = measure(lead, "Helvetica-Bold", S.body.size);
  const [first, ...more] = parts;
  const [line, ...rest] = lines(first, S.body, width - room);
  const head: Box = {
    h: S.body.leading,
    draw: (page, x, top) => {
      const y = top - S.body.leading + (S.body.leading - S.body.size) / 2 + S.body.size * 0.22;
      page.text(x, y, "Remarks.", "Helvetica-Bold", S.body.size, INK);
      page.text(x + room, y, line, "Helvetica", S.body.size, TEXT);
    },
  };
  return [head, ...text(rest.join(" "), S.body, width), ...more.flatMap((part) => [gap(1.6 * MM), ...text(part, S.body, width)]), gap(2 * MM)];
}

function questions(flow: Flow, items: string[]): void {
  if (!items.length) return;
  flow.space(3 * MM);
  flow.card([...text("Recommended questions for the interview team", S.h3, INNER), gap(MM), ...listed(items, S.body, INNER, true)], { fill: PALE, edge: null });
}

/** One sub-parameter or result: its name and tag, proof and grade, then the remark and where it was read. */
function gradedItem(title: string, tag: string | null, grade: Grade, proof: string | null, said: string, source: string): Box[] {
  const name = tag ? `${title}  ${tag}` : title;
  const body = text(source ? `${said} ${source}` : said, S.body, WIDTH);
  const head = columns([text(name, S.h3, WIDTH - 64 * MM), [chips([proof, grade], 62 * MM)]], [WIDTH - 62 * MM, 62 * MM]);
  return [whole([gap(2.5 * MM), head, gap(MM), ...body.slice(0, 1)]), ...body.slice(1)];
}

const rule: Box = { h: 2 * MM, draw: (page, x, top) => page.line(x, top - MM, x + WIDTH, top - MM, LINE, 0.6) };

// ── The summary page ────────────────────────────────────────────────────────

function summary(flow: Flow, { header, candidate, job, summary: said, scale, earlier_format }: VHintReport): void {
  const aside = 52 * MM;
  const notice = [...text("Employer view, confidential", S.tileLabel, 46 * MM), ...text(header.candidate_reference, S.tileValue, 46 * MM), ...text(header.report_date, S.tileLabel, 46 * MM)];
  const words = [...text(header.title, S.kicker, INNER - aside), ...text(candidate.name, S.title, INNER - aside), gap(MM), ...text(candidate.headline, S.lead, INNER - aside)];
  flow.card([columns([words, notice], [INNER - aside, aside])], { fill: INK, edge: null });
  flow.space(3 * MM);
  if (earlier_format) {
    flow.card(text("This report was written in an earlier format. It shows what was recorded then; anything that was not collected reads Not enough information.", S.small, INNER), { fill: PALE, edge: null });
    flow.space(3 * MM);
  }
  flow.card(labelled([["Employer", job.employer], ["Position", job.title], ["Location", job.location], ["Reporting to", job.reporting_to], ["Pay for the role", job.pay], ["Joining", job.joining]], 3, INNER));
  flow.space(3 * MM);
  const notes = [job.assessed_at, said.coverage_note].filter((note): note is string => Boolean(note));
  if (notes.length) {
    flow.card(notes.flatMap((note) => text(note, S.value, INNER)), { fill: PALE, edge: null });
    flow.space(3 * MM);
  }
  const half = WIDTH / 2;
  flow.put([columns([[radar(said.parts, half - 6 * MM, 14 * MM)], [gap(3 * MM), ...ladder(said.parts, half - 6 * MM)]], [half, half], true), gap(3 * MM)]);
  flow.card([columns([text("Overall analysis", S.h2, INNER - 50 * MM), [chip(said.overall, 50 * MM, "right")]], [INNER - 50 * MM, 50 * MM]), gap(2 * MM), ...remark(said.remark, INNER), ...(said.missing_note ? text(said.missing_note, S.value, INNER) : [])], { fill: PALE, edge: null });
  flow.space(3 * MM);
  flow.put([
    columns([[...text("Three strengths", S.h3, half - 6 * MM), ...listed(said.strengths, S.body, half - 6 * MM)], [...text("Confirm before you decide", S.h3, half - 6 * MM), ...listed(said.confirm, S.body, half - 6 * MM)]], [half, half], true),
    gap(3 * MM),
  ]);
  const each = INNER / Math.max(scale.rows.length, 1);
  flow.card([...text("What each grade means for this job", S.h3, INNER), gap(MM), ...text(scale.note, S.small, INNER), gap(2 * MM), columns(scale.rows.map((row) => [chip(row.grade, each - 2 * MM), gap(1.2 * MM), ...text(row.meaning, S.tiny, each - 3 * MM)]), Array(scale.rows.length).fill(each))]);
}

// ── The four parts ──────────────────────────────────────────────────────────

/** In place of a table the report holds no rows for, as on the screen. */
const NOT_RECORDED = "Not recorded in this report.";

const ITEMS_TITLE: Record<Part["key"], string> = {
  job_requirements: "Each requirement",
  functional_alignment: "Each area",
  business_match: "Each area",
  performance_outcomes: "Each agreed result",
};

const tagOf = (kind: string, reached?: string | null) => (kind === "Agreed result" ? (reached ?? null) : kind === "Area" ? null : kind);

function partOut(flow: Flow, number: number, part: Part): void {
  const half = WIDTH / 2;
  flow.space(6 * MM);
  flow.put([whole([heading(`Part ${number}`, part.label, part.purpose, part.grade, part.proof), columns([[radar(part.groups, half - 6 * MM, 19 * MM)], [gap(6 * MM), ...ladder(part.groups, half - 6 * MM)]], [half, half], true)]), gap(3 * MM)]);
  flow.put(remark(part.remark, WIDTH));
  if (part.quote) {
    flow.card(text(`Their words: \u201c${part.quote.replace(/^[\u201c"]|[\u201d"]$/g, "")}\u201d`, S.body, INNER), { fill: PALE, edge: null });
    flow.space(2 * MM);
  }
  if (part.note) flow.put([...text(part.note, S.small, WIDTH), gap(MM)]);
  flow.need(40 * MM);
  flow.put(text(ITEMS_TITLE[part.key], S.h2, WIDTH));
  part.items.forEach((item, index) => flow.put([...(index ? [rule] : []), ...gradedItem(item.name, tagOf(item.kind, item.reached), item.grade, item.proof, item.remark || item.reason || "", item.source)]));
  if (part.resume_claims.length) {
    flow.space(4 * MM);
    flow.table(
      ["Resume claim", "Their answers", "Result"],
      part.resume_claims.map((row) => [text(row.claim, S.tdBold, 58 * MM), text(row.answers, S.td, WIDTH - 108 * MM), [chip(row.result, 38 * MM)]]),
      [62 * MM, WIDTH - 104 * MM, 42 * MM],
      whole([...text("Resume and answers", S.h2, WIDTH), gap(1.5 * MM)]),
    );
  }
  if (part.after_joining) {
    const block = part.after_joining;
    flow.space(4 * MM);
    flow.need(45 * MM);
    flow.put([...text("Performance after joining", S.h2, WIDTH), ...text("How they are likely to perform in this job, by the measures your company uses for its own people.", S.small, WIDTH)]);
    flow.put(gradedItem("Against your own measures", null, block.grade, block.proof, block.remark || block.reason || "", block.source));
  }
  questions(flow, part.questions);
}

// ── Join and Stay, expects and offers, the first 90 days ────────────────────

function likely(flow: Flow, block: Likely): void {
  const said = remark(block.remark, WIDTH);
  flow.put([whole([gap(3 * MM), columns([text(block.label, S.h2, WIDTH - 62 * MM), [chips([block.proof ?? null, block.grade], 62 * MM)]], [WIDTH - 62 * MM, 62 * MM]), gap(1.5 * MM), ...said.slice(0, 1)]), ...said.slice(1)]);
  if (block.checks.length) {
    flow.table(["Check", "Grade", "Reason"], block.checks.map((check) => [text(check.label, S.tdBold, 46 * MM), [chip(check.grade, 38 * MM)], text(check.reason, S.td, WIDTH - 96 * MM)]), [50 * MM, 42 * MM, WIDTH - 92 * MM]);
  }
  if (block.survey) flow.put([gap(1.5 * MM), ...text(block.survey, S.muted, WIDTH)]);
}

function joinStay(flow: Flow, { join_stay: block }: VHintReport): void {
  flow.space(6 * MM);
  flow.put([heading("Part 5", "Join and Stay", block.note)]);
  likely(flow, block.join);
  likely(flow, block.stay);
  questions(flow, block.questions);
}

function expectsOffers(flow: Flow, { expects_offers: rows }: VHintReport): void {
  flow.space(6 * MM);
  const side = (WIDTH - 72 * MM) / 2;
  const title = heading("Expects and offers", "What they expect and what the job offers", "Settle the differences before the offer.");
  if (!rows.length) return flow.put([title, ...text(NOT_RECORDED, S.body, WIDTH)]);
  flow.table(["Point", "They expect", "The job offers", "Result"], rows.map((row) => [text(row.point, S.tdBold, 30 * MM), text(row.expects, S.td, side - 4 * MM), text(row.offers, S.td, side - 4 * MM), [chip(row.result, 34 * MM)]]), [34 * MM, side, side, 38 * MM], title);
}

function firstDays(flow: Flow, { first_90_days: rows }: VHintReport): void {
  flow.space(6 * MM);
  const side = (WIDTH - 30 * MM) / 2;
  const title = heading("First 90 days", "If they join", "Where they will need support, and what to agree early.");
  if (!rows.length) return flow.put([title, ...text(NOT_RECORDED, S.body, WIDTH)]);
  flow.table(["Time", "Support needed", "What the manager should agree"], rows.map((row) => [text(row.period, S.tdBold, 26 * MM), text(row.support, S.td, side - 4 * MM), text(row.agree, S.td, side - 4 * MM)]), [30 * MM, side, side], title);
}

// ── Background verification and conversation notes ──────────────────────────

const BGV = [0.19, 0.1, 0.15, 0.17, 0.1, 0.1, 0.09, 0.1].map((share) => share * WIDTH);
const BGV_HEADS = ["Employer", "Reply", "Period", "Job title", "Pay", "Education", "Address", "Identity"];

function background(flow: Flow, { background: block }: VHintReport): void {
  flow.space(6 * MM);
  const title = heading("Background verification", "What past employers confirmed", "With the candidate's consent, every previous employer is asked. The report shows who replied.", block.status);
  if (block.employers.length) {
    flow.table(
      BGV_HEADS,
      block.employers.map((row) => [
        [...text(row.employer, S.tiny, BGV[0] - 4 * MM), ...(row.present ? text("Present employer", S.label, BGV[0] - 4 * MM) : [])],
        text(row.reply, S.tiny, BGV[1] - 4 * MM),
        [...text(row.period, S.tiny, BGV[2] - 4 * MM), ...(row.period_note ? text(row.period_note, S.label, BGV[2] - 4 * MM) : [])],
        [...text(row.title, S.tiny, BGV[3] - 4 * MM), ...(row.title_note ? text(row.title_note, S.label, BGV[3] - 4 * MM) : [])],
        ...[row.pay, row.education, row.address, row.identity].map((value, index) => text(value, S.tiny, BGV[index + 4] - 4 * MM)),
      ]),
      BGV,
      title,
    );
  } else flow.put([title]);
  flow.put([gap(3 * MM), ...remark(block.remark, WIDTH), ...(block.note ? text(block.note, S.muted, WIDTH) : [])]);
}

function conversationNotes(flow: Flow, { conversation_notes: block, clarity }: VHintReport): void {
  flow.space(6 * MM);
  flow.put([heading("Conversation notes", "How the conversation took place", block.note)]);
  if (block.facts.length) flow.card(labelled(block.facts.map(({ label, value }) => [label, value]), 4, INNER));
  flow.put([gap(3 * MM), ...remark(block.remark, WIDTH), ...(block.conduct ? [...text(block.conduct, S.body, WIDTH), gap(2 * MM)] : []), ...text(block.identity, S.value, WIDTH)]);
  if (clarity) {
    const said = remark(clarity.remark, WIDTH);
    flow.put([whole([gap(4 * MM), columns([text("Clarity of answers", S.h2, WIDTH - 62 * MM), [chips([clarity.proof ?? null, clarity.grade], 62 * MM)]], [WIDTH - 62 * MM, 62 * MM]), gap(1.5 * MM), ...said.slice(0, 1)]), ...said.slice(1)]);
  }
}

// ── The full conversation ───────────────────────────────────────────────────

function conversation(flow: Flow, { questions_answers: block }: VHintReport): void {
  flow.put([heading("Questions and answers", "The full conversation", block.note)]);
  for (const item of block.items) {
    const said = item.answer !== null ? paras(item.answer, S.body, INNER) : text(`Private answer. Topic for discussion: ${item.private_topic}.`, S.muted, INNER);
    flow.card([...text(item.mode ? `${item.ref}. ${item.kind} \u00b7 ${item.mode}` : `${item.ref}. ${item.kind}`, S.tag, INNER), gap(0.6 * MM), ...paras(item.question, S.value, INNER), gap(MM), ...said]);
    flow.space(2 * MM);
  }
}

function mark(page: Page, x: number, y: number, size: number): void {
  const scale = size / 48;
  const at = ([px, py]: number[]): [number, number] => [x + px * scale, y + (48 - py) * scale];
  for (const chevron of [[[17.7, 14], [24, 3.25], [30.3, 14]], [[34, 17.7], [44.75, 24], [34, 30.3]], [[30.3, 34], [24, 44.75], [17.7, 34]], [[14, 30.3], [3.25, 24], [14, 17.7]]]) {
    page.path(chevron.map(at), { stroke: INK, width: 2.65 * scale, close: false });
  }
  page.circle(...at([24, 24]), 5.2 * scale, { fill: VIOLET });
}

/** The value on one line, cut with dots when it is longer than that. */
function oneLine(value: string, { font, size }: Style, width: number): string {
  let kept = printable(value);
  if (measure(kept, font, size) <= width) return kept;
  while (kept && measure(`${kept}...`, font, size) > width) kept = kept.slice(0, -1).trimEnd();
  return `${kept}...`;
}

/** What every page repeats: the candidate and the position, the company and the report. */
function furniture({ header, candidate, job }: VHintReport): (page: Page) => void {
  const half = WIDTH / 2;
  return (page) => {
    const top = SIZE.height - 10 * MM;
    page.text(MARGIN, top - 3 * MM, oneLine(candidate.name, S.value, half), "Helvetica-Bold", 9.2, INK);
    page.text(MARGIN, top - 7.4 * MM, oneLine(`Position: ${job.title}`, S.small, half), "Helvetica", 8, TEXT);
    mark(page, SIZE.width - MARGIN - 9 * MM, top - 8.4 * MM, 9 * MM);
    const right = SIZE.width - MARGIN - 11.5 * MM;
    page.textRight(right, top - 3 * MM, `${header.company} / ${header.legal_name}`, "Helvetica-Bold", 9.2, INK);
    page.textRight(right, top - 7.4 * MM, header.title, "Helvetica", 8, TEXT);
    page.line(MARGIN, SIZE.height - 21 * MM, SIZE.width - MARGIN, SIZE.height - 21 * MM, VIOLET, 1.2);
    page.line(MARGIN, 13.5 * MM, SIZE.width - MARGIN, 13.5 * MM, LINE, 0.6);
    page.text(MARGIN, 9 * MM, header.confidentiality, "Helvetica", 7.4, TEXT);
  };
}

/** The whole report, in the screen's order, the full conversation last. */
export function vhintPdf(report: VHintReport): Uint8Array {
  const flow = new Flow(furniture(report));
  summary(flow, report);
  flow.turnPage();
  report.parts.forEach((part, index) => partOut(flow, index + 1, part));
  joinStay(flow, report);
  expectsOffers(flow, report);
  firstDays(flow, report);
  background(flow, report);
  conversationNotes(flow, report);
  flow.turnPage();
  conversation(flow, report);
  flow.pages.forEach((page, index) => page.textRight(SIZE.width - MARGIN, 9 * MM, `Page ${index + 1} of ${flow.pages.length}`, "Helvetica", 7.4, TEXT));
  return writePdf(flow.pages, SIZE, { title: `${report.header.title}: ${report.candidate.name}`, author: report.header.company, subject: report.job.title });
}
