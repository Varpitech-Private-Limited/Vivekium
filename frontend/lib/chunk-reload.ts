// A JavaScript chunk that could not be loaded. React keeps the failed module,
// so rendering the page again cannot help: only a new document can.

const RELOADED_PATH = "pickready:chunk-reload";

/**
 * Takes a chunk's `<script>` out of the page when it fails. Turbopack retries a
 * failed chunk once, but if it finds such a script it waits for that one, and a
 * script that has already failed never answers: the page waited for ever. It
 * runs first in `<head>`, because the document's own scripts can fail before
 * any module has run.
 */
export const DROP_FAILED_CHUNK_SCRIPTS =
  'addEventListener("error",function(e){var s=e.target;if(s&&s.tagName==="SCRIPT"&&s.src.indexOf("/_next/static/chunks/")>=0)s.remove()},true)';

export function isChunkLoadFailure(raw: unknown): boolean {
  const message = raw instanceof Error ? `${raw.name}: ${raw.message}` : String(raw ?? "");
  return (
    message.includes("ChunkLoadError") ||
    message.includes("Loading chunk") ||
    message.includes("Loading CSS chunk") ||
    // A stale entry can surface as a bare module-factory error.
    message.includes("Cannot find module") ||
    message.includes("Failed to fetch dynamically imported module")
  );
}

/**
 * Reloads the page if `error` is a chunk failure, once per address in a row: a
 * second failure at the same address stays on screen, whatever time has passed.
 * With session storage off there is nothing to count with, so it never reloads
 * by itself. Offline it does not either: the browser would put its own error
 * page where "Try again" is. "Try again" always can.
 */
export function reloadOnChunkFailure(error: unknown): void {
  if (!isChunkLoadFailure(error) || navigator.onLine === false) return;
  const path = window.location.pathname;
  try {
    if (window.sessionStorage.getItem(RELOADED_PATH) === path) return;
    window.sessionStorage.setItem(RELOADED_PATH, path);
  } catch (storageError) {
    console.warn("no automatic reload: session storage is off", storageError instanceof Error ? storageError.name : "");
    return;
  }
  window.location.reload();
}
