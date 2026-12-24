#!/usr/bin/env node
/**
 * Layout test of the Candidates page, measured in a real browser on the demo
 * host with very long names, skills and degrees.
 *
 * Fails when, at any width or theme:
 *   - a word is broken in the middle;
 *   - a label leaves its own button or chip;
 *   - two controls overlap, or a row's actions are not on one line;
 *   - the page scrolls sideways, or is longer than its own content;
 *   - a table row is tall, or the candidate leaves the view when the table is
 *     scrolled sideways;
 *   - text is cut short with no way to read all of it;
 *   - Resume, V-HINT, PDF or Video (only where a video from an earlier
 *     assessment is stored) needs a sideways scroll, with the sidebar
 *     open or closed;
 *   - from 1280 px, the status or a decision button needs one;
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
const WIDTHS = [1440, 1280, 1024, 768, 360];
const THEMES = ["light", "dark"];
const ROW_LIMIT = 64;
/** Where the four actions must be in view, and where the demo bar is checked. */
const TABLE_WIDTHS = [1024, 1100, 1211, 1280, 1366, 1440, 1920];
const BAR_WIDTHS = [360, 768, ...TABLE_WIDTHS];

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

/** How much room each row's four actions have at the unscrolled table. */
function actionsInView(decisions) {
  const box = document.querySelector("[role=region][aria-label='Candidate table']");
  box.scrollIntoView({ block: "start" });
  window.scrollBy(0, -120);
  const right = box.getBoundingClientRect().left + box.clientWidth;
  const faults = new Set();
  let room = Infinity;
  let words = false;
  // Rows that are on screen, so that what covers a button can be asked for.
  const rows = [...box.querySelectorAll("tr[data-row]")].slice(0, 5);
  for (const row of rows) {
    for (const word of ["Resume", "V-HINT", "PDF", "Video"]) {
      const el = [...row.querySelectorAll("[data-row-actions] > *")].find((item) => item.ariaLabel?.startsWith(word) || (word === "Video" && item.ariaLabel?.startsWith("Stored video")));
      // An AI interview records no video, so most rows have no Video action.
      if (!el && word === "Video") continue;
      if (!el) { faults.add(`${word} is missing`); continue; }
      const r = el.getBoundingClientRect();
      room = Math.min(room, Math.round(right - r.right));
      words = el.innerText.includes(word);
      if (r.right > right) faults.add(`${word} needs a sideways scroll`);
      if (r.width < 32 || r.height < 32) faults.add(`${word} is ${Math.round(r.width)} by ${Math.round(r.height)}`);
      for (const x of [r.left + 2, r.left + r.width / 2, r.right - 2]) {
        if (!el.contains(document.elementFromPoint(x, r.top + r.height / 2))) faults.add(`${word} is covered`);
      }
    }
  }
  let decided = 0;
  for (const el of decisions ? box.querySelectorAll("tr[data-row] [data-decision] > *") : []) {
    decided = Math.max(decided, el.parentElement.children.length);
    if (el.getBoundingClientRect().right > right) faults.add(`${el.ariaLabel || el.textContent} needs a sideways scroll`);
  }
  if (decisions && decided < 2) faults.add("no row has two decision buttons to measure");
  return { faults: [...faults], room, words };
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
    if (width >= 1024) {
      const actions = await page.evaluate(actionsInView, width >= 1280);
      found.push(...actions.faults);
      measured = `, four actions end ${actions.room}px inside the table, ${actions.words ? "with words" : "as icons"}`;
      const later = page.locator("tr[data-row] [aria-disabled=true]").first();
      const [, reason] = (await later.getAttribute("aria-label")).split(/\. (.*)/);
      await later.hover();
      const said = page.getByRole("tooltip").filter({ hasText: reason });
      if (!(await said.waitFor({ state: "attached", timeout: 5000 }).then(() => true, () => false))) found.push("a reason cannot be read");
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
    await context.addInitScript((value) => {
      localStorage.setItem("vivekium-demo-who", JSON.stringify({ portal: "company", personaId: "p-owner" }));
      localStorage.setItem("pickready-theme", value);
    }, theme);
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
    await page.getByRole("button", { name: "Run AI matching" }).click();
    await page.getByText("Matching is complete.").waitFor({ timeout: 60_000 });
    await open();
    await check("normal");
    await page.evaluate(stretch, [LONG_NAME, LONG_SKILL, LONG_DEGREE]);
    await open();
    await check("long");

    const region = page.getByRole("region", { name: "Candidate table" });
    if (await region.count()) {
      const kept = await region.evaluate((el) => {
        el.scrollLeft = el.scrollWidth;
        const first = el.querySelector("[data-candidate-name]");
        if (!first) return false;
        const a = first.getBoundingClientRect();
        const b = el.getBoundingClientRect();
        return a.left >= b.left && a.right <= b.right;
      });
      if (!kept) failures.push(`${label}: the candidate is not in view when the table is scrolled sideways`);
      await check("scrolled");
      await region.evaluate((el) => { el.scrollLeft = 0; });
    }
    const details = page.getByRole("button", { name: /^Show details/ });
    if (await details.count()) {
      await details.first().click();
      await check("details");
      await page.getByRole("button", { name: /^Hide details/ }).first().click();
      const stored = page.getByRole("button", { name: /^Stored video of/ });
      if (await stored.count()) {
        await stored.first().click();
        const dialog = page.getByRole("dialog");
        await dialog.locator("video").or(dialog.getByText(/no recording|not taken/i)).first().waitFor({ timeout: 30_000 });
        await page.waitForTimeout(600);
        await check("video", "[role=dialog]");
        await page.keyboard.press("Escape");
      }
      await page.getByRole("button", { name: /^More actions/ }).first().click();
      await page.getByRole("menu").waitFor();
      await page.waitForTimeout(300);
      await check("menu", "[role=menu]");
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
