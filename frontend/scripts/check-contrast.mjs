#!/usr/bin/env node
/**
 * Contrast gate for the violet brand tokens, in the light and the dark theme.
 *
 * Reads the HSL triples straight out of `app/globals.css` (the same strings
 * the browser resolves), converts them to sRGB and checks WCAG ratios:
 *  - 4.5:1 (WCAG 1.4.3) for text: headings, paragraphs, links, the primary
 *    button label, the Confirmed label, every rating chip and the code editor.
 *  - 3:1 (WCAG 1.4.11) for the boundary of a control: field borders and the
 *    focus ring.
 *
 * Exits non-zero if any assertion fails, so CI can gate on it.
 */
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";

const here = dirname(fileURLToPath(import.meta.url));
const css = readFileSync(join(here, "..", "app", "globals.css"), "utf8");

/** Pull `--name: h s% l%;` out of a given block (`:root` or `.dark`). */
function tokens(blockName) {
  const start = css.indexOf(blockName);
  if (start === -1) throw new Error(`block ${blockName} not found in globals.css`);
  const open = css.indexOf("{", start);
  let depth = 0;
  let end = open;
  for (let i = open; i < css.length; i += 1) {
    if (css[i] === "{") depth += 1;
    if (css[i] === "}") {
      depth -= 1;
      if (depth === 0) {
        end = i;
        break;
      }
    }
  }
  const block = css.slice(open, end);
  const found = {};
  const pattern = /--([a-z0-9-]+):\s*([0-9.]+)\s+([0-9.]+)%\s+([0-9.]+)%/g;
  let match;
  while ((match = pattern.exec(block)) !== null) {
    found[match[1]] = [Number(match[2]), Number(match[3]), Number(match[4])];
  }
  return found;
}

function hslToRgb([h, s, l]) {
  const sat = s / 100;
  const lum = l / 100;
  const c = (1 - Math.abs(2 * lum - 1)) * sat;
  const hp = h / 60;
  const x = c * (1 - Math.abs((hp % 2) - 1));
  const [r, g, b] =
    hp < 1 ? [c, x, 0]
    : hp < 2 ? [x, c, 0]
    : hp < 3 ? [0, c, x]
    : hp < 4 ? [0, x, c]
    : hp < 5 ? [x, 0, c]
    : [c, 0, x];
  const m = lum - c / 2;
  return [r + m, g + m, b + m];
}

function relativeLuminance(hsl) {
  const linear = hslToRgb(hsl).map((channel) =>
    channel <= 0.03928 ? channel / 12.92 : ((channel + 0.055) / 1.055) ** 2.4
  );
  return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2];
}

function ratio(a, b) {
  const la = relativeLuminance(a);
  const lb = relativeLuminance(b);
  const [hi, lo] = la > lb ? [la, lb] : [lb, la];
  return (hi + 0.05) / (lo + 0.05);
}

const NON_TEXT = 3;
const TEXT = 4.5;

const failures = [];
const rows = [];

function assertRatio(label, fg, bg, minimum) {
  if (!fg || !bg) {
    failures.push(`${label}: a token is missing from globals.css`);
    rows.push({ label, ratio: "n/a", min: minimum.toFixed(1), ok: false });
    return;
  }
  const value = ratio(fg, bg);
  const ok = value >= minimum;
  rows.push({ label, ratio: value.toFixed(2), min: minimum.toFixed(1), ok });
  if (!ok) failures.push(`${label}: ${value.toFixed(2)}:1 < ${minimum}:1`);
}

const light = tokens("  :root");
const darkOnly = tokens("  .dark");
const dark = { ...light, ...darkOnly };

for (const [name, t] of [[":root", light], [".dark", dark]]) {
  const surface = t["surface"];
  const canvas = t["canvas"];

  // Text tokens on both backgrounds a page uses.
  for (const [label, bg] of [["surface", surface], ["canvas", canvas]]) {
    assertRatio(`${name} ink (headings) vs ${label}`, t["ink"], bg, TEXT);
    assertRatio(`${name} muted-ink (text) vs ${label}`, t["muted-ink"], bg, TEXT);
  }

  // Links: violet-600 in light; in dark globals.css paints violet text as violet-300.
  const link = name === ".dark" ? t["violet-300"] : t["violet-600"];
  assertRatio(`${name} violet link text vs surface`, link, surface, TEXT);
  assertRatio(`${name} violet link text vs canvas`, link, canvas, TEXT);

  // Primary button: violet with a white label in both themes.
  assertRatio(`${name} primary label vs violet-600 button`, t["primary-foreground"], t["violet-600"], TEXT);

  // Controls at rest and the focus ring.
  assertRatio(`${name} field border (idle) vs surface`, t["field-border"], surface, NON_TEXT);
  assertRatio(`${name} field border (idle) vs canvas`, t["field-border"], canvas, NON_TEXT);
  assertRatio(`${name} field border (hover) vs surface`, t["field-border-hover"], surface, NON_TEXT);
  assertRatio(`${name} focus ring vs surface`, t["violet-400"], surface, NON_TEXT);

  // The Confirmed label, the only use of teal.
  assertRatio(`${name} Confirmed teal-700 on teal-50`, t["teal-700"], t["teal-50"], TEXT);

  // Rating chips, Very High (1) to the weakest word (5).
  for (const step of [1, 2, 3, 4, 5]) {
    assertRatio(`${name} rating-${step} chip text on its fill`, t[`rating-${step}-fg`], t[`rating-${step}-bg`], TEXT);
  }

  // The code editor (lib/assessment/monaco-theme.ts) draws these on the surface.
  assertRatio(`${name} editor keyword violet-700 vs surface`, t["violet-700"], surface, TEXT);
  assertRatio(`${name} editor number violet-800 vs surface`, t["violet-800"], surface, TEXT);
  assertRatio(`${name} editor string teal-700 vs surface`, t["teal-700"], surface, TEXT);
}

const width = Math.max(...rows.map((row) => row.label.length));
for (const row of rows) {
  const mark = row.ok ? "PASS" : "FAIL";
  process.stdout.write(
    `${mark}  ${row.label.padEnd(width)}  ${row.ratio.padStart(6)}:1  (min ${row.min}:1)\n`
  );
}

if (failures.length > 0) {
  process.stdout.write(`\n${failures.length} contrast assertion(s) failed:\n`);
  for (const failure of failures) process.stdout.write(`  - ${failure}\n`);
  process.exit(1);
}
process.stdout.write(`\nAll ${rows.length} contrast assertions pass.\n`);
