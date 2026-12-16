import { apiFetch } from "@/lib/api";

/** The server's sentence for a refused download, else a plain one. */
async function refusalSentence(res: Response): Promise<string> {
  try {
    const body = (await res.json()) as { detail?: unknown };
    if (typeof body.detail === "string" && body.detail) return body.detail;
  } catch (e) {
    if (!(e instanceof SyntaxError)) throw e;
  }
  return `The PDF could not be downloaded (status ${res.status}). Please try again.`;
}

/** RFC 5987 `filename*=UTF-8''...` first (non-ASCII names), then `filename="..."`. */
export function filenameFromDisposition(header: string | null): string {
  const extended = header?.match(/filename\*=UTF-8'[^']*'([^;]+)/i);
  if (extended) {
    try {
      return decodeURIComponent(extended[1].trim());
    } catch (e) {
      if (!(e instanceof URIError)) throw e;
    }
  }
  const match = header?.match(/filename="([^"]+)"/);
  return match ? match[1] : "report.pdf";
}

/** Some browsers start the save after the click returns; revoking at once cancels it. */
export const REVOKE_AFTER_MS = 60_000;

/**
 * The file is fetched, not navigated to: a navigation to a refusal (consent,
 * an integrity hold, an expired session) would save the error body as a ".pdf"
 * or show the browser's generic failure. A refusal throws the server's own
 * sentence.
 */
export async function downloadFile(path: string): Promise<void> {
  const res = await apiFetch(path);
  if (!res.ok) throw new Error(await refusalSentence(res));
  const blob = await res.blob();
  const href = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = href;
  anchor.download = filenameFromDisposition(res.headers.get("Content-Disposition"));
  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();
  setTimeout(() => URL.revokeObjectURL(href), REVOKE_AFTER_MS);
}
