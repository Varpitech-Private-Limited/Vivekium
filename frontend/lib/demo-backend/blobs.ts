// Stand-in for object storage: an upload to a demo address is kept in this
// browser, and reading it back returns the same bytes, after a reload too.
import { DEMO_FILES } from "@/lib/demo-sim/store";

const kept = new Map<string, Blob>();

/** The files kept by an earlier page, read once before the first request is answered. */
let read: Promise<void> | null = null;
export const filesRead = (): Promise<void> => (read ??= restore());

async function restore(): Promise<void> {
  if (typeof caches === "undefined") return;
  const store = await caches.open(DEMO_FILES);
  for (const request of await store.keys()) {
    const response = await store.match(request);
    const key = new URL(request.url).pathname;
    if (response && !kept.has(key)) kept.set(key, await response.blob());
  }
}

async function keep(url: string, key: string, blob: Blob): Promise<void> {
  kept.set(key, blob);
  if (typeof caches === "undefined") return;
  const store = await caches.open(DEMO_FILES);
  await store.put(url, new Response(blob, { headers: { "Content-Type": blob.type } }));
}

const keyOf = (key: string) => `/${key.replace(/^\/+/, "")}`;

export async function handleBlob(request: Request): Promise<Response> {
  const key = new URL(request.url).pathname;
  if (request.method === "PUT" || request.method === "POST") {
    await keep(request.url, key, await request.blob());
    return new Response(null, { status: 200, headers: { ETag: `"${key.length}"` } });
  }
  const blob = kept.get(key);
  return blob ? new Response(blob, { status: 200 }) : new Response("Not found", { status: 404 });
}

/** A demo address for a stored object. */
export const blobUrl = (key: string) => `https://blob.demo.invalid/${key.replace(/^\/+/, "")}`;

/** The bytes stored under a key. */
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
