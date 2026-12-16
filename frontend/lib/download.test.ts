// @vitest-environment jsdom
import { afterEach, describe, expect, it, vi } from "vitest";

const apiFetch = vi.hoisted(() => vi.fn());
vi.mock("@/lib/api", () => ({ apiFetch }));

import { REVOKE_AFTER_MS, downloadFile, filenameFromDisposition } from "./download";

afterEach(() => vi.useRealTimers());

describe("filenameFromDisposition", () => {
  it("reads the extended name first so non-ASCII names survive", () => {
    expect(
      filenameFromDisposition(
        `attachment; filename="report.pdf"; filename*=UTF-8''Ana%C3%AFs%20Reddy.pdf`,
      ),
    ).toBe("Anaïs Reddy.pdf");
  });
  it("falls back to the plain name, then to report.pdf", () => {
    expect(filenameFromDisposition(`attachment; filename="a.pdf"`)).toBe("a.pdf");
    expect(filenameFromDisposition(null)).toBe("report.pdf");
    expect(filenameFromDisposition(`attachment; filename*=UTF-8''%E0%A4%A`)).toBe("report.pdf");
  });
});

describe("downloadFile", () => {
  it("keeps the object URL alive after the click", async () => {
    vi.useFakeTimers();
    const revoke = vi.fn();
    URL.createObjectURL = vi.fn(() => "blob:x");
    URL.revokeObjectURL = revoke;
    apiFetch.mockResolvedValue(new Response("pdf", { status: 200 }));
    HTMLAnchorElement.prototype.click = vi.fn();
    await downloadFile("/r");
    expect(revoke).not.toHaveBeenCalled();
    vi.advanceTimersByTime(REVOKE_AFTER_MS);
    expect(revoke).toHaveBeenCalledWith("blob:x");
  });
});
