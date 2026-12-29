// Where a resume opens: the authorized proxy route, never a storage URL.

import { API_BASE } from "@/lib/api";

/** How the document can be presented in-browser. */
type ResumeKind = "framable" | "word" | "unsupported";

const WORD_EXTENSIONS = ["doc", "docx", "dot", "dotx", "odt", "rtf"];
const FRAMABLE_EXTENSIONS = ["pdf", "png", "jpg", "jpeg", "gif", "webp", "txt"];
const UNSUPPORTED_EXTENSIONS = [
  "xls",
  "xlsx",
  "ppt",
  "pptx",
  "zip",
  "rar",
  "7z",
];

export interface ResumeDescriptor {
  fileName: string;
  extension: string;
  kind: ResumeKind;
}

/**
 * Derive a display filename and a preview strategy from a storage URL.
 * Legacy `raw` uploads are frequently extension-less, those are optimistic
 * framing attempts, guarded by the load/timeout fallback below.
 */
/**
 * Preview strategy for a stored MIME type, when the filename cannot decide.
 *
 * Private-storage object names carry no extension, so a DOCX whose original
 * filename was not recorded used to be classified "framable" and handed to an
 * iframe, which renders nothing. The MIME type recorded at upload is the more
 * reliable signal and is checked first.
 */
export function kindFromMimeType(mimeType?: string | null): ResumeKind | null {
  const value = (mimeType ?? "").toLowerCase().split(";")[0].trim();
  if (!value) return null;
  if (
    value === "application/msword" ||
    value === "application/rtf" ||
    value === "text/rtf" ||
    value.startsWith("application/vnd.openxmlformats-officedocument.wordprocessing") ||
    value === "application/vnd.oasis.opendocument.text"
  )
    return "word";
  if (value === "application/pdf" || value.startsWith("image/") || value === "text/plain")
    return "framable";
  return "unsupported";
}

export function describeResumeUrl(url: string): ResumeDescriptor {
  let pathname = url;
  try {
    pathname = new URL(url, "https://resume.local").pathname;
  } catch {
    // Not an absolute URL, fall back to treating the whole string as a path.
  }

  const lastSegment = pathname.split("/").filter(Boolean).pop() ?? "resume";
  let fileName = lastSegment;
  try {
    fileName = decodeURIComponent(lastSegment);
  } catch {
    // Malformed percent-encoding, keep the raw segment.
  }

  const extension = fileName.includes(".")
    ? (fileName.split(".").pop() ?? "").toLowerCase()
    : "";

  let kind: ResumeKind = "framable";
  if (WORD_EXTENSIONS.includes(extension)) kind = "word";
  else if (UNSUPPORTED_EXTENSIONS.includes(extension)) kind = "unsupported";
  else if (extension && !FRAMABLE_EXTENSIONS.includes(extension))
    kind = "unsupported";

  return { fileName, extension, kind };
}

/**
 * The authorized proxy URL for opening a resume in a NEW TAB.
 *
 * The brief's Resume Link column is a direct tap that opens the resume in a
 * tab, which means the href has to be something a browser can navigate to on
 * its own. It is never the storage object: that is an `s3://` reference no
 * browser fetches, and a bucket name and an object key must not cross an API
 * boundary. It is one of two authenticated routes:
 *
 *   word -> resume-preview, which renders the DOCX server-side as HTML,
 *           because a browser cannot display a Word document and a tab
 *           handed the raw bytes silently turns the tap into a download.
 *   everything else -> resume-file, which streams the bytes and lets the
 *           browser's own PDF and image viewers do their job.
 *
 * Both re-authorize on every request and both are same-origin, so the session
 * cookie is the only credential. The address carries no token: a remembered
 * or copied link opens nothing without a session that may see the profile.
 *
 * Returns null when there is no profile to read through, which is the row
 * that has no resume: the caller renders a disabled control rather than an
 * href that 404s.
 */
export function resumeTabUrl({
  profileId,
  resumeFileName,
  resumeMimeType,
}: {
  profileId?: string | null;
  resumeFileName?: string | null;
  resumeMimeType?: string | null;
}): string | null {
  if (!profileId) return null;
  const named = resumeFileName?.trim();
  // The filename decides when it actually carries an extension; otherwise the
  // recorded MIME type does, because a private object name has none.
  const fromName = named ? describeResumeUrl(named) : null;
  const kind =
    fromName && fromName.extension
      ? fromName.kind
      : (kindFromMimeType(resumeMimeType) ?? "framable");
  const endpoint = kind === "word" ? "resume-preview" : "resume-file";
  return `${API_BASE}/candidates/profiles/${profileId}/${endpoint}`;
}
