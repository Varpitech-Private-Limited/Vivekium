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

function filenameFromDisposition(header: string | null): string {
  const match = header?.match(/filename="([^"]+)"/);
  return match ? match[1] : "report.pdf";
}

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
  URL.revokeObjectURL(href);
}
