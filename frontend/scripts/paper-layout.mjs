#!/usr/bin/env node
/**
 * Layout test of the assessment paper, measured in a real browser on the demo
 * host, with the demo's strip and the monitoring status present.
 *
 * On the longest case study and on a coding question, at every width, at the
 * top, in the middle and scrolled to the very end, and with a warning open,
 * it fails when:
 *   - the time left, the question number or the way to the other questions is
 *     out of view, or is covered;
 *   - the bars at the top and the bottom leave too little room to read in;
 *   - the bar of the paper, the monitoring status and the demo strip overlap;
 *   - the monitoring status floats over the question instead of having a row
 *     of its own;
 *   - at the end, any text or control is still under a bar, so that no
 *     scrolling can show it;
 *   - the page scrolls sideways.
 *
 * Usage: start `next dev -p 3917`, then
 *   node scripts/paper-layout.mjs [baseUrl] [screenshot folder]
 * PW_CHANNEL=chrome uses the installed Chrome instead of Playwright's own.
 */
import { join } from "node:path";
import { chromium } from "playwright";

const BASE = process.argv[2] ?? "http://demo.localhost:3917";
const SHOTS = process.argv[3];
const WIDTHS = [360, 768, 1024, 1440];
/** The least height left between the bars, of a window 640 to 900 high. */
const READING_ROOM = 300;
/** Who sits which paper: the first has coding questions, the second only cases. */
const SITTINGS = [
  { persona: "cand-isha", link: "app-isha-frontend", coding: true },
  { persona: "cand-john", link: "app-john-backend", coding: false },
];

const failures = [];

/** Everything wrong at the present scroll position, as sentences. */
function inspect({ room, atEnd }) {
  const found = new Set();
  const box = (el) => el?.getBoundingClientRect();
  const bar = document.querySelector("[data-testid=paper-bar]");
  const status = document.querySelector("[data-testid=monitoring-status]");
  const strip = [...document.querySelectorAll("[role=note]")].find((el) => getComputedStyle(el).position === "fixed");
  if (!bar || !status || !strip) return ["the paper's bar, the monitoring status or the demo strip is missing"];
  // A warning covers the page with its own backdrop; what is behind it must still be in place.
  const covered = Boolean(document.querySelector("[role=dialog], [role=alertdialog]"));
  const must = {
    "the time left": document.querySelector("[data-testid=paper-clock]"),
    "the question number": bar.querySelector("[data-testid=paper-place]"),
    "the way to the other questions":
      [...bar.querySelectorAll("button")].find((el) => /Questions/.test(el.textContent) && box(el).width > 0) ??
      [...bar.querySelectorAll("ol button, ol [aria-current]")].find((el) => box(el).width > 0),
  };
  for (const [what, el] of Object.entries(must)) {
    const r = box(el);
    if (!r || r.width < 1) { found.add(`${what} is missing`); continue; }
    if (r.top < 0 || r.bottom > innerHeight || r.left < 0 || r.right > innerWidth) { found.add(`${what} is out of view (top ${Math.round(r.top)})`); continue; }
    const at = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2);
    if (!covered && !el.contains(at) && !at?.contains(el)) found.add(`${what} is covered`);
  }
  const [b, m, s] = [box(bar), box(status), box(strip)];
  if (m.bottom > s.top + 1) found.add("the demo strip covers the monitoring status");
  if (m.top < b.bottom) found.add("the monitoring status covers the paper's bar");
  const main = box(document.querySelector("main"));
  if (m.left > main.left + 1 || m.right < main.right - 1) found.add("the monitoring status floats over the question");
  if (m.top - b.bottom < room) found.add(`only ${Math.round(m.top - b.bottom)}px to read in`);
  const page = document.documentElement;
  if (page.scrollWidth > page.clientWidth + 1) found.add(`the page scrolls sideways (${page.scrollWidth} in ${page.clientWidth})`);
  if (atEnd) {
    const walker = document.createTreeWalker(document.querySelector("main"), NodeFilter.SHOW_ELEMENT);
    for (let el = walker.nextNode(); el; el = walker.nextNode()) {
      if (status.contains(el) || bar.contains(el) || el.closest(".sr-only, .monaco-editor")) continue;
      if (!el.matches("button, input, textarea") && ![...el.childNodes].some((n) => n.nodeType === 3 && n.data.trim())) continue;
      const r = box(el);
      if (r.width > 1 && r.height > 1 && r.bottom > m.top + 1 && r.top < innerHeight) {
        found.add(`at the end a bar still covers "${(el.ariaLabel || el.textContent || el.tagName).trim().slice(0, 40)}"`);
      }
    }
  }
  return [...found];
}

const browser = await chromium.launch({
  channel: process.env.PW_CHANNEL,
  args: ["--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream"],
});

async function sit({ persona, link, coding }, width) {
  const context = await browser.newContext({
    viewport: { width, height: width < 700 ? 640 : width < 1024 ? 1024 : 800 },
    permissions: ["camera", "microphone"],
  });
  await context.addInitScript((personaId) => {
    if (!localStorage.getItem("vivekium-demo-who")) {
      localStorage.setItem("vivekium-demo-who", JSON.stringify({ portal: "candidate", personaId }));
    }
  }, persona);
  const page = await context.newPage();
  page.setDefaultTimeout(90_000);
  const button = (name) => page.getByRole("button", { name });
  const seen = async (locator) => (await locator.count()) > 0;

  await page.goto(`${BASE}/portal/assessments/${link}`, { timeout: 180_000 });
  await page.addStyleTag({ content: "nextjs-portal{display:none!important}" });
  await page.getByRole("checkbox").first().check();
  await button("Continue").click();
  await page.waitForTimeout(1500);
  if (await seen(button("Continue Without Projects"))) await button("Continue Without Projects").click();
  const agree = button(/agree/i).first();
  for (let step = 0; step < 60 && !(await seen(agree)); step += 1) {
    // A project that could not be read holds the paper until it is read again.
    // Found and clicked in one step: the button may be gone a moment later.
    await page.evaluate((names) => {
      const buttons = [...document.querySelectorAll("button:enabled")];
      names.map((name) => buttons.find((one) => one.textContent.trim().startsWith(name))).find(Boolean)?.click();
    }, ["Finish and continue", "Skip this question", "Retry"]);
    await page.waitForTimeout(400);
  }
  await agree.click();
  await button(/Start the assessment/i).click();
  await button("Start the clock").click();
  const heading = page.locator("main h2").first();
  await page.getByRole("heading", { name: "Question 1", exact: true }).waitFor();

  const measure = async (what) => {
    for (const [where, part] of [["top", 0], ["middle", 0.5], ["end", 1]]) {
      await page.evaluate((share) => window.scrollTo(0, share * document.documentElement.scrollHeight), part);
      await page.waitForTimeout(250);
      const found = await page.evaluate(inspect, { room: READING_ROOM, atEnd: part === 1 });
      const label = `${width} ${what}, ${where}`;
      failures.push(...found.map((line) => `${label}: ${line}`));
      if (SHOTS) await page.screenshot({ path: join(SHOTS, `paper-${width}-${what.replaceAll(" ", "-")}-${where}.png`) });
      console.log(`${found.length ? "FAIL" : "PASS"}  ${label}${found.length ? `: ${found.join("; ")}` : ""}`);
    }
  };
  const next = async () => {
    const was = await heading.textContent();
    const radio = page.locator("main").getByRole("radio");
    await ((await seen(radio)) ? radio : page.locator("main").getByRole("checkbox")).first().click();
    await button("Submit answer").click();
    await page.waitForFunction((text) => document.querySelector("main h2")?.textContent !== text, was);
  };

  if (coding) {
    while (!(await seen(page.getByText("What it must do")))) await next();
    await page.locator(".monaco-editor").first().waitFor();
    await page.waitForTimeout(1500);
    await measure("coding question");
    // A warning locks the page where it is; the bar must not go with the scroll.
    await page.locator(".monaco-editor").first().click();
    await page.evaluate(() => document.dispatchEvent(new ClipboardEvent("paste", { bubbles: true, cancelable: true })));
    await page.getByText("Please read this before you carry on").waitFor();
    await measure("coding question with a warning");
  } else {
    // Each question that is longer than every one before it, so the longest of
    // the paper is among them wherever it stands.
    let longest = 0;
    for (let number = 1; number <= 30; number += 1) {
      const size = await page.evaluate(() => (document.querySelector("section[aria-label^=Situation]") ? document.documentElement.scrollHeight : 0));
      if (size > longest) {
        longest = size;
        await measure(`case question ${number}`);
      }
      if (number < 30) await next();
    }
  }
  await context.close();
}
for (const width of WIDTHS) for (const sitting of SITTINGS) await sit(sitting, width);
await browser.close();

if (failures.length) {
  console.error(`\n${failures.length} layout faults`);
  process.exit(1);
}
console.log("\nNo layout faults.");
