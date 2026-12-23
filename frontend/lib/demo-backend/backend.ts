// Answers one API request from the demo data in this browser. Loaded only on
// the demo host, on the first API call (install.ts).
import { latency } from "@/lib/demo-sim/store";
import { apiPath, DemoRefusal, DemoReply, match, type Method } from "./router";
import "./handlers";
import { closeOverdue } from "./handlers/candidate-paper";

const json = (status: number, body: unknown, headers: Record<string, string> = {}) =>
  new Response(status === 204 ? null : JSON.stringify(body ?? null), {
    status,
    headers: { "Content-Type": "application/json", ...headers },
  });

async function readBody(request: Request): Promise<{ body: unknown; form: FormData | null }> {
  if (request.method === "GET" || request.method === "HEAD") return { body: undefined, form: null };
  const type = request.headers.get("Content-Type") ?? "";
  if (type.includes("multipart/form-data")) return { body: undefined, form: await request.formData() };
  const text = await request.text();
  if (!text) return { body: undefined, form: null };
  try {
    return { body: JSON.parse(text), form: null };
  } catch {
    return { body: text, form: null };
  }
}

export async function handle(request: Request): Promise<Response> {
  const path = apiPath(request.url);
  if (!path) return json(404, { detail: "Not found" });
  const method = request.method.toUpperCase() as Method;
  const found = match(method, path);
  if (!found) {
    // The answer the product gives an address it does not have. Said on the
    // console too, so that scripts/demo-walk.mjs fails on it.
    console.warn(`[demo] no route: ${method} ${path}`);
    return json(404, { detail: "Not Found" });
  }
  const { body, form } = await readBody(request);
  const query = new URL(request.url, "http://demo.invalid").searchParams;
  await latency();
  try {
    closeOverdue();
    const result = await found.handler({ method, path, params: found.params, query, body, form });
    if (result instanceof DemoReply) {
      if (result.body instanceof Blob) return new Response(result.body, { status: result.status, headers: result.headers });
      return json(result.status, result.body, result.headers);
    }
    return json(200, result);
  } catch (error) {
    if (error instanceof DemoRefusal) {
      return json(error.status, { detail: error.detail });
    }
    // The cause goes to the console; the page gets one plain sentence.
    console.error(`[demo] ${method} ${path} failed`, error);
    return json(500, { detail: "Something went wrong in the demo. Try again, or reset the demo data." });
  }
}
