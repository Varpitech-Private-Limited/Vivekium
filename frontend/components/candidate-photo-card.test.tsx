// @vitest-environment jsdom
//
// The candidate photo (owner 2026-12-21): image types and a size limit,
// checked before anything is uploaded.

import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

const http = vi.hoisted(() => ({ api: vi.fn(), apiDelete: vi.fn() }));
vi.mock("@/lib/api", async () => {
  const actual = await vi.importActual<typeof import("@/lib/api")>("@/lib/api");
  return { ...actual, ...http };
});
const upload = vi.hoisted(() => vi.fn());
vi.mock("@/lib/direct-upload", () => ({ uploadDirect: upload }));

import { CandidatePhotoCard, PHOTO_MAX_BYTES, validatePhoto } from "./candidate-photo-card";

afterEach(() => {
  cleanup();
  vi.clearAllMocks();
});

const image = (type: string, size: number) =>
  new File([new Uint8Array(size)], "me", { type });

describe("validatePhoto", () => {
  it("accepts JPEG, PNG and WebP up to 2 MB and nothing else", () => {
    expect(validatePhoto(image("image/jpeg", 10))).toBeNull();
    expect(validatePhoto(image("image/png", 10))).toBeNull();
    expect(validatePhoto(image("image/webp", 10))).toBeNull();
    expect(validatePhoto(image("image/gif", 10))).toMatch(/jpeg, png or webp/i);
    expect(validatePhoto(image("application/pdf", 10))).toMatch(/jpeg, png or webp/i);
    expect(validatePhoto(image("image/png", PHOTO_MAX_BYTES + 1))).toMatch(/2 MB/);
  });
});

describe("the photo card", () => {
  it("uploads a valid image as a candidate photo and saves it", async () => {
    upload.mockResolvedValue("upload-9");
    http.api.mockResolvedValue({ has_photo: true });
    render(<CandidatePhotoCard />);
    fireEvent.change(screen.getByLabelText(/photo \(jpeg/i), {
      target: { files: [image("image/png", 100)] },
    });
    await vi.waitFor(() => expect(http.api).toHaveBeenCalled());
    expect(upload).toHaveBeenCalledWith("candidate-photo", expect.any(File));
    const [path, options] = http.api.mock.calls[0];
    expect(path).toBe("/portal/me/photo");
    expect((options.formData as FormData).get("photo_upload_id")).toBe("upload-9");
  });

  it("refuses an oversized image without uploading", () => {
    render(<CandidatePhotoCard />);
    fireEvent.change(screen.getByLabelText(/photo \(jpeg/i), {
      target: { files: [image("image/jpeg", PHOTO_MAX_BYTES + 1)] },
    });
    expect(screen.getByText(/2 MB or smaller/)).toBeTruthy();
    expect(upload).not.toHaveBeenCalled();
  });
});
