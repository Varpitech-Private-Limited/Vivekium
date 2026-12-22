// The two V-HINT downloads built in the browser for the demo host: the same
// document as backend/app/services/vhint/pdf.py (same order, words, page
// furniture and measures), so a change there is made here too. Words only:
// every grade is printed as the server's word, never a number.
import type { ReportAccess } from "@/components/report-access-panel";
import { SHORT_NOTE, type VHintReport } from "@/components/vhint/types";
import { type Font, measure, Page, printable, type Rgb, writePdf } from "./writer";

export const FOOTER = "Confidential. Prepared for this job only.";
const SUBTITLE = "Vivekium's Human Intelligence Analysis";
const BGV_WITHHELD = "Verification findings are not included in this copy.";
const REASONS_LABEL = "As the candidate stated them. Not verified.";
const KEYS = ["A", "B", "C", "D"] as const;
const LABELS: Record<(typeof KEYS)[number], string> = {
  A: "Job-based requirements",
  B: "Functional alignment",
  C: "Business match",
  D: "Performance outcomes",
};
const GRADES = ["Very High", "High", "Medium", "Low"];

// DESIGN.md: navy is structure, teal is evidence, paper is the field.
const NAVY: Rgb = [0x1b, 0x2b, 0x4b];
const TEAL: Rgb = [0x0f, 0x6b, 0x5c];
const MUTED: Rgb = [0x5b, 0x65, 0x78];
const LINE: Rgb = [0xdd, 0xd6, 0xcb];
const PAPER: Rgb = [0xf6, 0xf2, 0xeb];
const KITE_FILL: Rgb = [0xdf, 0xe1, 0xe6];

const MM = 72 / 25.4;
const PAGE_W = 595.2756;
const PAGE_H = 841.8898;
const PAGE_MARGIN = 18 * MM;
const TOP = 25 * MM;
const BOTTOM = 20 * MM;
// reportlab's frame pads its content by 6 points on every side.
const MARGIN = PAGE_MARGIN + 6;
const WIDTH = PAGE_W - 2 * MARGIN;
const CONTENT_TOP = PAGE_H - TOP - 6;
const CONTENT_BOTTOM = BOTTOM + 6;
const BODY_HEIGHT = CONTENT_TOP - CONTENT_BOTTOM;

interface Style {
  font: Font;
  size: number;
  leading: number;
  color: Rgb;
  before?: number;
  after?: number;
}

const S = {
  name: { font: "Times-Bold", size: 24, leading: 28, color: NAVY, after: 1.5 * MM },
  lead: { font: "Helvetica", size: 11, leading: 15, color: NAVY, after: 3 * MM },
  section: { font: "Times-Bold", size: 16, leading: 20, color: NAVY, before: 7 * MM, after: 1 * MM },
  sub: { font: "Helvetica-Bold", size: 10.5, leading: 14, color: NAVY, before: 3.5 * MM, after: 0.8 * MM },
  body: { font: "Helvetica", size: 9.8, leading: 14.5, color: NAVY, after: 2.6 * MM },
  meta: { font: "Helvetica", size: 8.8, leading: 12.5, color: MUTED, after: 2 * MM },
  label: { font: "Helvetica", size: 8.5, leading: 11, color: MUTED },
  value: { font: "Helvetica-Bold", size: 9.8, leading: 13, color: NAVY },
  cell: { font: "Helvetica", size: 9.8, leading: 13.5, color: NAVY },
  bullet: { font: "Helvetica", size: 9.8, leading: 14, color: NAVY, after: 1.2 * MM },
  remark: { font: "Helvetica", size: 9.3, leading: 13.5, color: NAVY },
} satisfies Record<string, Style>;

interface Run {
  text: string;
  font: Font;
  color: Rgb;
}
type Line = Run[];

const runs = (text: string, style: Style): Run[] => [{ text, font: style.font, color: style.color }];

/** Greedy line filling over runs of mixed faces. */
function wrap(parts: Run[], width: number, size: number): Line[] {
  const lines: Line[] = [];
  let line: Line = [];
  let used = 0;
  for (const part of parts) {
    // A run that does not open with a space continues the word before it ("High" then ". Proceed").
    const glued = !/^\s/.test(part.text);
    printable(part.text).split(" ").filter(Boolean).forEach((word, index) => {
      const wide = measure(word, part.font, size);
      const joined = index === 0 && glued;
      let space = line.length && !joined ? measure(" ", part.font, size) : 0;
      if (line.length && used + space + wide > width) {
        lines.push(line);
        line = [];
        used = 0;
        space = 0;
      }
      const last = line.at(-1);
      const text = last && space ? ` ${word}` : word;
      if (last && last.font === part.font && last.color === part.color) last.text += text;
      else line.push({ text, font: part.font, color: part.color });
      used += space + wide;
    });
  }
  return line.length || !lines.length ? [...lines, line] : lines;
}

class Flow {
  readonly pages: Page[] = [];
  page!: Page;
  y = 0;
  atTop = true;

  constructor() {
    this.newPage();
  }

  newPage(): void {
    this.page = new Page();
    this.pages.push(this.page);
    this.y = CONTENT_TOP;
    this.atTop = true;
  }

  /** Start a new page unless `height` fits on this one. */
  ensure(height: number): void {
    if (!this.atTop && Math.min(height, BODY_HEIGHT) > this.y - CONTENT_BOTTOM) this.newPage();
  }

  gap(height: number): void {
    if (!this.atTop) this.y -= height;
  }

  advance(height: number): void {
    this.y -= height;
    this.atTop = false;
  }
}

interface Block {
  height: number;
  render(flow: Flow): void;
}

function para(parts: Run[] | string, style: Style, indent = 0, bullet = false): Block {
  const lines = wrap(typeof parts === "string" ? runs(parts, style) : parts, WIDTH - indent, style.size);
  return {
    height: (style.before ?? 0) + lines.length * style.leading + (style.after ?? 0),
    render(flow) {
      flow.gap(style.before ?? 0);
      lines.forEach((line, index) => {
        flow.ensure(style.leading);
        const baseline = flow.y - style.leading * 0.78;
        if (bullet && index === 0) flow.page.text(MARGIN + 0.8 * MM, baseline, "\u2022", style.font, style.size, style.color);
        let x = MARGIN + indent;
        for (const run of line) {
          flow.page.text(x, baseline, run.text, run.font, style.size, run.color);
          x += measure(run.text, run.font, style.size);
        }
        flow.advance(style.leading);
      });
      flow.y -= style.after ?? 0;
    },
  };
}

/** Long server text: one paragraph for each block between blank lines, and the
 * note under a text recorded as short. */
function paras(text: string | null | undefined, short = false): Block[] {
  const parts = String(text ?? "")
    .split(/\n\s*\n/)
    .map((part) => part.trim())
    .filter(Boolean);
  const blocks = (parts.length ? parts : [""]).map((part) => para(part, S.body));
  return short ? [...blocks, para(SHORT_NOTE, S.meta)] : blocks;
}

const spacer = (height: number): Block => ({ height, render: (flow) => flow.advance(height) });

/** Blocks that move to the next page together. */
function keep(...blocks: Block[]): Block {
  return {
    height: blocks.reduce((sum, block) => sum + block.height, 0),
    render(flow) {
      flow.ensure(this.height);
      blocks.forEach((block) => block.render(flow));
    },
  };
}

function level(grade: string): number {
  const index = GRADES.indexOf(grade);
  return index < 0 ? 0 : 4 - index;
}

/** Four rising blocks filled up to the grade, and the grade's word. */
function meter(grade: string): Block {
  const height = 8 * MM;
  return {
    height,
    render(flow) {
      flow.ensure(height);
      const base = flow.y - height + 2.4 * MM;
      for (let index = 0; index < 4; index += 1) {
        const x = MARGIN + index * 3.4 * MM;
        flow.page.rect(x, base, 2.6 * MM, (2 + 0.9 * index) * MM, {
          stroke: NAVY,
          width: 0.6,
          fill: index < level(grade) ? NAVY : undefined,
        });
      }
      flow.page.text(MARGIN + 4 * 3.4 * MM + 2 * MM, flow.y - height + 2.8 * MM, grade, "Helvetica-Bold", 9.8, NAVY);
      flow.advance(height);
    },
  };
}

function bullets(title: string, items: string[]): Block[] {
  if (!items.length) return [];
  const rows = items.map((item) => para(item, S.bullet, 4.5 * MM, true));
  return [keep(para(title, S.sub), rows[0]), ...rows.slice(1)];
}

/** A heading never sits alone at the foot of a page. */
function section(title: string, ...opening: Block[]): Block[] {
  const accent: Block = {
    height: 0.5 * MM + 1.6 + 3 * MM,
    render(flow) {
      flow.page.line(MARGIN, flow.y - 0.5 * MM - 0.8, MARGIN + 16 * MM, flow.y - 0.5 * MM - 0.8, TEAL, 1.6);
      flow.advance(this.height);
    },
  };
  const group = keep(para(title, S.section), accent, ...opening);
  return [{ height: group.height, render: (flow) => (flow.ensure(Math.max(40 * MM, group.height)), group.render(flow)) }];
}

/** Whether a text was written short of its minimum; an older analysis has no list. */
const isShort = (report: VHintReport, location: string) => report.short_sections?.includes(location) ?? false;

function graded(title: string, grade: string, text: string, short: boolean): Block[] {
  const [first, ...rest] = paras(text, short);
  return [keep(para(title, S.sub), meter(grade), first), ...rest];
}

/** A two-column table: rows never split across pages. */
function table(
  rows: [string, string][],
  labelWidth: number,
  styles: [Style, Style],
  look: { pad: number; left: number; paper: boolean },
): Block {
  const measured = rows.map(([label, value]) => {
    const left = wrap(runs(label, styles[0]), labelWidth - look.left - 6, styles[0].size);
    const right = wrap(runs(value, styles[1]), WIDTH - labelWidth - 12, styles[1].size);
    const height = Math.max(left.length * styles[0].leading, right.length * styles[1].leading) + 2 * look.pad;
    return { left, right, height };
  });
  return {
    height: measured.reduce((sum, row) => sum + row.height, 0),
    render(flow) {
      measured.forEach((row, index) => {
        flow.ensure(row.height);
        const top = flow.y;
        if (look.paper) flow.page.rect(MARGIN, top - row.height, WIDTH, row.height, { fill: PAPER });
        const cell = (lines: Line[], style: Style, x: number) => {
          // Cells are centred in their row when the table is on paper, top-aligned otherwise.
          const offset = look.paper ? (row.height - 2 * look.pad - lines.length * style.leading) / 2 : 0;
          lines.forEach((line, n) =>
            flow.page.text(x, top - look.pad - offset - n * style.leading - style.leading * 0.78, line.map((run) => run.text).join(""), style.font, style.size, style.color),
          );
        };
        cell(row.left, styles[0], MARGIN + look.left);
        cell(row.right, styles[1], MARGIN + labelWidth + 6);
        if (!look.paper || index < measured.length - 1) flow.page.line(MARGIN, top - row.height, MARGIN + WIDTH, top - row.height, LINE, 0.4);
        if (look.paper) {
          flow.page.line(MARGIN, top, MARGIN, top - row.height, LINE, 0.6);
          flow.page.line(MARGIN + WIDTH, top, MARGIN + WIDTH, top - row.height, LINE, 0.6);
          if (index === 0) flow.page.line(MARGIN, top, MARGIN + WIDTH, top, LINE, 0.6);
          if (index === measured.length - 1) flow.page.line(MARGIN, top - row.height, MARGIN + WIDTH, top - row.height, LINE, 0.6);
        }
        flow.advance(row.height);
      });
    },
  };
}

/** The four parameters on four axes (A top, then clockwise), and their words. */
function kite(report: VHintReport): Block {
  const size = 58 * MM;
  const height = size + 6;
  return {
    height,
    render(flow) {
      flow.ensure(height);
      const page = flow.page;
      const cx = MARGIN + size / 2;
      const cy = flow.y - height / 2;
      const step = size * 0.11;
      const axes: [number, number][] = [[0, 1], [1, 0], [0, -1], [-1, 0]];
      const point = (index: number, at: number): [number, number] => [cx + axes[index][0] * at * step, cy + axes[index][1] * at * step];
      const shape = KEYS.map((key, index) => point(index, level(report.parameters[key].grade)));
      page.path(shape, { fill: KITE_FILL });
      for (const ring of [1, 2, 3, 4]) page.path([0, 1, 2, 3].map((index) => point(index, ring)), { stroke: LINE, width: 0.6 });
      for (const index of [0, 1, 2, 3]) page.line(cx, cy, ...point(index, 4), LINE, 0.6);
      page.path(shape, { stroke: NAVY, width: 1.5 });
      shape.forEach(([x, y]) => page.circle(x, y, 1.1 * MM, TEAL));
      // The caption, two by two, beside the chart.
      const left = MARGIN + size + 24; // the cell paddings of the backend's layout table
      KEYS.forEach((key, index) => {
        const x = left + (index % 2) * 48 * MM;
        const y = cy + (index < 2 ? 10 * MM : -3.5 * MM);
        page.text(x, y, report.parameters[key].label, "Helvetica", 8.5, MUTED);
        page.text(x, y - 13, report.parameters[key].grade, "Helvetica-Bold", 9.8, NAVY);
      });
      flow.advance(height);
    },
  };
}

/** The V-HINT remark under an answer, set off by a teal rule. */
function remark(text: string): Block {
  const pad = { top: 2 * MM, bottom: 2.4 * MM, left: 3.5 * MM };
  const lines = wrap(
    [
      { text: "V-HINT remark:", font: "Helvetica-Bold", color: TEAL },
      { text: ` ${text}`, font: "Helvetica", color: NAVY },
    ],
    WIDTH - pad.left - 6,
    S.remark.size,
  );
  const height = lines.length * S.remark.leading + pad.top + pad.bottom;
  return {
    height,
    render(flow) {
      flow.ensure(height);
      const top = flow.y;
      flow.page.rect(MARGIN, top - height, WIDTH, height, { fill: PAPER });
      flow.page.line(MARGIN, top, MARGIN, top - height, TEAL, 2);
      lines.forEach((line, n) => {
        let x = MARGIN + pad.left;
        const baseline = top - pad.top - n * S.remark.leading - S.remark.leading * 0.78;
        for (const run of line) {
          flow.page.text(x, baseline, run.text, run.font, S.remark.size, run.color);
          x += measure(run.text, run.font, S.remark.size);
        }
      });
      flow.advance(height);
    },
  };
}

const MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"];

/** "05 December 2026" from an ISO date, as the server writes it; any other text as given. */
function day(value: string | Date): string {
  if (typeof value === "string" && !/^\d{4}-\d{2}-\d{2}/.test(value)) return value;
  const date = typeof value === "string" ? new Date(/^\d{4}-\d{2}-\d{2}$/.test(value) ? `${value}T00:00:00Z` : value) : value;
  return `${String(date.getUTCDate()).padStart(2, "0")} ${MONTHS[date.getUTCMonth()]} ${date.getUTCFullYear()}`;
}

function header(report: VHintReport, title: string, tenant: string, generatedAt: Date): Block[] {
  return [
    spacer(5 * MM),
    para(report.candidate.name ?? "Candidate", S.name),
    para(`${title}. ${SUBTITLE}.`, S.lead),
    table(
      [
        ["Company", tenant],
        ["Job", `${report.job.title}, ${report.job.grade}`],
        ["Analysis dated", `${day(report.date)}. ${report.lock_status}.`],
        ["Downloaded", day(generatedAt)],
      ],
      32 * MM,
      [S.label, S.cell],
      { pad: 2.2 * MM, left: 3 * MM, paper: true },
    ),
    spacer(2 * MM),
  ];
}

function overall(report: VHintReport): Block[] {
  const { overall: o } = report;
  const verdict = para(
    [
      { text: o.phrase, font: "Helvetica-Bold", color: NAVY },
      { text: `. ${o.recommendation}.`, font: "Helvetica", color: NAVY },
    ],
    S.lead,
  );
  const [first, ...rest] = paras(o.summary, isShort(report, "overall_summary"));
  return [
    ...section("Overall analysis", kite(report), spacer(3 * MM), verdict, first),
    ...rest,
    ...(o.must_have_cap_applied ? [para("A must-have skill was not shown, which limits the overall phrase.", S.body)] : []),
    ...bullets("Where to focus", o.focus),
    ...bullets("First questions", o.first_questions),
  ];
}

function parameter(report: VHintReport, key: (typeof KEYS)[number]): Block[] {
  const item = report.parameters[key];
  const [first, ...rest] = paras(item.summary, isShort(report, `parameters.${key}.summary`));
  const out = [...section(item.label, meter(item.grade), first), ...rest];
  for (const sub of item.sub ?? []) {
    out.push(...graded(sub.label, sub.grade, sub.text, isShort(report, `parameters.${key}.sub.${sub.key}`)));
    if (sub.key === "capabilities_at_grade" && item.expected_at_grade) {
      out.push(para(`Expected at this grade: ${item.expected_at_grade}`, S.meta));
    }
    if (sub.evidence) out.push(...bullets("Skills evidence", sub.evidence.map((row) => `${row.name}: ${row.status}`)));
  }
  for (const outcome of item.outcomes ?? []) {
    // The whole description, in its paragraphs; the heading stays with the first.
    const [first, ...rest] = paras(
      `${outcome.status}. ${outcome.description}`,
      isShort(report, `parameters.${key}.outcomes.${outcome.id}`),
    );
    out.push(keep(para(outcome.text, S.sub), first), ...rest);
  }
  out.push(...bullets("Questions you may ask", item.probes));
  if (report.qa[key]?.length) out.push(para("The questions and answers for this parameter are in the separate Q and A download.", S.meta));
  return out;
}

function facts(report: VHintReport): Block[] {
  const f = report.facts;
  const compared = (value: { value: string; vs_requirement: string }, wanted: string) =>
    `${value.value}. ${value.vs_requirement}${value.vs_requirement === wanted ? "" : `. Job: ${wanted}`}`;
  return section(
    "Facts for the decision",
    para("Facts are not graded.", S.meta),
    table(
      [
        ["Expected pay", compared(f.expected_pay, f.requirements.pay_range)],
        ["Notice period", compared(f.notice, f.requirements.joining_window)],
        ["Work mode and location", compared(f.work_mode_location, f.requirements.work_mode_location)],
        ["Current pay", f.current_pay],
        ["Documents available", `PAN: ${f.documents.pan}, Aadhaar: ${f.documents.aadhaar}, PF/UAN: ${f.documents.pf_uan}`],
        ["Resignation acceptance copy", f.resignation_acceptance],
      ],
      48 * MM,
      [S.value, S.cell],
      { pad: 1.8 * MM, left: 0, paper: false },
    ),
  );
}

function joinStay(report: VHintReport): Block[] {
  const js = report.join_stay;
  if (!js) return [];
  const { join, stay, footnote } = js;
  const out = section(js.title);
  for (const [line, location] of [[join, "join_paragraph"], [stay, "stay_paragraph"]] as const) {
    out.push(...graded(line.line, line.grade, line.paragraph, isShort(report, location)), para(footnote, S.meta));
  }
  out.push(...bullets("Top drivers", stay.drivers.map((driver) => `${driver.label}: ${driver.fit}`)));
  if (stay.own_words) out.push(keep(para("In the candidate's own words", S.sub), para(stay.own_words, S.body)));
  out.push(...bullets("Tenure pattern", stay.tenure.map((job) => `${job.employer}, ${job.from} to ${job.to}. ${job.source}`)));
  const reasons = stay.tenure.filter((job) => job.reason).map((job) => `${job.employer}: ${job.reason}`);
  if (reasons.length) {
    const rows = reasons.map((item) => para(item, S.bullet, 4.5 * MM, true));
    out.push(keep(para("Reasons for leaving", S.sub), para(REASONS_LABEL, S.meta), rows[0]), ...rows.slice(1));
  }
  return [...out, ...bullets("Questions for the next round", stay.next_round_questions)];
}

export type BgvSection = NonNullable<ReportAccess["bgv"]>;

function bgv(found: BgvSection | null): Block[] {
  const shown = found ?? { state: BGV_WITHHELD, employers: [] };
  const out = section("Background verification", para(shown.state, S.body));
  for (const employer of shown.employers) {
    let line = employer.status;
    if (employer.responded_at) line += `. Responded ${day(employer.responded_at)}`;
    if (employer.late) line += ". Late response";
    const block = [para(employer.name, S.sub), para(line, S.body)];
    if (employer.confirmed) {
      block.push(para(`Employer confirmed. Experience: ${employer.confirmed.experience}. Pay: ${employer.confirmed.pay}.`, S.body));
    }
    out.push(keep(...block));
  }
  return out;
}

/** Draws the mark (`LogoGlyph`): four navy chevrons round a teal core. */
function mark(page: Page, x: number, y: number, size: number): void {
  const scale = size / 48;
  const at = (px: number, py: number): [number, number] => [x + px * scale, y + (48 - py) * scale];
  const chevrons: [number, number][][] = [
    [[18, 14], [24, 4], [30, 14]],
    [[34, 18], [44, 24], [34, 30]],
    [[30, 34], [24, 44], [18, 34]],
    [[14, 30], [4, 24], [14, 18]],
  ];
  for (const chevron of chevrons) page.path(chevron.map(([px, py]) => at(px, py)), { stroke: NAVY, width: 4 * scale, close: false });
  page.circle(...at(24, 24), 6 * scale, TEAL);
}

function decorate(pages: Page[], title: string, candidate: string): void {
  pages.forEach((page, index) => {
    const furniture = new Page();
    if (index === 0) {
      const band = 24 * MM;
      furniture.rect(0, PAGE_H - band, PAGE_W, band, { fill: PAPER });
      furniture.rect(0, PAGE_H - band, PAGE_W, 0.6 * MM, { fill: TEAL });
      mark(furniture, PAGE_MARGIN, PAGE_H - 18.5 * MM, 12 * MM);
      furniture.text(PAGE_MARGIN + 15 * MM, PAGE_H - 15 * MM, "Vivekium", "Times-Roman", 22, NAVY);
      furniture.textRight(PAGE_W - PAGE_MARGIN, PAGE_H - 11 * MM, title, "Helvetica-Bold", 10, NAVY);
      furniture.textRight(PAGE_W - PAGE_MARGIN, PAGE_H - 15.5 * MM, SUBTITLE, "Helvetica", 8.5, MUTED);
    } else {
      mark(furniture, PAGE_MARGIN, PAGE_H - 15 * MM, 7 * MM);
      furniture.text(PAGE_MARGIN + 9 * MM, PAGE_H - 12.6 * MM, "Vivekium", "Times-Roman", 13, NAVY);
      furniture.textRight(PAGE_W - PAGE_MARGIN, PAGE_H - 12.4 * MM, `${title}, ${candidate}`, "Helvetica", 8, MUTED);
      furniture.line(PAGE_MARGIN, PAGE_H - 18 * MM, PAGE_W - PAGE_MARGIN, PAGE_H - 18 * MM, LINE, 0.6);
    }
    furniture.line(PAGE_MARGIN, 13 * MM, PAGE_W - PAGE_MARGIN, 13 * MM, LINE, 0.6);
    furniture.text(PAGE_MARGIN, 9 * MM, FOOTER, "Helvetica", 8, MUTED);
    furniture.textRight(PAGE_W - PAGE_MARGIN, 9 * MM, `Page ${index + 1} of ${pages.length}`, "Helvetica", 8, MUTED);
    page.ops.unshift(...furniture.ops);
  });
}

function build(blocks: Block[], title: string, report: VHintReport): Uint8Array {
  const flow = new Flow();
  blocks.forEach((block) => block.render(flow));
  const candidate = report.candidate.name ?? "Candidate";
  decorate(flow.pages, title, candidate);
  return writePdf(flow.pages, { width: PAGE_W, height: PAGE_H }, {
    title: `${title}, ${candidate}`,
    author: "Vivekium",
    subject: `${report.job.title}. ${FOOTER}`,
  });
}

export interface PdfContext {
  tenantName: string;
  generatedAt: Date;
}

/** The full report, in the screen's order, BGV last. The Q and A has its own. */
export function analysisPdf(report: VHintReport, bgvSection: BgvSection | null, context: PdfContext): Uint8Array {
  const title = "V-HINT Analysis";
  const blocks = [...header(report, title, context.tenantName, context.generatedAt), ...overall(report)];
  for (const key of KEYS) blocks.push(...parameter(report, key));
  if (report.proof.attached && report.proof.note) blocks.push(para(`Proof reviewed: ${report.proof.note}`, S.body));
  blocks.push(
    ...facts(report),
    ...section("Hiring manager's decision", para(report.decision ? `Recorded: ${report.decision.choice}${report.decision.reason ? `. ${report.decision.reason}` : ""}` : "No decision recorded yet.", S.body)),
    ...joinStay(report),
    ...bgv(bgvSection),
  );
  return build(blocks, title, report);
}

/** Each answer, per parameter, with its "V-HINT remark". */
export function qaPdf(report: VHintReport, context: PdfContext): Uint8Array {
  const title = "Questions and answers";
  const blocks = header(report, title, context.tenantName, context.generatedAt);
  let answered = false;
  for (const key of KEYS) {
    const rows = report.qa[key] ?? [];
    if (!rows.length) continue;
    answered = true;
    const grade = report.parameters[key]?.grade;
    blocks.push(...section(LABELS[key], ...(grade ? [meter(grade)] : [])));
    for (const row of rows) {
      const [first, ...rest] = paras(row.answer);
      blocks.push(keep(para(row.question, S.sub), first), ...rest, keep(remark(row.v_hint_remark), spacer(2 * MM)));
    }
  }
  if (!answered) blocks.push(para("No answers are recorded for this analysis.", S.body));
  return build(blocks, title, report);
}
