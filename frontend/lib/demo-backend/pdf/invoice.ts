// The GST tax invoice in the browser: the same sums and the same page as
// backend/app/services/gst_invoice.py, which the product serves. All money is
// whole paise.
import { LEGAL_NAME } from "@/lib/vhint-report";
import { measure, Page, printable, writePdf, type Font, type Rgb } from "./writer";

const HOME_STATE = "36";
const ADDRESS = "Tower 9, 13th Floor, Raheja Mindspace, Hitec City, Hyderabad, Telangana";

export interface InvoiceInput {
  number: string;
  at: string;
  billTo: { legal_name: string; address: string; gstin: string; state_code: string };
  states: Record<string, string>;
  description: string;
  quantity: number;
  /** Whole rupees. */
  subtotal: number;
  total: number;
  terms: string;
}

const ONES = "Zero One Two Three Four Five Six Seven Eight Nine Ten Eleven Twelve Thirteen Fourteen Fifteen Sixteen Seventeen Eighteen Nineteen".split(" ");
const TENS = "Zero Ten Twenty Thirty Forty Fifty Sixty Seventy Eighty Ninety".split(" ");

function words(n: number): string {
  for (const [size, name] of [[10_000_000, "Crore"], [100_000, "Lakh"], [1_000, "Thousand"], [100, "Hundred"]] as const) {
    if (n >= size) return [words(Math.floor(n / size)), name, n % size ? words(n % size) : ""].filter(Boolean).join(" ");
  }
  if (n < 20) return ONES[n];
  return [TENS[Math.floor(n / 10)], n % 10 ? ONES[n % 10] : ""].filter(Boolean).join(" ");
}
export const amountInWords = (rupees: number) => `Rupees ${words(rupees)} Only`;

/** Indian digit grouping with paise: 1,41,128.00. */
export const money = (paise: number) => (paise / 100).toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 });

/** CGST and SGST inside Telangana, IGST for any other state. */
export function taxes({ billTo, states, subtotal, total }: InvoiceInput) {
  const own = billTo.state_code || (states[billTo.gstin.slice(0, 2)] ? billTo.gstin.slice(0, 2) : "");
  const supply = own || HOME_STATE;
  const intra = supply === HOME_STATE;
  const taxable = subtotal * 100;
  const tax = (percent: number) => Math.floor((taxable * percent + 50) / 100);
  const [half, igst] = intra ? [tax(9), 0] : [0, tax(18)];
  return { own, supply, intra, taxable, cgst: half, sgst: half, igst, roundOff: total * 100 - taxable - 2 * half - igst };
}

const SIZE = { width: 595.28, height: 841.89 };
const LEFT = 28;
const WIDTH = SIZE.width - 2 * LEFT;
const BAND: Rgb = [219, 230, 247];
const GRID: Rgb = [115, 115, 115];
const INK: Rgb = [0, 0, 0];

export function invoicePdf(input: InvoiceInput): Uint8Array {
  const { billTo, states } = input;
  const sums = taxes(input);
  const page = new Page();
  let y = SIZE.height - 42;

  const write = (x: number, at: number, text: string, size = 8, font: Font = "Helvetica") => page.text(x, at, printable(text), font, size, INK);
  const bold = (x: number, at: number, text: string, size = 8) => write(x, at, text, size, "Helvetica-Bold");
  const right = (x: number, at: number, text: string, size = 8, font: Font = "Helvetica") => page.textRight(x, at, text, font, size, INK);
  const centred = (x: number, w: number, at: number, text: string, size = 8, font: Font = "Helvetica") =>
    write(x + (w - measure(text, font, size)) / 2, at, text, size, font);
  const box = (x: number, top: number, w: number, h: number, fill?: Rgb) => page.rect(x, top - h, w, h, { fill, stroke: GRID, width: 0.5 });
  const wrap = (text: string, w: number, size = 8): string[] => {
    const lines = [""];
    for (const word of printable(text).split(" ")) {
      const longer = `${lines[lines.length - 1]} ${word}`.trim();
      if (measure(longer, "Helvetica", size) > w && lines[lines.length - 1]) lines.push(word);
      else lines[lines.length - 1] = longer;
    }
    return lines;
  };

  bold(LEFT, y, LEGAL_NAME, 14);
  write(LEFT, (y -= 15), ADDRESS);

  y -= 12;
  box(LEFT, y, WIDTH, 17, BAND);
  centred(LEFT, WIDTH, y - 12, "TAX INVOICE", 11, "Helvetica-Bold");
  box(LEFT, y - 17, WIDTH, 13);
  centred(LEFT, WIDTH, y - 26, "Original for recipient", 6.5);
  y -= 30;

  const state = (code: string) => `${states[code] ?? ""} (${code})`;
  const buyer = [
    `Name: ${billTo.legal_name}`,
    ...wrap(`Address: ${billTo.address || "Not provided"}`, WIDTH * 0.55 - 12),
    `GSTIN: ${billTo.gstin || "Unregistered"}`,
    `State & code: ${sums.own ? state(sums.own) : "Not provided"}`,
  ];
  const facts = [
    `Invoice No.: ${input.number}`,
    `Date: ${new Date(input.at).toLocaleDateString("en-GB", { day: "2-digit", month: "short", year: "numeric", timeZone: "Asia/Kolkata" })}`,
    `Place of supply: ${state(sums.supply)}`,
    `Supply type: ${sums.intra ? "Intra-state" : "Inter-state"}`,
    "Reverse charge: No",
  ];
  const tall = Math.max(buyer.length + 1, facts.length) * 10.5 + 10;
  box(LEFT, y, WIDTH * 0.55, tall);
  box(LEFT + WIDTH * 0.55, y, WIDTH * 0.45, tall);
  bold(LEFT + 6, y - 12, "Bill to");
  buyer.forEach((line, index) => write(LEFT + 6, y - 22.5 - index * 10.5, line));
  facts.forEach((line, index) => write(LEFT + WIDTH * 0.55 + 6, y - 12 - index * 10.5, line));
  y -= tall + 10;

  const unused = "-";
  const tax = (paise: number, applies: boolean) => (applies ? money(paise) : unused);
  const amount = sums.taxable + sums.cgst + sums.sgst + sums.igst;
  const columns: [string, number][] = [
    ["#", 14], ["Description of services", 100], ["Qty", 26], ["Unit", 26], ["Rate", 48], ["Discount", 36], ["Taxable value", 60],
    ["GST %", 26], ["CGST", 49], ["SGST", 49], ["IGST", 47.28], ["Amount", 58],
  ];
  const description = wrap(input.description, 96, 6.5);
  const taxCells = [tax(sums.cgst, sums.intra), tax(sums.sgst, sums.intra), tax(sums.igst, !sums.intra), money(amount)];
  const rows: [string[], number, Rgb | undefined][] = [
    [columns.map(([name]) => name), 14, BAND],
    [["1", "", String(input.quantity), "Nos", money(Math.round(sums.taxable / input.quantity)), "0.00", money(sums.taxable), "18", ...taxCells], description.length * 8 + 6, undefined],
    [["", "Total", "", "", "", "", money(sums.taxable), "", ...taxCells], 14, BAND],
  ];
  rows.forEach(([cells, high, fill], row) => {
    let x = LEFT;
    cells.forEach((cell, index) => {
      const w = columns[index][1];
      box(x, y, w, high, fill);
      if (row === 0) centred(x, w, y - 9.5, cell, 6.5, "Helvetica-Bold");
      else if (index < 2 || index === 3) write(x + 2, y - 9.5, cell, 6.5, row === 2 ? "Helvetica-Bold" : "Helvetica");
      else right(x + w - 2, y - 9.5, cell, 6.5);
      if (row === 1 && index === 1) description.forEach((line, at) => write(x + 2, y - 9.5 - at * 8, line, 6.5));
      x += w;
    });
    y -= high;
  });
  y -= 10;

  const totals = [
    ["Taxable value", money(sums.taxable)], ["CGST", taxCells[0]], ["SGST", taxCells[1]], ["IGST", taxCells[2]],
    ["Round off", money(sums.roundOff)], ["Grand total", `Rs. ${money(input.total * 100)}`],
  ];
  const side = LEFT + WIDTH - 170;
  totals.forEach(([name, value], index) => {
    const last = index === totals.length - 1;
    box(side, y - index * 15, 85, 15, last ? BAND : undefined);
    box(side + 85, y - index * 15, 85, 15, last ? BAND : undefined);
    right(side + 81, y - index * 15 - 10.5, name, 8, last ? "Helvetica-Bold" : "Helvetica");
    right(side + 166, y - index * 15 - 10.5, value, 8, last ? "Helvetica-Bold" : "Helvetica");
  });
  let note = y - 9;
  for (const [title, text] of [["Amount in words", amountInWords(input.total)], ["Terms & conditions", input.terms]]) {
    bold(LEFT, note, title);
    for (const line of wrap(text, WIDTH - 190)) write(LEFT, (note -= 10.5), line);
    note -= 17;
  }
  y -= 120;

  right(LEFT + WIDTH, y, `For ${LEGAL_NAME}`, 8, "Helvetica-Bold");
  y -= 46;
  for (const [x, label] of [[LEFT, "Receiver's signature"], [LEFT + WIDTH - 150, "Authorised signatory"]] as const) {
    page.line(x, y, x + 150, y, INK, 0.8);
    centred(x, 150, y - 11, label);
  }
  return writePdf([page], SIZE, { title: `Tax invoice ${input.number}`, author: LEGAL_NAME, subject: input.description });
}
