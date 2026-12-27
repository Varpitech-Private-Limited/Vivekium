// The V-HINT Analysis as one PDF, drawn in the browser. It follows the server's
// file (backend/app/services/vhint/pdf.py), which follows the owner's sample:
// the same sections in the same order, an ink opening panel, violet accents, a
// radar for each parameter, ink table heads, each grade in a tinted chip, and
// the candidate, the position and the company repeated on every page. A row, a
// card or a question moves to the next page whole; only one longer than a page
// is cut. Nothing is reworded here.
import { correctLabel, evidenceLead, isInterviewItem, optionsIn, reach, type Code, type Group, type InterviewItem, type Match, type Likely, type ReportParameter, type TranscriptItem, type VHintReport } from "@/lib/vhint-report";
import { measure, Page, printable, writePdf, type Font, type Rgb } from "./writer";

const hex = (value: string): Rgb => [1, 3, 5].map((at) => parseInt(value.slice(at, at + 2), 16)) as unknown as Rgb;
// The violet brand palette (W-102), as the server's file.
const [INK, INK_CARD, TEXT, VIOLET, VIOLET_DEEP] = ["#060E36", "#101942", "#434A68", "#7F43EC", "#5A25C4"].map(hex);
const [VIOLET_MID, VIOLET_LIGHT, VIOLET_PALE, LINE, WHITE] = ["#BFA0F7", "#E6DAFF", "#F5F0FF", "#E3E4EE", "#FFFFFF"].map(hex);

type Tint = [ink: Rgb, ground: Rgb, edge?: Rgb];
const STRONG: Tint = [WHITE, VIOLET_DEEP];
const GOOD: Tint = [INK, VIOLET_MID];
const FAIR: Tint = [INK, VIOLET_LIGHT];
const WEAK: Tint = [INK, WHITE, INK];
const NONE: Tint = [TEXT, VIOLET_PALE, LINE];
const TINTS: Record<string, Tint> = {
  "Highly Matching": STRONG, Matching: GOOD, "Partly Matching": FAIR, "Not Matching": WEAK,
  Right: STRONG, "Partly right": FAIR, Wrong: WEAK,
  "Strongest choice": STRONG, "Acceptable choice": GOOD, "Weak choice": FAIR, "Harmful choice": WEAK,
  "Strong solution": STRONG, "Workable solution": GOOD, "Weak solution": WEAK,
  "Very High": STRONG, High: GOOD, Medium: FAIR, Low: WEAK,
  "No flags observed": FAIR, "Flagged for review": WEAK,
};
const LIKELIHOODS = ["Low", "Medium", "High", "Very High"];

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
  title: bold(23, 29, WHITE), lead: style(9.2, 13.5, WHITE), tileLabel: style(7.4, 10, VIOLET_MID), tileValue: bold(9.2, 12.5, WHITE),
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

interface Point { label: string; grade: Match }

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

function bullets(title: string, items: string[], width: number, numbered = false): Box[] {
  if (!items.length) return [];
  const rows = listed(items, S.body, width, numbered);
  // The title never stays behind without its first item.
  return [whole([...text(title, S.h3, width), rows[0]]), ...rows.slice(1), gap(2 * MM)];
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
        this.page.rect(MARGIN, this.y - rowH, WIDTH, rowH, { fill: number % 2 ? VIOLET_PALE : WHITE, stroke: LINE, width: 0.5 });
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

/** A section's name, what it covers and its word, over a violet rule. */
const heading = (title: string, purpose: string, word?: string): Box => {
  const wide = word ? WIDTH - 45 * MM : WIDTH;
  return whole([
    columns([[...text(title, S.h1, wide), ...text(purpose, S.muted, wide)], word ? [gap(2.4), chip(word, 45 * MM, "right")] : []], [wide, WIDTH - wide]),
    gap(1.5 * MM),
    { h: 1.2, draw: (page, x, top) => page.rect(x, top - 1.2, WIDTH, 1.2, { fill: VIOLET }) },
    gap(3 * MM),
  ]);
};

// ── The opening page ────────────────────────────────────────────────────────

function opening(flow: Flow, { header, candidate, job, ...report }: VHintReport): void {
  const aside = 52 * MM;
  const notice = [...text(header.confidentiality, S.tileLabel, 46 * MM), ...text(header.candidate_reference, S.tileValue, 46 * MM), ...text(header.report_date, S.tileLabel, 46 * MM)];
  const boxed: Box = {
    h: heightOf(notice) + 4 * MM,
    draw: (page, x, top) => {
      page.rect(x, top - heightOf(notice) - 4 * MM, aside, heightOf(notice) + 4 * MM, { stroke: VIOLET_MID, width: 0.6 });
      drawAll(notice, page, x + 2.5 * MM, top - 2 * MM);
    },
  };
  const tile = INNER / 4;
  const tiles = (
    [["Candidate", candidate.name], ["Employer", job.employer], ["Position", job.title], ["Job reference", header.job_reference]] as const
  ).map(([label, value]) => [...text(label, S.tileLabel, tile - 5 * MM), ...text(value, S.tileValue, tile - 5 * MM)]);
  const tall = Math.max(...tiles.map(heightOf)) + 4.4 * MM;
  flow.card(
    [
      gap(2 * MM),
      columns([[...text(header.title, S.title, INNER - aside - 4 * MM), gap(MM), ...text(header.subtitle, S.lead, INNER - aside - 4 * MM)], [boxed]], [INNER - aside, aside]),
      ...(candidate.headline ? [gap(2 * MM), ...text(candidate.headline, S.lead, INNER)] : []),
      gap(4 * MM),
      {
        h: tall,
        draw: (page, x, top) =>
          tiles.forEach((cell, index) => {
            page.rect(x + index * tile, top - tall, tile - (index < 3 ? 2.5 : 0), tall, { fill: INK_CARD });
            drawAll(cell, page, x + index * tile + 2.5 * MM, top - 2 * MM);
          }),
      },
    ],
    { fill: INK, edge: null },
  );
  flow.space(4 * MM);
  if (candidate.facts.length) {
    flow.card([...text("About the candidate", S.h2, INNER), gap(1.5 * MM), ...labelled(candidate.facts.map((fact) => [fact.label, fact.value]), 3, INNER)]);
    flow.space(3 * MM);
  }
  flow.card(
    [
      ...text("The job", S.h2, INNER),
      gap(1.5 * MM),
      ...labelled([["Employer", job.employer], ["Position", job.title], ["Job level", job.grade_level], ["Location", job.location], ["Reporting to", job.reporting_line], ["Compensation", job.compensation], ["Joining requirement", job.joining_requirement]], 3, INNER),
    ],
    { top: VIOLET },
  );
  flow.space(3 * MM);
  if (report.from_earlier_assessment) {
    flow.card(text("This report comes from an earlier assessment. It shows what was recorded then. Anything that assessment did not collect reads Not assessed, which is not a negative finding.", S.small, INNER), { fill: VIOLET_LIGHT, edge: null, bar: VIOLET });
    flow.space(3 * MM);
  }
  flow.need(60 * MM);
  flow.put([...text("How to read the grades", S.h3, WIDTH), gap(MM)]);
  flow.table(["Grade", "What it means"], report.scale.map((row) => [[chip(row.grade, 34 * MM)], [gap(1.5), ...text(row.meaning, S.td, WIDTH - 42 * MM)]]), [38 * MM, WIDTH - 38 * MM]);
  flow.space(6 * MM);
}

function overall(flow: Flow, { overall: said }: VHintReport): void {
  const widths = [WIDTH * 0.24, WIDTH * 0.41, WIDTH * 0.35];
  const [first, second, third] = widths.map((width) => width - 6 * MM);
  const head = heading("Overall Analysis", "What the four parameters say together. It is not a fifth parameter.");
  const cards = columns(
    [
      [...text("Overall V-HINT grade", S.label, first, "centre"), gap(7 * MM), ...text(said.grade, S.big, first, "centre"), gap(2.5 * MM), steps(reach(said.grade), first), gap(4 * MM), ...text(said.recommendation, S.td, first, "centre"), gap(3 * MM), chip(said.confidence, first, "centre")],
      [radar(said.radar, second, 14 * MM)],
      [...text("The four parameters", S.h3, third), gap(2 * MM), ...ladder(said.radar, third)],
    ],
    widths,
    true,
  );
  flow.need(head.h + cards.h);
  flow.put([head, cards]);
  flow.space(3 * MM);
  if (said.must_have_note) {
    flow.card(text(said.must_have_note, S.h3, INNER), { fill: VIOLET_LIGHT, edge: null, bar: VIOLET_DEEP });
    flow.space(3 * MM);
  }
  flow.card(paras(said.narrative, S.body, INNER), { fill: VIOLET_PALE, edge: null, bar: VIOLET });
  flow.space(3 * MM);
  const points = [...bullets("Strengths", said.strengths, INNER), ...bullets("Gaps", said.gaps, INNER), ...bullets("What to focus on next", said.focus, INNER)];
  if (points.length) flow.card(points);
  flow.space(6 * MM);
}

// ── The four parameters ─────────────────────────────────────────────────────

function groupOut(flow: Flow, group: Group): void {
  const widths = [46 * MM, 36 * MM, WIDTH - 82 * MM];
  const finding = widths[2] - 4 * MM;
  const head = whole([columns([text(group.label, S.h2, WIDTH - 45 * MM), [chip(group.grade, 45 * MM, "right")]], [WIDTH - 45 * MM, 45 * MM]), gap(1.5 * MM), steps(reach(group.grade), WIDTH), gap(2 * MM), ...paras(group.remarks, S.body, WIDTH), gap(2 * MM)]);
  if (!group.lines.length) flow.put([head]);
  else {
    flow.table(
      ["Requirement", "Grade", "Finding and evidence"],
      group.lines.map((line) => [
        text(line.name, S.tdBold, widths[0] - 4 * MM),
        [chip(line.grade, widths[1] - 4 * MM)],
        [...text(line.finding, S.td, finding), ...line.evidence.flatMap((row) => [gap(2), ...text(`${evidenceLead(row)}${row.text}`, { ...S.tiny, color: TEXT }, finding)])],
      ]),
      widths,
      head,
    );
  }
  flow.space(5 * MM);
}

function parameterOut(flow: Flow, block: ReportParameter): void {
  const half = WIDTH / 2;
  const chart = block.chart.length >= 3;
  const wide = chart ? half - 6 * MM : INNER;
  const cover = [...text("What was covered", S.h3, wide), gap(MM), ...text(block.coverage, S.small, wide), gap(3 * MM), chip(block.confidence, wide)];
  const head = heading(block.label, block.purpose, block.grade);
  if (chart) {
    const first = columns([[radar(block.chart, half - 6 * MM, 21 * MM)], cover], [half, half], true);
    flow.need(head.h + first.h);
    flow.put([head, first]);
  } else {
    flow.need(head.h + 40 * MM);
    flow.put([head]);
    flow.card(cover);
  }
  flow.space(3 * MM);
  if (block.remarks.trim()) {
    flow.card(paras(block.remarks, S.body, INNER), { fill: VIOLET_PALE, edge: null, bar: VIOLET });
    flow.space(5 * MM);
  }
  for (const group of block.groups) groupOut(flow, group);
  const findings = (
    [["Aligned", block.aligned], ["Partly aligned", block.partial], ["Gaps", block.gaps], ["Contradictions to clear up", block.contradictions], ["What this reading assumes", block.assumptions]] as const
  ).flatMap(([title, items]) => bullets(title, items, INNER));
  if (findings.length) flow.card(findings);
  flow.space(3 * MM);
  probes(flow, block.label, block.probes);
  flow.space(7 * MM);
}

function probes(flow: Flow, about: string, items: string[]): void {
  if (items.length) flow.card(bullets(`Recommended questions: ${about}`, items, INNER, true), { fill: VIOLET_PALE });
}

// ── Joining, staying, integrity, background ─────────────────────────────────

const facts = (flow: Flow, head: [string, string], rows: [string, string][]) =>
  flow.table(head, rows.map(([label, reading]) => [text(label, S.tdBold, 51 * MM), text(reading, S.td, WIDTH - 59 * MM)]), [55 * MM, WIDTH - 55 * MM]);

function likelyOut(flow: Flow, purpose: string, block: Likely): void {
  const widths = [WIDTH * 0.3, WIDTH * 0.7];
  const [first, second] = widths.map((width) => width - 6 * MM);
  const head = heading(block.title, purpose);
  const said = columns(
    [
      [...text("Grade", S.label, first, "centre"), gap(2 * MM), ...text(block.grade, S.big, first, "centre"), gap(2.5 * MM), steps(LIKELIHOODS.indexOf(block.grade) + 1, first), gap(2 * MM)],
      [...text("Remarks.", S.h3, second), gap(1.5 * MM), ...text(block.limits, S.muted, second)],
    ],
    widths,
    true,
  );
  flow.need(head.h + said.h + 30 * MM);
  flow.put([head, said, gap(3 * MM), ...paras(block.remark, S.body, WIDTH), gap(3 * MM)]);
  if (block.checks.length) {
    flow.table(
      ["Check", "Grade", "Reason"],
      block.checks.map((check) => [text(check.label, S.tdBold, 51 * MM), text(check.grade, S.td, 31 * MM), text(check.reason, S.td, WIDTH - 94 * MM)]),
      [55 * MM, 35 * MM, WIDTH - 90 * MM],
    );
    flow.space(3 * MM);
  }
  flow.put([...text(block.survey, S.muted, WIDTH), gap(3 * MM)]);
  probes(flow, block.title, block.questions);
  flow.space(7 * MM);
}

function proctoring(flow: Flow, { proctoring: block }: VHintReport): void {
  const head = heading("Proctoring and Session Integrity", "What was observed during the assessment session.", block.status);
  flow.need(head.h + 50 * MM);
  flow.put([head]);
  flow.card(paras(block.summary, S.body, INNER));
  flow.space(3 * MM);
  if (block.checks.length) {
    facts(flow, ["Check", "What was recorded"], block.checks.map((check) => [check.label, check.status]));
    flow.space(3 * MM);
  }
  if (block.events.length) {
    const widths = [36 * MM, 50 * MM, WIDTH - 86 * MM];
    flow.table(["When", "What happened", "Detail"], block.events.map((event) => [text(event.at, S.td, widths[0] - 4 * MM), text(event.label, S.tdBold, widths[1] - 4 * MM), text(event.detail, S.td, widths[2] - 4 * MM)]), widths);
    flow.space(3 * MM);
  }
  flow.card([...text("Employer review", S.h3, INNER), gap(MM), ...text(block.review_note ?? "Read this section beside the rest of the report. It moves no grade, and it holds nothing back.", S.small, INNER)], { fill: VIOLET_PALE, edge: null, bar: VIOLET });
  flow.space(7 * MM);
}

/** Employer, response, period, title, pay, then the three third-party checks. */
const BGV = [0.165, 0.105, 0.17, 0.18, 0.12, 0.09, 0.08, 0.09].map((share) => share * WIDTH);
const BGV_HEADS = ["Previous employer", "Response", "Employment period", "Job title", "Compensation", "Education", "Address", "Identity proof"];

function background(flow: Flow, { background: block }: VHintReport): void {
  const head = heading("Background Verification", "What previous employers have confirmed so far, one row for each employer.");
  const rows = block.employers.map((row) =>
    [row.employer, row.response, row.period, row.title, row.compensation, row.education, row.address, row.identity].map((value, index) => text(value, index ? S.tiny : { ...S.tiny, font: "Helvetica-Bold" }, BGV[index] - 2.4 * MM)),
  );
  const headH = 16.5 * MM;
  const heads: Box = {
    h: headH,
    draw: (page, x, top) => {
      page.rect(x, top - headH, WIDTH, headH, { fill: INK });
      const from = x + BGV.slice(0, 5).reduce((sum, width) => sum + width, 0);
      drawAll(text("Third-party checks by the previous employer", S.tinyTh, WIDTH - (from - x) - 2 * MM), page, from + 1.3 * MM, top - 1.2 * MM);
      page.line(from, top - 8 * MM, x + WIDTH, top - 8 * MM, INK_CARD, 0.6);
      let at = x;
      BGV_HEADS.forEach((word, index) => {
        drawAll(text(word, S.tinyTh, BGV[index] - 2 * MM), page, at + 1.3 * MM, top - (index > 4 ? 8.8 : 3) * MM);
        at += BGV[index];
      });
    },
  };
  const body = rows.map((cells, number): Box => {
    const h = Math.max(...cells.map(heightOf)) + 3.4 * MM;
    return {
      h,
      draw: (page, x, top) => {
        page.rect(x, top - h, WIDTH, h, { fill: number % 2 ? VIOLET_PALE : WHITE, stroke: LINE, width: 0.5 });
        let at = x;
        cells.forEach((cell, index) => {
          if (index) page.line(at, top, at, top - h, LINE, 0.5);
          drawAll(cell, page, at + 1.3 * MM, top - 1.7 * MM);
          at += BGV[index];
        });
      },
    };
  });
  const table = rows.length ? [whole([heads, ...body]), gap(3 * MM)] : [];
  flow.need(head.h + 14 * MM + Math.min(heightOf(table), FRAME / 2));
  flow.put([head]);
  flow.card(text(block.status, S.h3, INNER));
  flow.space(3 * MM);
  if (rows.length) {
    flow.put(table);
    flow.card([...text("How to read this view", S.h3, INNER), gap(MM), ...text("Each entry shows what the previous employer answered. Pending means no answer yet. Not reported means the employer did not say, and it is not a failed check.", S.small, INNER)], { fill: VIOLET_PALE, edge: null, bar: VIOLET });
  }
  flow.space(7 * MM);
}

// ── The transcript ──────────────────────────────────────────────────────────

/** Code keeps its spaces; a line wider than the block goes on in the next. */
function codeOut({ language, text: source }: Code): Box[] {
  const columnsWide = Math.floor((INNER - 6 * MM) / (S.code.size * 0.6));
  const rows = source.replace(/\t/g, "    ").split("\n").flatMap((line) => line.match(new RegExp(`.{1,${columnsWide}}`, "g")) ?? [""]);
  const ground = (box: Box): Box => ({ h: box.h, draw: (page, x, top) => { page.rect(x, top - box.h, INNER, box.h + 0.3, { fill: VIOLET_PALE }); box.draw(page, x + 3 * MM, top); } });
  return [gap(1.5 * MM), ...[gap(1.5 * MM), ...text(language, S.label, INNER), ...rows.map((line): Box => ({ h: S.code.leading, draw: (page, x, top) => page.text(x, top - 8, line, "Courier", S.code.size, INK) })), gap(1.5 * MM)].map(ground), gap(2 * MM)];
}

function itemOut(item: TranscriptItem, situation: boolean): Box[] {
  const right = 45 * MM;
  const said = (words: string, kind: Style) => {
    const options = optionsIn(item, words);
    return options ? listed(options, kind, INNER) : paras(words, kind, INNER);
  };
  return [
    columns([text(`${item.reference ?? `Question ${item.number}`}. ${item.kind}`, S.label, INNER - right), item.result ? [chip(item.result, right, "right")] : []], [INNER - right, right]),
    gap(MM),
    ...(situation && item.situation ? [...text(item.case_title ?? "The situation", S.h3, INNER), ...paras(item.situation, S.small, INNER), gap(2 * MM)] : []),
    ...paras(item.question, S.value, INNER),
    ...(item.code ? codeOut(item.code) : [gap(1.5 * MM)]),
    ...text("Candidate's answer", S.label, INNER),
    ...said(item.answer, S.body),
    ...(item.answer_code ? codeOut(item.answer_code) : []),
    ...(item.correct_answer ? [gap(1.5 * MM), ...text(correctLabel(item), S.label, INNER), ...said(item.correct_answer, S.small)] : []),
    ...(item.explanation ? [gap(1.5 * MM), ...text("Why", S.label, INNER), ...paras(item.explanation, S.small, INNER)] : []),
  ];
}

/** One main question of an AI interview: the extra turn when there was one, its grade word and reason. */
function interviewOut(item: InterviewItem): Box[] {
  const right = 45 * MM;
  return [
    columns([text(`Question ${item.position}`, S.label, INNER - right), [chip(item.grade_word, right, "right")]], [INNER - right, right]),
    gap(MM),
    ...paras(item.question, S.value, INNER),
    gap(1.5 * MM),
    ...text("Candidate's answer", S.label, INNER),
    ...paras(item.answer, S.body, INNER),
    ...(item.extra_question
      ? [gap(1.5 * MM), ...text("Further question", S.label, INNER), ...paras(item.extra_question, S.value, INNER), gap(1.5 * MM), ...text("Answer to the further question", S.label, INNER), ...paras(item.extra_answer || "No response recorded", S.body, INNER)]
      : []),
    gap(1.5 * MM),
    ...text("Why", S.label, INNER),
    ...paras(item.reason, S.small, INNER),
  ];
}

function transcript(flow: Flow, { transcript: block }: VHintReport): void {
  const head = heading("Questions and Answers", "Each question in the order it was asked, with the answer as given.");
  flow.need(head.h + 60 * MM);
  flow.put([head, ...text(block.note, S.small, WIDTH), ...(block.conduct_note ? [gap(2 * MM), ...paras(block.conduct_note, S.body, WIDTH)] : []), gap(3 * MM)]);
  for (const section of block.sections) {
    let told: string | null = null;
    section.items.forEach((item, index) => {
      // The situation is printed with the first question asked about it.
      const card = isInterviewItem(item) ? interviewOut(item) : itemOut(item, item.situation !== told);
      told = isInterviewItem(item) ? null : item.situation;
      if (!index) {
        flow.need(Math.min(heightOf(card) + 14 * MM, FRAME));
        flow.put([...text(section.label, S.h2, WIDTH), gap(2 * MM)]);
      }
      flow.card(card, { bar: VIOLET });
      flow.space(3 * MM);
    });
    flow.space(3 * MM);
  }
}

// ── Pages ───────────────────────────────────────────────────────────────────

/** The Vivekium mark (`LogoGlyph`): four ink chevrons round a violet dot. */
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

/** The whole report, in order, the questions and answers last. */
export function vhintPdf(report: VHintReport): Uint8Array {
  const flow = new Flow(furniture(report));
  opening(flow, report);
  overall(flow, report);
  for (const block of report.parameters) parameterOut(flow, block);
  likelyOut(flow, "Join and Stay. Based on what the candidate told us. It is separate from the four parameters.", report.joining);
  likelyOut(flow, "Join and Stay. Based on what the candidate told us, for the years the employer chose.", report.stay);
  proctoring(flow, report);
  background(flow, report);
  transcript(flow, report);
  flow.pages.forEach((page, index) => page.textRight(SIZE.width - MARGIN, 9 * MM, `Page ${index + 1} of ${flow.pages.length}`, "Helvetica", 7.4, TEXT));
  return writePdf(flow.pages, SIZE, { title: `${report.header.title}: ${report.candidate.name}`, author: report.header.company, subject: report.job.title });
}
