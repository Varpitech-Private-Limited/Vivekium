// Reading a project in the demo, by the product's rules (services/projects/
// pipeline.py, lifecycle.py): the same states, sentences and record. A ZIP is
// opened and read in this tab; a public GitHub link is read by github.ts. The
// sample people's projects are prepared, and move through the same states by
// the time since they were added.
import type { ProjectUnderstood } from "@/components/project-understood";
import type { Candidate } from "@/lib/demo-sim/types";
import { JOHN } from "@/lib/demo-sim/seed";
import { getState, update } from "@/lib/demo-sim/store";
import { storedBlob } from "./blobs";
import { readRepository, RepositoryRejected, repositoryOf, RepositoryUnavailable, type Repository } from "./github";
import { ArchiveRejected, openArchive, type Contents } from "./project-archive";
import { hiddenIn, LIMITS, notRead, readFile, readingOrder, SAYS, type ReadFile } from "./project-files";
import { buildRecord, buildUnits, contributionOf, mostCommon, type Unit } from "./project-record";
import { interpret } from "./project-summary";

export interface ProjectRow {
  id: string;
  name: string;
  description: string;
  repository_url: string | null;
  submission_kind: "repository" | "files" | "mixed";
  files: { filename: string; size_bytes: number; family: string; label: string; supported: boolean }[];
  created_at: string;
  /** When the current reading began; Retry moves it to now. */
  started_at: string;
  /** Why this reading ends without a record, or null when it succeeds. */
  failure: { detail: string; status: "failed_extraction" | "failed_security"; retryable: boolean } | null;
  reading: ProjectUnderstood;
  /** A project a visitor added. A prepared one of the sample people has none. */
  live?: {
    status: "submitted" | "processing" | "processed";
    detail: string;
    /** The last sign of the tab that reads it. */
    at: string;
    /** The uploads, held in this tab until the record is saved. */
    keys: string[];
    /** The commit, or the checksum of the upload. */
    revision: string | null;
    units: Unit[];
    gaps: string[];
  };
}

const FETCHING_MS = 2_000;
const READING_MS = 5_000;
const READ_MS = 9_000;
const SUMMARY_MS = 13_000;
const RECEIVED = "Received. Waiting to be read.";

const held = (row: ProjectRow) => Boolean(row.live?.keys.some((key) => storedBlob(key)));

/** The project as its owner sees it at this moment. */
export function projectOut(row: ProjectRow) {
  const { reading, failure, started_at, live, ...stored } = row;
  const age = Date.now() - Date.parse(started_at);
  const at = (status: string, status_detail: string | null) => ({
    ...stored,
    status,
    status_detail,
    failure_code: null as string | null,
    can_retry: false,
    understood: null as ProjectUnderstood | null,
    processed_at: null as string | null,
  });
  if (live) {
    if (failure) return { ...at(failure.status, failure.detail), failure_code: "source_unavailable", can_retry: Boolean(row.repository_url) || held(row) };
    return live.status === "processed" ? { ...at("processed", live.detail), understood: reading, processed_at: live.at } : at(live.status, live.detail);
  }
  if (age < FETCHING_MS) return at("submitted", RECEIVED);
  if (age < READING_MS) return at("processing", SAYS.fetching);
  if (failure) {
    return { ...at(failure.status, failure.detail), failure_code: "source_unavailable", can_retry: failure.retryable };
  }
  if (age < READ_MS) return at("processing", SAYS.reading);
  const read = { understood: reading, processed_at: new Date(Date.parse(started_at) + READ_MS).toISOString() };
  if (age < SUMMARY_MS) {
    return {
      ...at("partially_processed", SAYS.read),
      ...read,
      understood: { ...reading, summary: null },
    };
  }
  return { ...at("processed", SAYS.ready), ...read };
}

const STATE: Record<string, string> = {
  submitted: "queued",
  processing: "analysing",
  partially_processed: "summary_only",
  processed: "ready",
};

/** What the hiring team is given (`context.recruiter_overview`). */
export function hiringEvidence(rows: ProjectRow[]) {
  const now = rows.map((row) => {
    const out = projectOut(row);
    const written = out.status === "processed" ? interpret(row.reading, row.live?.gaps ?? []) : null;
    return { row, out, written };
  });
  const stateOf = (status: string) => STATE[status] ?? "failed";
  const count = (state: string) => now.filter(({ out }) => stateOf(out.status) === state).length;
  return {
    projects: now.flatMap(({ row, out, written }) =>
      out.understood
        ? [
            {
              id: row.id,
              name: row.name,
              status: out.status,
              submission_kind: row.submission_kind,
              repository_url: row.repository_url,
              candidate_description: row.description,
              ownership_claim: SAYS.ownership,
              ...out.understood,
              capabilities: written?.capabilities ?? [],
              claim_assessments: [],
              synthesis: written?.synthesis ?? null,
              evidence_strength: written?.evidence_strength ?? null,
              potential_gaps: row.live?.gaps ?? [],
              validation_areas: written?.validation_areas ?? [],
              processed_at: out.processed_at,
            },
          ]
        : [],
    ),
    submissions: now.map(({ row, out }) => ({
      id: row.id,
      name: row.name,
      state: stateOf(out.status),
      status_detail: out.status_detail,
      submitted_at: row.created_at,
      updated_at: out.processed_at ?? row.live?.at ?? row.started_at,
      processed_at: out.processed_at,
    })),
    counts: {
      submitted: rows.length,
      queued: count("queued"),
      analysing: count("analysing"),
      ready: count("ready"),
      summary_only: count("summary_only"),
      failed: count("failed"),
    },
  };
}

/** Why an assessment waits for the projects (services/projects/gate.py), in
 *  its words, or null when it may go ahead. */
export function projectsHold(rows: ProjectRow[]): string | null {
  const statuses = rows.map((row) => projectOut(row).status);
  if (statuses.some((status) => status.startsWith("failed"))) {
    return "A project you added could not be read. Open My Profile, then retry or remove that project, and start the assessment again.";
  }
  return statuses.some((status) => status === "submitted" || status === "processing") ? "Your project is still being read" : null;
}

// ── Reading what a visitor adds ─────────────────────────────────────────────

/** A reading that ends without a record, in words for the person who added it. */
class Ended extends Error {
  constructor(detail: string, readonly status: "failed_extraction" | "failed_security" = "failed_extraction") {
    super(detail);
  }
}

type Holder = Candidate & { extra?: { projects?: ProjectRow[] } };
const rowOf = (candidates: Candidate[], candidateId: string, id: string) =>
  (candidates.find((item) => item.id === candidateId) as Holder | undefined)?.extra?.projects?.find((row) => row.id === id);

/** Change a stored project. One that was removed meanwhile, or lost to "Reset", stays gone. */
function amend(candidateId: string, id: string, change: (row: ProjectRow) => void): void {
  if (!rowOf(getState().candidates, candidateId, id)) return;
  update((draft) => {
    const row = rowOf(draft.candidates, candidateId, id);
    if (row) change(row);
  });
}

const wait = (ms: number) => new Promise((resolve) => setTimeout(resolve, ms));
const hex = async (data: BufferSource) =>
  [...new Uint8Array(await crypto.subtle.digest("SHA-256", data))].map((byte) => byte.toString(16).padStart(2, "0")).join("");

interface Source extends Contents { sums: { filename: string; sha256: string }[] }

async function openUploads(row: ProjectRow): Promise<Source> {
  const found: Source = { files: [], skipped: [], sums: [] };
  const budget = { bytes: 0, files: 0 }; // one for the whole project, not one for each archive
  for (const [index, key] of row.live!.keys.entries()) {
    const blob = storedBlob(key);
    // Held in this tab's memory only: a reload ends it.
    if (!blob) throw new Ended(SAYS.upload_gave_up);
    const bytes = await blob.arrayBuffer();
    const { filename } = row.files[index];
    found.sums.push({ filename, sha256: await hex(bytes) });
    const inside = await openArchive(bytes, budget);
    // The archive's own name is only useful when there are several.
    const placed = <T extends { path: string }>(file: T): T => ({ ...file, path: row.files.length > 1 ? `${filename}/${file.path}` : file.path });
    found.files.push(...inside.files.map(placed));
    found.skipped.push(...inside.skipped.map(placed));
  }
  return found;
}

async function revisionOf(sums: Source["sums"]): Promise<string | null> {
  if (sums.length < 2) return sums[0]?.sha256 ?? null;
  return hex(new TextEncoder().encode(sums.map((sum) => `${sum.sha256}  ${sum.filename}`).sort().join("\n")));
}

/** The repository, tried again a counted number of times when GitHub does not answer. */
async function fetchRepository(url: string, stage: (status: "submitted" | "processing", detail: string) => void): Promise<Repository> {
  for (let failures = 1; ; failures += 1) {
    try {
      return await readRepository(repositoryOf(url));
    } catch (error) {
      if (!(error instanceof RepositoryUnavailable)) throw error;
      if (failures >= LIMITS.fetch_failures) throw new Ended(SAYS.repository_gave_up);
      stage("submitted", SAYS.retrying);
      await wait(1000 * 2 ** (failures - 1));
      stage("processing", SAYS.fetching);
    }
  }
}

async function readAll(found: Contents): Promise<ReadFile[]> {
  const read: ReadFile[] = [];
  const deadline = performance.now() + LIMITS.reading_seconds * 1000;
  let rested = performance.now();
  for (const file of found.files.sort((a, b) => readingOrder(a.path, b.path))) {
    if (performance.now() - rested > 50) {
      await wait(0); // the page stays usable while it reads
      rested = performance.now();
    }
    // shortcut: one slow file is not stopped, only the files after it; read in a Worker if one ever is.
    read.push(performance.now() < deadline ? await readFile(file.path, file.data) : notRead(file.path, SAYS.no_time));
  }
  return [...read, ...found.skipped.map(({ path, reason }) => notRead(path, reason))];
}

const reasonIn = (error: unknown) => (error instanceof Error ? error.message : String(error));

/** Everything read about one project. */
async function understand(row: ProjectRow, person: { name: string; email: string }, stage: (status: "submitted" | "processing", detail: string) => void) {
  stage("processing", SAYS.fetching);
  const found = await openUploads(row);
  const limits: string[] = [];
  let repository: Repository | null = null;
  if (row.repository_url) {
    try {
      repository = await fetchRepository(row.repository_url, stage);
      found.files.push(...repository.files);
      found.skipped.push(...repository.skipped);
    } catch (error) {
      if (!(error instanceof RepositoryRejected) || !found.files.length) throw error;
      limits.push(`The repository link was not used. ${error.message}`);
    }
  }
  if (found.files.reduce((sum, file) => sum + file.data.length, 0) > LIMITS.max_extracted_bytes) {
    throw new Ended("The files of this project are too large to read together. Add fewer or smaller files.");
  }
  stage("processing", SAYS.reading);
  const files = await readAll(found);
  if (!files.some((file) => file.supported)) {
    const [reason = "It holds no files."] = mostCommon(files.flatMap((file) => file.limitation ?? []));
    throw new Ended(`Nothing in this project could be read. ${reason}`);
  }
  if (files.some((file) => file.document?.hidden) || hiddenIn(row.description)) {
    limits.push("This submission contains content a person reading it would not see. The visible content was used to build this evidence and the hidden content was set aside. A human should review the submission.");
  }
  const { units, screenedOut } = buildUnits(files);
  if (screenedOut) limits.push("Some names or passages in the files read like instructions, credentials or abuse, so they were left out.");
  const { reading: built, gaps } = buildRecord(files, units);
  const reading: ProjectUnderstood = {
    ...built,
    limits,
    read_from: repository ? `Read from the public repository at commit ${repository.commit.slice(0, 10)}.` : "Read from the uploaded files.",
    contribution: contributionOf(repository, person),
  };
  return {
    units,
    gaps,
    revision: repository?.commit ?? (await revisionOf(found.sums)),
    reading: { ...reading, summary: interpret(reading, gaps).summary },
  };
}

const running = new Set<string>();

/** Read a project now, in this tab. The result is on its row; this never fails. */
export async function readProject(candidateId: string, id: string): Promise<void> {
  const candidate = getState().candidates.find((item) => item.id === candidateId);
  const row = rowOf(getState().candidates, candidateId, id);
  if (!candidate || !row?.live || running.has(id)) return;
  running.add(id);
  const stage = (status: "submitted" | "processing", detail: string) =>
    amend(candidateId, id, (item) => Object.assign(item.live!, { status, detail, at: new Date().toISOString() }));
  try {
    const { reading, ...kept } = await understand(row, { name: candidate.profile.name, email: candidate.profile.email }, stage);
    amend(candidateId, id, (item) => {
      item.failure = null;
      item.reading = reading;
      // The uploads are named nowhere after this, so storage forgets them (blobs.ts).
      Object.assign(item.live!, { ...kept, keys: [], status: "processed", detail: SAYS.ready, at: new Date().toISOString() });
    });
  } catch (error) {
    const known = error instanceof Ended || error instanceof ArchiveRejected || error instanceof RepositoryRejected;
    if (!known) console.error("The demo could not read a project.", error);
    amend(candidateId, id, (item) => {
      item.live!.at = new Date().toISOString();
      item.failure = {
        detail: known ? reasonIn(error) : SAYS.crashed,
        status: error instanceof ArchiveRejected ? "failed_security" : "failed_extraction",
        retryable: true,
      };
    });
  } finally {
    running.delete(id);
  }
}

/** A reading a reload cut off is started again once its tab has been quiet for the product's lease. */
export function resumeReadings(candidateId: string, rows: ProjectRow[]): void {
  for (const { id, live, failure } of rows) {
    if (live && !failure && live.status !== "processed" && Date.now() - Date.parse(live.at) > LIMITS.lease_seconds * 1000) void readProject(candidateId, id);
  }
}

/** What a new or retried project waits with. */
export const waiting = (keys: string[], detail = RECEIVED): NonNullable<ProjectRow["live"]> => ({
  status: "submitted", detail, at: new Date().toISOString(), keys, revision: null, units: [], gaps: [],
});

/** A reading with nothing in it yet; also what a prepared one starts from. */
export const record = (over: Partial<ProjectUnderstood>): ProjectUnderstood => ({
  summary: null,
  own_words: null,
  domains: [],
  technologies: [],
  findings: [],
  read_from: "Read from the uploaded files.",
  coverage: "Every file in the project was read.",
  files_not_read: [],
  files_read_in_part: [],
  limits: [],
  contribution: SAYS.contribution.no_history,
  ...over,
});

// ── The sample people's projects ────────────────────────────────────────────

const found = (statement: string, names: string[], path: string, location: string | null = null, kind = "implementation") => ({
  kind,
  statement,
  names,
  path,
  location,
});

export const SAMPLES: Record<string, ProjectUnderstood> = {
  "Ledger replay tool": record({
    summary: "Rebuilds account balances from stored events and lists where they differ from the ledger.",
    technologies: ["PostgreSQL", "Python"],
    findings: [
      found("Python source code", ["replay_events", "explain_difference"], "replay/engine.py", "line 14"),
      found("Database queries", [], "replay/store.py", "line 31"),
      found("Automated tests in Python", ["test_replay_is_repeatable"], "tests/test_engine.py", "line 9", "testing"),
      found("Project README", ["Why this exists", "Running a replay"], "README.md", "line 1", "documentation"),
    ],
  }),
  "Grocery pricing experiment": record({
    summary: "Compares sales between store groups that were given different prices.",
    technologies: ["Python", "pandas"],
    findings: [
      found("Statistical analysis", ["difference_in_means"], "analysis/price_test.ipynb", "cell 6"),
      found("Data table", ["store_group", "week", "units", "price"], "data/weekly_sales.csv", null, "data"),
      found("Document section", ["Design of the test", "What we found"], "report.docx", null, "documentation"),
    ],
  }),
  "dbt migration": record({
    summary: "Rebuilds client reports as tested dbt models.",
    technologies: ["SQL", "dbt"],
    findings: [
      found("SQL source code", ["orders", "customers"], "models/marts/orders.sql", "line 1"),
      found("Structured data or settings in YAML", ["not_null", "unique"], "models/schema.yml", null, "testing"),
      found("Project README", ["Running the models"], "README.md", "line 1", "documentation"),
    ],
  }),
  "Statement download": record({
    summary: "Lets a distributor download a monthly statement as a PDF.",
    technologies: ["Django", "Python"],
    findings: [
      found("REST API endpoints", ["GET /statements"], "billing/views.py", "line 22"),
      found("Automated tests in Python", ["test_statement_is_own"], "billing/tests.py", "line 11", "testing"),
    ],
  }),
  "Operations internship, Saltmarsh Distribution (example)": record({
    summary: "Notes and a daily tracker from a warehouse internship.",
    technologies: ["Excel"],
    findings: [
      found("Document section", ["Daily dispatch", "Weekly stock count"], "internship-report.docx", null, "documentation"),
      found("Spreadsheet sheet", ["Dispatch", "Date", "Route", "Cases", "Short"], "dispatch-tracker.xlsx", "sheet 1", "data"),
    ],
  }),
  "Weekly reconciliation sheet": record({
    summary: "Compares counted stock with the system and names the cause of each difference.",
    technologies: ["Excel"],
    findings: [
      found("Spreadsheet formulas", ["SUMIFS", "XLOOKUP"], "reconciliation.xlsx", null),
      found("Spreadsheet sheet", ["Week", "Item", "Counted", "System", "Difference", "Cause"], "reconciliation.xlsx", "sheet 1", "data"),
    ],
  }),
  "Rolling cash forecast": record({
    summary: "Forecasts the cash of a packaged food company thirteen weeks ahead and shows what moved since the last forecast.",
    domains: ["Data analysis"],
    findings: [
      found("Spreadsheet formulas", ["SUMIFS", "XLOOKUP", "EOMONTH"], "cash-forecast.xlsx", null, "engineering_domain"),
      found("Spreadsheet sheet", ["Forecast", "Week", "Receipts", "Payments", "Closing cash"], "cash-forecast.xlsx", "sheet 1", "data"),
      found("Document section", ["What the board reads each month"], "board-note.docx", "section 1", "engineering_domain"),
    ],
  }),
  "Supplier payment tracker": record({
    summary: "Lists supplier bills by due date and marks those that wait for a goods receipt or an approval.",
    domains: ["Data analysis"],
    findings: [
      found("Spreadsheet formulas", ["COUNTIFS", "XLOOKUP"], "supplier-payments.xlsx", null, "engineering_domain"),
      found("Spreadsheet sheet", ["Bills", "Supplier", "Due date", "Goods received", "Approved by"], "supplier-payments.xlsx", "sheet 1", "data"),
      found("Document section", ["How a bill is checked"], "steps.docx", "section 1", "engineering_domain"),
    ],
  }),
  "Bus delay dashboard": record({
    summary: "Shows which city bus routes run late, by hour and by day.",
    technologies: ["Excel", "SQL"],
    findings: [
      found("SQL source code", ["late_trips", "routes"], "queries/late_trips.sql", "line 1"),
      found("Spreadsheet formulas", ["COUNTIFS", "AVERAGEIFS"], "dashboard.xlsx", "sheet Summary"),
      found("Written document", ["Where the data comes from"], "notes.md", "line 1", "documentation"),
    ],
  }),
};

const JOHNS: Pick<ProjectRow, "name" | "description" | "repository_url" | "failure" | "reading">[] = [
  {
    name: "Small cluster in Terraform",
    description: "A small cluster in my own cloud account, with a pipeline that deploys a sample service and rolls back when the health check fails.",
    repository_url: "https://github.com/johndoe-sample/terraform-cluster",
    failure: null,
    reading: record({
      summary: "Creates a small container cluster and deploys one sample service to it.",
      technologies: ["AWS", "GitHub Actions", "Terraform"],
      findings: [
        found("Cloud infrastructure written as code", ["aws_ecs_cluster", "aws_ecs_service", "aws_lb"], "infra/main.tf", "line 1", "infrastructure"),
        found("Continuous integration workflow", ["plan", "deploy", "rollback"], ".github/workflows/release.yml", null, "infrastructure"),
        found("Project README", ["What this is", "What I would change"], "README.md", "line 1", "documentation"),
      ],
      read_from: "Read from the public repository at commit 4be1d07a92.",
      coverage: "Most of the files were read. The rest are listed with the reason.",
      files_not_read: [{ path: "docs/diagram.png", reason: "Pictures, sound and video are listed but not looked at or listened to." }],
      contribution: SAYS.contribution.sole_author,
    }),
  },
  {
    name: "Queue consumer sample",
    description: "A consumer that is safe to run twice on the same message.",
    repository_url: "https://github.com/johndoe-sample/queue-consumer",
    failure: { detail: SAYS.repository_gave_up, status: "failed_extraction", retryable: true },
    reading: record({
      summary: "Reads messages from a queue and ignores one it has already handled.",
      technologies: ["PostgreSQL", "Python"],
      findings: [
        found("Python source code", ["handle", "already_seen"], "consumer.py", "line 12"),
        found("Database queries", [], "store.py", "line 8"),
        found("Automated tests in Python", ["test_same_message_twice"], "tests/test_consumer.py", "line 5", "testing"),
      ],
      read_from: "Read from the public repository at commit 91c3e5f0ab.",
      contribution: SAYS.contribution.sole_author,
    }),
  },
];

/** A candidate's projects: the ones they changed here, else the sample ones. */
export function projectsOf(candidate: Candidate & { extra?: { projects?: ProjectRow[] } }): ProjectRow[] {
  if (candidate.extra?.projects) return candidate.extra.projects;
  const at = candidate.profile.resume?.updatedAt || new Date(Date.now() - 86_400_000).toISOString();
  const row = (index: number, over: Partial<ProjectRow> & Pick<ProjectRow, "name" | "description" | "reading">): ProjectRow => ({
    id: `proj-${candidate.id}-${index + 1}`,
    repository_url: null,
    submission_kind: over.repository_url ? "repository" : "files",
    files: over.repository_url ? [] : [{ filename: "project.zip", size_bytes: 240_000, family: "archive", label: "ZIP", supported: true }],
    created_at: at,
    started_at: at,
    failure: null,
    ...over,
  });
  const own = candidate.profile.projects.map((project, index) =>
    row(index, { name: project.name, description: project.about, reading: SAMPLES[project.name] ?? record({}) }),
  );
  return candidate.id === JOHN ? [...own, ...JOHNS.map((project, index) => row(own.length + index, project))] : own;
}
