/**
 * Draws the sign-in art: Vivekium's own business district in fine ink,
 * as two transparent layers
 * `components/auth-shell.tsx` stacks (`skyline` behind, `streets` in
 * front), each in the WIDTHS its `srcSet` offers. Run `node scripts/draw-hero-city.mjs`; it also
 * prints the SKY profile of the drawing.
 * Everything is seeded, so a rerun draws the same picture.
 */
import { mkdirSync } from "node:fs";
import { fileURLToPath } from "node:url";
import sharp from "sharp";

const W = 1536;
const H = 1024;
const SCALE = 2; // rendered at twice the layout size, for fine lines on dense screens
const WIDTHS = [1024, 1680, 2400]; // the same list is in components/auth-shell.tsx
const INK = "#060E36";
const PAPER = "#FFFFFF";
const CREAM = "#F5F0FF";
const TEAL = "#7F43EC";
const MID = "#BFA0F7";
const MINT = "#D9C6FF";
const PALE = "#E6DAFF";
const SAND = "#E6DAFF";
const AMBER = "#9B6BF2";
const CLAY = "#5A25C4";
const WATER = "#EEE6FF";

let seed = 560081;
const next = () => (seed = (seed * 48271) % 2147483647) / 2147483647;
const between = (a, b) => a + next() * (b - a);
const pick = (list) => list[Math.floor(next() * list.length)];
const n = (v) => v.toFixed(1);

/** A straight run redrawn with the small wander of a pen. */
function wander(points, close, amount) {
  const all = close ? [...points, points[0]] : points;
  const j = () => between(-amount, amount);
  let d = `M${n(all[0][0] + j())} ${n(all[0][1] + j())}`;
  for (let i = 1; i < all.length; i++) {
    const [ax, ay] = all[i - 1];
    const [bx, by] = all[i];
    const steps = Math.max(1, Math.round(Math.hypot(bx - ax, by - ay) / 38));
    for (let s = 1; s <= steps; s++) {
      const t = s / steps;
      d += `L${n(ax + (bx - ax) * t + j())} ${n(ay + (by - ay) * t + j())}`;
    }
  }
  return close ? `${d}Z` : d;
}

let parts = [];
const add = (markup) => parts.push(markup);
const shape = (points, fill = PAPER, sw = 1.8, stroke = INK, amount = 0.6) =>
  add(`<path d="${wander(points, true, amount)}" fill="${fill}" stroke="${stroke}" stroke-width="${sw}" stroke-linejoin="round"/>`);
const line = (points, sw = 1.2, stroke = INK, amount = 0.4) =>
  add(`<path d="${wander(points, false, amount)}" fill="none" stroke="${stroke}" stroke-width="${sw}" stroke-linecap="round" stroke-linejoin="round"/>`);
const path = (d, fill = "none", sw = 1.4, stroke = INK) =>
  add(`<path d="${d}" fill="${fill}" stroke="${stroke}" stroke-width="${sw}" stroke-linecap="round" stroke-linejoin="round"/>`);
const rect = (x, y, w, h, fill = PAPER, sw = 1.2, stroke = INK) =>
  add(`<rect x="${n(x)}" y="${n(y)}" width="${n(w)}" height="${n(h)}" fill="${fill}" stroke="${stroke}" stroke-width="${sw}"/>`);
const box = (x, y, w, h, fill = PAPER, sw = 1.8) => shape([[x, y], [x + w, y], [x + w, y + h], [x, y + h]], fill, sw);
const dot = (x, y, r, fill = PAPER, sw = 1.2, stroke = INK) =>
  add(`<circle cx="${n(x)}" cy="${n(y)}" r="${n(r)}" fill="${fill}" stroke="${stroke}" stroke-width="${sw}"/>`);

/* ── towers ────────────────────────────────────────────────────── */

/** The shaded flank that turns a flat front into a block. */
function flank(x, top, d, bottom, floor) {
  shape([[x, top], [x + d, top + d * 0.55], [x + d, bottom], [x, bottom]], PALE, 1.8);
  for (let y = top + floor; y < bottom; y += floor) line([[x + 1, y], [x + d - 1, y + d * 0.55]], 0.9);
  for (let k = 1; k < 4; k++) line([[x + (d * k) / 4, top + (d * k * 0.55) / 4 + 4], [x + (d * k) / 4, bottom]], 0.7, TEAL);
}

/** Rows of small windows, each its own pane, a few lit. */
function panes(x, y0, w, y1, { bay = 11, floor = 15, lit = 0.12, arched = false } = {}) {
  const cols = Math.max(1, Math.floor((w - 6) / bay));
  const gap = (w - cols * bay) / 2;
  for (let y = y0 + 6; y + floor - 5 < y1; y += floor) {
    for (let c = 0; c < cols; c++) {
      const px = x + gap + c * bay + 2;
      const fill = next() < lit ? pick([SAND, SAND, AMBER, MINT]) : next() < 0.35 ? PALE : PAPER;
      if (arched) path(`M${n(px)} ${n(y + floor - 5)}V${n(y + 4)}Q${n(px + (bay - 4) / 2)} ${n(y - 2)} ${n(px + bay - 4)} ${n(y + 4)}V${n(y + floor - 5)}Z`, fill, 0.9);
      else rect(px, y, bay - 4, floor - 5, fill, 0.9);
    }
  }
}

function antenna(x, base, height) {
  line([[x, base], [x, base - height]], 1.8);
  for (const t of [0.35, 0.55, 0.72]) line([[x - 9 * (1 - t), base - height * t], [x + 9 * (1 - t), base - height * t]], 1.2);
  line([[x - 6, base], [x, base - height * 0.5], [x + 6, base]], 0.9);
  dot(x, base - height, 2.4, CLAY, 1);
}

/** Art-deco: setbacks, fluted piers, a stepped crown and a needle. */
function deco(cx, top, half, bottom, needle = 70) {
  const tiers = [
    [half * 0.34, top, top + 40],
    [half * 0.52, top + 40, top + 96],
    [half * 0.74, top + 96, top + 210],
    [half, top + 210, bottom],
  ];
  antenna(cx, top - 14, needle);
  shape([[cx - half * 0.34, top], [cx - 5, top - 22], [cx + 5, top - 22], [cx + half * 0.34, top]], SAND, 1.6);
  for (const [h, y0, y1] of tiers) {
    flank(cx + h, y0, h * 0.34, bottom, 15);
    box(cx - h, y0, h * 2, y1 - y0, PAPER, 2);
    panes(cx - h, y0 + 4, h * 2, y1, { bay: 10, floor: 15 });
    for (let k = 1; k < 4; k++) line([[cx - h + (h * k) / 2, y0], [cx - h + (h * k) / 2, y1]], 1.5);
    rect(cx - h - 3, y0 - 4, h * 2 + 6, 5, CREAM, 1.3);
    for (let k = 0; k <= 4; k++) line([[cx - h + (h * k) / 2, y0 - 4], [cx - h + (h * k) / 2, y0 - 13]], 1.4);
  }
}

/** A diagrid glass tower with a swelling profile. */
function diagrid(cx, top, half, bottom) {
  const outline = `M${cx - half * 0.82} ${bottom}C${cx - half * 1.24} ${bottom - (bottom - top) * 0.5} ${cx - half * 0.8} ${top + 60} ${cx} ${top}C${cx + half * 0.8} ${top + 60} ${cx + half * 1.24} ${bottom - (bottom - top) * 0.5} ${cx + half * 0.82} ${bottom}Z`;
  const id = `g${Math.round(cx)}`;
  path(outline, PALE, 2.2);
  add(`<clipPath id="${id}"><path d="${outline}"/></clipPath><g clip-path="url(#${id})">`);
  for (let y = top - 200; y < bottom; y += 30) {
    line([[cx - half * 1.3, y], [cx + half * 1.3, y + 190]], 1.3);
    line([[cx + half * 1.3, y], [cx - half * 1.3, y + 190]], 1.3);
  }
  for (let y = top + 28; y < bottom; y += 22) path(`M${cx - half * 1.3} ${y}Q${cx} ${y + 12} ${cx + half * 1.3} ${y}`, "none", 0.7, TEAL);
  for (let i = 0; i < 60; i++) {
    const px = cx + between(-half, half);
    const py = between(top + 40, bottom - 40);
    path(`M${n(px)} ${n(py)}l7 10l-7 10l-7 -10Z`, pick([MINT, SAND, PAPER]), 0.7);
  }
  add("</g>");
  path(outline, "none", 2.2);
  antenna(cx, top + 4, 46);
}

/** The ringed drum of Hitec City. */
function drum(cx, top, rx, bottom) {
  const ry = rx * 0.2;
  path(`M${cx - rx} ${top}V${bottom}H${cx + rx}V${top}`, PAPER, 2.2);
  for (let y = top + 8; y < bottom - 8; y += 21) {
    path(`M${cx - rx} ${y}Q${cx} ${y + ry * 1.9} ${cx + rx} ${y}v10Q${cx} ${y + ry * 1.9 + 10} ${cx - rx} ${y + 10}Z`, MINT, 1.2);
    for (let k = -8; k <= 8; k++) {
      const a = (k / 9) * (Math.PI / 2);
      const wx = cx + Math.sin(a) * rx;
      const wy = y + Math.cos(a) * ry * 0.95;
      line([[wx, wy], [wx, wy + 10]], 0.8);
    }
  }
  add(`<ellipse cx="${cx}" cy="${top}" rx="${rx}" ry="${ry}" fill="${CREAM}" stroke="${INK}" stroke-width="2.2"/>`);
  add(`<ellipse cx="${cx}" cy="${top - 7}" rx="${rx * 0.72}" ry="${ry * 0.7}" fill="${PAPER}" stroke="${INK}" stroke-width="1.6"/>`);
  add(`<ellipse cx="${cx}" cy="${top - 13}" rx="${rx * 0.4}" ry="${ry * 0.4}" fill="${SAND}" stroke="${INK}" stroke-width="1.4"/>`);
  antenna(cx, top - 16, 40);
}

/** A slim curtain-wall slab with a slanted crown. */
function slab(x, top, w, bottom, d, { bay = 10, floor = 13, slant = 26 } = {}) {
  flank(x + w, top, d, bottom, floor);
  shape([[x, top + slant], [x + w, top], [x + w, bottom], [x, bottom]], PAPER, 2);
  panes(x, top + slant, w, bottom, { bay, floor, lit: 0.08 });
  for (let k = 0; k < 3; k++) line([[x + 3, top + slant - k * 7 + 22], [x + w - 3, top - k * 7 + 22]], 0.9, TEAL);
  line([[x + w * 0.2, top + slant + 120], [x + w * 0.75, top + slant + 40]], 1.3, TEAL);
  line([[x + w * 0.3, top + slant + 150], [x + w * 0.9, top + slant + 62]], 1.3, TEAL);
}

/* ── the headquarters ──────────────────────────────────────────── */

function figure(x, base, s, coat = pick([INK, INK, TEAL, CLAY, AMBER, PAPER])) {
  line([[x - 1.5 * s, base - 9 * s], [x - 4 * s, base]], 2 * s);
  line([[x + 1.5 * s, base - 9 * s], [x + 4 * s, base]], 2 * s);
  shape([[x - 4.5 * s, base - 21 * s], [x + 4.5 * s, base - 21 * s], [x + 5.5 * s, base - 8 * s], [x - 5.5 * s, base - 8 * s]], coat, 1.1, INK, 0.2);
  dot(x, base - 25.5 * s, 3.8 * s, "#000000", 1);
  path(`M${n(x - 3.8 * s)} ${n(base - 26 * s)}q${n(3.8 * s)} ${n(-6 * s)} ${n(7.6 * s)} 0Z`, INK, 0.6);
  if (next() < 0.35) rect(x + 5 * s, base - 11 * s, 6 * s, 5 * s, SAND, 0.9);
}

/** A monumental front: colonnade, a great glass arch with working floors, stairs. */
function headquarters(cx, ground) {
  const wing = (x, w, top) => {
    flank(x + w, top, 18, ground - 40, 18);
    box(x, top, w, ground - 40 - top, CREAM, 2);
    rect(x - 5, top - 8, w + 10, 9, PAPER, 1.6);
    for (let k = x + 4; k < x + w; k += 9) line([[k, top - 8], [k, top - 18]], 1.2);
    line([[x - 4, top - 18], [x + w + 4, top - 18]], 1.4);
    panes(x + 4, top + 6, w - 8, ground - 130, { bay: 17, floor: 25, arched: true, lit: 0.2 });
    for (let k = x + 9; k <= x + w - 8; k += 19) {
      rect(k - 4, ground - 124, 8, 78, PAPER, 1.4);
      line([[k, ground - 120], [k, ground - 50]], 0.7);
      rect(k - 6, ground - 128, 12, 5, SAND, 1);
      rect(k - 6, ground - 47, 12, 6, SAND, 1);
    }
    rect(x - 4, ground - 138, w + 8, 10, PAPER, 1.4);
  };
  wing(cx - 190, 96, ground - 226);
  wing(cx + 94, 96, ground - 226);

  const top = ground - 342;
  box(cx - 104, top + 70, 208, ground - 40 - top - 70, PAPER, 2.4);
  path(`M${cx - 104} ${top + 100}Q${cx} ${top - 46} ${cx + 104} ${top + 100}Z`, CREAM, 2.4);
  antenna(cx, top + 24, 58);
  const arch = `M${cx - 80} ${ground - 40}V${top + 158}Q${cx - 80} ${top + 66} ${cx} ${top + 66}Q${cx + 80} ${top + 66} ${cx + 80} ${top + 158}V${ground - 40}Z`;
  path(arch, WATER, 2.6);
  add(`<clipPath id="atrium"><path d="${arch}"/></clipPath><g clip-path="url(#atrium)">`);
  for (let y = top + 120; y < ground - 60; y += 34) {
    for (let x = cx - 74; x < cx + 70; x += 29) {
      if (next() < 0.7) {
        figure(x + between(2, 16), y + 27, 0.72);
        rect(x + 4, y + 21, 20, 3, SAND, 0.8);
        rect(x + 14, y + 12, 9, 7, PAPER, 0.8);
      } else rect(x + 5, y + 7, 18, 12, pick([PAPER, MINT, SAND]), 0.8);
    }
    rect(cx - 82, y + 28, 164, 4, PAPER, 1.1);
  }
  for (let x = cx - 66; x <= cx + 66; x += 22) line([[x, top + 66], [x, ground - 40]], 0.9);
  for (let a = 1; a < 8; a++) line([[cx, top + 158], [cx + Math.cos((a / 8) * Math.PI) * 96, top + 158 - Math.sin((a / 8) * Math.PI) * 96]], 1);
  path(`M${cx - 48} ${top + 158}A48 48 0 0 1 ${cx + 48} ${top + 158}`, "none", 1);
  add("</g>");
  path(arch, "none", 2.8);
  path(`M${cx - 90} ${ground - 40}V${top + 158}Q${cx - 90} ${top + 55} ${cx} ${top + 55}Q${cx + 90} ${top + 55} ${cx + 90} ${top + 158}V${ground - 40}`, "none", 1.6);
  for (const x of [cx - 98, cx + 98]) { rect(x - 4, top + 108, 8, ground - 150 - top, SAND, 1.2); dot(x, top + 104, 5, AMBER, 1.2); }

  // The great stair, and everyone arriving on it.
  for (let step = 0; step < 6; step++) {
    const y = ground - 40 + step * 7;
    shape([[cx - 150 - step * 13, y], [cx + 150 + step * 13, y], [cx + 156 + step * 13, y + 7], [cx - 156 - step * 13, y + 7]], step % 2 ? CREAM : PAPER, 1.4, INK, 0.3);
  }
  for (let i = 0; i < 24; i++) figure(cx + between(-170, 170), ground - 38 + between(0, 40), between(0.78, 0.95));
  for (const x of [cx - 168, cx - 128, cx + 128, cx + 168]) {
    line([[x, ground - 20], [x, ground - 112]], 1.6);
    path(`M${x} ${ground - 112}q14 -6 28 0v18q-14 -6 -28 0Z`, x < cx ? TEAL : CLAY, 1.3);
  }
}

/* ── landscape ─────────────────────────────────────────────────── */

function palm(x, base, s = 1) {
  const lean = between(-10, 10) * s;
  const tip = [x + lean, base - 92 * s];
  path(`M${x - 4 * s} ${base}Q${x + lean * 0.2 - 2 * s} ${base - 50 * s} ${tip[0] - 2 * s} ${tip[1]}L${tip[0] + 2 * s} ${tip[1]}Q${x + lean * 0.2 + 5 * s} ${base - 50 * s} ${x + 4 * s} ${base}Z`, SAND, 1.3);
  for (let y = 8; y < 88; y += 7) line([[x + (lean * y * y) / 8400 - 4 * s, base - y * s], [x + (lean * y * y) / 8400 + 4 * s, base - (y + 3) * s]], 0.8);
  for (const angle of [-172, -140, -108, -76, -44, -10, 14]) {
    const a = (angle * Math.PI) / 180;
    const reach = between(34, 52) * s;
    const ex = tip[0] + Math.cos(a) * reach;
    const ey = tip[1] + Math.sin(a) * reach * 0.7 + 14 * s;
    const mx = tip[0] + Math.cos(a) * reach * 0.55;
    const my = tip[1] + Math.sin(a) * reach * 0.7 - 12 * s;
    path(`M${n(tip[0])} ${n(tip[1])}Q${n(mx)} ${n(my - 7 * s)} ${n(ex)} ${n(ey)}Q${n(mx)} ${n(my + 7 * s)} ${n(tip[0])} ${n(tip[1])}Z`, pick([TEAL, MID, TEAL]), 1);
    path(`M${n(tip[0])} ${n(tip[1])}Q${n(mx)} ${n(my)} ${n(ex)} ${n(ey)}`, "none", 0.7);
  }
  dot(tip[0] - 3 * s, tip[1] + 4 * s, 3 * s, AMBER, 1);
  dot(tip[0] + 4 * s, tip[1] + 5 * s, 3 * s, AMBER, 1);
}

function shrub(x, base, r) {
  for (let i = 0; i < 9; i++) dot(x + between(-r, r), base - between(0, r * 0.9), between(r * 0.32, r * 0.56), pick([MINT, MID, PALE, MINT]), 1.1);
}

function car(x, base, s, paint, flip = false) {
  const f = flip ? -1 : 1;
  const at = (dx, dy) => [x + dx * s * f, base + dy * s];
  shape([at(-30, -6), at(-28, -15), at(-17, -17), at(-9, -27), at(10, -27), at(20, -17), at(29, -14), at(31, -6)], paint, 1.5, INK, 0.2);
  shape([at(-13, -18), at(-7, -24), at(-1, -24), at(-1, -18)], WATER, 0.9, INK, 0);
  shape([at(2, -18), at(2, -24), at(9, -24), at(15, -18)], WATER, 0.9, INK, 0);
  for (const dx of [-17, 18]) { dot(...at(dx, -5), 5.6 * s, INK, 1); dot(...at(dx, -5), 2 * s, PAPER, 0.8); }
}

function boat(x, y, s) {
  shape([[x - 52 * s, y - 14 * s], [x + 58 * s, y - 16 * s], [x + 40 * s, y + 4 * s], [x - 40 * s, y + 4 * s]], CLAY, 1.6);
  box(x - 30 * s, y - 32 * s, 54 * s, 17 * s, PAPER, 1.4);
  for (let k = -24; k < 20; k += 10) rect(x + k * s, y - 28 * s, 6 * s, 8 * s, WATER, 0.8);
  box(x - 14 * s, y - 43 * s, 24 * s, 11 * s, SAND, 1.2);
  line([[x + 4 * s, y - 43 * s], [x + 4 * s, y - 58 * s]], 1.2);
  path(`M${x + 4 * s} ${y - 58 * s}l14 ${4 * s}l-14 ${4 * s}Z`, TEAL, 1);
  for (let i = 0; i < 5; i++) line([[x - between(50, 110) * s, y + between(2, 14)], [x - between(10, 46) * s, y + between(2, 14)]], 1, TEAL);
}

function helicopter(x, y) {
  path(`M${x - 24} ${y}q2 -16 26 -15q20 1 22 15q-4 10 -24 10q-20 0 -24 -10Z`, TEAL, 1.6);
  path(`M${x + 2} ${y - 12}q16 1 19 11h-19Z`, WATER, 1);
  line([[x - 24, y - 2], [x - 58, y - 8]], 2.4);
  line([[x - 58, y - 18], [x - 58, y + 1]], 1.6);
  line([[x - 38, y - 22], [x + 38, y - 24]], 1.8);
  line([[x, y - 15], [x, y - 23]], 1.8);
  line([[x - 12, y + 17], [x + 18, y + 16]], 1.6);
  line([[x - 6, y + 9], [x - 8, y + 17]], 1.2);
  line([[x + 8, y + 9], [x + 10, y + 16]], 1.2);
}

function bird(x, y, s) {
  path(`M${x - 11 * s} ${y}q${6 * s} ${-8 * s} ${11 * s} 0q${5 * s} ${-8 * s} ${12 * s} ${-1 * s}`, "none", 1.5);
}

/* ── the far layer ─────────────────────────────────────────────── */

function farLayer() {
  parts = [];
  const ceiling = (x) => (x < 420 ? between(752, 806) : x < 640 ? between(650, 740) : x < 860 ? between(430, 600) : x < 1060 ? between(280, 470) : between(90, 330));
  for (const [dx, tone, rise] of [[0, PALE, 0], [23, MINT, 66]]) {
    for (let x = -30 + dx; x < W; ) {
      const w = between(26, 66);
      const top = ceiling(x + w / 2) + rise;
      const style = Math.floor(next() * 5);
      const outline =
        style === 0 ? [[x, 900], [x, top + 22], [x + w / 2, top], [x + w, top + 22], [x + w, 900]]
        : style === 1 ? [[x, 900], [x, top + 28], [x + w * 0.22, top + 28], [x + w * 0.22, top], [x + w * 0.78, top], [x + w * 0.78, top + 28], [x + w, top + 28], [x + w, 900]]
        : style === 2 ? [[x, 900], [x, top], [x + w, top + 24], [x + w, 900]]
        : [[x, 900], [x, top], [x + w, top], [x + w, 900]];
      shape(outline, tone, 0.8, MID, 0.4);
      if (x > 430) {
        for (let y = top + 36; y < 872; y += 13) line([[x + 5, y], [x + w - 5, y]], 1, MID, 0.2);
        if (next() > 0.45) for (let k = x + 9; k < x + w - 6; k += 10) line([[k, top + 30], [k, 872]], 0.6, MID, 0.2);
      }
      if (x > 780 && next() > 0.6) line([[x + w / 2, top], [x + w / 2, top - between(24, 58)]], 1.6, MID, 0.2);
      x += w + between(-6, 8);
    }
  }
  // A tower crane over the rising district.
  line([[742, 700], [742, 430]], 2, MID);
  line([[752, 700], [752, 430]], 2, MID);
  for (let y = 440; y < 690; y += 18) line([[742, y], [752, y + 18], [742, y + 18]], 1, MID);
  line([[690, 430], [860, 430]], 2.4, MID);
  line([[690, 430], [747, 400], [860, 430]], 1.2, MID);
  line([[836, 430], [836, 486]], 1, MID);
  return parts.join("");
}

/* ── the near layer ────────────────────────────────────────────── */

function nearLayer() {
  parts = [];
  const ground = 880;

  // The skyline, back to front.
  slab(1462, 70, 70, ground, 24, { slant: 34 });
  deco(1388, 128, 58, ground, 96);
  slab(1196, 196, 62, ground, 20, { slant: -22 });
  diagrid(1286, 150, 62, ground);
  deco(1124, 236, 54, ground, 84);
  slab(910, 392, 56, ground, 18, { slant: 20, bay: 9 });
  drum(1024, 438, 70, ground);
  slab(820, 520, 54, ground, 16, { slant: -18, bay: 9 });
  slab(1452, 356, 76, ground, 22, { slant: 8, bay: 12, floor: 16 });
  // A skybridge between the two tallest.
  rect(1230, 470, 118, 18, PAPER, 1.8);
  for (let x = 1236; x < 1344; x += 12) rect(x, 474, 8, 10, WATER, 0.8);
  line([[1230, 488], [1289, 506], [1348, 488]], 1.4);

  // Mid-rise offices in front of the towers.
  for (const [x, y, w] of [[1176, 662, 84], [1262, 618, 70], [1336, 690, 96], [1434, 636, 106]]) {
    flank(x + w, y, 14, ground, 17);
    box(x, y, w, ground - y, pick([PAPER, CREAM]), 2);
    rect(x - 4, y - 7, w + 8, 8, SAND, 1.4);
    panes(x, y + 4, w, ground - 38, { bay: 14, floor: 19, lit: 0.22, arched: next() > 0.5 });
    for (let k = 0; k < Math.floor(w / 14); k++) path(`M${x + 4 + k * 14} ${ground - 36}h13l-2 11h-9Z`, k % 2 ? PAPER : pick([TEAL, CLAY]), 1);
    panes(x, ground - 28, w, ground, { bay: 20, floor: 30, lit: 0.4 });
    for (let k = 0; k < 3; k++) shrub(x + between(8, w - 8), y - 9, 8);
  }

  headquarters(700, ground);

  // Plaza, avenue and everything moving on it.
  shape([[440, ground - 2], [W + 10, ground - 8], [W + 10, 944], [420, 950]], PAPER, 1.8);
  for (let x = 470; x < W; x += 38) line([[x, ground], [x - 40, 946]], 0.6, MID);
  for (let y = 898; y < 944; y += 15) line([[436, y], [W, y - 4]], 0.6, MID);
  shape([[420, 950], [W + 10, 944], [W + 10, 1030], [392, 1030]], CREAM, 2);
  for (let x = 470; x < W; x += 82) line([[x, 990], [x + 38, 989]], 3, MID);
  for (let x = 664; x < 760; x += 19) shape([[x, 951], [x + 10, 951], [x - 6, 1026], [x - 20, 1026]], PAPER, 1.2);

  // The elevated metro, running into the district.
  shape([[1010, 826], [W + 10, 812], [W + 10, 828], [1010, 842]], PAPER, 1.8);
  for (let x = 1052; x < W; x += 104) shape([[x, 840 - (x - 1010) * 0.026], [x + 18, 839 - (x - 1010) * 0.026], [x + 14, 886], [x + 4, 886]], CREAM, 1.5);
  for (let car0 = 0; car0 < 4; car0++) {
    const x = 1096 + car0 * 106;
    const y = 822 - (x - 1010) * 0.026;
    shape([[x, y], [x + 3, y - 24], [x + (car0 === 0 ? 16 : 6), y - 31], [x + 98, y - 34], [x + 100, y - 3]], PAPER, 1.7);
    rect(x + 4, y - 12, 94, 4, TEAL, 0.8);
    for (let k = 14; k < 88; k += 14) rect(x + k, y - 28, 9, 12, WATER, 0.9);
  }

  // A fountain on the forecourt.
  add(`<ellipse cx="950" cy="926" rx="62" ry="13" fill="${WATER}" stroke="${INK}" stroke-width="1.8"/>`);
  rect(942, 896, 16, 27, SAND, 1.4);
  add(`<ellipse cx="950" cy="896" rx="24" ry="6" fill="${PAPER}" stroke="${INK}" stroke-width="1.4"/>`);
  for (const dx of [-42, -28, -14, 14, 28, 42]) path(`M950 874Q${950 + dx * 0.8} ${852 + Math.abs(dx) * 0.2} ${950 + dx * 1.2} 920`, "none", 1.1, TEAL);
  line([[950, 894], [950, 868]], 1.6, TEAL);

  for (const [x, s] of [[452, 1.1], [494, 0.82], [902, 0.9], [1012, 1.04], [1070, 0.78], [1214, 0.96], [1424, 1.08], [1508, 0.86]]) palm(x, 912, s);
  for (const x of [540, 590, 826, 872, 1130, 1160, 1300, 1360]) shrub(x, 912, between(11, 17));
  for (let i = 0; i < 52; i++) figure(between(470, 1524), between(904, 942), between(1, 1.22));
  for (const x of [860, 1112, 1334]) {
    line([[x, 938], [x, 900]], 1.8);
    path(`M${x - 30} 902Q${x} ${874} ${x + 30} 902Z`, pick([TEAL, CLAY]), 1.4);
    figure(x - 18, 940, 1.05);
    figure(x + 18, 940, 1.05);
    rect(x - 12, 922, 24, 4, SAND, 1);
  }
  for (const [x, y, s, paint, flip] of [[560, 984, 1.35, CLAY, false], [858, 1010, 1.5, TEAL, true], [1040, 982, 1.3, PAPER, false], [1230, 1008, 1.5, AMBER, false], [1440, 984, 1.35, TEAL, true]]) car(x, y, s, paint, flip);

  // The waterfront on the quiet left: river, cable-stayed bridge, ferries.
  path(`M-10 884C110 872 260 892 450 878L470 884L392 1030H-10Z`, WATER, 1.8);
  for (let i = 0; i < 170; i++) {
    const y = between(892, 1020);
    const x = between(-6, 456 - (y - 884) * 0.55);
    line([[x, y], [x + between(8, 34), y + between(-1, 1)]], 0.9, pick([TEAL, MID, MID]));
  }
  const deck = 850;
  for (const [px, top] of [[128, 752], [338, 762]]) {
    for (let k = 1; k <= 9; k++) {
      line([[px, top + 5 + k * 3], [px - k * 12.5, deck]], 0.9);
      line([[px, top + 5 + k * 3], [px + k * 12.5, deck]], 0.9);
    }
    shape([[px - 10, 914], [px - 4, top], [px + 4, top], [px + 10, 914], [px + 3, 914], [px, top + 56], [px - 3, 914]], PAPER, 1.6);
    dot(px, top - 2, 3, CLAY, 1);
  }
  shape([[-10, deck], [478, deck - 2], [478, deck + 11], [-10, deck + 13]], PAPER, 1.8);
  for (let x = 6; x < 470; x += 14) line([[x, deck], [x, deck - 6]], 0.9);
  line([[-6, deck - 6], [476, deck - 8]], 1);
  for (const [x, paint] of [[60, TEAL], [196, CLAY], [276, PAPER], [414, AMBER]]) car(x, deck - 1, 0.68, paint, next() > 0.5);
  for (let x = 40; x < 470; x += 86) path(`M${x} ${deck + 12}q43 34 86 0`, "none", 1.2);
  boat(188, 958, 1.05);
  boat(66, 1004, 0.72);
  boat(330, 928, 0.6);
  for (let x = 452; x > 392; x -= 9) dot(x - 4, 884 + (452 - x) * 2.25, 4, CREAM, 1);

  // The air.
  helicopter(992, 262);
  for (const [x, y, s] of [[880, 360, 0.9], [914, 338, 0.7], [946, 372, 0.6], [1050, 176, 0.8], [1086, 154, 0.6], [826, 420, 0.55]]) bird(x, y, s);
  return parts.join("");
}

const svg = (body) =>
  `<svg xmlns="http://www.w3.org/2000/svg" width="${W * SCALE}" height="${H * SCALE}" viewBox="0 0 ${W} ${H}">${body}</svg>`;
const out = fileURLToPath(new URL("../public/hero-city/", import.meta.url));
mkdirSync(out, { recursive: true });

const layers = { skyline: svg(farLayer()), streets: svg(nearLayer()) };
const top = Array(48).fill(H);
for (const [name, markup] of Object.entries(layers)) {
  const image = sharp(Buffer.from(markup), { limitInputPixels: false });
  for (const width of WIDTHS) {
    await image.clone().resize(width).webp({ quality: 86, alphaQuality: 90 }).toFile(`${out}${name}-${width}.webp`);
  }
  const { data, info } = await image.clone().resize(W, H).ensureAlpha().raw().toBuffer({ resolveWithObject: true });
  for (let c = 0; c < 48; c++) {
    scan: for (let y = 0; y < info.height; y++) {
      for (let x = c * 32; x < (c + 1) * 32; x++) {
        if (data[(y * info.width + x) * 4 + 3] > 24) {
          top[c] = Math.min(top[c], y);
          break scan;
        }
      }
    }
  }
}
console.log(`SKY = [${top.join(", ")}]`);
