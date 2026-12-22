// @vitest-environment jsdom
//
// The recruiter's view of a stored recording, after the single-mode change
// (Phase 3, 2026-09-24): there is no "mode" to report for a new session, and
// a recording made as a video interview before that says what it is.

import { act, cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { VideoAccess } from "@/lib/types";

const { apiGet, apiPost, toastApi } = vi.hoisted(() => ({
  apiGet: vi.fn(),
  apiPost: vi.fn(),
  // Stable across renders, as the real hook's `toast` is: the section lists it
  // in an effect's dependency array.
  toastApi: { toast: vi.fn() },
}));

vi.mock("@/lib/api", async () => ({
  ...(await vi.importActual<typeof import("@/lib/api")>("@/lib/api")),
  apiGet,
  apiPost,
}));
vi.mock("@/components/ui/toast", () => ({ useToast: () => toastApi }));

import { ApiError } from "@/lib/api";
import { AssessmentVideoSection, LEGACY_FORMAT_NOTE } from "./assessment-video-section";

function access(overrides: Partial<VideoAccess> = {}): VideoAccess {
  return {
    job_candidate_link_id: "link-1",
    recording_id: "recording-1",
    assessment_mode: "conversational",
    assessment_mode_label: "Conversational",
    video_status: "Ready",
    video_status_detail: "The assessment video is ready to preview.",
    video_stage: "ready",
    video_stage_detail: "The assessment video is ready to preview.",
    last_reported_at: null,
    duration_seconds: 1840,
    compressed_size_bytes: 1000,
    preview_available: true,
    download_available: false,
    download_blocked_reason: null,
    can_retry: false,
    ...overrides,
  };
}

afterEach(() => {
  cleanup();
  vi.clearAllMocks();
  vi.unstubAllGlobals();
});

describe("AssessmentVideoSection", () => {
  it("names no mode for a session taken in the one mode there is", async () => {
    apiGet.mockResolvedValue(access());
    render(<AssessmentVideoSection canDownload linkId="link-1" />);
    expect(await screen.findByText("Ready")).toBeTruthy();
    expect(screen.queryByText("Assessment mode")).toBeNull();
    expect(screen.queryByText("Conversational")).toBeNull();
    expect(screen.queryByText(LEGACY_FORMAT_NOTE)).toBeNull();
  });

  it("says a recording made as a video interview is from an earlier format", async () => {
    apiGet.mockResolvedValue(
      access({ assessment_mode: "video_interview", assessment_mode_label: "Video interview" })
    );
    render(<AssessmentVideoSection canDownload linkId="link-1" />);
    expect(await screen.findByText(LEGACY_FORMAT_NOTE)).toBeTruthy();
    // The recording itself is still offered, exactly as before.
    expect(screen.getByRole("button", { name: /Preview video/i })).toBeTruthy();
  });

  it("names no mode when no session was ever started", async () => {
    apiGet.mockResolvedValue(
      access({
        recording_id: null,
        assessment_mode: null,
        assessment_mode_label: "Not started",
        video_status: "No recording",
        video_status_detail: "No video was recorded for this assessment.",
        video_stage: "missing",
        video_stage_detail: "No video was recorded for this assessment.",
        duration_seconds: null,
        preview_available: false,
      })
    );
    render(<AssessmentVideoSection canDownload linkId="link-1" />);
    expect(await screen.findByText("No video was recorded for this assessment.")).toBeTruthy();
    expect(screen.queryByText("Not started")).toBeNull();
  });
  it("says plainly when processing has stalled and offers no retry the server would refuse", async () => {
    apiGet.mockResolvedValue(
      access({
        video_status: "Processing",
        video_stage: "stalled",
        video_stage_detail: "Processing has not reported progress for longer than it should.",
        last_reported_at: "2026-11-01T01:00:00Z",
        preview_available: false,
        duration_seconds: null,
      })
    );
    render(<AssessmentVideoSection canDownload linkId="link-1" />);
    expect(await screen.findByText(/has not reported progress/)).toBeTruthy();
    expect(screen.getByText(/Last updated/)).toBeTruthy();
    expect(screen.queryByRole("button", { name: /Retry processing/i })).toBeNull();
    expect(screen.queryByRole("button", { name: /Preview video/i })).toBeNull();
  });

  it("offers retry for a failed recording and explains a withheld download", async () => {
    apiGet.mockResolvedValue(
      access({
        video_status: "Failed",
        video_stage: "failed",
        video_stage_detail: "Processing this recording did not complete. Use Retry processing.",
        preview_available: false,
        can_retry: true,
      })
    );
    render(<AssessmentVideoSection canDownload linkId="link-1" />);
    expect(await screen.findByRole("button", { name: /Retry processing/i })).toBeTruthy();
    cleanup();
    apiGet.mockResolvedValue(
      access({ download_available: false, download_blocked_reason: "view-only retention" })
    );
    render(<AssessmentVideoSection canDownload linkId="link-1" />);
    expect(await screen.findByText("view-only retention")).toBeTruthy();
    expect(screen.queryByRole("button", { name: /Download video/i })).toBeNull();
  });

  it("loads the video into memory, shows the wait, plays the blob and revokes it on unmount", async () => {
    apiGet.mockResolvedValue(access());
    apiPost.mockResolvedValue({ url: "https://s3.example/v.mp4", expires_in_seconds: 60, disposition: "inline" });
    let finish: (r: Response) => void = () => undefined;
    const fetchMock = vi.fn(() => new Promise<Response>((resolve) => (finish = resolve)));
    vi.stubGlobal("fetch", fetchMock);
    const createObjectURL = vi.fn(() => "blob:video-1");
    const revokeObjectURL = vi.fn();
    vi.stubGlobal("URL", Object.assign(URL, { createObjectURL, revokeObjectURL }));

    const { container, unmount } = render(<AssessmentVideoSection canDownload linkId="link-1" />);
    fireEvent.click(await screen.findByRole("button", { name: /Preview video/i }));

    expect(await screen.findByText(/Loading the video/)).toBeTruthy();
    expect(apiPost).toHaveBeenCalledWith("/videos/links/link-1/preview");
    expect(fetchMock).toHaveBeenCalledWith(
      "https://s3.example/v.mp4",
      expect.objectContaining({ cache: "no-store" }),
    );

    finish(new Response(new Blob(["mp4"], { type: "video/mp4" })));
    await waitFor(() => expect(container.querySelector("video")?.getAttribute("src")).toBe("blob:video-1"));
    expect(screen.queryByText(/Loading the video/)).toBeNull();

    unmount();
    expect(revokeObjectURL).toHaveBeenCalledWith("blob:video-1");
  });

  it("says the video could not be loaded when the fetch is refused", async () => {
    apiGet.mockResolvedValue(access());
    apiPost.mockResolvedValue({ url: "https://s3.example/v.mp4", expires_in_seconds: 60, disposition: "inline" });
    vi.stubGlobal("fetch", vi.fn(async () => new Response("", { status: 403 })));
    const { container } = render(<AssessmentVideoSection canDownload linkId="link-1" />);
    fireEvent.click(await screen.findByRole("button", { name: /Preview video/i }));
    await waitFor(() =>
      expect(toastApi.toast).toHaveBeenCalledWith(
        expect.objectContaining({ description: "The video could not be loaded." }),
      ),
    );
    expect(container.querySelector("video")).toBeNull();
  });
});

describe("the processing poll", () => {
  const VIDEO_POLL_MS = 15_000;
  beforeEach(() => vi.useFakeTimers());
  afterEach(() => vi.useRealTimers());

  const working = () => access({ video_stage: "compressing", video_stage_detail: "Working on it." });

  it.each([
    [503, true],
    [404, false],
  ])("after a %i keeps asking: %s", async (status, again) => {
    apiGet.mockResolvedValueOnce(working()).mockRejectedValue(new ApiError(status, null));
    render(<AssessmentVideoSection canDownload linkId="link-1" />);
    await act(() => vi.advanceTimersByTimeAsync(0));
    await act(() => vi.advanceTimersByTimeAsync(VIDEO_POLL_MS));
    expect(apiGet).toHaveBeenCalledTimes(2);
    // A failed read waits longer than one period, a refused one for ever.
    await act(() => vi.advanceTimersByTimeAsync(VIDEO_POLL_MS));
    expect(apiGet).toHaveBeenCalledTimes(2);
    await act(() => vi.advanceTimersByTimeAsync(120_000));
    expect(apiGet.mock.calls.length > 2).toBe(again);
  });

  it("drops a poll answer for the recording that was left", async () => {
    let late: (value: VideoAccess) => void = () => undefined;
    apiGet
      .mockResolvedValueOnce(working())
      .mockImplementationOnce(() => new Promise((resolve) => (late = resolve)))
      .mockResolvedValue(access({ video_stage_detail: "Recording of B." }));
    const { rerender } = render(<AssessmentVideoSection canDownload linkId="a" />);
    await act(() => vi.advanceTimersByTimeAsync(0));
    await act(() => vi.advanceTimersByTimeAsync(VIDEO_POLL_MS));
    rerender(<AssessmentVideoSection canDownload linkId="b" />);
    await act(() => vi.advanceTimersByTimeAsync(0));

    await act(async () => late(access({ video_stage_detail: "Recording of A." })));
    expect(screen.getByText("Recording of B.")).toBeTruthy();
  });
});

describe("the player a row's Video button opens", () => {
  const created = vi.fn(() => "blob:viewing-copy");
  const revoked = vi.fn();
  beforeEach(() => {
    created.mockClear();
    revoked.mockClear();
    vi.stubGlobal("URL", Object.assign(URL, { createObjectURL: created, revokeObjectURL: revoked }));
    apiPost.mockResolvedValue({ url: "https://media.test/v", expires_in_seconds: 60, disposition: "inline", filename: null });
  });

  it("loads the video by itself, shows how far it is, and lets the copy go when it closes", async () => {
    apiGet.mockResolvedValue(access());
    let send!: ReadableStreamDefaultController<Uint8Array>;
    const body = new ReadableStream<Uint8Array>({ start: (controller) => void (send = controller) });
    const fetched = vi.fn().mockResolvedValue(new Response(body, { headers: { "Content-Length": "4" } }));
    vi.stubGlobal("fetch", fetched);
    const { container, unmount } = render(<AssessmentVideoSection player canDownload linkId="link-1" />);
    const bar = (await screen.findByRole("progressbar", { name: "Video loading" })) as HTMLProgressElement;
    await waitFor(() => expect(fetched).toHaveBeenCalled());
    await act(async () => send.enqueue(new Uint8Array(2)));
    await waitFor(() => expect(bar.value).toBe(0.5));
    await act(async () => {
      send.enqueue(new Uint8Array(2));
      send.close();
    });
    await waitFor(() => expect(container.querySelector("video")?.getAttribute("src")).toBe("blob:viewing-copy"));
    // No copy reaches the browser's cache, and none outlives the player.
    expect(fetched.mock.calls[0][1]).toMatchObject({ cache: "no-store" });
    expect(fetched).toHaveBeenCalledTimes(1);
    unmount();
    expect(revoked).toHaveBeenCalledWith("blob:viewing-copy");
  });

  it("asks for nothing while the recording is still being prepared", async () => {
    apiGet.mockResolvedValue(
      access({ video_status: "Processing", video_stage: "compressing", video_stage_detail: "The recording is being converted to a playable video.", preview_available: false }),
    );
    render(<AssessmentVideoSection player canDownload linkId="link-1" />);
    expect(await screen.findByText("The recording is being converted to a playable video.")).toBeTruthy();
    expect(apiPost).not.toHaveBeenCalled();
  });
});
