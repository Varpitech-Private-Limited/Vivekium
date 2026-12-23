#!/usr/bin/env node
/**
 * Walks the whole demo in a real browser, as every demo person.
 *
 * For each person it follows every link it finds to every page of this site,
 * and on each page fills the forms and presses every button, tab, menu,
 * disclosure, select and dialog control. Each page starts from the untouched
 * sample data, so one press never spoils the next page. Then it goes through
 * the navigation once more by clicking, and signs out.
 *
 * It fails on:
 *   - a console error or warning, or an unhandled error or rejection;
 *   - a 4xx or 5xx answer, from the server or from the demo backend;
 *   - a request to any other host;
 *   - an error screen, or a page with an empty main area;
 *   - "not simulated", "undefined", "NaN", an em dash;
 *   - a word about the provider side of the product or the staff host;
 *   - a number shown as a candidate's score or percentage;
 *   - a page that scrolls sideways at 1440 or 360 px.
 *
 * Usage: start `next dev -p <port>`, then
 *   node scripts/demo-walk.mjs [baseUrl] [screenshot folder]
 * PW_CHANNEL=chrome uses the installed Chrome instead of Playwright's own.
 * PEOPLE=p-owner,cand-john walks only those people. PAGES=/org/jobs walks only
 * pages that start so. BROWSERS=2 runs fewer side by side (3 is the most).
 * WIDTH=360 presses the controls on a phone's width; both widths are always looked at.
 * Each assessment a candidate can take is also sat, from the consent to handing it in.
 * Every page is opened and checked; of pages of one kind, the first PER_KIND are pressed.
 */
import { mkdirSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { chromium } from "playwright";

const BASE = (process.argv[2] ?? "http://demo.localhost:3917").replace(/\/$/, "");
const SHOTS = process.argv[3];
const ONLY = process.env.PEOPLE?.split(",");
const PAGES = process.env.PAGES;
const BROWSERS = Math.min(3, Number(process.env.BROWSERS ?? 3));
const WIDTH = Number(process.env.WIDTH ?? 1440);
/** Presses on one page before the walk says it is stuck. */
const LIMIT = 400;
/** Pages of one kind (one job, one candidate) whose controls one person presses. */
const PER_KIND = Number(process.env.PER_KIND ?? 2);
/** Controls with one name (the same button on every row) pressed on one page. */
const PER_NAME = 2;

/** Pages with no link to them from inside: an email or another person sends them. */
const DOORS = {
  candidate: ["/employers", "/register", "/demo-sim/emails"],
  company: ["/demo-sim/emails", "/company/register", "/join"],
};

/** The other workspace, which this person's session does not open, and the ways back to the hub. */
const NOT_THEIRS = { candidate: /^\/(org|company)\b/, company: /^\/(portal|register)\b/ };
const HUB = /^\/(|demo|login|company\/login|portal\/login)$/;
/** What depends on who is signed in. The rest (the public site, the mailbox, the pages an
 *  email opens) is the same for everyone: the first person of each workspace walks it. */
const WORKSPACE = /^\/(org|portal|apply)\b/;

/**
 * Answers the product gives too, so not faults: `[method, path, statuses, why]`.
 */
const EXPECTED = [
  ["GET", /^\/portal\/me\/photo$/, [404], "a candidate with no photo; the page shows initials"],
  ["GET", /^\/candidates\/[^/]+\/photo$/, [404], "the same, on the hiring team's side"],
  ["GET", /^\/jobs\/[^/]+\/candidates$/, [403], "the candidate table, for a role on the job that may not read profiles; the page says so"],
  ["GET", /^\/companies\/me\/staff$/, [403], "suggestions for the hiring team; a role that may not list the team types the names"],
  ["GET", /^\/dashboard\/jobs\/[^/]+\/candidates\/[^/]+\/profile$/, [404], "Candidate evidence before the assessment is complete; the panel says so"],
  ["PUT", /^\/leadership\/on-behalf$/, [409], "saving a leader's sections with nothing written"],
  ["POST", /\/manager-decision$/, [422], "a decision against the recommendation, sent without its reason"],
  ["POST", /\/settings\/lock$/, [409], "locking the V-HINT settings before the questions are answered; the sentence names them"],
  ["GET", /^\/jobs\/public\/[^/]+$/, [404], "a posting that has ended; the page says so"],
  ["GET", /^\/portal\/jobs\/[^/]+$/, [403], "the same page asks the candidate's own route next, which a company person may not read"],
  ["GET", /^\/companies\/invites\//, [410], "an invitation that was already used; the page says so"],
  ["GET", /^\/bgv\/form\//, [409], "an employment form that was already sent back"],
  ["POST", /\/skills\/save$/, [409], "saving the skills of a job that has no must-have skill"],
  ["POST", /^\/auth\/firebase\/session$/, [403], "joining by signing in, with an address that has no account yet"],
];

/** Runs in every page before its own code: records what the page says and gets. */
function record() {
  const seen = (window.__walk = { pending: 0, found: [] });
  const say = (kind, text) => seen.found.push({ kind, text: String(text).slice(0, 3000) });
  /** Said only because this is a development build, or because the walk asks for less motion. */
  const OURS = /^(eval\(\) is not supported in this environment|You have Reduced Motion enabled|\[HMR\]|\[Fast Refresh\])/;
  const words = (args) => args.map((item) => (item instanceof Error ? item.stack : typeof item === "object" ? JSON.stringify(item) : item)).join(" ");
  for (const level of ["error", "warn"]) {
    const plain = console[level];
    console[level] = (...args) => {
      if (!OURS.test(args[0])) say(`console ${level}`, words(args));
      plain.apply(console, args);
    };
  }
  addEventListener("unhandledrejection", (event) => say("unhandled rejection", event.reason?.stack ?? event.reason));
  // The demo answers inside the page, so its statuses never reach the network
  // log. Whatever the page installs as `fetch` is wrapped.
  const watch = (current) => async (input, init) => {
    const method = (init?.method ?? input?.method ?? "GET").toUpperCase();
    const url = new URL(input?.url ?? input, location.href);
    seen.pending += 1;
    try {
      const response = await current(input, init);
      if (response.status >= 400) {
        const detail = await response.clone().text().catch(() => "");
        say("status", `${response.status} ${method} ${url.pathname.replace(/^\/api\/v1/, "")} ${detail.slice(0, 200)}`);
      }
      return response;
    } finally {
      seen.pending -= 1;
    }
  };
  // The demo waits 150 to 400 ms before it answers, as a server would. The walk need not.
  const later = window.setTimeout.bind(window);
  window.setTimeout = (run, delay, ...rest) => later(run, delay >= 150 && delay <= 400 ? 15 : delay, ...rest);
  let fetch = watch(window.fetch.bind(window));
  Object.defineProperty(window, "fetch", { configurable: true, get: () => fetch, set: (next) => (fetch = watch(next)) });
}

/** Everything wrong with what is on screen now. */
function inspect() {
  const found = [];
  const main = document.querySelector("main");
  if (!main || !main.innerText.trim()) found.push(["empty page", document.title]);
  const shown = [document.body.innerText, ...[...document.querySelectorAll("[aria-label],[title],[placeholder]")].filter((item) => item.checkVisibility()).flatMap((item) => ["aria-label", "title", "placeholder"].map((name) => item.getAttribute(name) ?? ""))].join("\n");
  const near = (match) => shown.slice(Math.max(0, match.index - 50), match.index + 60).replace(/\s+/g, " ");
  const rules = {
    "unbuilt words": /not simulated|not part of the demo|in the demo,|the demo does not/gi,
    "raw value": /\bundefined\b|\bNaN\b|\[object |Invalid Date/g,
    "em dash": /\u2014/g,
    "provider side": /admin\.vivekium|\bprovider (portal|console|side|workspace)\b|\bsuper admin portal\b|\bBD\b|business development/gi,
    "candidate number": /\b(score|scored|match|fit|confidence|rating|percentile|marks?)\b[^\n.]{0,25}?\b\d{1,3}(\.\d+)?\s?(%|\/\s?\d+|out of \d+)|\b\d{1,3}(\.\d+)?\s?%[^\n.]{0,15}\b(match|fit|confidence|score)\b/gi,
  };
  for (const [kind, rule] of Object.entries(rules)) for (const match of shown.matchAll(rule)) found.push([kind, near(match)]);
  const failed = [...document.querySelectorAll('[role="alert"] h1, [role="alert"] .text-subheading')].map((item) => item.textContent);
  if (failed.length) found.push(["error screen", failed.join("; ")]);
  return found;
}

const wide = () => {
  const over = document.documentElement.scrollWidth - document.documentElement.clientWidth;
  if (over <= 0) return null;
  const who = [...document.querySelectorAll("body *")].filter((item) => item.checkVisibility() && item.getBoundingClientRect().right > innerWidth + 1).at(-1);
  return `${over}px, ${who?.tagName.toLowerCase()}.${String(who?.className).slice(0, 80)}`;
};

/** The controls a person could press now, in the top layer when one is open. */
function controls() {
  const layers = [...document.querySelectorAll('[role="dialog"],[role="alertdialog"],[role="menu"],[role="listbox"]')].filter((item) => item.checkVisibility() && getComputedStyle(item).pointerEvents !== "none");
  const layer = layers.at(-1);
  const root = layer ?? document.body;
  const title = layer ? `${layer.getAttribute("role")}: ${(document.getElementById(layer.getAttribute("aria-labelledby") ?? "")?.textContent ?? layer.getAttribute("aria-label") ?? "").slice(0, 60)}` : "";
  const list = [];
  const count = {};
  document.querySelectorAll("[data-walk]").forEach((item) => item.removeAttribute("data-walk"));
  const all = root.querySelectorAll('button,summary,[role="button"],[role="tab"],[role="menuitem"],[role="menuitemcheckbox"],[role="menuitemradio"],[role="option"],[role="switch"],[role="checkbox"],[role="radio"],[role="combobox"],input[type="checkbox"],input[type="radio"],input[type="file"]');
  for (const item of all) {
    if (item.closest("[data-demo-bar],nextjs-portal,[inert],[aria-hidden='true']") || item.matches(':disabled,[aria-disabled="true"],[data-disabled]')) continue;
    if (!item.checkVisibility({ visibilityProperty: true, opacityProperty: false }) && item.type !== "file") continue;
    const box = item.getBoundingClientRect();
    if (box.width < 2 && item.type !== "file") continue;
    const role = item.getAttribute("role") ?? (item.tagName === "INPUT" ? item.type : item.tagName.toLowerCase());
    const label = item.getAttribute("aria-label") || item.innerText || item.labels?.[0]?.innerText || item.getAttribute("title") || item.name || item.id || "";
    const name = `${title} | ${role} ${label.replace(/\s+/g, " ").trim().slice(0, 70)}`;
    count[name] = (count[name] ?? 0) + 1;
    const key = `${name} #${count[name]}`;
    item.setAttribute("data-walk", key);
    list.push({ key, name, nth: count[name], role, file: item.type === "file" });
  }
  return { layer: title, list };
}

/** Type something fitting into every empty field that is shown. */
async function fill(page) {
  const fields = page.locator('input:visible:not([type="checkbox"]):not([type="radio"]):not([type="file"]):not([role="combobox"]),textarea:visible');
  for (let index = 0, total = await fields.count(); index < total; index += 1) {
    const field = fields.nth(index);
    const about = await field.evaluate((item) => item.readOnly || item.disabled || item.value || item.closest("[inert]") ? null : { type: item.type, mode: item.inputMode, min: item.min, max: item.maxLength, says: `${item.name} ${item.id} ${item.placeholder} ${item.getAttribute("aria-label") ?? ""} ${item.labels?.[0]?.innerText ?? ""}`.toLowerCase() }, { timeout: 1000 }).catch(() => null);
    if (!about) continue;
    // A search box would hide the rows still to be pressed.
    if (about.type === "search" || /search|filter/.test(about.says)) continue;
    const value =
      about.type === "email" || /email/.test(about.says) ? "sample.person@northwind.example"
      : about.type === "url" || /https?:|website|link/.test(about.says) ? "https://www.example.com"
      : about.type === "date" ? "2027-01-15"
      : about.type === "month" ? "2024-05"
      : about.type === "time" ? "10:30"
      : about.type === "datetime-local" ? "2027-01-15T10:30"
      : about.type === "tel" || /phone|mobile/.test(about.says) ? "+91 90000 00000"
      : about.type === "number" || about.mode === "numeric" || about.mode === "decimal" ? String(Math.max(1, Number(about.min) || 5))
      : about.type === "password" ? "Sample-pass-2026!"
      : "Sample words for the walk";
    await field.fill(about.max > 0 ? value.slice(0, about.max) : value, { timeout: 1000 }).catch(() => undefined);
  }
}

const OPENING = "opening the page";
const PDF = Buffer.from("%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF");
const PNG = Buffer.from("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==", "base64");
const ZIP = Buffer.from("UEsFBgAAAAAAAAAAAAAAAAAAAAAAAA==", "base64");
const sample = (accept = "") =>
  /zip/.test(accept) ? { name: "sample.zip", mimeType: "application/zip", buffer: ZIP }
  : /pdf/.test(accept) || !accept ? { name: "sample.pdf", mimeType: "application/pdf", buffer: PDF }
  : { name: "sample.png", mimeType: "image/png", buffer: PNG };

/** One page of many of its kind: /org/jobs/job-backend and /org/jobs/job-x. */
const kindOf = (path) =>
  path.replace(/\?.*/, "").split("/").map((part, index) => (index > 1 && (/\d|^(job|app|cand|link|conv|thread|req)-/.test(part) || /^(employers|apply)$/.test(path.split("/")[index - 1])) ? ":id" : part)).join("/") + (path.includes("?") ? `?${[...new URLSearchParams(path.split("?")[1]).keys()].join("&")}` : "");

const quiet = async (page) => {
  await page.waitForTimeout(40);
  await page.waitForFunction(() => !window.__walk?.pending && !document.querySelector('[aria-busy="true"],.animate-spin') && document.querySelector("main")?.innerText.trim(), null, { timeout: 8000, polling: 60 }).catch(() => undefined);
  await page.waitForTimeout(20);
};

async function walk(browser, person, first) {
  const faults = new Map();
  const visited = new Set();
  let presses = 0;
  let where = "";
  const from = {};
  /** Addresses that appeared only after a press, such as the page of a job just published. */
  const made = new Set();
  let last = "";
  const fault = (kind, text) => {
    const clean = text.replaceAll(BASE, "");
    const key = `${kind}: ${clean}`;
    if (!faults.has(key)) faults.set(key, { kind, text: clean, page: where + (from[where] ? ` (linked from ${from[where]})` : ""), after: last, person: person.id, times: 0 });
    if (!faults.get(key).times && process.env.VERBOSE) console.log(`  ${person.id} [${kind}] ${clean.slice(0, 300)} (${where}, after ${last})`);
    faults.get(key).times += 1;
  };

  const context = await browser.newContext({ viewport: { width: WIDTH, height: 900 }, reducedMotion: "reduce", acceptDownloads: true, permissions: [] });
  await context.addInitScript(record);
  await context.addInitScript(() => {
    const hide = () => document.head?.insertAdjacentHTML("beforeend", "<style>nextjs-portal{display:none!important}</style>");
    document.head ? hide() : addEventListener("DOMContentLoaded", hide);
  });
  const page = await context.newPage();
  context.on("page", (popup) => popup !== page && setTimeout(() => popup.close().catch(() => undefined), 300));
  page.on("dialog", (dialog) => {
    if (dialog.type() === "alert") fault("alert box", dialog.message());
    dialog.accept().catch(() => undefined);
  });
  page.on("pageerror", (error) => fault("page error", error.message));
  page.on("filechooser", (chooser) => void chooser.element().getAttribute("accept").then((accept) => chooser.setFiles(sample(accept ?? ""))).catch(() => undefined));
  context.on("request", (request) => {
    const url = request.url();
    if (!/^(data|blob|about):/.test(url) && new URL(url).host !== new URL(BASE).host) fault("other host", `${request.method()} ${url}`);
  });
  context.on("response", (response) => {
    if (response.status() >= 400) fault("status", `${response.status()} ${response.request().method()} ${new URL(response.url()).pathname}`);
  });

  const collect = async () => {
    const got = await page.evaluate(() => {
      const list = window.__walk?.found.splice(0) ?? [];
      return list;
    }).catch(() => []);
    for (const { kind, text } of got) {
      if (kind === "status" && EXPECTED.some(([method, path, statuses]) => statuses.some((status) => text.startsWith(`${status} ${method} `) && path.test(text.split(" ")[2])))) continue;
      // Each page starts from the untouched data, where what a press made is not there yet.
      if (kind === "status" && made.has(where) && /^40[34] GET /.test(text)) continue;
      fault(kind, text);
    }
    for (const [kind, text] of await page.evaluate(inspect).catch(() => [])) fault(kind, text);
  };
  const shot = async (name) => SHOTS && page.screenshot({ path: join(SHOTS, `${person.id}${name.replace(/[^\w-]+/g, "_").slice(0, 90)}.png`) }).catch(() => undefined);

  /** Open a page on untouched sample data, signed in as this person. */
  const open = async (path) => {
    if (!page.url().startsWith(BASE)) await page.goto(`${BASE}/demo-sim/emails`, { waitUntil: "commit" });
    await page.evaluate((who) => {
      localStorage.clear();
      sessionStorage.clear();
      localStorage.setItem("vivekium-demo-who", JSON.stringify(who));
      localStorage.setItem("pickready-theme", "light");
    }, { portal: person.portal, personaId: person.id });
    await page.goto(`${BASE}${path}`, { waitUntil: "domcontentloaded", timeout: 120_000 });
    await page.waitForSelector("main", { timeout: 60_000 }).catch(() => undefined);
    await quiet(page);
  };

  /** Sit the paper that is open, by the way forward each screen offers. */
  const FORWARD = [/^Submit answer$/, /^Submit the paper$/, /^Start the clock$/, /^Start the assessment/i, /\bagree\b/i, /^Finish and continue$/, /^Save and continue$/, /^Continue to the assessment$/, /^Continue Without Projects$/, /^Continue$/, /^Yes/];
  const sit = async () => {
    const main = () => page.locator("main").innerText({ timeout: 2000 }).catch(() => "");
    let steps = 0;
    let questions = 0;
    let idle = 0;
    while (steps < LIMIT && idle < 40) {
      const text = await main();
      if (/Your paper is handed in/.test(text)) {
        await shot(`${where}_done`);
        if (process.env.VERBOSE) console.log(`  ${person.id} ${where}: ${questions} questions, ${steps} presses`);
        return steps;
      }
      // A choice, or code, before the button that needs it.
      const choices = page.locator('main [role="radio"]:visible,main [role="checkbox"]:visible,main input[type="radio"]:visible,main input[type="checkbox"]:visible');
      const chosen = await choices.evaluateAll((items) => items.some((item) => item.checked || item.getAttribute("aria-checked") === "true")).catch(() => true);
      if ((await choices.count()) && !chosen) await choices.nth(steps % (await choices.count())).click({ timeout: 2000 }).catch(() => undefined);
      const editor = page.locator(".monaco-editor:visible").first();
      if (await editor.count()) {
        await editor.click({ timeout: 2000 }).catch(() => undefined);
        await page.keyboard.type("answer = 1");
      }
      await fill(page);
      let went = false;
      for (const name of FORWARD) {
        const button = page.getByRole("button", { name }).last();
        if (!(await button.isVisible().catch(() => false)) || !(await button.isEnabled().catch(() => false))) continue;
        last = `sitting: ${await button.innerText().catch(() => name.source)}`;
        went = await button.click({ timeout: 4000 }).then(() => true, () => false);
        break;
      }
      if (!went) {
        idle += 1;
        await page.waitForTimeout(300);
        continue;
      }
      idle = 0;
      steps += 1;
      if (/Submit answer/.test(last)) questions += 1;
      await quiet(page);
      await collect();
      const over = await page.evaluate(wide).catch(() => null);
      if (over) fault("sideways scroll", `in the paper at ${WIDTH}px by ${over}`);
    }
    await shot(`${where}_stopped`);
    fault("paper not finished", `after ${questions} answers, at: ${(await main()).replace(/\s+/g, " ").slice(0, 160)}`);
    return steps;
  };

  const queue = [person.home, ...(first ? DOORS[person.portal] : [])];
  /** The names pressed on each address, so `?metric=x` presses only what `?` adds. */
  const known = {};
  const kinds = {};
  const add = async () => {
    const links = await page.evaluate(() => [...document.querySelectorAll("a[href]")].filter((item) => item.checkVisibility() && !item.closest("[data-demo-bar]")).map((item) => item.href)).catch(() => []);
    // The mailbox holds everyone's emails; a link in one is for the person it was sent to.
    const theirs = !where.startsWith("/demo-sim/emails") || (await page.locator("main article").innerText({ timeout: 500 }).catch(() => "")).includes(person.email);
    for (const link of links) {
      const url = new URL(link);
      if (/admin\.vivekium/.test(url.host)) fault("provider side", link);
      if (url.origin !== BASE || /^\/(api|demo)\//.test(url.pathname) || HUB.test(url.pathname) || NOT_THEIRS[person.portal].test(url.pathname) || (!first && !WORKSPACE.test(url.pathname))) continue;
      if (!theirs && /^\/(org|portal)\b/.test(url.pathname)) continue;
      const path = url.pathname + url.search;
      if (!visited.has(path) && !queue.includes(path)) {
        queue.push(path);
        from[path] = where;
        if (last !== OPENING) made.add(path);
      }
    }
  };

  while (queue.length) {
    const path = queue.shift();
    const kind = kindOf(path);
    const press = (kinds[kind] ?? 0) < (path.includes("?") ? 1 : PER_KIND);
    // The same page under another address filter is opened once for each workspace.
    if (visited.has(path) || (!press && path.includes("?") && !first) || (PAGES && path !== person.home && !path.startsWith(PAGES))) continue;
    kinds[kind] = (kinds[kind] ?? 0) + 1;
    visited.add(path);
    where = path;
    last = OPENING;
    await open(path);
    await collect();
    await add();
    await shot(path);
    for (const width of [1800 - WIDTH, WIDTH]) {
      await page.setViewportSize({ width, height: 900 });
      if (width === 360 && path === person.home) {
        last = "Open menu at 360px";
        await page.getByRole("button", { name: "Open menu" }).click({ timeout: 5000 }).catch((error) => fault("mobile menu", error.message.split("\n")[0]));
        await quiet(page);
        await collect();
        await shot("_menu_360");
        await page.keyboard.press("Escape");
      }
      await page.waitForTimeout(120);
      const over = await page.evaluate(wide).catch(() => null);
      if (over) fault("sideways scroll", `at ${width}px by ${over}`);
      if (width !== WIDTH) await collect();
      if (width === 360) await shot(`${path}_360`);
    }
    if (!press) continue;

    const at = page.url();
    const pressed = new Set();
    const names = {};
    const filled = new Set();
    let steps = 0;
    const base = path.replace(/\?.*/, "");
    const before = path.includes("?") ? new Set(known[base]) : new Set();
    known[base] ??= new Set();
    const forgiven = new Set();
    const kept = new Set();
    /** When the last press led to another page: note that page and return to this one. */
    const back = async () => {
      if (page.url().split("#")[0] === at.split("#")[0]) return false;
      const went = page.url().replace(BASE, "");
      if (went.startsWith("/") && !HUB.test(went) && !NOT_THEIRS[person.portal].test(went)) {
        queue.push(went);
        from[went] ??= `${path}, ${last}`;
      }
      await open(path);
      filled.clear();
      return true;
    };
    while (steps < LIMIT) {
      const { layer, list } = await page.evaluate(controls).catch(() => ({ layer: "", list: [] }));
      if (!filled.has(layer) && !layer.startsWith("menu") && !layer.startsWith("listbox")) {
        filled.add(layer);
        await fill(page);
      }
      const next = list.find((item) => !pressed.has(item.key) && !before.has(item.name) && (names[item.name] ?? 0) < (item.role === "option" ? 1 : PER_NAME) && !/\b(Sign out|Log out)\b/i.test(item.name)
        // One choice from each list of options is enough; the rest differ only in the value.
        && !(item.role === "option" && names[`option of ${last}`]));
      if (!next) {
        if (!layer) break;
        await page.keyboard.press("Escape");
        let after = layer;
        for (let tries = 0; after === layer && tries < 15; tries += 1) {
          await page.waitForTimeout(120);
          after = (await page.evaluate(controls).catch(() => ({ layer: "" }))).layer;
        }
        if (after === layer) {
          // Escape does not close it (a full-screen player), or the address itself opens it.
          if (kept.has(layer)) break;
          kept.add(layer);
          await open(path);
        }
        continue;
      }
      steps += 1;
      presses += 1;
      pressed.add(next.key);
      names[next.name] = (names[next.name] ?? 0) + 1;
      known[base].add(next.name);
      if (next.role === "option") names[`option of ${last}`] = 1;
      else last = next.key;
      const target = page.locator(`[data-walk="${next.key.replace(/["\\]/g, "\\$&")}"]`).first();
      if (next.file) await target.setInputFiles(sample((await target.getAttribute("accept").catch(() => "")) ?? ""), { timeout: 1500 }).catch(() => undefined);
      else
        await target.click({ timeout: 2500 }).catch(async (error) => {
          // Gone or changed since the list was made is fine; covered by something else is not.
          const cover = /(<[^>]+>).*intercepts pointer events/.exec(error.message)?.[1];
          if (cover && !forgiven.has(next.key) && ((await back()) || (await page.evaluate(controls)).layer !== layer)) {
            // The press before this one was slow to open its dialog or page.
            forgiven.add(next.key);
            pressed.delete(next.key);
            names[next.name] -= 1;
            return;
          }
          // A notice covers what is under it until it goes.
          if (cover && (await target.click({ timeout: 8000 }).then(() => false, () => target.isVisible().catch(() => false)))) fault("cannot be pressed", `${next.name} is under ${cover.slice(0, 160)}`);
          else if (process.env.VERBOSE) console.log(`  ${person.id} not pressed: ${next.key} on ${path}: ${error.message.split("\n").at(-1).slice(0, 120)}`);
        });
      await quiet(page);
      await collect();
      await add();
      await back();
    }
    if (process.env.VERBOSE) console.log(`  ${person.id} ${path}: ${steps} presses, ${Math.round((Date.now() - started) / 1000)}s`);
    if (steps >= LIMIT) fault("stuck", `more than ${LIMIT} presses`);
  }

  for (const path of [...visited].filter((item) => item.startsWith("/portal/assessments/"))) {
    where = `${path} (sitting)`;
    await open(path);
    presses += await sit();
  }

  // The navigation once more, by clicking, so no page depends on a fresh load.
  where = "navigation";
  await open(person.home);
  const menu = async () => {
    if (WIDTH < 1024) await page.getByRole("button", { name: "Open menu" }).click({ timeout: 5000 }).catch((error) => fault("mobile menu", error.message.split("\n")[0]));
  };
  await menu();
  const rail = await page.locator("aside nav a[href], nav[aria-label] a[href]").evaluateAll((items) => [...new Set(items.filter((item) => item.checkVisibility()).map((item) => item.getAttribute("href")))]);
  for (const href of rail) {
    last = `click ${href}`;
    await page.locator(`nav a[href="${href}"]:visible`).first().click({ timeout: 5000 }).catch((error) => fault("navigation", `${href}: ${error.message.split("\n")[0]}`));
    await page.waitForURL((url) => url.pathname === href.replace(/\?.*/, ""), { timeout: 60_000 }).catch(() => fault("navigation", `${href} was not opened`));
    await quiet(page);
    await collect();
    await menu();
  }
  last = "Sign out";
  await page.getByRole("button", { name: "Sign out" }).first().click({ timeout: 5000 }).catch((error) => fault("sign out", error.message.split("\n")[0]));
  await page.waitForURL(`${BASE}/`, { timeout: 15_000 }).catch(() => fault("sign out", `ended at ${page.url()}`));
  await context.close();
  return { person: person.id, pages: visited.size, presses, faults: [...faults.values()] };
}

if (SHOTS) mkdirSync(SHOTS, { recursive: true });
const launch = () => chromium.launch({ channel: process.env.PW_CHANNEL || undefined, args: ["--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream"] });

// Everyone the hub offers, read from the demo's own data, and where they land.
const first = await launch();
const hub = await first.newPage();
await hub.goto(BASE, { waitUntil: "domcontentloaded", timeout: 120_000 });
await hub.waitForSelector("section button", { timeout: 60_000 });
const everyone = await hub.evaluate(() => [...document.querySelectorAll("section[aria-labelledby] li button")].length);
const people = [];
for (let index = 0; index < everyone; index += 1) {
  await hub.goto(BASE, { waitUntil: "domcontentloaded" });
  await hub.locator("section[aria-labelledby] li button").nth(index).click();
  await hub.waitForURL(/\/(org|portal)/, { timeout: 60_000, waitUntil: "commit" });
  const { portal, personaId, email } = await hub.evaluate(() => {
    const who = JSON.parse(localStorage.getItem("vivekium-demo-who"));
    const { personas } = JSON.parse(localStorage.getItem(Object.keys(localStorage).find((key) => /^vivekium-demo-v\d/.test(key))));
    return { ...who, email: personas.find((item) => item.id === who.personaId).email };
  });
  people.push({ id: personaId, email, portal, home: new URL(hub.url()).pathname });
}
await first.close();

const todo = people.filter((person) => !ONLY || ONLY.includes(person.id));
const results = [];
const started = Date.now();
await Promise.all(
  Array.from({ length: Math.min(BROWSERS, todo.length) }, async () => {
    const browser = await launch();
    for (let person = todo.shift(); person; person = todo.shift()) {
      const result = await walk(browser, person, person.id === people.find((item) => item.portal === person.portal).id).catch((error) => ({ person: person.id, pages: 0, presses: 0, faults: [{ kind: "walk stopped", text: error.stack, page: "", after: "", person: person.id, times: 1 }] }));
      results.push(result);
      console.log(`${result.faults.length ? "FAIL" : "PASS"} ${result.person}: ${result.pages} pages, ${result.presses} presses, ${result.faults.length} faults, ${Math.round((Date.now() - started) / 1000)}s`);
    }
    await browser.close();
  }),
);

// One line per fault, with everyone who met it.
const merged = new Map();
for (const fault of results.flatMap((result) => result.faults)) {
  const key = `${fault.kind}: ${fault.text}`;
  if (!merged.has(key)) merged.set(key, { ...fault, people: new Set() });
  merged.get(key).people.add(fault.person);
}
for (const { kind, text, page, after, people: who } of merged.values()) {
  console.log(`\n[${kind}] ${text}\n    on ${page}, after ${after}\n    ${[...who].join(", ")}`);
}
if (SHOTS) writeFileSync(join(SHOTS, "walk.json"), JSON.stringify(results, null, 1));
const total = (name) => results.reduce((sum, result) => sum + result[name], 0);
console.log(`\n${results.length} people, ${total("pages")} pages, ${total("presses")} presses, ${merged.size} faults`);
process.exit(merged.size ? 1 : 0);
