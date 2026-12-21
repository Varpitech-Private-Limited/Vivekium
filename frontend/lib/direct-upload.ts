/**
 * Uploads straight to storage (rebuild phase 3, task 3.7).
 *
 * A file never travels in a request to the API: a function's request body is
 * capped at 6 MB. Instead the browser
 *   1. declares the file (name, type, size) and gets a short-lived link signed
 *      for exactly that size and type,
 *   2. PUTs the bytes to storage on that link, with byte-level progress,
 *   3. waits while the API checks the bytes on arrival (type, size, signature),
 *   4. names the returned upload id in the request that uses the file.
 *
 * A file the checks refuse rejects with the server's sentence, so the caller
 * shows it exactly as it showed an in-request refusal before.
 */
import { ApiError, apiGet, apiPost } from "./api";

export type UploadKind =
  | "resume"
  | "sourced-resume"
  | "compliance-document"
  | "project-file"
  | "chat-attachment"
  | "kpi-file"
  | "company-logo"
  | "candidate-photo";

export interface SignedUpload {
  url: string;
  headers: Record<string, string>;
}

interface UploadLink extends SignedUpload {
  upload_id: string;
}

interface UploadState {
  state: "pending" | "ready" | "rejected";
  message: string | null;
}

/** How long to wait for the arrival check, and how often to ask. */
const CHECK_POLL_MS = 1000;
const CHECK_TIMEOUT_MS = 60_000;

const wait = (ms: number) => new Promise((resolve) => setTimeout(resolve, ms));

/**
 * PUT one body to a signed storage link. XHR rather than fetch only because
 * fetch cannot report upload progress. No cookies: the signature is the grant.
 */
export function putToStorage(
  link: SignedUpload,
  body: Blob,
  onProgress?: (percent: number) => void,
): Promise<void> {
  return new Promise((resolve, reject) => {
    const request = new XMLHttpRequest();
    request.open("PUT", link.url);
    for (const [name, value] of Object.entries(link.headers)) {
      request.setRequestHeader(name, value);
    }
    request.upload.onprogress = (event) => {
      if (event.lengthComputable && onProgress) {
        onProgress(Math.min(99, Math.round((event.loaded / event.total) * 100)));
      }
    };
    request.onerror = () =>
      reject(new ApiError(0, null, "Network error. Check your connection and retry."));
    request.onabort = () => reject(new ApiError(0, null, "Upload cancelled. Please retry."));
    request.onload = () => {
      if (request.status < 200 || request.status >= 300) {
        reject(new ApiError(request.status, null, "The file could not be uploaded. Please retry."));
        return;
      }
      onProgress?.(100);
      resolve();
    };
    request.send(body);
  });
}

/** Upload one file and return its id once its arrival checks passed. */
export async function uploadDirect(
  kind: UploadKind,
  file: File,
  onProgress?: (percent: number) => void,
): Promise<string> {
  const contentType = file.type || "application/octet-stream";
  const link = await apiPost<UploadLink>(`/uploads/${kind}`, {
    filename: file.name,
    content_type: contentType,
    size_bytes: file.size,
  });
  await putToStorage(
    { url: link.url, headers: { ...link.headers, "Content-Type": contentType } },
    file,
    onProgress,
  );
  const deadline = Date.now() + CHECK_TIMEOUT_MS;
  for (;;) {
    const checked = await apiGet<UploadState>(`/uploads/${link.upload_id}`);
    if (checked.state === "ready") return link.upload_id;
    if (checked.state === "rejected") {
      throw new ApiError(422, null, checked.message ?? "This file could not be accepted.");
    }
    if (Date.now() >= deadline) {
      throw new ApiError(0, null, "The file is still being checked. Please try again in a moment.");
    }
    await wait(CHECK_POLL_MS);
  }
}
