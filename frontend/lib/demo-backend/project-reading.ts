// The demo's stand-in for reading a project (services/projects/pipeline.py):
// the same states, sentences and record shape. A project moves through its
// states by the time since it was added, so a reload does not lose its place.
// A ZIP's own file list is read in the browser; a link is not opened, and the
// record says so.
import type { ProjectUnderstood } from "@/components/project-understood";
import type { Candidate } from "@/lib/demo-sim/types";
import { JOHN } from "@/lib/demo-sim/seed";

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
}

const FETCHING_MS = 2_000;
const READING_MS = 5_000;
const READ_MS = 9_000;
const SUMMARY_MS = 13_000;

export const NOT_PUBLIC =
  "This repository is private, empty, or the link is wrong. Only public repositories can be read. If yours is private, download it from GitHub as a ZIP file and upload that instead.";
const OUTAGE =
  "We could not reach your repository after several tries. Check that the link is correct and the repository is public, then try again.";
export const BAD_ZIP = "The file could not be read as a ZIP. Make the ZIP again and upload it once more.";
const NOTHING_READ = "No file in this ZIP is of a kind we can read. Add the source files or documents of the project.";

/** The project as its owner sees it at this moment. */
export function projectOut(row: ProjectRow) {
  const { reading, failure, started_at, ...stored } = row;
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
  if (age < FETCHING_MS) return at("submitted", null);
  if (age < READING_MS) return at("processing", "Getting your project files.");
  if (failure) {
    return { ...at(failure.status, failure.detail), failure_code: "source_unavailable", can_retry: failure.retryable };
  }
  if (age < READ_MS) return at("processing", "Reading your project files.");
  const read = { understood: reading, processed_at: new Date(Date.parse(started_at) + READ_MS).toISOString() };
  if (age < SUMMARY_MS) {
    return {
      ...at("partially_processed", "Your project has been read. We are writing a short summary of it."),
      ...read,
      understood: { ...reading, summary: null },
    };
  }
  return { ...at("processed", "Your project has been read."), ...read };
}

const STATE: Record<string, string> = {
  submitted: "queued",
  processing: "analysing",
  partially_processed: "summary_only",
  processed: "ready",
};

/** What the hiring team is given (`context.recruiter_overview`). */
export function hiringEvidence(rows: ProjectRow[]) {
  const now = rows.map((row) => ({ row, out: projectOut(row) }));
  const stateOf = (status: string) => STATE[status] ?? "failed";
  const count = (state: string) => now.filter(({ out }) => stateOf(out.status) === state).length;
  return {
    projects: now.flatMap(({ row, out }) =>
      out.understood
        ? [
            {
              id: row.id,
              name: row.name,
              status: out.status,
              submission_kind: row.submission_kind,
              repository_url: row.repository_url,
              candidate_description: row.description,
              ownership_claim: "The candidate added this project as their own work.",
              ...out.understood,
              capabilities: [],
              claim_assessments: [],
              synthesis: null,
              evidence_strength: null,
              potential_gaps: [],
              validation_areas: out.status === "processed" ? ["Ask what they did themselves and what the team did."] : [],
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
      updated_at: out.processed_at ?? row.started_at,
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

// ── What a reading holds ────────────────────────────────────────────────────

const UPLOADED = "The project was uploaded as files, which carry no history of who did the work.";

const record = (over: Partial<ProjectUnderstood>): ProjectUnderstood => ({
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
  contribution: UPLOADED,
  ...over,
});

const found = (statement: string, names: string[], path: string, location: string | null = null, kind = "implementation") => ({
  kind,
  statement,
  names,
  path,
  location,
});

/** Extension to what the file is, for the kinds a demo ZIP is likely to hold. */
const KINDS: Record<string, string> = {
  py: "Python source code", js: "JavaScript source code", ts: "TypeScript source code", tsx: "TypeScript source code",
  jsx: "JavaScript source code", java: "Java source code", go: "Go source code", cs: "C# source code", sql: "SQL queries",
  r: "R source code", tf: "Cloud infrastructure written as code", yml: "Configuration", yaml: "Configuration", json: "Data or configuration",
  toml: "Configuration", html: "Web page", css: "Style sheet", md: "Written notes", txt: "Written notes", docx: "Document", pdf: "Document",
  odt: "Document", pptx: "Presentation", xlsx: "Spreadsheet", csv: "Data table", ipynb: "Notebook", step: "3D model (STEP)",
  stp: "3D model (STEP)", stl: "3D mesh (STL)", dxf: "Drawing (DXF)", ifc: "Building model (IFC)",
};
const PICTURES = new Set(["png", "jpg", "jpeg", "gif", "webp", "svg", "heic"]);
const IGNORED = /(^|\/)(node_modules|\.git|__pycache__|dist|build|\.venv)\//;

/** The file names in a ZIP, from its own directory, or null when it is not one. */
export function zipNames(bytes: ArrayBuffer): string[] | null {
  const view = new DataView(bytes);
  let end = bytes.byteLength - 22;
  while (end >= 0 && view.getUint32(end, true) !== 0x06054b50) end -= 1;
  if (end < 0) return null;
  const names: string[] = [];
  let at = view.getUint32(end + 16, true);
  for (let left = view.getUint16(end + 10, true); left > 0; left -= 1) {
    if (at + 46 > bytes.byteLength || view.getUint32(at, true) !== 0x02014b50) return null;
    const length = view.getUint16(at + 28, true);
    names.push(new TextDecoder().decode(new Uint8Array(bytes, at + 46, length)));
    at += 46 + length + view.getUint16(at + 30, true) + view.getUint16(at + 32, true);
  }
  return names.filter((name) => !name.endsWith("/"));
}

type Read = Pick<ProjectRow, "reading" | "failure">;

const fails = (detail: string, retryable: boolean): Read => ({
  failure: { detail, status: "failed_extraction", retryable },
  reading: record({}),
});

/** Read one uploaded ZIP by the names of the files in it. */
export function readZip(bytes: ArrayBuffer | null): Read {
  const names = bytes && zipNames(bytes);
  if (!names) return fails(BAD_ZIP, false);
  const extension = (name: string) => name.split(".").pop()?.toLowerCase() ?? "";
  const kept = names.filter((name) => !IGNORED.test(name));
  const read = kept.filter((name) => KINDS[extension(name)]);
  if (read.length === 0) return fails(NOTHING_READ, false);
  const skipped = kept.filter((name) => !KINDS[extension(name)]);
  return {
    failure: null,
    reading: record({
      findings: read.slice(0, 40).map((name) => {
        const base = name.split("/").pop() ?? name;
        return found(KINDS[extension(name)], [base.replace(/\.[^.]+$/, "")], name);
      }),
      coverage: skipped.length
        ? `${read.length >= skipped.length ? "Most" : "Some"} of the files were read. The rest are listed with the reason.`
        : "Every file in the project was read.",
      files_not_read: skipped.map((path) => ({
        path,
        reason: PICTURES.has(extension(path)) ? "Pictures are not read." : "Files of this kind are not read.",
      })),
      limits: ["This demo goes by the names of the files. The product opens each one and reads what is inside."],
    }),
  };
}

/** A link is not opened by the demo: a believable sample reading, marked as one. */
export function readRepository(url: string): Read {
  const repository = url.replace(/\/+$/, "").split("/").pop() ?? "project";
  if (/private/i.test(repository)) return fails(NOT_PUBLIC, true);
  return {
    failure: null,
    reading: record({
      summary: "A small service with its own tests and setup notes.",
      technologies: ["Docker", "FastAPI", "PostgreSQL", "Python"],
      findings: [
        found("REST API endpoints", ["GET /items", "POST /items"], "src/app.py", "line 18"),
        found("Database queries", [], "src/store.py", "line 9"),
        found("Error handling", [], "src/app.py", "line 41"),
        found("Automated tests in Python", ["test_create_item", "test_missing_item"], "tests/test_app.py", "line 7", "testing"),
        found("Continuous integration workflow", ["test"], ".github/workflows/ci.yml", null, "infrastructure"),
        found("Project README", ["Setup", "Running the tests"], "README.md", "line 1", "documentation"),
      ],
      read_from: "Read from the public repository.",
      limits: ["This is a sample reading. The demo does not open links; the product reads the real files."],
      contribution: "The recent public commit history names only the candidate.",
    }),
  };
}

// ── The sample people's projects ────────────────────────────────────────────

const SAMPLES: Record<string, ProjectUnderstood> = {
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
      found("Document", ["Design of the test", "What we found"], "report.docx", null, "documentation"),
    ],
  }),
  "dbt migration": record({
    summary: "Rebuilds client reports as tested dbt models.",
    technologies: ["SQL", "dbt"],
    findings: [
      found("SQL queries", ["orders", "customers"], "models/marts/orders.sql", "line 1"),
      found("Data tests", ["not_null", "unique"], "models/schema.yml", null, "testing"),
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
      found("Document", ["Daily dispatch", "Weekly stock count"], "internship-report.docx", null, "documentation"),
      found("Spreadsheet columns", ["Dispatch", "Date", "Route", "Cases", "Short"], "dispatch-tracker.xlsx", "sheet 1", "data"),
    ],
  }),
  "Weekly reconciliation sheet": record({
    summary: "Compares counted stock with the system and names the cause of each difference.",
    technologies: ["Excel"],
    findings: [
      found("Spreadsheet formulas", ["SUMIFS", "XLOOKUP"], "reconciliation.xlsx", null),
      found("Spreadsheet columns", ["Week", "Item", "Counted", "System", "Difference", "Cause"], "reconciliation.xlsx", "sheet 1", "data"),
    ],
  }),
  "Bus delay dashboard": record({
    summary: "Shows which city bus routes run late, by hour and by day.",
    technologies: ["Excel", "SQL"],
    findings: [
      found("SQL queries", ["late_trips", "routes"], "queries/late_trips.sql", "line 1"),
      found("Spreadsheet formulas", ["COUNTIFS", "AVERAGEIFS"], "dashboard.xlsx", "sheet Summary"),
      found("Written notes", ["Where the data comes from"], "notes.md", "line 1", "documentation"),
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
      files_not_read: [{ path: "docs/diagram.png", reason: "Pictures are not read." }],
      contribution: "The recent public commit history names only the candidate.",
    }),
  },
  {
    name: "Queue consumer sample",
    description: "A consumer that is safe to run twice on the same message.",
    repository_url: "https://github.com/johndoe-sample/queue-consumer",
    failure: { detail: OUTAGE, status: "failed_extraction", retryable: true },
    reading: record({
      summary: "Reads messages from a queue and ignores one it has already handled.",
      technologies: ["PostgreSQL", "Python"],
      findings: [
        found("Python source code", ["handle", "already_seen"], "consumer.py", "line 12"),
        found("Database queries", [], "store.py", "line 8"),
        found("Automated tests in Python", ["test_same_message_twice"], "tests/test_consumer.py", "line 5", "testing"),
      ],
      read_from: "Read from the public repository at commit 91c3e5f0ab.",
      contribution: "The recent public commit history names only the candidate.",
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
