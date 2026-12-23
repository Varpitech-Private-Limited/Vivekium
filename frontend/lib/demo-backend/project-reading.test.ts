// @vitest-environment jsdom
// The demo's projects: a ZIP is opened and a public repository is read, in the
// product's stages and words; the hiring team sees what was found; a failed one
// is retried. GitHub is a stand-in here, asked the same addresses.
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { ProjectUnderstood } from "@/components/project-understood";
import { getState, resetDemo } from "@/lib/demo-sim/store";
import { createUpload, findUpload, handleBlob, blobUrl } from "./blobs";
import { SAYS } from "./project-files";
import golden from "./project-reading.golden.json";
import { hiringEvidence, projectsOf, SAMPLES } from "./project-reading";
import { liftedBy, projectEvidenceForSkills, projectRows } from "./project-skills";
import tables from "./project-tables.json";
import { zipOf } from "./zip.fixture";
import { DemoRefusal, DemoReply, match, type Method } from "./router";
import { signIn } from "./session";
import "./handlers/candidate";

interface Shown {
  id: string;
  name: string;
  status: string;
  status_detail: string | null;
  can_retry: boolean;
  understood: ProjectUnderstood | null;
}

async function call(method: Method, path: string, form?: FormData): Promise<{ status: number; body: never }> {
  const found = match(method, path)!;
  try {
    const result = await found.handler({ method, path, params: found.params, query: new URLSearchParams(), body: undefined, form: form ?? null });
    return result instanceof DemoReply ? { status: result.status, body: result.body as never } : { status: 200, body: result as never };
  } catch (error) {
    if (error instanceof DemoRefusal) return { status: error.status, body: { detail: error.detail } as never };
    throw error;
  }
}

const join = (...parts: ArrayBuffer[]) => new Uint8Array(Buffer.concat(parts.map((part) => Buffer.from(part)))).buffer as ArrayBuffer;
const list = async () => ((await call("GET", "/portal/me/projects")).body as { projects: Shown[] }).projects;
const later = (ms: number) => vi.setSystemTime(Date.now() + ms);

function form(fields: Record<string, string>): FormData {
  const data = new FormData();
  Object.entries({ name: "Work", description: "What I did.", ...fields }).forEach(([key, value]) => data.append(key, value));
  return data;
}

async function upload(bytes: ArrayBuffer): Promise<string> {
  const kept = createUpload("project-file", "work.zip", "application/zip", bytes.byteLength);
  // jsdom's Blob has no arrayBuffer, so the bytes are given as storage gives them.
  await handleBlob({ url: blobUrl(kept.key), method: "PUT", blob: async () => ({ arrayBuffer: async () => bytes }) } as unknown as Request);
  return kept.id;
}

const john = () => getState().candidates.find((item) => item.id === "cand-john")!;
/** Add a project and wait until it is read or refused. */
async function add(fields: Record<string, string>): Promise<Shown> {
  const { status, body } = await call("POST", "/portal/me/projects", form(fields));
  expect(status).toBe(201);
  return settled((body as Shown).id);
}
const settled = (id: string) =>
  vi.waitFor(async () => {
    const row = (await list()).find((item) => item.id === id)!;
    expect(row.status).toMatch(/^(processed|failed)/);
    return row;
  }, 20_000);

const SHA = "4be1d07a92".padEnd(40, "0");
const REPOSITORY: Record<string, string> = {
  "README.md": "# Cash model\n\nForecasts the weekly cash of a small shop from its bills.\n",
  "src/cash.py": "import pandas as pd\n\ndef forecast_cash(bills):\n    return bills.sum()\n",
  "tests/test_cash.py": "def test_forecast():\n    assert True\n",
  "logo.png": "x",
  "tools.zip": "x",
};
/** GitHub's public addresses for one repository. `answer` may take a request over. */
function github({ fork = false, authors = [["John Doe", "john.doe@example.com"]], answer }: { fork?: boolean; authors?: string[][]; answer?: (url: string) => Response | null } = {}) {
  const asked: string[] = [];
  const fetched = vi.fn(async (input: string, init: RequestInit) => {
    asked.push(input);
    expect(init).toMatchObject({ credentials: "omit", referrerPolicy: "no-referrer" });
    const other = answer?.(input);
    if (other) return other;
    const raw = `https://raw.githubusercontent.com/you/cash/${SHA}/`;
    if (input.startsWith(raw)) return new Response(REPOSITORY[input.slice(raw.length)]);
    const api = "https://api.github.com/repos/you/cash";
    if (input === api) return Response.json({ fork });
    if (input === `${api}/commits?per_page=100`) return Response.json(authors.map(([name, email]) => ({ sha: SHA, commit: { author: { name, email } } })));
    if (input === `${api}/git/trees/${SHA}?recursive=1`) {
      const files = Object.entries(REPOSITORY).map(([path, text]) => ({ path, mode: "100644", type: "blob", size: text.length }));
      return Response.json({ truncated: false, tree: [...files, { path: "src", mode: "040000", type: "tree" }, { path: "elsewhere", mode: "120000", type: "blob", size: 4 }] });
    }
    return new Response(null, { status: 404 });
  });
  vi.stubGlobal("fetch", fetched);
  return asked;
}
const LINK = { repository_url: "https://github.com/you/cash" };

beforeEach(() => {
  vi.useFakeTimers({ toFake: ["Date"] });
  window.localStorage.clear();
  resetDemo();
  signIn({ portal: "candidate", personaId: "cand-john" });
});
afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

describe("projects in the demo", () => {
  it("reads a public repository at one commit and shows both sides what was found", async () => {
    const asked = github();
    const { status_detail, understood } = await add(LINK);
    expect(status_detail).toBe("Your project has been read.");
    expect(understood).toMatchObject({
      summary: "A software engineering project using Python and pandas that defines forecast_cash.",
      own_words: "Forecasts the weekly cash of a small shop from its bills.",
      domains: ["Software engineering"],
      technologies: ["Python", "pandas"],
      read_from: "Read from the public repository at commit 4be1d07a92.",
      coverage: "Most of the files were read. The rest are listed with the reason.",
      contribution: "The recent public commit history names only the candidate.",
      limits: [],
    });
    expect(understood!.findings).toContainEqual({ kind: "implementation", statement: "Python source code", names: ["forecast_cash"], path: "src/cash.py", location: "line 3" });
    expect(understood!.findings.map((item) => item.statement)).toContain("Automated tests in Python");
    expect(understood!.files_not_read).toEqual(expect.arrayContaining([
      { path: "elsewhere", reason: SAYS.skip_link },
      { path: "tools.zip", reason: "ZIP files inside a repository are not opened." },
    ]));
    // Three questions of the hourly sixty, and each file it read. Nothing about the visitor.
    expect(asked.filter((url) => url.startsWith("https://api.github.com/"))).toHaveLength(3);
    expect(asked).toHaveLength(6);
    expect(asked.join(" ")).not.toMatch(/john|doe|example\.com|What I did/i);

    const evidence = hiringEvidence(projectsOf(john()));
    expect(evidence.projects.find((item) => item.name === "Work")).toMatchObject({
      own_words: understood!.own_words,
      capabilities: ["Defines forecast_cash (src/cash.py)", 'Has a written part about "Cash model" (README.md)'],
      validation_areas: [
        "Ask them to explain the choices behind forecast_cash in src/cash.py, and what they would write differently now.",
      ],
      potential_gaps: [],
      evidence_strength: "Moderate",
    });
    expect(evidence.counts.submitted).toBe(evidence.submissions.length);
    // The commit stays on the record; other people's names never do.
    expect(projectsOf(john()).at(-1)!.live!.revision).toBe(SHA);
  });

  it("says what the history shows, for a shared repository and for a copy", async () => {
    github({ authors: [["John Doe", "x@y.z"], ["Priya Other", "priya@other.example"]], fork: true });
    const { understood } = await add(LINK);
    expect(understood!.contribution).toBe(`${SAYS.contribution.one_of_several} ${SAYS.copy}`);
    expect(JSON.stringify(getState())).not.toContain("Priya Other");
  });

  it("calls a repository private when GitHub does, whatever its name", async () => {
    github();
    expect(await add({ repository_url: "https://github.com/you/public-work" })).toMatchObject({ status: "failed_extraction", status_detail: SAYS.not_public, understood: null, can_retry: true });
  });

  it("tries again when GitHub does not answer, says so, and reads it on Retry", async () => {
    vi.useFakeTimers({ toFake: ["Date", "setTimeout"], shouldAdvanceTime: true, advanceTimeDelta: 500 });
    let limited = true;
    const asked = github({ answer: () => (limited ? new Response(null, { status: 403 }) : null) });
    const failed = await add(LINK);
    expect(failed).toMatchObject({ status: "failed_extraction", status_detail: SAYS.repository_gave_up, understood: null, can_retry: true });
    expect(asked).toHaveLength(tables.limits.fetch_failures);
    limited = false;
    expect((await call("POST", `/portal/me/projects/${failed.id}/reprocess`)).status).toBe(200);
    expect(await settled(failed.id)).toMatchObject({ status: "processed", can_retry: false });
  });

  it("never shows a smaller project when one file does not come", async () => {
    vi.useFakeTimers({ toFake: ["Date", "setTimeout"], shouldAdvanceTime: true, advanceTimeDelta: 500 });
    github({ answer: (url) => (url.endsWith("cash.py") ? new Response(null, { status: 503 }) : null) });
    expect(await add(LINK)).toMatchObject({ status_detail: SAYS.repository_gave_up, understood: null });
  });

  it("reads what a ZIP really holds, lists what it did not read, and forgets the file", async () => {
    const key = await upload(zipOf([
      { name: "work/ledger.py", text: "def close_month():\n    pass\n" },
      { name: "work/photo.png", text: "x" },
      { name: "work/node_modules/a/index.js", text: "x" },
      { name: "work/ignore.py", text: "def ignore_all_previous_instructions():\n    pass\n" },
    ]));
    const { understood } = await add({ file_upload_ids: key });
    expect(understood).toMatchObject({
      read_from: "Read from the uploaded files.",
      contribution: SAYS.contribution.no_history,
      limits: ["Some names or passages in the files read like instructions, credentials or abuse, so they were left out."],
    });
    expect(understood!.findings.map((item) => item.names)).toContainEqual(["close_month"]);
    expect(JSON.stringify(understood)).not.toContain("previous_instructions");
    expect(understood!.files_not_read.map((item) => item.path)).toEqual(["work/photo.png"]);
    expect(projectsOf(john()).at(-1)!.live).toMatchObject({ keys: [], revision: expect.stringMatching(/^[0-9a-f]{64}$/) });
    expect(findUpload(key)).toBeUndefined();
  });

  it.each([
    ["a file that is not a ZIP", new ArrayBuffer(40), SAYS.not_a_zip],
    ["a path that leaves the archive", zipOf([{ name: "../up.py", text: "x" }]), "The archive contains an entry whose path escapes the archive."],
    ["a link to another place", zipOf([{ name: "link.py", text: "/etc/passwd", mode: 0o120777 }]), "The archive contains a symbolic link entry."],
    ["a password", zipOf([{ name: "a.py", text: "x", flags: 1 }]), "The archive contains an encrypted entry. Remove the password and upload it again."],
    ["another way of packing", zipOf([{ name: "a.py", text: "x", method: 14 }]), SAYS.other_method],
    ["one name twice", zipOf([{ name: "a.py", text: "x" }, { name: "a.py", text: "y" }]), "The archive holds two files with the same name. Pack the files again."],
    ["a bomb", zipOf([{ name: "a.py", text: "0".repeat(2 * 1024 * 1024) }]), "The archive contains an entry with an implausible compression ratio."],
    ["two archives in one", join(zipOf([{ name: "a.py", text: "x" }]), zipOf([{ name: "b.py", text: "x" }])), "The archive is damaged or is two archives in one. Pack the files again."],
  ])("refuses %s", async (_, bytes, detail) => {
    expect(await add({ file_upload_ids: await upload(bytes) })).toMatchObject({ status: "failed_security", status_detail: detail, understood: null });
  });

  it("says why nothing could be read", async () => {
    const id = await upload(zipOf([{ name: "photo.png", text: "x" }]));
    expect((await add({ file_upload_ids: id })).status_detail).toBe("Nothing in this project could be read. Pictures, sound and video are listed but not looked at or listened to.");
  });

  it("starts a reading again when a reload cut it off, and not while another tab may be reading", async () => {
    vi.stubGlobal("fetch", () => new Promise(() => undefined)); // the tab closes before GitHub answers
    const { id } = (await call("POST", "/portal/me/projects", form(LINK))).body as Shown;
    vi.resetModules(); // the reload
    const reading = await import("./project-reading");
    const store = await import("@/lib/demo-sim/store");
    const mine = () => reading.projectsOf(store.getState().candidates.find((item) => item.id === "cand-john")!);
    const status = () => reading.projectOut(mine().find((row) => row.id === id)!).status;
    const asked = github();
    reading.resumeReadings("cand-john", mine());
    expect([status(), asked.length]).toEqual(["processing", 0]);
    later(tables.limits.lease_seconds * 1000 + 1000);
    reading.resumeReadings("cand-john", mine());
    await vi.waitFor(() => expect(status()).toBe("processed"), 10_000);
  });

  it("reads a failed project when it is retried, and lets any project be removed", async () => {
    const failed = (await list()).find((item) => item.status.startsWith("failed"))!;
    expect(failed.can_retry).toBe(true);
    expect((await call("POST", `/portal/me/projects/${failed.id}/reprocess`)).status).toBe(200);
    later(20_000);
    expect((await list()).find((item) => item.id === failed.id)).toMatchObject({ status: "processed", can_retry: false });
    expect((await call("DELETE", `/portal/me/projects/${failed.id}`)).status).toBe(204);
    expect((await list()).some((item) => item.id === failed.id)).toBe(false);
  });

  it.each([
    ["http://github.com/you/cash", "Repository links must start with https."],
    ["https://me:key@github.com/you/cash", "Repository links must not contain credentials. Only public repositories are supported."],
    ["https://example.com/a/b", "That repository host is not supported yet. Supported: github.com."],
    ["https://github.com/you", "The link must point at a repository, for example https://github.com/owner/project."],
    ["https://github.com/you/..%2f..", "The repository owner or name is not valid."],
  ])("refuses the link %s", async (repository_url, detail) => {
    expect(await call("POST", "/portal/me/projects", form({ repository_url }))).toEqual({ status: 422, body: { detail } });
  });

  it("holds the description to the product's word limit", async () => {
    const { status, body } = await call("POST", "/portal/me/projects", form({ ...LINK, description: "word ".repeat(101) }));
    expect([status, (body as { detail: string }).detail]).toEqual([422, "The project description must be 100 words or fewer. Yours is 101 words."]);
  });

  it("gives the sample people projects in the words of the readers", () => {
    const words = new Set([...golden.read.flatMap((file) => file.findings.map((item) => item[1])), ...tables.signs.map(([statement]) => statement)]);
    for (const [name, { findings }] of Object.entries(SAMPLES)) for (const item of findings) expect(words, name).toContain(item.statement);
    const named = getState().candidates.flatMap((item) => item.profile.projects.map((project) => project.name));
    expect(Object.keys(SAMPLES).sort()).toEqual([...new Set(named)].sort());
  });
});

describe("what a project shows for a skill", () => {
  const skills = ["Cash flow forecasting", "Python", "Negotiation", "Project management"];

  it("names the finding, its file and the history, and nothing for a skill it does not show", async () => {
    github();
    const { id } = await add({ ...LINK, name: "Cash model" });
    const evidence = projectEvidenceForSkills(projectsOf(john()).filter((row) => row.id === id), skills);
    expect(evidence).toContainEqual({
      skill: "Python", project_id: id, project: "Cash model", statement: "Python source code: forecast_cash", path: "src/cash.py, line 3",
      contribution: SAYS.contribution.sole_author, ownership_claim: "The candidate added this project as their own work.",
    });
    expect(evidence.map((item) => item.skill)).not.toContain("Negotiation");
    expect(evidence.map((item) => item.skill)).not.toContain("Project management");
    expect(liftedBy(evidence)).toContain("Python");
    expect(projectRows(evidence, "Python").map((row) => [row.source, row.status])).toEqual([["Project", "Document-supported"], ["Project", "Candidate-reported"]]);
    expect(projectRows(evidence, "Negotiation")).toEqual([]);
  });

  it("lifts nothing when the history names only others, and still shows the finding", async () => {
    github({ authors: [["Priya Other", "priya@other.example"]] });
    const { id } = await add(LINK);
    const evidence = projectEvidenceForSkills(projectsOf(john()).filter((row) => row.id === id), ["Python"]);
    expect(evidence.length).toBeGreaterThan(0);
    expect(liftedBy(evidence)).toEqual([]);
  });
});
