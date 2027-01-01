#!/usr/bin/env node
/**
 * Layout test of the Candidates page, measured in a real browser on the demo
 * host with very long names, skills and degrees.
 *
 * Fails when, at any width:
 *   - a word is broken in the middle;
 *   - a label leaves its own button or chip;
 *   - a button, chip or heading runs into the next column;
 *   - two controls overlap;
 *   - the page scrolls sideways, or is longer than its own content;
 *   - a table row is taller than one line;
 *   - text is cut short with no way to read all of it;
 *   - at a 1366 by 768 laptop (build document 2026-12-27, section 10), with
 *     the sidebar open or closed, the seven columns, ten rows and Previous and
 *     Next do not all fit the window without scrolling in any direction;
 *   - the demo's bar covers a control or text.
 *
 * Usage: start `next dev -p 3917`, then
 *   node scripts/candidates-layout.mjs [baseUrl] [screenshot folder]
 * PW_CHANNEL=chrome uses the installed Chrome instead of Playwright's own.
 */
import { join } from "node:path";
import { chromium } from "playwright";

const BASE = process.argv[2] ?? "http://demo.localhost:3917";
const SHOTS = process.argv[3];
const WIDTHS = [1440, 1366, 1280, 1180, 1024, 820, 768, 360];
/** Light only (W-104). */
const THEMES = ["light"];
/** One line: a 44 px row and a little room. */
const ROW_LIMIT = 52;
const BAR_WIDTHS = [360, 768, 1024, 1366, 1440, 1920];

const LONG_NAME = "Venkatanarasimharajuvaripeta Subrahmanya Chandrashekhar Krishnamoorthy-Balasubramaniam";
const LONG_SKILL = "Internationalisation and accessibility engineering for multilingual applications";
const LONG_DEGREE = "Postgraduate Diploma in Computational Biostatistics and Bioinformatics Engineering";

const failures = [];

/** The demo's own data with the longest text a real workspace could hold. */
function stretch([name, skill, degree]) {
  const key = Object.keys(localStorage).find((item) => /^vivekium-demo-v/.test(item));
  const state = JSON.parse(localStorage.getItem(key));
  const onJob = state.applications.filter((item) => item.jobId === "job-backend");
  for (const app of onJob.filter((_, index) => index % 2 === 0)) {
    const { profile } = state.candidates.find((item) => item.id === app.candidateId);
    profile.name = name;
    profile.education = [{ degree, school: degree, from: "2014", to: "2018" }];
    profile.skills = [skill, ...profile.skills];
  }
  const { skills } = state.hiring.setups["job-backend"];
  skills.must = [skill, ...skills.must, `${skill} at scale`];
  skills.nice = [`${skill} in production`, ...skills.nice];
  state.jobs.find((item) => item.id === "job-backend").jd.skills.unshift(skill);
  localStorage.setItem(key, JSON.stringify(state));
}

/** Everything wrong with what is on screen, as sentences. */
function inspect({ rowLimit, scope }) {
  const found = new Set();
  const root = document.querySelector(scope) ?? document.body;
  const visible = (el) => {
    if (el.closest(".sr-only")) return false;
    const box = el.getBoundingClientRect();
    const style = getComputedStyle(el);
    return box.width > 1 && box.height > 1 && style.visibility !== "hidden" && style.opacity !== "0";
  };
  const name = (el) => (el.getAttribute("aria-label") || el.textContent || el.tagName).trim().replace(/\s+/g, " ").slice(0, 60);
  const clips = (el) => ["hidden", "clip"].includes(getComputedStyle(el).overflowX);

  const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
  for (let node = walker.nextNode(); node; node = walker.nextNode()) {
    const el = node.parentElement;
    if (!el || !node.data.trim() || !visible(el) || el.closest("option, script, style")) continue;
    // A line may turn after a hyphen or a slash; anywhere else inside a word is a break.
    for (const match of node.data.matchAll(/[^\s/-]+/g)) {
      const range = document.createRange();
      range.setStart(node, match.index);
      range.setEnd(node, match.index + match[0].length);
      const lines = new Set([...range.getClientRects()].filter((r) => r.width > 0.5).map((r) => Math.round(r.top)));
      if (lines.size > 1) found.add(`broken word "${match[0].slice(0, 40)}"`);
    }
    const range = document.createRange();
    range.selectNodeContents(node);
    const text = range.getBoundingClientRect();
    const boxed = el.closest("button, a, [data-chip], th, td, li");
    if (boxed && root.contains(boxed)) {
      let cut = null;
      for (let up = el; up && up !== boxed.parentElement; up = up.parentElement) if (clips(up)) { cut = up; break; }
      const box = boxed.getBoundingClientRect();
      if (!cut && (text.right > box.right + 1 || text.left < box.left - 1)) {
        found.add(`text leaves its box: "${name(boxed)}"`);
      }
      if (cut && cut.scrollWidth > cut.clientWidth + 1 && !cut.closest("[title]")) {
        found.add(`text cut short with no full text: "${name(cut)}"`);
      }
    }
  }

  for (const cell of root.querySelectorAll("td, th")) {
    const next = cell.nextElementSibling;
    if (!next || clips(cell) || !visible(cell)) continue;
    const heading = document.createRange();
    heading.selectNodeContents(cell);
    const parts = cell.tagName === "TH" ? [heading] : [...cell.querySelectorAll("button, a, [data-chip]")].filter(visible);
    const over = Math.max(...parts.map((part) => part.getBoundingClientRect().right)) - next.getBoundingClientRect().left;
    if (over > 1) found.add(`"${name(cell)}" runs into the next column by ${Math.round(over)}px`);
  }

  const controls = [...root.querySelectorAll("button, a, input, select, [data-chip]")].filter(visible);
  const pinned = (el) => Boolean(el.closest("[data-sticky]"));
  const boxes = controls.map((el) => [el, el.getBoundingClientRect()]);
  boxes.forEach(([a, ra], index) => {
    for (const [b, rb] of boxes.slice(index + 1)) {
      if (a.contains(b) || b.contains(a) || pinned(a) !== pinned(b)) continue;
      const wide = Math.min(ra.right, rb.right) - Math.max(ra.left, rb.left);
      const tall = Math.min(ra.bottom, rb.bottom) - Math.max(ra.top, rb.top);
      // The header is meant to cover the rows that scroll under it.
      if (wide > 1 && tall > 1 && !a.closest("thead") && !b.closest("thead")) found.add(`overlap: "${name(a)}" and "${name(b)}"`);
    }
  });
  for (const el of root.querySelectorAll("tbody [data-sticky]")) {
    if (!/^rgb\(/.test(getComputedStyle(el).backgroundColor)) found.add("a pinned cell is see-through");
  }

  for (const row of root.querySelectorAll("tbody tr:not([data-details])")) {
    const height = row.getBoundingClientRect().height;
    if (height > rowLimit) found.add(`row ${Math.round(height)}px tall`);
  }
  for (const group of root.querySelectorAll("[data-row-actions]")) {
    const kids = [...group.children].map((el) => el.getBoundingClientRect());
    if (group.closest("tr") && new Set(kids.map((r) => `${Math.round(r.top)}/${Math.round(r.height)}`)).size > 1) {
      found.add("a row's actions are not on one line");
    }
  }

  const page = document.documentElement;
  if (page.scrollWidth > page.clientWidth + 1) found.add(`the page scrolls sideways (${page.scrollWidth} in ${page.clientWidth})`);
  const main = document.querySelector("main");
  if (main && page.scrollHeight > main.getBoundingClientRect().bottom + window.scrollY + 160) {
    found.add(`the page is longer than its content (${page.scrollHeight}px)`);
  }
  return [...found];
}

/** Section 10 at a laptop: seven columns, ten rows and the pager in the
 *  window, with no scrolling in any direction. */
function laptopFits() {
  const faults = [];
  const view = { w: document.documentElement.clientWidth, h: window.innerHeight };
  const page = document.documentElement;
  if (page.scrollHeight > view.h + 1) faults.push(`the page scrolls down (${page.scrollHeight} in ${view.h})`);
  if (page.scrollWidth > view.w + 1) faults.push(`the page scrolls sideways (${page.scrollWidth} in ${view.w})`);
  const heads = [...document.querySelectorAll("thead th")].filter((th) => th.textContent.trim());
  if (heads.length !== 7) faults.push(`${heads.length} columns, not seven`);
  for (const th of heads) if (th.getBoundingClientRect().right > view.w) faults.push(`${th.textContent} is out of view`);
  const rows = [...document.querySelectorAll("tbody tr[data-row]")];
  if (rows.length !== 10) faults.push(`${rows.length} rows, not ten`);
  const last = rows.at(-1)?.getBoundingClientRect();
  if (last && last.bottom > view.h) faults.push(`the tenth row ends at ${Math.round(last.bottom)}`);
  const pager = document.querySelector("nav[aria-label='Candidate pages']")?.getBoundingClientRect();
  if (!pager) faults.push("no Previous and Next");
  else if (pager.bottom > view.h) faults.push(`Previous and Next end at ${Math.round(pager.bottom)}`);
  return faults;
}

/** What the demo's bar lies on. Content scrolls out of the window beneath it,
 *  so what must be clear is everything that stays put, at any scroll position,
 *  and the whole page once it is scrolled to its end. */
function underBar(atEnd) {
  window.scrollTo(0, atEnd ? document.documentElement.scrollHeight : 0);
  const bar = [...document.querySelectorAll("[role=note]")].find((el) => getComputedStyle(el).position === "fixed");
  if (!bar) return ["there is no demo bar"];
  const b = bar.getBoundingClientRect();
  const found = new Set();
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_ELEMENT);
  for (let el = walker.nextNode(); el; el = walker.nextNode()) {
    if (bar.contains(el) || el.closest(".sr-only, nextjs-portal, script, style")) continue;
    const holds = el.matches("button, a, input, select, textarea") || [...el.childNodes].some((n) => n.nodeType === 3 && n.data.trim());
    const fixed = el.closest("aside");
    if (!holds || !(atEnd || fixed)) continue;
    let r = el.getBoundingClientRect();
    let [top, bottom] = [r.top, r.bottom];
    // Only what a scrolling box shows counts.
    for (let up = el.parentElement; up; up = up.parentElement) {
      if (getComputedStyle(up).overflowY === "visible" || up === document.documentElement || up === document.body) continue;
      const c = up.getBoundingClientRect();
      top = Math.max(top, c.top);
      bottom = Math.min(bottom, c.bottom);
    }
    if (r.width < 2 || bottom - top < 2) continue;
    if (Math.min(r.right, b.right) - Math.max(r.left, b.left) > 1 && Math.min(bottom, b.bottom) - Math.max(top, b.top) > 1) {
      found.add(`the demo bar covers "${(el.ariaLabel || el.textContent).trim().replace(/\s+/g, " ").slice(0, 40)}"`);
    }
  }
  return [...found];
}

// With the scrollbars a reader on Windows has: they take room from the table.
const browser = await chromium.launch({ channel: process.env.PW_CHANNEL, ignoreDefaultArgs: ["--hide-scrollbars"] });
for (const width of BAR_WIDTHS) {
  for (const sidebar of width < 768 ? ["none"] : ["open", "closed"]) {
    const context = await browser.newContext({ viewport: { width, height: width < 700 ? 800 : 900 } });
    await context.addInitScript((closed) => {
      localStorage.setItem("vivekium-demo-who", JSON.stringify({ portal: "company", personaId: "p-owner" }));
      localStorage.setItem("pickready-sidebar-collapsed", closed ? "1" : "0");
    }, sidebar === "closed");
    const page = await context.newPage();
    await page.goto(`${BASE}/org/candidates?job=job-backend`, { timeout: 180_000 });
    await page.locator("tr[data-row], [data-card]").first().waitFor({ timeout: 60_000 });
    await page.getByRole("note").filter({ hasText: "Demo with sample data" }).waitFor();
    await page.addStyleTag({ content: "nextjs-portal{display:none!important}" });
    await page.waitForTimeout(500);
    const label = `${width} sidebar ${sidebar}`;
    const found = [...(await page.evaluate(underBar, false)), ...(await page.evaluate(underBar, true))];
    let measured = "";
    if (width === 1366) {
      await page.setViewportSize({ width: 1366, height: 768 });
      await page.waitForTimeout(300);
      found.push(...(await page.evaluate(laptopFits)));
      measured = ", 1366 by 768 measured";
    }
    for (const line of new Set(found)) failures.push(`${label}: ${line}`);
    if (SHOTS) await page.screenshot({ path: join(SHOTS, `bar-${width}-${sidebar}.png`) });
    console.log(`${found.length ? "FAIL" : "PASS"}  ${label}${measured}${found.length ? `: ${[...new Set(found)].slice(0, 8).join("; ")}` : ""}`);
    await context.close();
  }
}
for (const theme of THEMES) {
  for (const width of WIDTHS) {
    const context = await browser.newContext({ viewport: { width, height: width < 700 ? 800 : 900 }, colorScheme: theme });
    await context.addInitScript(() => {
      localStorage.setItem("vivekium-demo-who", JSON.stringify({ portal: "company", personaId: "p-owner" }));
    });
    const page = await context.newPage();
    const label = `${width}-${theme}`;
    const rows = "tbody tr[data-row], [data-card], tbody tr:has(input[type=checkbox])";
    const check = async (step, scope = "main") => {
      const found = await page.evaluate(inspect, { rowLimit: ROW_LIMIT, scope });
      for (const line of found) failures.push(`${label} ${step}: ${line}`);
      if (SHOTS) await page.screenshot({ path: join(SHOTS, `${label}-${step}.png`), fullPage: scope === "main" });
      console.log(`${found.length ? "FAIL" : "PASS"}  ${label} ${step}${found.length ? `: ${found.slice(0, 8).join("; ")}` : ""}`);
    };
    const open = async () => {
      await page.goto(`${BASE}/org/candidates?job=job-backend`, { timeout: 180_000 });
      await page.locator(rows).first().waitFor({ timeout: 60_000 });
      // The development badge is not the product.
      await page.addStyleTag({ content: "nextjs-portal{display:none!important}" });
      await page.waitForTimeout(400);
    };

    await open();
    await check("normal");
    // The demo writes its data down on the first change; Reset is one.
    page.once("dialog", (dialog) => void dialog.accept());
    await page.getByRole("note").getByRole("button", { name: "Reset" }).click();
    await page.waitForFunction(() => Object.keys(localStorage).some((item) => /^vivekium-demo-v/.test(item)));
    await page.evaluate(stretch, [LONG_NAME, LONG_SKILL, LONG_DEGREE]);
    await open();
    await check("long");
    const more = page.getByRole("button", { name: /^More for/ });
    if (await more.count()) {
      await more.first().click();
      await page.getByRole("menu").waitFor();
      await page.waitForTimeout(300);
      await check("menu", "[role=menu]");
      await page.keyboard.press("Escape");
      await page.getByRole("menu").waitFor({ state: "detached" });
    }
    const send = page.getByRole("button", { name: "Send assessments" });
    if (await send.count()) {
      await send.click();
      await check("ticking");
    }
    await context.close();
  }
}
await browser.close();

if (failures.length) {
  console.error(`\n${failures.length} layout faults`);
  process.exit(1);
}
console.log("\nNo layout faults.");
