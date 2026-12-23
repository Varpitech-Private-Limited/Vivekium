// @vitest-environment jsdom
//
// The candidate Projects section (Project Evidence Intelligence, 2026-09-01).
// The load-bearing claims: projects are optional and read as optional, the
// retention promise comes from the SERVER so the UI cannot drift from what
// the pipeline does, the 100-word ceiling is visible while typing, and no
// affordance implies a stored original.

import { act, cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

const api = vi.hoisted(() => ({
  apiGet: vi.fn(),
  apiPost: vi.fn(),
  apiDelete: vi.fn(),
  apiUpload: vi.fn(),
}));
vi.mock("@/lib/api", async () => ({
  ...(await vi.importActual<typeof import("@/lib/api")>("@/lib/api")),
  ...api,
}));
const uploadDirect = vi.hoisted(() => vi.fn());
vi.mock("@/lib/direct-upload", () => ({ uploadDirect }));
vi.mock("@/components/ui/toast", () => ({
  useToast: () => ({ toast: vi.fn() }),
}));

import { ApiError } from "@/lib/api";
import { ProjectsSection } from "./projects-section";

afterEach(() => {
  cleanup();
  vi.clearAllMocks();
});

const LIMITS = {
  max_projects: 10,
  max_files: 20,
  max_file_bytes: 25 * 1024 * 1024,
  max_total_bytes: 100 * 1024 * 1024,
  max_unpacked_bytes: 200 * 1024 * 1024,
  description_max_words: 100,
  supported_repository_hosts: ["github.com"],
};

const RETENTION =
  "Adding projects is optional. Your original files are deleted once the record is saved.";

const UNDERSTOOD = {
  summary: null,
  own_words: null,
  domains: [],
  technologies: ["Excel"],
  findings: [
    { kind: "implementation", statement: "Spreadsheet formulas", names: ["NPV", "IRR"], path: "model.xlsx", location: "sheet 1" },
  ],
  read_from: "Read from the uploaded files.",
  coverage: "Some of the files were read. The rest are listed with the reason.",
  files_not_read: [{ path: "photo.png", reason: "Pictures are not read." }],
  files_read_in_part: [],
  limits: [],
  contribution: "The project was uploaded as files, which carry no history of who did the work.",
};

describe("candidate projects section", () => {
  it("renders the server's retention notice, never a local promise", async () => {
    api.apiGet.mockResolvedValue({
      retention_notice: RETENTION,
      limits: LIMITS,
      projects: [],
    });
    render(<ProjectsSection />);
    await waitFor(() =>
      expect(screen.getByText(RETENTION)).toBeTruthy()
    );
    // Optionality is stated, and no download affordance exists for originals.
    expect(screen.queryByText(/download/i)).toBeNull();
  });

  it("shows an empty state that invites but never demands", async () => {
    api.apiGet.mockResolvedValue({
      retention_notice: RETENTION,
      limits: LIMITS,
      projects: [],
    });
    render(<ProjectsSection />);
    await waitFor(() =>
      expect(screen.getByRole("button", { name: /add project/i })).toBeTruthy()
    );
    expect(screen.getByText(/no projects yet/i)).toBeTruthy();
  });

  it("renders a processed project with its status word", async () => {
    api.apiGet.mockResolvedValue({
      retention_notice: RETENTION,
      limits: LIMITS,
      projects: [
        {
          id: "p1",
          name: "Garage System",
          description: "d",
          repository_url: "https://github.com/x/garage",
          submission_kind: "repository",
          status: "processed",
          status_detail: "Project evidence is ready.",
          failure_code: null,
          can_retry: false,
          files: [],
          created_at: "2026-09-01T00:00:00Z",
          processed_at: "2026-09-01T00:05:00Z",
        },
      ],
    });
    render(<ProjectsSection />);
    await waitFor(() => expect(screen.getByText("Garage System")).toBeTruthy());
    expect(screen.getByText("Read")).toBeTruthy();
    expect(screen.getByText(/github\.com\/x\/garage/)).toBeTruthy();
  });

  it("offers a retry only for retryable states", async () => {
    api.apiGet.mockResolvedValue({
      retention_notice: RETENTION,
      limits: LIMITS,
      projects: [
        {
          id: "p2",
          name: "Broken Upload",
          description: "d",
          repository_url: null,
          submission_kind: "files",
          status: "failed_extraction",
          status_detail: "No readable content was found in this submission.",
          failure_code: "nothing_extractable",
          can_retry: true,
          files: [
            {
              filename: "notes.rar",
              size_bytes: 10,
              family: "archive",
              label: "RAR",
              supported: false,
            },
          ],
          created_at: "2026-09-01T00:00:00Z",
          processed_at: null,
        },
      ],
    });
    render(<ProjectsSection />);
    await waitFor(() =>
      expect(screen.getByRole("button", { name: "Retry" })).toBeTruthy()
    );
    expect(screen.getByText("No readable content was found in this submission.")).toBeTruthy();
    expect(screen.getByRole("button", { name: "Remove" })).toBeTruthy();
  });

  it("shows what was understood, where it was found, and what was not read", async () => {
    api.apiGet.mockResolvedValue({
      retention_notice: RETENTION,
      limits: LIMITS,
      projects: [
        {
          id: "p3",
          name: "Cash model",
          description: "d",
          repository_url: null,
          status: "processed",
          status_detail: "Your project has been read.",
          can_retry: false,
          files: [{ filename: "model.zip", size_bytes: 1, family: "archive", label: "ZIP", supported: true }],
          understood: UNDERSTOOD,
          created_at: "2026-09-01T00:00:00Z",
          processed_at: "2026-09-01T00:05:00Z",
        },
      ],
    });
    render(<ProjectsSection />);
    fireEvent.click(await screen.findByText("What we understood from it"));
    expect(screen.getByText("Spreadsheet formulas: NPV, IRR")).toBeTruthy();
    expect(screen.getByText("model.xlsx")).toBeTruthy();
    expect(screen.getByText("photo.png")).toBeTruthy();
    expect(screen.getByText(/Pictures are not read/)).toBeTruthy();
    expect(screen.getByText(/carry no history/)).toBeTruthy();
  });

  it("uploads a ZIP with its real progress, then the next project can be added", async () => {
    api.apiGet.mockResolvedValue({ retention_notice: RETENTION, limits: LIMITS, projects: [] });
    let finish: (id: string) => void = () => {};
    uploadDirect.mockImplementation((_kind, _file, onProgress) => {
      onProgress(40);
      return new Promise((resolve) => (finish = resolve));
    });
    api.apiUpload.mockResolvedValue({});
    render(<ProjectsSection />);
    fireEvent.click(await screen.findByRole("button", { name: "Add project" }));
    expect(screen.getByText(/private, download it from GitHub as a ZIP/)).toBeTruthy();
    expect(screen.getByText(/larger than 200 MB once unpacked is refused/)).toBeTruthy();
    fireEvent.change(screen.getByLabelText("Project name"), { target: { value: "Gearbox" } });
    fireEvent.change(screen.getByLabelText("What it is and what you did"), { target: { value: "A gearbox." } });
    const zip = new File(["PK"], "gearbox.zip", { type: "application/zip" });
    fireEvent.change(screen.getByLabelText("Project ZIP file"), { target: { files: [zip] } });
    fireEvent.click(screen.getByRole("button", { name: "Add project" }));
    const bar = await screen.findByRole("progressbar", { name: "Upload progress" });
    expect((bar as HTMLProgressElement).value).toBe(40);
    await act(async () => finish("upl-1"));
    const sent = api.apiUpload.mock.calls[0][1] as FormData;
    expect(sent.getAll("file_upload_ids")).toEqual(["upl-1"]);
    expect(await screen.findByRole("button", { name: "Add project" })).toBeTruthy();
    expect(screen.queryByLabelText("Project name")).toBeNull();
  });
});

describe("the analysis poll", () => {
  afterEach(() => vi.useRealTimers());

  it.each([
    [503, true],
    [404, false],
  ])("after a %i keeps asking: %s", async (status, again) => {
    vi.useFakeTimers();
    api.apiGet
      .mockResolvedValueOnce({
        retention_notice: RETENTION,
        limits: LIMITS,
        projects: [{ id: "p1", name: "Garage", status: "processing", files: [] }],
      })
      .mockRejectedValue(new ApiError(status, null));
    render(<ProjectsSection />);
    await act(() => vi.advanceTimersByTimeAsync(0));
    await act(() => vi.advanceTimersByTimeAsync(5_000));
    expect(api.apiGet).toHaveBeenCalledTimes(2);
    await act(() => vi.advanceTimersByTimeAsync(5_000));
    expect(api.apiGet).toHaveBeenCalledTimes(2);
    await act(() => vi.advanceTimersByTimeAsync(120_000));
    expect(api.apiGet.mock.calls.length > 2).toBe(again);
  });
});
