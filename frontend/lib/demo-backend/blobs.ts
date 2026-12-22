// Stand-in for object storage: an upload to a demo address is kept in memory
// for this tab, and reading it back returns the same bytes.
const kept = new Map<string, Blob>();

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
