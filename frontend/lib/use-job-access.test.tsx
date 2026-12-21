// @vitest-environment jsdom
//
// The per-job answer: no until it is known, never one job's answer under
// another's id, and never a loop of refusals.
import { act, cleanup, renderHook, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, expect, it, vi } from "vitest";

const api = vi.hoisted(() => ({ apiGet: vi.fn() }));
vi.mock("@/lib/api", () => api);
const session = vi.hoisted(() => ({ capabilities: ["publish_job"] }));
vi.mock("@/lib/use-permissions", () => ({
  usePermissions: () => ({ can: () => true, capabilities: session.capabilities }),
}));

import { useJobAccess } from "./use-job-access";

const answer = (...permissions: string[]) => ({ permissions, job_role: "recruiter", reach: "assigned" });
const failure = (status: number) => Object.assign(new Error("Not found"), { status });
const show = (id = "j1") => renderHook(({ jobId }) => useJobAccess(jobId), { initialProps: { jobId: id } });

beforeEach(() => {
  api.apiGet.mockReset();
  session.capabilities = ["publish_job"];
});
afterEach(cleanup);

it("says no until the server answers, whatever the account holds", async () => {
  let finish: (value: unknown) => void = () => undefined;
  api.apiGet.mockReturnValue(new Promise((resolve) => (finish = resolve)));
  const { result } = show();
  expect(result.current.loading).toBe(true);
  expect(result.current.can("publish_job")).toBe(false);
  await act(async () => finish(answer("publish_job")));
  expect(result.current.can("publish_job")).toBe(true);
  expect(result.current.can("download_reports")).toBe(false);
});

it("never shows one job's answer for the next", async () => {
  api.apiGet.mockResolvedValueOnce(answer("publish_job"));
  const { result, rerender } = show();
  await waitFor(() => expect(result.current.can("publish_job")).toBe(true));
  api.apiGet.mockReturnValue(new Promise(() => undefined));
  rerender({ jobId: "j2" });
  expect(result.current.can("publish_job")).toBe(false);
  expect(result.current.loading).toBe(true);
});

it("asks again when the account's permissions are read again, but not after a refusal", async () => {
  api.apiGet.mockResolvedValue(answer("publish_job"));
  const { result, rerender } = show();
  await waitFor(() => expect(result.current.loading).toBe(false));
  api.apiGet.mockRejectedValue(failure(404));
  session.capabilities = [];
  rerender({ jobId: "j1" });
  await waitFor(() => expect(result.current.missing).toBe(true));
  expect(result.current.can("publish_job")).toBe(false);
  // A refusal refreshes the list again; asking once more would go round forever.
  session.capabilities = [];
  rerender({ jobId: "j1" });
  expect(api.apiGet).toHaveBeenCalledTimes(2);
  api.apiGet.mockResolvedValue(answer("publish_job"));
  act(() => result.current.reload());
  await waitFor(() => expect(result.current.can("publish_job")).toBe(true));
});

it("keeps the last answer through a dropped connection, and says so", async () => {
  api.apiGet.mockResolvedValueOnce(answer("publish_job"));
  const { result } = show();
  await waitFor(() => expect(result.current.loading).toBe(false));
  api.apiGet.mockRejectedValue(failure(503));
  act(() => result.current.reload());
  await waitFor(() => expect(result.current.error).toBe("Not found"));
  expect(result.current.can("publish_job")).toBe(true);
});
