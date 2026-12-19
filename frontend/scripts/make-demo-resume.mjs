// Writes John Doe's one-page sample resume from the same JSON the demo parses
// into his profile, so the file and the profile cannot disagree.
//   node scripts/make-demo-resume.mjs
import { mkdirSync, readFileSync, writeFileSync } from "node:fs";

const root = new URL("../", import.meta.url);
const cv = JSON.parse(readFileSync(new URL("lib/demo-sim/resume.json", root), "utf8"));

const NAVY = "0.106 0.169 0.294";
const TEAL = "0.059 0.420 0.361";
const CREAM = "0.965 0.949 0.922";
const WHITE = "1 1 1";
const ops = [];

const escape = (text) => {
  if (/[^\x20-\x7e]/.test(text)) throw new Error(`The resume uses plain ASCII only: ${text}`);
  return text.replace(/([\\()])/g, "\\$1");
};
const box = (color, x, y, w, h) => ops.push(`${color} rg ${x} ${y} ${w} ${h} re f`);
const text = (value, x, y, { size = 10, bold = false, color = NAVY } = {}) =>
  ops.push(`BT ${color} rg /${bold ? "F2" : "F1"} ${size} Tf ${x} ${y} Td (${escape(value)}) Tj ET`);

/** shortcut: Helvetica averages about half its size per letter; measure properly if columns get tight. */
function wrap(value, width, size) {
  const limit = Math.floor(width / (size * 0.49));
  const lines = [""];
  for (const word of value.split(" ")) {
    const last = lines.at(-1);
    if (last && last.length + word.length + 1 > limit) lines.push(word);
    else lines[lines.length - 1] = last ? `${last} ${word}` : word;
  }
  return lines;
}

// A4 is 595 by 842 points. Header band, side column, main column.
box(NAVY, 0, 722, 595, 120);
text(cv.name, 40, 784, { size: 30, bold: true, color: WHITE });
text(cv.headline, 40, 760, { size: 13, color: WHITE });
text("Sample resume. This person is fictional.", 40, 738, { size: 8.5, color: WHITE });
box(CREAM, 0, 0, 190, 722);

let y = 690;
const side = (title, lines) => {
  text(title.toUpperCase(), 40, y, { size: 9, bold: true, color: TEAL });
  y -= 18;
  for (const line of lines) {
    text(line, 40, y, { size: 9.5 });
    y -= 15;
  }
  y -= 16;
};
side("Contact", [cv.email, cv.phone, `${cv.city}, India`]);
side("Skills", cv.skills);
for (const item of cv.education) {
  side("Education", [item.degree, ...wrap(item.school, 130, 9.5), `${item.from} to ${item.to}`]);
}

y = 690;
const heading = (title) => {
  text(title, 220, y, { size: 14, bold: true });
  box(TEAL, 220, y - 7, 335, 1.2);
  y -= 26;
};
const paragraph = (value) => {
  for (const line of wrap(value, 335, 10)) {
    text(line, 220, y);
    y -= 15;
  }
};
heading("Profile");
paragraph(cv.summary);
y -= 16;
heading("Experience");
for (const job of cv.experience) {
  text(job.title, 220, y, { size: 11.5, bold: true });
  y -= 15;
  text(`${job.company}, ${job.location}. ${job.from} to ${job.to}`, 220, y, { size: 9.5, color: TEAL });
  y -= 17;
  paragraph(job.work);
  y -= 12;
}
y -= 4;
heading("Projects");
for (const project of cv.projects) {
  text(project.name, 220, y, { size: 11.5, bold: true });
  y -= 16;
  paragraph(project.about);
}

const stream = ops.join("\n");
const objects = [
  "<< /Type /Catalog /Pages 2 0 R /Lang (en) >>",
  "<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
  "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Contents 4 0 R /Resources << /Font << /F1 5 0 R /F2 6 0 R >> >> >>",
  `<< /Length ${stream.length} >>\nstream\n${stream}\nendstream`,
  "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",
  "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>",
  `<< /Title (${escape(cv.name)}, sample resume) /Author (Vivekium demo) >>`,
];

let pdf = "%PDF-1.4\n";
const offsets = objects.map((body, index) => {
  const offset = pdf.length;
  pdf += `${index + 1} 0 obj\n${body}\nendobj\n`;
  return offset;
});
const xref = pdf.length;
pdf += `xref\n0 ${objects.length + 1}\n0000000000 65535 f \n`;
pdf += offsets.map((offset) => `${String(offset).padStart(10, "0")} 00000 n \n`).join("");
pdf += `trailer\n<< /Size ${objects.length + 1} /Root 1 0 R /Info 7 0 R >>\nstartxref\n${xref}\n%%EOF\n`;

mkdirSync(new URL("public/demo/", root), { recursive: true });
writeFileSync(new URL("public/demo/john-doe-resume.pdf", root), pdf, "latin1");
console.log(`public/demo/john-doe-resume.pdf, ${pdf.length} bytes`);
