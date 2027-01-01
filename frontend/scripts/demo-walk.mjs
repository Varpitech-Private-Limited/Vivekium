#!/usr/bin/env node
/**
 * Walks the whole demo in a real browser, as every demo person.
 *
 * For each person it follows every link it finds to every page of this site,
 * and on each page fills the forms and presses every button, tab, menu,
 * disclosure, select, option and dialog control. Each page starts from the
 * untouched sample data, so one press never spoils the next page, and is opened
 * again until a fresh page offers nothing that was not pressed. A page that only
 * a press leads to, such as the job it created, starts from what the demo held then. Then it goes
 * through the navigation once more by clicking, and signs out.
 *
 * Two whole AI interviews are taken as well (`INTERVIEWS`), an Entry Level one
 * and a CXO one, each asking every need of the job once: the hiring team sends the
 * invitation, the candidate opens the email, scrolls the terms to the end and
 * ticks them, answers Join and Stay, passes the system check and goes
 * fullscreen, answers every question in the chat (the first one too short, so
 * that it earns its one follow-up), and the hiring team reads the report, a
 * grade word for each question, and downloads its PDF. The demo offers no
 * microphone, so the walk checks that none is shown; Chrome's fake audio
 * device (the flags at `launch`) serves the product's own run, where the mic
 * is turned on and off. And a candidate adds projects (`projects`): a public GitHub
 * link and a ZIP that are read, a link GitHub does not show, a GitHub that does
 * not answer, and an assessment that waits for the reading. GitHub's two
 * addresses are answered here, in the browser, so the walk never asks GitHub.
 *
 * It fails on:
 *   - a console error or warning, or an unhandled error or rejection;
 *   - a 4xx or 5xx answer, from the server or from the demo backend;
 *   - a request to any other host; the two of GitHub are allowed only once a
 *     visitor has added a project link, and only without a cookie or a referrer;
 *   - an error screen, or a page with an empty main area;
 *   - "not simulated", "in the demo", "sample result" and the like outside the
 *     demo's own foot bar; "undefined", "NaN", an em dash;
 *   - a control that is shown and cannot be pressed;
 *   - a word about the provider side of the product or the staff host;
 *   - a number shown as a candidate's score or percentage;
 *   - an interview that does not ask every need once and end there, a counter
 *     that changes its total or goes back, a short answer with no follow-up, a
 *     report whose conversation is not every answer sent, or a microphone shown in the demo;
 *   - a page that scrolls sideways at 1440 or 360 px.
 *
 * Usage: start `next dev -p <port>`, then
 *   node scripts/demo-walk.mjs [baseUrl] [screenshot folder]
 * PW_CHANNEL=chrome uses the installed Chrome instead of Playwright's own.
 * PEOPLE=p-owner,cand-john walks only those people, PEOPLE=interviews only the
 * two interviews, PEOPLE=projects only the project steps. PAGES=/org/jobs walks only pages that start so.
 * BROWSERS=2 runs fewer side by side (3 is the most), PARTS=2 sets the parts of a person.
 * WIDTH=360 presses the controls on a phone's width; both widths are always looked at.
 * SHARD=2/6 does the second of six parts, which together are the whole walk: the
 * pages of a person who has many are shared out between the parts.
 */
import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { chromium } from "playwright";

const BASE = (process.argv[2] ?? "http://demo.localhost:3917").replace(/\/$/, "");
const SHOTS = process.argv[3];
const ONLY = process.env.PEOPLE?.split(",");
const PAGES = process.env.PAGES;
const BROWSERS = Math.min(3, Number(process.env.BROWSERS ?? 3));
const SCREEN = Number(process.env.WIDTH ?? 1440);
const [SHARD, SHARDS] = (process.env.SHARD ?? "1/1").split("/").map(Number);
/** Presses on one page before the walk says it is stuck. */
const LIMIT = 3000;
/** From this many controls on, a page is shared out by control and not by address. */
const SHARED = 40;
/** How many parts the pages of a company person are shared out into: more for those who reach every job. */
const REACH = { "p-owner": 8, "p-hr": 8, "p-admin": 8, "p-chro": 8 };
const partsOf = (person) => (person.portal !== "company" ? 1 : Number(process.env.PARTS ?? (SHARDS > 1 ? (REACH[person.id] ?? 2) : 1)));

/**
 * The interviews taken from the invitation to the PDF: Entry Level and CXO, each
 * ending once every need of the job is covered (there is no fixed number of
 * questions: build document section 4). Each candidate applies first, the job's
 * level is set, and the job is matched.
 */
const INTERVIEWS = [
  { id: "interview-entry", job: "job-accounts-assistant", level: "Entry Level", title: "Accounts Assistant", candidate: "cand-isha", team: "p-owner" },
  { id: "interview-cxo", job: "job-backend", level: "CXO", title: "Senior Backend Engineer", candidate: "cand-devika", team: "p-owner" },
];
/** Vivekium AI's fixed follow-up (`lib/demo-sim/interview.ts` SAYS.follow_up). */
const FOLLOW_UP = "Could you explain that in more detail, with an example from your own work?";
const SHORT_ANSWER = "I am not sure about that.";
const FULL_ANSWER =
  "When I led this work we decided to rebuild the process so that customers got their results faster. I set up testing, planned the release with the team, fixed the issues we found and measured the results each week, because the business needed proof that it worked.";

/** The visitor's repository as GitHub would give it: at one commit, with two files. */
const GITHUB = /^https:\/\/(api\.github|raw\.githubusercontent)\.com\//;
const COMMIT = "4f1c2d3e4a5b6c7d8e9f0a1b2c3d4e5f60718293";
const FILES = {
  "README.md": "# Shop\n\nA small shop that takes orders and sends invoices.\n",
  "src/orders.py": "from fastapi import APIRouter\n\nrouter = APIRouter()\n\n\n@router.post('/orders')\ndef create_order(order: dict):\n    return order\n",
};
const repository = (url) => {
  const { host, pathname } = new URL(url);
  if (host.startsWith("raw.")) return FILES[pathname.split(`/${COMMIT}/`)[1]];
  if (/\/commits$/.test(pathname)) return JSON.stringify([{ sha: COMMIT, commit: { author: { name: "Sample Author", email: "author@example.com" } } }]);
  if (/\/git\/trees\//.test(pathname)) return JSON.stringify({ truncated: false, tree: Object.entries(FILES).map(([path, text]) => ({ path, mode: "100644", type: "blob", size: text.length })) });
  return JSON.stringify({ fork: false });
};

/** Pages with no link to them from inside: an email or another person sends them. */
const DOORS = {
  candidate: ["/employers", "/register", "/demo-sim/emails"],
  company: ["/demo-sim/emails", "/company/register", "/join"],
};

/** The other workspace, which this person's session does not open, and the ways back to the hub. */
const NOT_THEIRS = { candidate: /^\/(org|company)\b/, company: /^\/(portal|register)\b/ };
const HUB = /^\/(|demo|login|company\/login|portal\/login)(\?|$)/;
/** What depends on who is signed in. The rest (the public site, the mailbox, the pages an
 *  email opens) is the same for everyone: the first person of each workspace walks it. */
const WORKSPACE = /^\/(org|portal|apply)\b/;

/** Why an invitation may not start (`job_posting.py`): the page that says one is the product's answer, not an error. */
const START_REFUSED = [
  "This job has closed, so this interview can no longer be started.",
  "This job is on hold, so this assessment cannot be started now.",
  "The 30 days for this job are over, so this assessment can no longer be started.",
];
const refusedStart = (text) => START_REFUSED.some((sentence) => text.includes(sentence));

/**
 * Answers the product gives too, so not faults: `[method, path, statuses, why]`,
 * and the sentence it must hold where another answer there would be a fault.
 */
const EXPECTED = [
  ["GET", /^\/portal\/me\/photo$/, [404], "a candidate with no photo; the page shows initials"],
  ["GET", /^\/candidates\/[^/]+\/photo$/, [404], "the same, on the hiring team's side"],
  ["GET", /^\/jobs\/[^/]+\/candidates$/, [403], "the candidate table, for a role on the job that may not read profiles; the page says so"],
  ["GET", /^\/companies\/me\/staff$/, [403], "suggestions for the hiring team; a role that may not list the team types the names"],
  ["GET", /^\/dashboard\/jobs\/[^/]+\/candidates\/[^/]+\/profile$/, [404], "Candidate evidence before the assessment is complete; the panel says so"],
  ["GET", /^\/(api\/v2\/(vhint|assessments\/transcripts)\/links\/|dashboard\/jobs\/[^/]+\/candidates\/[^/]+\/profile$)/, [403], "the report of a candidate who withdrew the consent to share it; the page says so", "there is no current consent to share it with the hiring team for this job"],
  ["POST", /^\/(pipeline\/applications\/[^/]+\/change-status|intelligence\/applications\/[^/]+\/offer)$/, [403], "a stage held for an integrity finding, with a report that is shared", "Pending integrity review, HR Manager only"],
  ["POST", /^\/(pipeline\/applications\/[^/]+\/change-status|intelligence\/applications\/[^/]+\/offer)$/, [403], "the same, without the consent to share", "An HR Manager must record a decision before this stage can change."],
  ["PUT", /^\/leadership\/on-behalf$/, [409], "saving a leader's sections with nothing written"],
  ["POST", /\/manager-decision$/, [422], "a decision against the recommendation, sent without its reason"],
  ["POST", /\/settings\/lock$/, [409], "locking the V-HINT settings before the questions are answered; the sentence names them"],
  ["GET", /^\/jobs\/public\/[^/]+$/, [404], "a posting that has ended; the page says so"],
  ["GET", /^\/portal\/jobs\/[^/]+$/, [403], "the same page asks the candidate's own route next, which a company person may not read"],
  ["GET", /^\/companies\/invites\//, [410], "an invitation that was already used; the page says so"],
  ["GET", /^\/bgv\/form\//, [409], "an employment form that was already sent back"],
  ["POST", /^\/api\/v2\/assessments\/jobs\/[^/]+\/skills(\/bulk)?$/, [409], "adding a skill that is already in another list; the walk types the same words everywhere", "is already an entry under"],
  ["POST", /\/skills\/save$/, [409], "saving the skills of a job that has no must-have skill"],
  ["POST", /^\/(auth\/password-(change|reset)|company-onboarding\/code)\//, [400, 429], "a security code that is wrong, or asked for twice within a minute"],
  ["POST", /^\/jobs\/generate-jd$/, [402], "a company whose credits are used up; the page shows this sentence", "Your credits are used up, so new jobs cannot be created."],
  ["POST", /^\/auth\/firebase\/session$/, [403], "joining by signing in, with an address that has no account yet"],
  ["POST", /^\/auth\/(firebase|demo)\/session$/, [409], "a second new candidate; the walk types the same number everywhere, and one number holds one account", "You already have a Vivekium account."],
  ...START_REFUSED.map((sentence) => ["GET", /^\/api\/v2\/assessments\/conversations\/links\/[^/]+\/consent$/, [409], "an invitation on a job that is closed, held or past its 30 days; the page says why it cannot start", sentence]),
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
    // A page is quiet while a project is still read behind it.
    const counts = url.origin === location.origin ? 1 : 0;
    seen.pending += counts;
    try {
      const response = await current(input, init);
      if (response.status >= 400) {
        const detail = await response.clone().text().catch(() => "");
        say("status", `${response.status} ${method} ${url.pathname.replace(/^\/api\/v1/, "")} ${detail.slice(0, 200)}`);
      }
      return response;
    } finally {
      seen.pending -= counts;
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
  // The foot bar, and the demo's own mailbox around the emails, are where the demo may speak about itself.
  const own = document.querySelector("[data-demo-bar]")?.innerText;
  const mailbox = location.pathname.startsWith("/demo-sim/");
  const shown = [own ? document.body.innerText.replace(own, "") : document.body.innerText, ...[...document.querySelectorAll("[aria-label],[title],[placeholder]")].filter((item) => item.checkVisibility()).flatMap((item) => ["aria-label", "title", "placeholder"].map((name) => item.getAttribute(name) ?? ""))].join("\n");
  const near = (match) => match.input.slice(Math.max(0, match.index - 50), match.index + 60).replace(/\s+/g, " ");
  const rules = {
    "unbuilt words": /not simulated|not (part of|available in) (the|this) demo|\b(in|on) (the|this) demo\b|\b(the|this) demo (does|do|is|has|can|will|keeps|shows|drafts|reads|goes)\b|\bsample (result|answer|report|data|resume)s?\b|\bsimulat(ed|ion)\b|\bany six digits\b/gi,
    "raw value": /\bundefined\b|\bNaN\b|\[object |Invalid Date/g,
    "em dash": /\u2014/g,
    "provider side": /admin\.vivekium|\bprovider (portal|console|side|workspace)\b|\bsuper admin portal\b|\bBD\b|business development/gi,
    "candidate number": /\b(score|scored|(?<!databank )match|fit|confidence|rating|percentile|marks?)\b[^\n.]{0,25}?\b\d{1,3}(\.\d+)?\s?(%|\/\s?\d+|out of \d+)|\b\d{1,3}(\.\d+)?\s?%[^\n.]{0,15}\b(match|fit|confidence|score)\b/gi,
  };
  // An Insights article quotes research word for word ("a simulated AI"); it is not the demo speaking about itself.
  const article = document.querySelector(".ins-prose")?.innerText;
  const unbuilt = mailbox ? (document.querySelector("main article")?.innerText ?? "") : article ? shown.replace(article, "") : shown;
  for (const [kind, rule] of Object.entries(rules)) for (const match of (kind === "unbuilt words" ? unbuilt : shown).matchAll(rule)) found.push([kind, near(match)]);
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
    // A count or a time in a label changes with every press; its place on the page does not.
    const name = `${title} | ${role} ${label.replace(/\s+/g, " ").trim().replace(/\d+/g, "0").slice(0, 70)}`;
    count[name] = (count[name] ?? 0) + 1;
    const key = `${name} #${count[name]}`;
    item.setAttribute("data-walk", key);
    list.push({ key, name, nth: count[name], role, file: item.type === "file" });
  }
  const codes = [...root.querySelectorAll('input[autocomplete="one-time-code"]')].some((item) => item.checkVisibility() && !item.disabled && !item.value);
  const fields = [...new Set([...root.querySelectorAll('input:not([type="checkbox"]):not([type="radio"]):not([type="file"]),textarea,select')].filter((item) => item.checkVisibility()).map((item) => (item.name || item.id || item.placeholder).replace(/\d+/g, "0")))].sort().join();
  return { layer: title, list, codes, fields };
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
      /config-outcome_window-days/.test(about.says) ? "30, 90"
      : /config-priority_values-names/.test(about.says) ? "High, Medium, Low"
      : /public github link/.test(about.says) ? "https://github.com/sample-visitor/shop"
      : about.type === "email" || /email/.test(about.says) ? "sample.person@northwind.example"
      : about.type === "url" || /https?:|website|link/.test(about.says) ? "https://www.example.com"
      : about.type === "date" ? "2027-01-15"
      : about.type === "month" ? "2024-05"
      : about.type === "time" ? "10:30"
      : about.type === "datetime-local" ? "2027-01-15T10:30"
      : about.type === "tel" || /phone|mobile/.test(about.says) ? "+91 98765 43210"
      : about.type === "number" || about.mode === "numeric" || about.mode === "decimal" ? String(Math.max(1, Number(about.min) || 5))
      : about.type === "password" ? "Sample-pass-2026!"
      : "Sample words for the walk";
    await field.fill(about.max > 0 ? value.slice(0, about.max) : value, { timeout: 1000 }).catch(() => undefined);
  }
  const lists = page.locator("select:visible");
  for (let index = 0, total = await lists.count(); index < total; index += 1) {
    const list = lists.nth(index);
    if (await list.evaluate((item) => !item.disabled && !item.value && item.options.length > 1, null, { timeout: 1000 }).catch(() => false)) await list.selectOption({ index: 1 }, { timeout: 1000 }).catch(() => undefined);
  }
}

const OPENING = "opening the page";
const PDF = Buffer.from("%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF");
const PNG = Buffer.from("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==", "base64");
/** A README.md and an orders.py. */
const ZIP = Buffer.from("UEsDBBQAAAAIAAAAIVz6bgRFKgAAACgAAAAJAAAAUkVBRE1FLm1kU1YIzsgv4OJyVCjOTczJUSjOyC9QKMlILFEoScxOLVbIL0pJLSrW4wIAUEsDBBQAAAAIAAAAIVyTowOdJQAAACgAAAAJAAAAb3JkZXJzLnB5S0lNUyjJL0nM0cjJzEst1rTiUlBQUChKLSktylMoLs2FCnMBAFBLAQIUABQAAAAIAAAAIVz6bgRFKgAAACgAAAAJAAAAAAAAAAAAAACAAQAAAABSRUFETUUubWRQSwECFAAUAAAACAAAACFck6MDnSUAAAAoAAAACQAAAAAAAAAAAAAAgAFRAAAAb3JkZXJzLnB5UEsFBgAAAAACAAIAbgAAAJ0AAAAAAA==", "base64");
const sample = (accept = "") =>
  /zip/.test(accept) ? { name: "sample.zip", mimeType: "application/zip", buffer: ZIP }
  : /pdf/.test(accept) || !accept ? { name: "sample.pdf", mimeType: "application/pdf", buffer: PDF }
  : { name: "sample.png", mimeType: "image/png", buffer: PNG };

/** Which of `parts` presses something. */
const partOf = (name, parts) => [...name].reduce((sum, letter) => (sum * 31 + letter.charCodeAt(0)) % 9973, 7) % parts;

/** Wait until nothing loads any more; false when something still did after `timeout`. */
const quiet = async (page, timeout = 8000) => {
  await page.waitForTimeout(40);
  const settled = await page.waitForFunction(() => !window.__walk?.pending && !document.querySelector('[aria-busy="true"],.animate-spin') && document.querySelector("main")?.innerText.trim(), null, { timeout, polling: 60 }).then(() => true, () => false);
  await page.waitForTimeout(20);
  return settled;
};

async function walk(browser, { person, part = 0, parts = 1, interview, team, projects, width: WIDTH = SCREEN }, first) {
  const faults = new Map();
  const visited = new Set();
  let presses = 0;
  let looked = 0;
  let where = "";
  const from = {};
  /** What the demo held when a press first led to an address, such as the page of a job just created. */
  const made = new Map();
  let last = "";
  const fault = (kind, text) => {
    const clean = text.replaceAll(BASE, "");
    const key = `${kind}: ${clean}`;
    if (!faults.has(key)) faults.set(key, { kind, text: clean, page: where + (from[where] ? ` (linked from ${from[where]})` : ""), after: last, person: person.id, times: 0 });
    if (!faults.get(key).times && process.env.VERBOSE) console.log(`  ${person.id} [${kind}] ${clean.slice(0, 300)} (${where}, after ${last})`);
    faults.get(key).times += 1;
  };

  const context = await browser.newContext({ viewport: { width: WIDTH, height: 900 }, reducedMotion: "reduce", acceptDownloads: true, permissions: [], userAgent: DESKTOP_CHROME });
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
  /** How GitHub answers now: "nobody asked", "yes", "missing" or "down"; `held` keeps it waiting. */
  const github = { says: "nobody asked", held: Promise.resolve() };
  await context.route(GITHUB, async (route) => {
    const { says, held } = github;
    const sent = await route.request().allHeaders();
    if (sent.cookie || sent.referer) fault("other host", `GitHub was sent ${sent.cookie ? "a cookie" : sent.referer}`);
    await held;
    const status = { yes: 200, missing: 404, down: 503 }[says] ?? 503;
    await route.fulfill({ status, headers: { "access-control-allow-origin": "*" }, body: status === 200 ? repository(route.request().url()) : "{}" }).catch(() => undefined);
  });
  context.on("request", (request) => {
    const url = request.url();
    if (GITHUB.test(url) && github.says !== "nobody asked") return;
    if (!/^(data|blob|about):/.test(url) && new URL(url).host !== new URL(BASE).host) fault("other host", `${request.method()} ${url}`);
  });
  context.on("response", (response) => {
    if (response.status() >= 400 && !GITHUB.test(response.url())) fault("status", `${response.status()} ${response.request().method()} ${new URL(response.url()).pathname}`);
  });

  const collect = async () => {
    const got = await page.evaluate(() => {
      const list = window.__walk?.found.splice(0) ?? [];
      return list;
    }).catch(() => []);
    for (const { kind, text } of got) {
      if (kind === "status" && EXPECTED.some(([method, path, statuses, , sentence = ""]) => text.includes(sentence) && statuses.some((status) => text.startsWith(`${status} ${method} `) && path.test(text.split(" ")[2])))) continue;
      // GitHub's own refusals, which the project steps ask for.
      if (kind === "status" && projects && / GET \/repos\//.test(text)) continue;
      fault(kind, text);
    }
    for (const [kind, text] of await page.evaluate(inspect).catch(() => [])) {
      if (kind === "error screen" && refusedStart(await page.locator("main").innerText({ timeout: 2000 }).catch(() => ""))) continue;
      fault(kind, text);
    }
  };
  const shot = async (name) => SHOTS && page.screenshot({ path: join(SHOTS, `${interview?.id ?? projects ?? person.id}${name.replace(/[^\w-]+/g, "_").slice(0, 90)}.png`) }).catch(() => undefined);

  /** Sign in as somebody without touching what the demo holds so far. */
  const become = (who) => page.evaluate((next) => localStorage.setItem("vivekium-demo-who", JSON.stringify(next)), { portal: who.portal, personaId: who.id });
  const load = async (path) => {
    await page.goto(`${BASE}${path}`, { waitUntil: "domcontentloaded", timeout: 120_000 });
    await page.waitForSelector("main", { timeout: 60_000 }).catch(() => undefined);
    // A page that still loads has nothing to press, and would pass without a press.
    if (!(await quiet(page, 60_000))) fault("still loading", `${path} after a minute`);
  };
  /** Remember what the demo holds, for the addresses that only this press led to. */
  const keep = async (paths) => {
    if (!paths.length) return;
    const held = await page.evaluate(() => ({ ...localStorage }));
    for (const path of paths) made.set(path, held);
  };
  /** Open a page on untouched sample data, or on what the press that led to it left, signed in as this person. */
  const open = async (path) => {
    if (!projects && !made.has(path)) github.says = "nobody asked";
    if (!page.url().startsWith(BASE)) await page.goto(`${BASE}/demo-sim/emails`, { waitUntil: "commit" });
    await page.evaluate(({ who, held }) => {
      localStorage.clear();
      sessionStorage.clear();
      Object.entries(held).forEach(([key, value]) => localStorage.setItem(key, value));
      localStorage.setItem("vivekium-demo-who", JSON.stringify(who));
      localStorage.setItem("pickready-theme", "light");
    }, { who: { portal: person.portal, personaId: person.id }, held: made.get(path) ?? {} });
    await load(path);
  };

  /** Close what the page opened by itself, such as the notice that the reports are used up. */
  const dismiss = async () => {
    if (await page.locator('[role="dialog"]:visible,[role="alertdialog"]:visible').count()) {
      await page.keyboard.press("Escape");
      await page.waitForTimeout(150);
    }
  };
  /** The ways forward on the screens before the interview: the terms, Join and Stay, the system check, fullscreen. */
  const FORWARD = [/^Start the interview/i, /^Start the assessment/i, /fullscreen/i, /^Agree\b/i, /\bagree\b/i, /^Finish and continue$/, /^Save and continue$/, /^Continue to the (assessment|interview)$/i, /^Continue Without Projects$/, /^Continue$/, /^Yes/];
  /** The terms unlock their box once read to the end: scroll every scrolling box of the page to its end. */
  const readToEnd = () =>
    page
      .evaluate(() => {
        for (const box of document.querySelectorAll("main *")) {
          if (!/(auto|scroll)/.test(getComputedStyle(box).overflowY) || box.scrollHeight <= box.clientHeight + 2) continue;
          box.scrollTop = box.scrollHeight;
          box.dispatchEvent(new Event("scroll"));
        }
      })
      .catch(() => undefined);
  /** A choice or words, before the button that needs them. */
  const answer = async (turn) => {
    await readToEnd();
    const choices = page.locator('main [role="radio"]:visible,main [role="checkbox"]:visible,main input[type="radio"]:visible,main input[type="checkbox"]:visible');
    const chosen = await choices.evaluateAll((items) => items.some((item) => item.checked || item.getAttribute("aria-checked") === "true")).catch(() => true);
    if ((await choices.count()) && !chosen) await choices.nth(turn % (await choices.count())).click({ timeout: 2000 }).catch(() => undefined);
    await fill(page);
  };
  /** Press on, by the same ways forward, until the screen says something. */
  const sitUntil = async (words) => {
    const end = Date.now() + 120_000;
    while (Date.now() < end) {
      const text = await page.locator("main").innerText({ timeout: 2000 }).catch(() => "");
      if (words.test(text)) return collect();
      await answer(0);
      for (const name of FORWARD) {
        const button = page.getByRole("button", { name }).last();
        if (!(await button.isVisible().catch(() => false)) || !(await button.isEnabled().catch(() => false))) continue;
        await press(button, await button.innerText());
        break;
      }
      await page.waitForTimeout(300);
    }
    fault("project", `the assessment did not say ${words.source} but "${(await page.locator("main").innerText()).replace(/\s+/g, " ").slice(0, 200)}"`);
  };
  /** Sit the interview that is open: the screens before it, then every question in the
   *  chat. There is no fixed number of questions: the page counts the needs covered (one
   *  line for the Must-haves, one for the rest), and the interview ends when every need is covered. */
  let answersSent = 0;
  const converse = async () => {
    const main = () => page.locator("main").innerText({ timeout: 2000 }).catch(() => "");
    let expected = null;
    let steps = 0;
    let sent = 0;
    let covered = 0;
    let followed = false;
    let idle = 0;
    const end = Date.now() + 20 * 60_000;
    while (Date.now() < end && idle < 200) {
      const text = await main();
      const at = /Must-have needs: (\d+) of (\d+) covered(?:\.?\s+Other needs: (\d+) of (\d+) covered)?/.exec(text);
      if (at) {
        const needs = Number(at[2]) + Number(at[4] ?? 0);
        expected ??= needs;
        const now = Number(at[1]) + Number(at[3] ?? 0);
        if (needs !== expected) fault("interview not whole", `"${at[0]}" in an interview of ${expected} needs`);
        if (now < covered) fault("interview not whole", `"${at[0]}" after ${covered} were covered`);
        covered = Math.max(covered, now);
      }
      if (/your interview is complete/i.test(text)) {
        await shot(`${interview ? "" : where}_done`);
        // The counter shows the needs covered before the question on screen, so the last question is need covered + 1.
        if (covered + 1 < expected) fault("interview not whole", `ended at need ${covered + 1} of ${expected}`);
        // Every need once, and the short first answer once more: its follow-up. Full answers leave nothing to ask again.
        if (sent !== expected + 1) fault("interview not whole", `${sent} answers sent for ${expected} needs and one follow-up`);
        if (!followed) fault("interview not whole", "the short first answer earned no follow-up");
        if (process.env.VERBOSE) console.log(`  ${person.id} ${where}: ${sent} answers, ${steps} presses`);
        answersSent = sent;
        return steps;
      }
      if (/A project needs your attention/.test(text)) {
        await press(page.getByRole("button", { name: /^Remove / }).first(), "Remove the project that could not be read");
        await press(page.getByRole("alertdialog").getByRole("button", { name: "Remove" }), "Remove, confirmed");
        idle += 1;
        continue;
      }
      const box = page.locator("main textarea:visible").first();
      const send = page.getByRole("button", { name: /^Send\b/ }).last();
      if (at && (await box.isEditable().catch(() => false))) {
        if (await page.getByRole("button", { name: /\b(mic|microphone)\b/i }).first().isVisible().catch(() => false)) fault("microphone", "the demo offers no voice, and a mic button is shown");
        const short = sent === 0;
        await box.fill(short ? SHORT_ANSWER : FULL_ANSWER);
        if (await send.isEnabled().catch(() => false)) {
          await press(send, short ? "Send, a short answer" : "Send");
          sent += 1;
          steps += 1;
          idle = 0;
          if (short) followed = await page.getByText(FOLLOW_UP).first().waitFor({ timeout: 10_000 }).then(() => true, () => false);
          const over = await page.evaluate(wide).catch(() => null);
          if (over) fault("sideways scroll", `in the interview at ${WIDTH}px by ${over}`);
          continue;
        }
      }
      // The next question is being written, or the answer is on its way: wait.
      if (at) {
        idle += 1;
        await page.waitForTimeout(500);
        continue;
      }
      await answer(steps);
      let went = false;
      for (const name of FORWARD) {
        const button = page.getByRole("button", { name }).last();
        if (!(await button.isVisible().catch(() => false)) || !(await button.isEnabled().catch(() => false))) continue;
        last = `before the interview: ${await button.innerText().catch(() => name.source)}`;
        went = await button.click({ timeout: 4000 }).then(() => true, () => false);
        break;
      }
      idle = went ? 0 : idle + 1;
      if (went) steps += 1;
      await quiet(page);
      await collect();
      if (!went) await page.waitForTimeout(300);
    }
    await shot(`${interview ? "" : where}_stopped`);
    fault("interview not finished", `after ${sent} answers, at: ${(await main()).replace(/\s+/g, " ").slice(0, 160)}`);
    return steps;
  };

  const press = async (target, name) => {
    last = name;
    await target.click({ timeout: 10_000 }).catch((error) => fault("cannot be pressed", `${name}: ${error.message.split("\n")[0]}`));
    presses += 1;
    await quiet(page);
    await collect();
  };

  /** Projects added, read, refused, tried again and removed; and an interview that waits for one. */
  if (projects) {
    const NOT_PUBLIC = "This repository is private, empty, or the link is wrong.";
    const NO_ANSWER = "We could not reach your repository after several tries.";
    const card = (name) => page.locator("#projects div.rounded-md.border").filter({ has: page.getByText(name, { exact: true }) });
    const says = async (name, words) => {
      last = `waiting for "${words}"`;
      await card(name).getByText(words).first().waitFor({ timeout: 45_000 }).catch(async () => fault("project", `${name} did not say "${words}" but "${(await card(name).innerText({ timeout: 1000 }).catch(() => "nothing")).replace(/\s+/g, " ").slice(0, 200)}"`));
      await collect();
      const over = await page.evaluate(wide).catch(() => null);
      if (over) fault("sideways scroll", `at ${WIDTH}px by ${over}`);
    };
    const give = async (name, { link, zip }) => {
      where = `${projects}: ${name}`;
      await press(page.locator("#projects").getByRole("button", { name: /^Add (another )?project$/ }), "Add project");
      await page.locator("#project-name").fill(name);
      await page.locator("#project-description").fill("I built this shop on my own, from the orders to the invoices.");
      if (link) await page.locator("#project-repo").fill(link);
      if (zip) await page.locator("#project-files").setInputFiles(sample(".zip"));
      await press(page.locator("#projects").getByRole("button", { name: "Add project", exact: true }), "Add project, with the form filled in");
    };
    const hold = () => {
      let release;
      github.held = new Promise((done) => (release = done));
      return release;
    };

    await open("/portal/profile");
    let release = hold();
    github.says = "yes";
    await give("Shop from a link", { link: "https://github.com/sample-visitor/shop" });
    await says("Shop from a link", "Getting your project files.");
    release();
    await says("Shop from a link", "Your project has been read.");
    await press(card("Shop from a link").getByText("What we understood from it"), "What we understood from it");
    await says("Shop from a link", "src/orders.py");
    await shot("_link");

    github.says = "nobody asked";
    await give("Shop from a ZIP", { zip: true });
    await says("Shop from a ZIP", "Your project has been read.");
    await press(card("Shop from a ZIP").getByText("What we understood from it"), "What we understood from it");
    await says("Shop from a ZIP", "Read from the uploaded files.");

    github.says = "missing";
    await give("Shop nobody can see", { link: "https://github.com/sample-visitor/private-shop" });
    await says("Shop nobody can see", NOT_PUBLIC);
    // The page also says it in a dialog, once.
    await page.keyboard.press("Escape");
    await shot("_refused");
    github.says = "yes";
    await press(card("Shop nobody can see").getByRole("button", { name: "Retry" }), "Retry");
    await says("Shop nobody can see", "Your project has been read.");
    // The second is John's own sample, which failed too: the interview would wait for it.
    for (const name of ["Shop nobody can see", "Queue consumer sample"]) {
      await press(card(name).getByRole("button", { name: "Remove" }), `Remove ${name}`);
      await press(page.getByRole("alertdialog").getByRole("button", { name: "Remove" }), "Remove, confirmed");
      await card(name).waitFor({ state: "detached", timeout: 10_000 }).catch(() => fault("project", `${name} was removed and is still listed`));
    }

    github.says = "down";
    await give("Shop out of reach", { link: "https://github.com/sample-visitor/far-shop" });
    await says("Shop out of reach", NO_ANSWER);
    await page.keyboard.press("Escape");
    await shot("_out_of_reach");

    // The reading runs in this tab, so the assessment is reached by links and not by a new load.
    where = `${projects}: an assessment that waits`;
    release = hold();
    github.says = "yes";
    await press(card("Shop out of reach").getByRole("button", { name: "Retry" }), "Retry");
    if (WIDTH < 1024) await press(page.getByRole("button", { name: "Open menu" }), "Open menu");
    await press(page.locator('nav a[href="/portal/applications"]:visible').first(), "Applied Jobs");
    await press(page.getByRole("button", { name: "Start assessment" }), "Start assessment");
    await sitUntil(/Your project is still being read|Your questions draw on the projects you added/);
    await shot("_waits");
    if (/needs: \d+ of \d+ covered/.test(await page.locator("main").innerText())) fault("project", "the interview started while a project was being read");
    release();
    await sitUntil(/needs: \d+ of \d+ covered/);

    // Nothing is asked of GitHub again by opening the page.
    where = `${projects}: the page opened again`;
    last = OPENING;
    github.says = "nobody asked";
    await load("/portal/profile");
    await says("Shop out of reach", "Your project has been read.");
    await context.close();
    return { person: projects, pages: 3, presses, faults: [...faults.values()] };
  }

  /** One interview from the invitation to the PDF, on one set of sample data. */
  if (interview) {
    const { job, title, id, level } = interview;
    where = `${id}: applying and matching`;
    last = OPENING;
    await open("/portal");
    const ask = (method, path, form) => page.evaluate(async ([method, path, form]) => {
      const body = form ? Object.entries(form).reduce((all, [key, value]) => (all.append(key, value), all), new FormData()) : undefined;
      const answer = await fetch(`/api/v1${path}`, { method, body });
      return { ok: answer.ok, body: await answer.json().catch(() => null) };
    }, [method, path, form]);
    const applied = await ask("POST", `/portal/jobs/${job}/apply`, { reuse_previous: "true", validation: JSON.stringify({ role_interest: "The work of this team is the work I want to do next, and I have done it before." }) });
    // The job's level decides the count: set it as the hiring team would, before the job is matched. The demo writes its state on the first change, so after applying.
    await page.evaluate(([job, level]) => {
      const key = Object.keys(localStorage).find((name) => /^vivekium-demo-v\d/.test(name));
      const state = JSON.parse(localStorage.getItem(key));
      Object.assign(state.hiring.setups[job], { grade: level });
      state.hiring.setups[job].analysis.grade = level;
      localStorage.setItem(key, JSON.stringify(state));
    }, [job, level]);
    await load("/portal");
    await become(team);
    const matched = await ask("POST", `/matching/jobs/${job}/run`);
    if (!applied.ok || !matched.ok) fault("interview not started", JSON.stringify([applied.body, matched.body]));
    const link = applied.body?.link_id;

    where = `${id}: sending the invitation`;
    await load(`/org/candidates?job=${job}`);
    await press(page.getByRole("button", { name: "Send assessments", exact: true }), "Send assessments");
    // Ten rows to a page: the candidate may be on a later one.
    const tick = page.getByRole("checkbox", { name: `Tick ${person.name}` }).first();
    for (let turn = 0; turn < 10 && !(await tick.isVisible().catch(() => false)); turn += 1) {
      const next = page.getByRole("button", { name: "Next", exact: true });
      if (!(await next.isEnabled().catch(() => false))) break;
      await press(next, "Next page");
    }
    await press(tick, `tick ${person.name}`);
    await press(page.getByRole("group", { name: "Send assessments" }).getByRole("button", { name: "Send", exact: true }), "Send");
    await press(page.getByRole("dialog").getByRole("button", { name: "OK", exact: true }), "OK, send the email");
    await shot("_invited");

    where = `${id}: opening the invitation`;
    await become(person);
    await load("/demo-sim/emails");
    await press(page.getByRole("button", { name: /assessment/i }).filter({ hasText: title }).filter({ hasText: person.name }).first(), "the invitation email");
    await press(page.locator("main article").getByRole("link", { name: "Start your conversation" }), "Start your conversation");
    await page.waitForURL(`**/portal/assessments/${link}`, { timeout: 30_000 }).catch(() => fault("navigation", `the invitation opened ${page.url()}`));
    await quiet(page);
    where = `${id}: sitting`;
    presses += await converse();

    where = `${id}: reading the report`;
    await become(team);
    await load(`/org/jobs/${job}/vhint/${link}`);
    await collect();
    // One numbered line for each answer sent, the follow-up's as a line of its own.
    const lines = await page.locator("#vhint-conversation li").count();
    if (lines !== answersSent) fault("interview not whole", `the report shows ${lines} lines for ${answersSent} answers sent`);
    if (!(await page.locator("#vhint-conversation").getByText(FOLLOW_UP).count())) fault("interview not whole", "the report does not show the follow-up");
    await shot("_report");
    last = "Download V-HINT Report (PDF)";
    const file = page.waitForEvent("download", { timeout: 60_000 }).catch(() => null);
    await press(page.getByRole("button", { name: last }), last);
    const pdf = await (await file)?.path();
    const bytes = pdf ? readFileSync(pdf) : Buffer.alloc(0);
    if (!bytes.subarray(0, 5).equals(Buffer.from("%PDF-")) || bytes.length < 10_000) fault("no PDF", `${bytes.length} bytes`);
    if (SHOTS) writeFileSync(join(SHOTS, `${id}.pdf`), bytes);
    await context.close();
    return { person: id, pages: 4, presses, faults: [...faults.values()] };
  }

  const queue = [person.home, ...(first ? DOORS[person.portal] : [])];
  /** The names pressed on each address, so `?metric=x` presses only what `?` adds. */
  const known = {};
  /** Pages only a press leads to. The other parts may never see them, so whoever finds one presses it. */
  const found = new Set();
  const mine = (path) => found.has(path) || partOf(path.replace(/\?.*/, ""), parts) === part;
  /** Pages with so many controls that every part presses its share of them. */
  const shared = new Set();
  const add = async () => {
    const links = await page.evaluate(() => [...document.querySelectorAll("a[href]")].filter((item) => item.checkVisibility() && !item.closest("[data-demo-bar]")).map((item) => item.href)).catch(() => []);
    // The mailbox holds everyone's emails; a link in one is for the person it was sent to.
    const theirs = !where.startsWith("/demo-sim/emails") || (await page.locator("main article").innerText({ timeout: 500 }).catch(() => "")).includes(person.email);
    const news = [];
    for (const link of links) {
      const url = new URL(link);
      if (/admin\.vivekium/.test(url.host)) fault("provider side", link);
      if (url.origin !== BASE || /^\/(api|demo)\//.test(url.pathname) || HUB.test(url.pathname) || NOT_THEIRS[person.portal].test(url.pathname) || (!first && !WORKSPACE.test(url.pathname))) continue;
      if (!theirs && /^\/(org|portal|assessments\/invite)\b/.test(url.pathname)) continue;
      const path = url.pathname + url.search;
      if (!visited.has(path) && !queue.includes(path)) {
        queue.push(path);
        from[path] = where;
        if (last !== OPENING || made.has(where)) news.push(path);
        if (last !== OPENING || found.has(where)) found.add(path);
      }
    }
    await keep(news);
  };

  /** Open a page, take its links and, when it is this part's, look at it at both widths. */
  const look = async (path) => {
    where = path;
    last = OPENING;
    await open(path);
    await collect();
    await add();
    if (parts > 1 && !found.has(path) && (await page.evaluate(controls).catch(() => ({ list: [] }))).list.length >= SHARED) shared.add(path);
    if (!mine(path)) return shared.has(path);
    looked += 1;
    await shot(path);
    for (const width of [1800 - WIDTH, WIDTH]) {
      await page.setViewportSize({ width, height: 900 });
      if (width === 360 && path === person.home) {
        await dismiss();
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
    return true;
  };

  /** Press everything on a page, and on every dialog and menu it opens. */
  const pressAll = async (path) => {
    where = path;
    last = OPENING;
    await open(path);
    const at = page.url();
    const pressed = new Set();
    const failed = {};
    /** What the other parts press here. A control that only a press of ours shows is ours. */
    let theirs = shared.has(path) ? null : new Set();
    const filled = new Set();
    const kept = new Set();
    let steps = 0;
    /** Presses since the page was last opened on untouched data. */
    let fresh = 0;
    /** Nothing at all was pressed since then. */
    let clean = true;
    const base = path.replace(/\?.*/, "");
    const before = path.includes("?") ? new Set(known[base]) : new Set();
    known[base] ??= new Set();
    const restart = async () => {
      await open(path);
      filled.clear();
      fresh = 0;
      clean = true;
    };
    /** When the last press led to another page: note that page and return to this one. */
    const back = async () => {
      if (page.url().split("#")[0] === at.split("#")[0]) return false;
      const went = page.url().replace(BASE, "");
      if (went.startsWith("/") && !HUB.test(went) && !NOT_THEIRS[person.portal].test(went) && !visited.has(went) && !queue.includes(went)) {
        queue.push(went);
        found.add(went);
        await keep([went]);
        from[went] = `${path}, ${last}`;
      }
      await restart();
      return true;
    };
    while (steps < LIMIT) {
      const { layer, list, codes, fields } = await page.evaluate(controls).catch(() => ({ layer: "", list: [] }));
      // Once for each set of fields: a press can show the next step of a form.
      if (!filled.has(`${layer} ${fields}`) && !layer.startsWith("menu") && !layer.startsWith("listbox")) {
        filled.add(`${layer} ${fields}`);
        await fill(page);
        if (await page.locator("#project-repo:visible").count()) github.says = "yes";
      }
      // The security code is where a person finds it: in the newest email.
      if (codes) {
        const code = await page.evaluate(() => JSON.parse(localStorage.getItem(Object.keys(localStorage).find((key) => /^vivekium-demo-v\d/.test(key))) ?? "{}").emails?.[0]?.data?.code).catch(() => null);
        if (code) await page.locator('input[autocomplete="one-time-code"]:visible').first().fill(String(code), { timeout: 1000 }).catch(() => undefined);
      }
      if (!theirs) {
        theirs = new Set(list.filter((item) => partOf(item.key, parts) !== part).map((item) => item.key));
        list.filter((item) => theirs.has(item.key)).forEach((item) => known[base].add(item.name));
      }
      const next = list.find((item) => !pressed.has(item.key) && !theirs.has(item.key) && !before.has(item.name) && !/\b(Sign out|Log out)\b/i.test(item.name));
      if (!next) {
        if (!layer) {
          // What an earlier press removed or disabled is there again on a fresh page.
          if (!fresh) break;
          await restart();
          continue;
        }
        await page.keyboard.press("Escape");
        let after = layer;
        for (let tries = 0; after === layer && tries < 15; tries += 1) {
          await page.waitForTimeout(60);
          after = (await page.evaluate(controls).catch(() => ({ layer: "" }))).layer;
        }
        if (after === layer) {
          // Escape does not close it (a full-screen player), or the address itself opens it.
          if (kept.has(layer)) break;
          kept.add(layer);
          await restart();
        }
        continue;
      }
      // It went or was covered before: now it is pressed on a page nothing was pressed on.
      if (failed[next.key] && !layer && !clean) {
        await restart();
        fresh = 1;
        continue;
      }
      clean = false;
      steps += 1;
      fresh += 1;
      presses += 1;
      pressed.add(next.key);
      known[base].add(next.name);
      last = next.key;
      const target = page.locator(`[data-walk="${next.key.replace(/["\\]/g, "\\$&")}"]`).first();
      const error = await (next.file
        ? target.getAttribute("accept", { timeout: 1500 }).then((accept) => target.setInputFiles(sample(accept ?? ""), { timeout: 1500 }))
        : target.click({ timeout: 2500 })
      ).then(() => null, (thrown) => thrown.message);
      if (error) {
        const cover = /(<[^>]+>).*intercepts pointer events/.exec(error)?.[1];
        // It went, or a notice or a slow dialog covers it. A fresh page settles which, once.
        if (failed[next.key]) {
          if (cover || (await target.isVisible().catch(() => false))) fault("cannot be pressed", `${next.name}${cover ? ` is under ${cover.slice(0, 160)}` : ""}`);
        } else {
          failed[next.key] = true;
          pressed.delete(next.key);
          known[base].delete(next.name);
          await restart();
          fresh = 1;
        }
        continue;
      }
      await quiet(page);
      await collect();
      await add();
      await back();
    }
    if (process.env.VERBOSE) console.log(`  ${person.id} ${path}: ${steps} presses, ${Math.round((Date.now() - started) / 1000)}s`);
    if (steps >= LIMIT) fault("stuck", `more than ${LIMIT} presses`);
  };

  // Every page a link leads to is opened first, by every part, so all parts share out one list.
  // Then the pages of this part are pressed, and so is each page only a press led to.
  const todo = [];
  while (queue.length || todo.length) {
    if (queue.length) {
      const path = queue.shift();
      if (visited.has(path) || (PAGES && path !== person.home && !path.startsWith(PAGES))) continue;
      visited.add(path);
      if (await look(path)) todo.push(path);
      continue;
    }
    const path = todo.shift();
    await pressAll(path);
    if (path.startsWith("/portal/assessments/")) {
      where = `${path} (sitting)`;
      await open(path);
      // An invitation that may no longer start says why; there is nothing to sit.
      if (!refusedStart(await page.locator("main").innerText({ timeout: 2000 }).catch(() => ""))) presses += await converse();
    }
  }

  const result = () => ({ person: parts > 1 ? `${person.id} ${part + 1}/${parts}` : person.id, pages: looked, presses, faults: [...faults.values()] });
  if (part > 0) {
    await context.close();
    return result();
  }

  // The navigation once more, by clicking, so no page depends on a fresh load.
  where = "navigation";
  await open(person.home);
  const menu = async () => {
    await dismiss();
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
  return result();
}

if (SHOTS) mkdirSync(SHOTS, { recursive: true });
// The interview takes desktop Chrome or Edge only (W-106). CI runs real Chrome
// (PW_CHANNEL=chrome), whose headless user agent says HeadlessChrome; the walk
// is the candidate's desktop Chrome.
const DESKTOP_CHROME = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36";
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
  const { portal, personaId, email, name } = await hub.evaluate(() => {
    const who = JSON.parse(localStorage.getItem("vivekium-demo-who"));
    const { personas } = JSON.parse(localStorage.getItem(Object.keys(localStorage).find((key) => /^vivekium-demo-v\d/.test(key))));
    const { email, name } = personas.find((item) => item.id === who.personaId);
    return { ...who, email, name };
  });
  people.push({ id: personaId, email, name, portal, home: new URL(hub.url()).pathname });
}
await first.close();

const named = (id) => people.find((person) => person.id === id);
const units = [
  ...(!ONLY || ONLY.includes("projects") ? [1440, 360].map((width) => ({ person: named("cand-john"), projects: `projects-${width}`, width })) : []),
  ...(!ONLY || ONLY.includes("interviews") ? INTERVIEWS.map((interview) => ({ person: named(interview.candidate), team: named(interview.team), interview })) : []),
  ...people
    .filter((person) => !ONLY || ONLY.includes(person.id))
    .flatMap((person) => {
      const parts = partsOf(person);
      return Array.from({ length: parts }, (_, part) => ({ person, part, parts }));
    }),
];
// The heavy ones first, so that they are spread over the shards.
const todo = units.sort((a, b) => (b.parts ?? 1) - (a.parts ?? 1)).filter((_, index) => index % SHARDS === SHARD - 1);
const results = [];
const started = Date.now();
await Promise.all(
  Array.from({ length: Math.min(BROWSERS, todo.length) }, async () => {
    const browser = await launch();
    for (let unit = todo.shift(); unit; unit = todo.shift()) {
      const { person } = unit;
      const result = await walk(browser, unit, person.id === people.find((item) => item.portal === person.portal).id).catch((error) => ({ person: unit.interview?.id ?? unit.projects ?? person.id, pages: 0, presses: 0, faults: [{ kind: "walk stopped", text: error.stack, page: "", after: "", person: person.id, times: 1 }] }));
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
console.log(`\n${new Set(results.map((result) => result.person.split(" ")[0])).size} people and interviews, ${total("pages")} pages, ${total("presses")} presses, ${merged.size} faults`);
process.exit(merged.size ? 1 : 0);
