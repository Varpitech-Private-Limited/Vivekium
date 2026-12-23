// Stand-in for object storage. An upload to a demo address is kept in this
// tab's memory and nowhere else: it may be a visitor's real document. Closing
// or reloading the tab ends it, and so does removing or replacing it, deleting
// the account and "Reset". A page then shows the file as not added.
import { getState, onReset, subscribe } from "@/lib/demo-sim/store";

const kept = new Map<string, Blob>();
/** Files the demo's data names, or did: they go when it no longer does. */
const filed = new Set<string>();

function drop(key: string): void {
  kept.delete(key);
  filed.delete(key);
  for (const [id, upload] of uploads) if (keyOf(upload.key) === key) uploads.delete(id);
}

/** Forget a file that has been read and is not needed again. */
export const removeBlob = (key: string): void => drop(keyOf(key));

/** Forget each file the data has stopped naming; `all` also takes one it never named. */
export function forgetUnused(all = false): void {
  if (all) {
    urls.forEach((url) => URL.revokeObjectURL(url));
    urls.clear();
  }
  if (!kept.size && !uploads.size) return;
  const state = JSON.stringify(getState());
  for (const key of new Set([...kept.keys(), ...[...uploads.values()].map((upload) => keyOf(upload.key))])) {
    if (state.includes(key.slice(1))) filed.add(key);
    else if (all || filed.has(key)) drop(key);
  }
}

const urls = new Set<string>();
/** An address a page can open or play the file from, until the file is forgotten. */
export function fileUrl(blob: Blob): string {
  const url = URL.createObjectURL(blob);
  urls.add(url);
  return url;
}

/** How many files are held, for the test that none is left behind. */
export const heldFiles = () => kept.size + uploads.size;

if (typeof window !== "undefined") subscribe(() => forgetUnused());
onReset(() => forgetUnused(true));

const keyOf = (key: string) => `/${key.replace(/^\/+/, "")}`;

export async function handleBlob(request: Request): Promise<Response> {
  const key = new URL(request.url).pathname;
  if (request.method === "PUT" || request.method === "POST") {
    kept.set(key, await request.blob());
    return new Response(null, { status: 200, headers: { ETag: `"${key.length}"` } });
  }
  const blob = kept.get(key);
  return blob ? new Response(blob, { status: 200 }) : new Response("Not found", { status: 404 });
}

/** A demo address for a stored object. */
export const blobUrl = (key: string) => `https://blob.demo.invalid/${key.replace(/^\/+/, "")}`;

/** The bytes stored under a key, while this tab is open. */
export const storedBlob = (key: string): Blob | undefined => kept.get(keyOf(key));

/** One file a page uploaded through `POST /uploads/{kind}` (lib/direct-upload.ts). */
export interface DemoUpload {
  id: string;
  kind: string;
  filename: string;
  contentType: string;
  sizeBytes: number;
  key: string;
  at: string;
}

const uploads = new Map<string, DemoUpload>();

/** Record an upload and the storage key its bytes go to. */
export function createUpload(kind: string, filename: string, contentType: string, sizeBytes: number): DemoUpload {
  const id = `upl-${crypto.randomUUID()}`;
  const upload = { id, kind, filename, contentType, sizeBytes, key: `uploads/${kind}/${id}`, at: new Date().toISOString() };
  uploads.set(id, upload);
  return upload;
}

/** An upload by id, for the route that names it (an apply, a project, a logo). */
export const findUpload = (id: string): DemoUpload | undefined => uploads.get(id);
